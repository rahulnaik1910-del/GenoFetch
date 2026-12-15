import time

from pathlib import Path
from pyfaidx import Fasta

from genofetch_core_v20 import (
    REFERENCES,
    validate_query_identifiers,
    write_csv
)

from query_validation_v20 import get_valid_queries


SEQUENCE_REPORT_COLUMNS = [
    "query_id",
    "chromosome",
    "start",
    "end",
    "length",
    "status",
    "message"
]


def extract_sequences(species, queries):

    started = time.perf_counter()

    queries = validate_query_identifiers(queries)

    if species not in REFERENCES:

        raise ValueError(
            f"Unknown reference genome: {species}"
        )

    reference = REFERENCES[species][0]

    if not reference.is_file():

        raise FileNotFoundError(reference)

    fasta_lines = []
    reports = []

    with Fasta(
        str(reference),
        as_raw=True,
        sequence_always_upper=True
    ) as genome:

        chrom_limits = {
            chrom: len(genome[chrom])
            for chrom in genome.keys()
        }

        for query in queries:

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

                validated = get_valid_queries(
                    [{
                        "chromosome": chromosome,
                        "start": str(start),
                        "end": str(end)
                    }],
                    chrom_limits,
                    True
                )

                if len(validated) != 1:

                    raise ValueError(
                        "Query validation failed"
                    )

                sequence = str(
                    genome[chromosome][start - 1:end]
                )

                expected_length = end - start + 1

                if len(sequence) != expected_length:

                    raise ValueError(
                        "Extracted length mismatch"
                    )

                fasta_lines.append(
                    f">query_{query_id}|"
                    f"{chromosome}:{start}-{end}"
                )

                for index in range(
                    0, len(sequence), 60
                ):

                    fasta_lines.append(
                        sequence[index:index + 60]
                    )

                report.update({
                    "start": start,
                    "end": end,
                    "length": len(sequence),
                    "status": "PASS",
                    "message": ""
                })

            except (ValueError, TypeError) as error:

                report["message"] = str(error)

            reports.append(report)

    elapsed = time.perf_counter() - started

    return {
        "fasta": "\n".join(fasta_lines),
        "reports": reports,
        "elapsed": elapsed
    }


def save_sequence_results(result, output_dir):

    output_dir = Path(output_dir)

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    fasta = result["fasta"]

    fasta_path = output_dir / "sequences.fasta"

    fasta_path.write_text(
        fasta + "\n" if fasta else "",
        encoding="utf-8"
    )

    write_csv(
        output_dir / "report.csv",
        result["reports"],
        SEQUENCE_REPORT_COLUMNS
    )

    return output_dir


def print_sequence_summary(result):

    reports = result["reports"]

    passed = sum(
        row["status"] == "PASS"
        for row in reports
    )

    failed = sum(
        row["status"] == "FAIL"
        for row in reports
    )

    bases = sum(
        row["length"]
        for row in reports
        if row["status"] == "PASS"
    )

    print("\n===== GENOFETCH v2.1 =====")
    print("Mode: Sequence-only extraction")
    print("Data source: Reference FASTA")
    print("Annotation processing: Not required")
    print("Submitted queries:", len(reports))
    print("Passed queries:", passed)
    print("Failed queries:", failed)
    print("Extracted nucleotides:", bases)
    print("Algorithm: Indexed FASTA retrieval")

    print(
        "Processing time:",
        f'{result["elapsed"]:.6f}',
        "seconds"
    )


if __name__ == "__main__":

    from tempfile import TemporaryDirectory

    print("\n===== SEQUENCE ENGINE TEST =====")

    queries = [{
        "query_id": "TEST_1",
        "chromosome": "U00096.3",
        "start": "10000",
        "end": "19000"
    }]

    result = extract_sequences(
        "ecoli",
        queries
    )

    print_sequence_summary(result)

    report = result["reports"][0]

    sequence = "".join(
        line
        for line in result["fasta"].splitlines()
        if not line.startswith(">")
    )

    checks = {
        "Report count":
            len(result["reports"]) == 1,

        "Query status":
            report["status"] == "PASS",

        "Expected sequence length":
            len(sequence) == 9001,

        "Report sequence length":
            report["length"] == 9001,

        "Uppercase sequence":
            sequence == sequence.upper(),

        "Original query identifier":
            report["query_id"] == "TEST_1",

        "FASTA header":
            result["fasta"].startswith(
                ">query_TEST_1|U00096.3:10000-19000"
            )
    }

    with TemporaryDirectory() as directory:

        output = save_sequence_results(
            result,
            directory
        )

        checks["FASTA export"] = (
            output / "sequences.fasta"
        ).is_file()

        checks["Report export"] = (
            output / "report.csv"
        ).is_file()

        checks["Sequence-only output files"] = (
            {file.name for file in output.iterdir()}
            == {"sequences.fasta", "report.csv"}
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

        print("SEQUENCE ENGINE: PASS")

    else:

        print("SEQUENCE ENGINE: FAIL")

        raise SystemExit(1)
