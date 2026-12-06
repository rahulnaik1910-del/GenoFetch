import ast
import csv
import time
import hashlib
import json

from pathlib import Path
from collections import defaultdict
from urllib.parse import unquote
from pyfaidx import Fasta
from intervaltree import IntervalTree

REFERENCE = Path("data/arabidopsis_TAIR10.fa")
GFF_FILE = Path("data/arabidopsis_TAIR10.gff3")

HAS_FASTA = True
HAS_GFF = True

FEATURES = {
    "gene", "mRNA", "transcript",
    "exon", "CDS",
    "five_prime_UTR", "three_prime_UTR"
}

with Fasta(str(REFERENCE)) as genome:
    CHROM_LIMITS = {
        chrom: len(genome[chrom])
        for chrom in genome.keys()
    }

def load_engine(filename):

    source = Path(filename).read_text(
        encoding="utf-8-sig"
    )

    tree = ast.parse(source)

    names = {
        "parse_attributes",
        "extract_data",
        "extract_data_linear",
        "extract_data_indexed"
    }

    nodes = []

    for node in tree.body:

        if isinstance(node, ast.FunctionDef):
            if node.name in names:
                nodes.append(node)

        elif isinstance(node, ast.Assign):
            if any(
                isinstance(target, ast.Name)
                and target.id == "HYBRID_THRESHOLD"
                for target in node.targets
            ):
                nodes.append(node)

    namespace = globals().copy()

    exec(
        compile(
            ast.Module(body=nodes, type_ignores=[]),
            filename,
            "exec"
        ),
        namespace
    )

    return namespace["extract_data"]

def fingerprint(result):

    payload = {
        "fasta": result["fasta"],
        "annotations": result["annotations"],
        "reports": result["reports"]
    }

    return hashlib.sha256(
        json.dumps(
            payload, sort_keys=True
        ).encode("utf-8")
    ).hexdigest()

engines = {
    "v1.7": load_engine("app_v1_7.py"),
    "v1.8": load_engine("app_v1_8.py"),
    "v1.9": load_engine("app_v1_9.py")
}

with open(
    "data/benchmarks/benchmark_1000.csv",
    encoding="utf-8-sig",
    newline=""
) as file:
    all_queries = list(csv.DictReader(file))

assert len(all_queries) >= 1000

sizes = [10, 100, 349, 350, 351, 500, 1000]

results = []

print("=" * 60)
print("GENOFETCH v1.9 REAL DATA VALIDATION")
print("=" * 60)

for size in sizes:

    queries = all_queries[:size]

    print(f"\nTesting {size} queries")

    hashes = {}
    all_passed = True

    for version, engine in engines.items():

        started = time.perf_counter()
        result = engine(queries)
        elapsed = time.perf_counter() - started

        hashes[version] = fingerprint(result)

        passed = sum(
            row["status"] == "PASS"
            for row in result["reports"]
        )

        all_passed = all_passed and passed == size

        algorithm = result.get(
            "algorithm",
            "Linear search" if version == "v1.7"
            else "IntervalTree"
        )

        if version == "v1.9":
            selected = result.get("algorithm")

        print(
            f"{version} | {algorithm} | "
            f"{elapsed:.3f}s | PASS {passed}/{size}"
        )

    expected = (
        "Linear search" if size < 350
        else "IntervalTree"
    )

    identical = len(set(hashes.values())) == 1
    correct = selected == expected

    status = (
        identical and correct and all_passed
    )

    results.append({
        "queries": size,
        "expected_algorithm": expected,
        "selected_algorithm": selected,
        "outputs_identical": identical,
        "all_queries_passed": all_passed,
        "validation": "PASS" if status else "FAIL"
    })

    print("Output equivalence:", identical)
    print("Correct algorithm:", correct)
    print("Validation:", "PASS" if status else "FAIL")

folder = Path("benchmarks")
folder.mkdir(exist_ok=True)

with (folder / "hybrid_validation_v19.csv").open(
    "w", newline="", encoding="utf-8"
) as file:

    writer = csv.DictWriter(
        file, fieldnames=results[0].keys()
    )

    writer.writeheader()
    writer.writerows(results)

passed_tests = sum(
    row["validation"] == "PASS"
    for row in results
)

print("\n" + "=" * 60)
print("VALIDATION COMPLETED")
print(f"Successful tests: {passed_tests}/{len(sizes)}")
print("Total extraction runs:", len(sizes) * len(engines))
print("Results saved: hybrid_validation_v19.csv")
print("=" * 60)
