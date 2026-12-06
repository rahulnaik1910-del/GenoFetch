import csv
import hashlib
import time

from pathlib import Path
from pyfaidx import Fasta
from adaptive_engine_v20 import select_algorithm
from query_validation_v20 import get_valid_queries

ROOT = Path(__file__).resolve().parent

REFERENCES = {
    "ecoli": (
        ROOT / "data/genomes/escherichia_coli_asm584v2/genome.fa",
        ROOT / "data/genomes/escherichia_coli_asm584v2/annotations.gff3"
    ),
    "yeast": (
        ROOT / "data/genomes/saccharomyces_cerevisiae_r64/genome.fa",
        ROOT / "data/genomes/saccharomyces_cerevisiae_r64/annotations.gff3"
    ),
    "arabidopsis": (
        ROOT / "data/arabidopsis_TAIR10.fa",
        ROOT / "data/arabidopsis_TAIR10.gff3"
    )
}

REPORT_COLUMNS = [
    "query_id", "chromosome", "start", "end",
    "length", "annotation_count", "status", "message"
]

ANNOTATION_COLUMNS = [
    "query_id", "chromosome", "query_start",
    "query_end", "feature_type", "feature_start",
    "feature_end", "strand", "feature_id",
    "parent", "name", "description"
]


def create_engine(species):

    if species not in REFERENCES:
        raise ValueError("Unknown reference genome: " + species)

    reference, gff_file = REFERENCES[species]

    if not reference.is_file():
        raise FileNotFoundError(reference)

    if not gff_file.is_file():
        raise FileNotFoundError(gff_file)

    with Fasta(str(reference)) as genome:

        chrom_limits = {
            chrom: len(genome[chrom])
            for chrom in genome.keys()
        }

    helper = ROOT / "validate_hybrid_v19.py"

    source = helper.read_text(encoding="utf-8-sig")

    marker = "engines = {"

    if marker not in source:
        raise RuntimeError("Backend loader marker not found")

    namespace = globals().copy()

    exec(
        compile(
            source.split(marker, 1)[0],
            str(helper),
            "exec"
        ),
        namespace
    )

    engine = namespace["load_engine"](
        str(ROOT / "app_v2_0.py")
    )

    engine.__globals__.update({
        "REFERENCE": reference,
        "GFF_FILE": gff_file,
        "HAS_FASTA": True,
        "HAS_GFF": True,
        "CHROM_LIMITS": chrom_limits,
        "select_algorithm": select_algorithm,
        "get_valid_queries": get_valid_queries,
        "time": time
    })

    return engine


def restore_query_identifiers(result, queries):

    # Map internal numeric IDs to original input IDs
    id_map = {
        str(index): str(query.get("query_id") or index)
        for index, query in enumerate(queries, 1)
    }

    # Restore report identifiers
    for row in result["reports"]:
        row["query_id"] = id_map[str(row["query_id"])]

    # Restore annotation identifiers
    for row in result["annotations"]:
        row["query_id"] = id_map[str(row["query_id"])]

    # Normalize FASTA representation
    fasta = result["fasta"]

    if isinstance(fasta, (list, tuple)):
        fasta = "\n".join(fasta)

    if isinstance(fasta, bytes):
        fasta = fasta.decode("utf-8")

    # Restore FASTA header identifiers
    updated_lines = []

    for line in fasta.splitlines():

        if line.startswith(">query_"):

            identifier, separator, remaining = (
                line[len(">query_"):].partition("|")
            )

            if not separator:
                raise ValueError("Unexpected FASTA header")

            original_id = id_map[identifier]

            line = (
                ">query_" + original_id
                + separator + remaining
            )

        updated_lines.append(line)

    result["fasta"] = "\n".join(updated_lines)

    return result


def validate_query_identifiers(queries):

    import re

    safe_pattern = re.compile(r"[A-Za-z0-9_.-]+")

    seen = {}
    validated = []

    for index, query in enumerate(queries, 1):

        query = dict(query)

        raw_id = query.get("query_id")

        if raw_id is None or raw_id == "":
            identifier = str(index)
        else:
            identifier = str(raw_id)

        if not safe_pattern.fullmatch(identifier):

            raise ValueError(
                f"Unsafe query identifier at row {index}: "
                f"{identifier!r}. "
                "Use letters, numbers, underscores, "
                "periods or hyphens only."
            )

        if identifier in seen:

            raise ValueError(
                f"Duplicate query identifier "
                f"{identifier!r} at rows "
                f"{seen[identifier]} and {index}. "
                "Query identifiers must be unique."
            )

        seen[identifier] = index

        query["query_id"] = identifier

        validated.append(query)

    return validated


def run_queries(species, queries):

    queries = validate_query_identifiers(queries)

    engine = create_engine(species)

    result = engine(queries)

    return restore_query_identifiers(result, queries)


def write_csv(path, records, fields):

    with path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=fields,
            extrasaction="ignore"
        )

        writer.writeheader()
        writer.writerows(records)


def save_results(result, output_dir):

    output_dir = Path(output_dir)

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    fasta = result["fasta"]

    if isinstance(fasta, (list, tuple)):
        fasta = "\n".join(fasta)

    if isinstance(fasta, bytes):
        fasta = fasta.decode("utf-8")

    fasta_path = output_dir / "sequences.fasta"

    fasta_path.write_text(
        fasta.rstrip() + "\n" if fasta.strip() else "",
        encoding="utf-8"
    )

    write_csv(
        output_dir / "annotations.csv",
        result["annotations"],
        ANNOTATION_COLUMNS
    )

    write_csv(
        output_dir / "report.csv",
        result["reports"],
        REPORT_COLUMNS
    )

    return output_dir


def print_summary(result):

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
        int(row["length"])
        for row in reports
        if row["status"] == "PASS"
    )

    print("\n===== GENOFETCH EXECUTION SUMMARY =====")
    print("Submitted queries:", len(reports))
    print("Passed queries:", passed)
    print("Failed queries:", failed)
    print("Extracted nucleotides:", bases)
    print("Annotation records:", len(result["annotations"]))
    print("Selected algorithm:", result["algorithm"])
    print("Processing time:", f'{result["elapsed"]:.6f}', "seconds")


if __name__ == "__main__":

    print("\n===== GENOFETCH STANDALONE CORE TEST =====")

    app = ROOT / "app_v2_0.py"

    original_hash = hashlib.sha256(
        app.read_bytes()
    ).hexdigest()

    queries = [{
        "query_id": "1",
        "chromosome": "U00096.3",
        "start": "10000",
        "end": "19000"
    }]

    result = run_queries("ecoli", queries)

    print_summary(result)

    assert len(result["reports"]) == 1

    report = result["reports"][0]

    assert report["status"] == "PASS"

    assert int(report["length"]) == 9001

    assert len(result["annotations"]) == 24

    output = save_results(
        result,
        ROOT / "outputs/cli_core_test"
    )

    print("\n===== VALIDATION =====")
    print("Query processing: PASS")
    print("Expected sequence length: 9001 bp")
    print("Sequence length validation: PASS")
    print("Expected annotation records: 24")
    print("Annotation count validation: PASS")

    assert hashlib.sha256(
        app.read_bytes()
    ).hexdigest() == original_hash

    print("Original web application unchanged: PASS")

    print("\nOutput directory:", output)

    print("\nGENOFETCH STANDALONE CORE: PASS")
