import csv
import re
from reference_registry_v21 import load_registry
import time

from pathlib import Path

from genofetch_paths import HOME as ROOT

REFERENCES = {}

# Load custom references at process startup; preserve built-in aliases.
for alias, entry in load_registry().items():
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", alias) or alias in REFERENCES:
        raise ValueError(f"Invalid or reserved reference alias: {alias}")
    if not isinstance(entry, dict):
        raise ValueError(f"Invalid registry entry: {alias}")
    paths = (Path(entry["fasta"]), Path(entry["gff"]) if entry.get("gff") is not None else None)
    if not all(path is None or path.is_absolute() for path in paths):
        raise ValueError(f"Reference paths must be absolute: {alias}")
    REFERENCES[alias] = paths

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
    # Local imports avoid circular imports of shared core utilities.
    from sequence_engine_v21 import extract_sequences
    from annotation_engine_v21 import extract_annotations

    started = time.perf_counter()
    queries = validate_query_identifiers(queries)
    if species not in REFERENCES:
        raise ValueError(f"Unknown reference genome: {species}")
    if REFERENCES[species][1] is None:
        raise ValueError("No GFF3 registered; use seq or batch-seq for this reference")
    sequence = extract_sequences(species, queries)
    annotation = extract_annotations(species, queries)
    reports = []
    if len(sequence["reports"]) != len(annotation["reports"]) or len(sequence["reports"]) != len(queries):
        raise RuntimeError("Engine report count mismatch")
    for seq, ann in zip(sequence["reports"], annotation["reports"]):
        for field in ("query_id", "chromosome", "start", "end", "length", "status"):
            if seq[field] != ann[field]:
                raise RuntimeError(f"Engine disagreement for query {seq['query_id']}: {field}")
        row = dict(ann)
        row["message"] = "Extraction successful" if seq["status"] == "PASS" else seq["message"]
        reports.append(row)
    return {
        "fasta": sequence["fasta"],
        "annotations": annotation["annotations"],
        "reports": reports,
        "algorithm": annotation["algorithm"],
        "adaptive_decision": annotation["adaptive_decision"],
        "elapsed": time.perf_counter() - started,
    }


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
    result = run_queries("ecoli", [{"query_id": "1", "chromosome": "U00096.3", "start": "10000", "end": "19000"}])
    print_summary(result)
    assert len(result["reports"]) == 1
    assert result["reports"][0]["status"] == "PASS"
    assert result["reports"][0]["length"] == 9001
    assert len(result["annotations"]) == 24
    print("GENOFETCH STANDALONE CORE: PASS")
