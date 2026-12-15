import time

from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote
from pyfaidx import Fasta
from intervaltree import IntervalTree

from genofetch_core_v20 import (
    REFERENCES,
    ANNOTATION_COLUMNS,
    validate_query_identifiers,
    write_csv
)

from adaptive_engine_v20 import select_algorithm


FEATURES = {
    "gene",
    "mRNA",
    "transcript",
    "exon",
    "CDS",
    "five_prime_UTR",
    "three_prime_UTR"
}


ANNOTATION_REPORT_COLUMNS = [
    "query_id",
    "chromosome",
    "start",
    "end",
    "length",
    "annotation_count",
    "status",
    "message"
]


def parse_attributes(text):

    attributes = {}

    for item in text.split(";"):

        if "=" in item:

            key, value = item.split("=", 1)

            attributes[key] = unquote(value)

    return attributes


def get_chromosome_limits(reference):

    with Fasta(str(reference)) as genome:

        return {
            chromosome: len(genome[chromosome])
            for chromosome in genome.keys()
        }


def prepare_queries(queries, chrom_limits):

    valid_queries = defaultdict(list)

    reports = []

    for index, query in enumerate(queries):

        query_id = query["query_id"]

        chromosome = str(
            query.get("chromosome") or ""
        ).strip()

        start_text = str(
            query.get("start")
            if query.get("start") is not None
            else ""
        ).strip()

        end_text = str(
            query.get("end")
            if query.get("end") is not None
            else ""
        ).strip()

        report = {
            "query_id": query_id,
            "chromosome": chromosome,
            "start": start_text,
            "end": end_text,
            "length": 0,
            "annotation_count": 0,
            "status": "FAIL",
            "message": ""
        }

        try:

            if chromosome not in chrom_limits:

                raise ValueError(
                    "Chromosome not found"
                )

            start = int(start_text)
            end = int(end_text)

            if start < 1:

                raise ValueError(
                    "Start must be at least 1"
                )

            if end < start:

                raise ValueError(
                    "End must be greater than "
                    "or equal to start"
                )

            if end > chrom_limits[chromosome]:

                raise ValueError(
                    "End exceeds chromosome length"
                )

            valid_queries[chromosome].append({
                "index": index,
                "query_id": query_id,
                "chromosome": chromosome,
                "start": start,
                "end": end
            })

            report.update({
                "start": start,
                "end": end,
                "length": end - start + 1,
                "status": "PASS",
                "message": (
                    "Annotation extraction successful"
                )
            })

        except (ValueError, TypeError) as error:

            report["message"] = str(error)

        reports.append(report)

    return valid_queries, reports


def read_features(gff_file, active_chromosomes):

    with gff_file.open(
        encoding="utf-8"
    ) as handle:

        for line in handle:

            if line.startswith("##FASTA"):

                break

            if line.startswith("#") or not line.strip():

                continue

            columns = line.rstrip("\r\n").split("\t")

            if len(columns) != 9:

                continue

            (
                chromosome,
                source,
                feature,
                feature_start,
                feature_end,
                score,
                strand,
                phase,
                attributes_text
            ) = columns

            if chromosome not in active_chromosomes:

                continue

            if feature not in FEATURES:

                continue

            try:

                feature_start = int(feature_start)

                feature_end = int(feature_end)

            except ValueError:

                continue

            if (
                feature_start < 1
                or feature_end < feature_start
            ):

                continue

            yield {
                "chromosome": chromosome,
                "feature_type": feature,
                "feature_start": feature_start,
                "feature_end": feature_end,
                "strand": strand,
                "attributes_text": attributes_text
            }


def make_annotation(query, feature, attrs):

    return {
        "query_id": query["query_id"],

        "chromosome": feature["chromosome"],

        "query_start": query["start"],

        "query_end": query["end"],

        "feature_type": feature["feature_type"],

        "feature_start": feature["feature_start"],

        "feature_end": feature["feature_end"],

        "strand": feature["strand"],

        "feature_id": attrs.get("ID", ""),

        "parent": attrs.get("Parent", ""),

        "name": attrs.get("Name", ""),

        "description": attrs.get("description", "")
    }


def extract_linear(
    gff_file,
    valid_queries,
    reports
):

    annotations = []

    for feature in read_features(
        gff_file,
        valid_queries
    ):

        chromosome = feature["chromosome"]

        attrs = None

        for query in valid_queries[chromosome]:

            overlaps = (
                feature["feature_start"]
                <= query["end"]
                and feature["feature_end"]
                >= query["start"]
            )

            if not overlaps:

                continue

            if attrs is None:

                attrs = parse_attributes(
                    feature["attributes_text"]
                )

            annotations.append(
                make_annotation(
                    query,
                    feature,
                    attrs
                )
            )

            reports[
                query["index"]
            ]["annotation_count"] += 1

    return annotations


def extract_indexed(
    gff_file,
    valid_queries,
    reports
):

    query_trees = {}

    query_lookup = {}

    annotations = []

    for chromosome, queries in valid_queries.items():

        tree = IntervalTree()

        for query in queries:

            index = query["index"]

            query_lookup[index] = query

            tree.addi(
                query["start"],
                query["end"] + 1,
                index
            )

        query_trees[chromosome] = tree

    for feature in read_features(
        gff_file,
        valid_queries
    ):

        chromosome = feature["chromosome"]

        matches = query_trees[chromosome].overlap(
            feature["feature_start"],
            feature["feature_end"] + 1
        )

        if not matches:

            continue

        attrs = parse_attributes(
            feature["attributes_text"]
        )

        for interval in sorted(
            matches,
            key=lambda item: item.data
        ):

            query = query_lookup[interval.data]

            annotations.append(
                make_annotation(
                    query,
                    feature,
                    attrs
                )
            )

            reports[
                query["index"]
            ]["annotation_count"] += 1

    return annotations


def extract_annotations(species, queries):

    started = time.perf_counter()

    queries = validate_query_identifiers(
        queries
    )

    if species not in REFERENCES:

        raise ValueError(
            f"Unknown reference genome: {species}"
        )

    fasta_file, gff_file = REFERENCES[species]

    if not fasta_file.is_file():

        raise FileNotFoundError(
            f"Reference FASTA missing: {fasta_file}"
        )

    if gff_file is None:
        raise ValueError("No GFF3 registered; use seq or batch-seq for this reference")

    if not gff_file.is_file():

        raise FileNotFoundError(
            f"Annotation GFF3 missing: {gff_file}"
        )

    chrom_limits = get_chromosome_limits(
        fasta_file
    )

    valid_queries, reports = prepare_queries(
        queries,
        chrom_limits
    )

    workload = [
        query
        for group in valid_queries.values()
        for query in group
    ]

    decision = select_algorithm(
        workload,
        gff_file,
        features=FEATURES
    )

    algorithm = decision["algorithm"]

    if not workload:

        annotations = []

        algorithm = "Not required"

    elif algorithm == "IntervalTree":

        annotations = extract_indexed(
            gff_file,
            valid_queries,
            reports
        )

    else:

        annotations = extract_linear(
            gff_file,
            valid_queries,
            reports
        )

        algorithm = "Linear search"

    elapsed = time.perf_counter() - started

    return {
        "annotations": annotations,
        "reports": reports,
        "algorithm": algorithm,
        "adaptive_decision": decision,
        "elapsed": elapsed
    }


def save_annotation_results(result, output_dir):

    output_dir = Path(output_dir)

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    write_csv(
        output_dir / "annotations.csv",
        result["annotations"],
        ANNOTATION_COLUMNS
    )

    write_csv(
        output_dir / "report.csv",
        result["reports"],
        ANNOTATION_REPORT_COLUMNS
    )

    return output_dir


def print_annotation_summary(result):

    reports = result["reports"]

    passed = sum(
        row["status"] == "PASS"
        for row in reports
    )

    failed = sum(
        row["status"] == "FAIL"
        for row in reports
    )

    queried_bases = sum(
        row["length"]
        for row in reports
        if row["status"] == "PASS"
    )

    print("\n===== GENOFETCH v2.1 =====")
    print("Mode: Annotation-only extraction")
    print("Data source: Reference GFF3")
    print("Boundary validation: FASTA index")
    print("DNA extraction: Not required")
    print("Submitted queries:", len(reports))
    print("Passed queries:", passed)
    print("Failed queries:", failed)
    print("Queried region length:", queried_bases)
    print(
        "Annotation records:",
        len(result["annotations"])
    )
    print(
        "Selected algorithm:",
        result["algorithm"]
    )
    print(
        "Weighted workload:",
        result["adaptive_decision"]["weighted_queries"]
    )
    print(
        "Processing time:",
        f'{result["elapsed"]:.6f}',
        "seconds"
    )


if __name__ == "__main__":

    from tempfile import TemporaryDirectory

    print("\n===== ANNOTATION ENGINE TEST =====")

    queries = [{
        "query_id": "ANN_TEST_1",
        "chromosome": "U00096.3",
        "start": "10000",
        "end": "19000"
    }]

    result = extract_annotations(
        "ecoli",
        queries
    )

    print_annotation_summary(result)

    annotations = result["annotations"]

    report = result["reports"][0]

    checks = {
        "Report count":
            len(result["reports"]) == 1,

        "Query successful":
            report["status"] == "PASS",

        "Expected query length":
            report["length"] == 9001,

        "Expected annotation count":
            len(annotations) == 24,

        "Report annotation count":
            report["annotation_count"] == 24,

        "Original query identifier":
            report["query_id"] == "ANN_TEST_1",

        "Annotation query identifiers":
            bool(annotations)
            and all(
                row["query_id"] == "ANN_TEST_1"
                for row in annotations
            ),

        "Supported feature types":
            bool(annotations)
            and all(
                row["feature_type"] in FEATURES
                for row in annotations
            ),

        "Correct annotation overlap":
            bool(annotations)
            and all(
                row["feature_start"] <= 19000
                and row["feature_end"] >= 10000
                for row in annotations
            ),

        "Annotation schema":
            bool(annotations)
            and all(
                set(row) == set(ANNOTATION_COLUMNS)
                for row in annotations
            ),

        "Linear algorithm selected":
            result["algorithm"] == "Linear search",

        "No DNA sequence in result":
            "fasta" not in result
    }

    with TemporaryDirectory() as directory:

        output = save_annotation_results(
            result,
            directory
        )

        checks["Annotation CSV export"] = (
            output / "annotations.csv"
        ).is_file()

        checks["Report CSV export"] = (
            output / "report.csv"
        ).is_file()

        checks["Annotation-only output files"] = (
            {file.name for file in output.iterdir()}
            == {"annotations.csv", "report.csv"}
        )

    print("\n===== VALIDATION RESULTS =====")

    for name, status in checks.items():

        print(
            "[PASS]" if status else "[FAIL]",
            name
        )

    passed = sum(checks.values())

    print("\nChecks passed:", passed)
    print("Total checks:", len(checks))

    if all(checks.values()):

        print("ANNOTATION ENGINE: PASS")

    else:

        print("ANNOTATION ENGINE: FAIL")

        raise SystemExit(1)
