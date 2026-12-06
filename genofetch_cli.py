import argparse
import csv
import sys

from pathlib import Path
from pyfaidx import Fasta

from genofetch_core_v20 import (
    ROOT,
    REFERENCES,
    run_queries,
    save_results,
    print_summary
)

from gene_visualizer_adaptive_v20 import (
    make_adaptive_structure
)

VERSION = "2.0 CLI Prototype"


def list_genomes(args):

    print("\n===== GENOFETCH LOCAL GENOMES =====")

    for species, paths in REFERENCES.items():

        reference, annotation = paths

        available = (
            reference.is_file()
            and annotation.is_file()
        )

        status = "AVAILABLE" if available else "MISSING"

        print(f"\nGenome: {species}")
        print("Status:", status)
        print("FASTA:", reference)
        print("GFF3:", annotation)

    return 0


def list_chromosomes(args):

    reference, annotation = REFERENCES[args.genome]

    print("\n===== CHROMOSOME INFORMATION =====")
    print("Genome:", args.genome)

    with Fasta(str(reference)) as genome:

        for chromosome in genome.keys():

            print(
                chromosome,
                "| Length:",
                len(genome[chromosome]),
                "bp"
            )

    return 0


def single_query(args):

    return [{
        "query_id": "1",
        "chromosome": args.chr,
        "start": str(args.start),
        "end": str(args.end)
    }]


def execute_extraction(args, queries):

    print("\n===== GENOFETCH v2.0 CLI =====")
    print("Genome:", args.genome)
    print("Data source: Local reference files")
    print("Submitted queries:", len(queries))

    result = run_queries(args.genome, queries)

    output = save_results(result, args.outdir)

    print_summary(result)

    print("\n===== GENERATED OUTPUT FILES =====")

    for filename in [
        "sequences.fasta",
        "annotations.csv",
        "report.csv"
    ]:

        path = output / filename

        print(
            path.resolve(),
            "|",
            path.stat().st_size,
            "bytes"
        )

    return result


def extract_region(args):

    result = execute_extraction(
        args,
        single_query(args)
    )

    return int(
        any(
            row["status"] == "FAIL"
            for row in result["reports"]
        )
    )


def batch_extract(args):

    path = Path(args.queries)

    if not path.is_file():
        raise FileNotFoundError(path)

    with path.open(
        encoding="utf-8-sig",
        newline=""
    ) as f:

        reader = csv.DictReader(f)

        required = {
            "chromosome",
            "start",
            "end"
        }

        if not required.issubset(
            set(reader.fieldnames or [])
        ):
            raise ValueError(
                "CSV requires chromosome, start, end columns"
            )

        queries = []

        for index, row in enumerate(reader, 1):

            queries.append({
                "query_id": row.get("query_id") or str(index),
                "chromosome": row["chromosome"],
                "start": row["start"],
                "end": row["end"]
            })

    if not queries:
        raise ValueError("Query file is empty")

    result = execute_extraction(args, queries)

    return int(
        any(
            row["status"] == "FAIL"
            for row in result["reports"]
        )
    )


def visualize_region(args):

    result = execute_extraction(
        args,
        single_query(args)
    )

    if result["reports"][0]["status"] != "PASS":

        print("Visualization cancelled: Invalid query")

        return 1

    image, mode = make_adaptive_structure(
        chromosome=args.chr,
        region_start=args.start,
        region_end=args.end,
        annotations=result["annotations"],
        output_format=args.format
    )

    print("\n===== GENE STRUCTURE VISUALIZATION =====")
    print("Visualization mode:", mode)

    if image is None:

        print("No supported gene structure available")

        return 0

    path = Path(args.outdir) / (
        "gene_structure." + args.format
    )

    path.write_bytes(image)

    print("Output format:", args.format.upper())
    print("Image size:", len(image), "bytes")
    print("Saved figure:", path.resolve())
    print("Visualization export: COMPLETED")

    return 0


def add_genome_argument(parser):

    parser.add_argument(
        "--genome",
        required=True,
        choices=sorted(REFERENCES),
        help="Select a local reference genome"
    )


def add_region_arguments(parser):

    add_genome_argument(parser)

    parser.add_argument(
        "--chr",
        required=True,
        help="Chromosome identifier"
    )

    parser.add_argument(
        "--start",
        required=True,
        type=int,
        help="1-based starting coordinate"
    )

    parser.add_argument(
        "--end",
        required=True,
        type=int,
        help="Inclusive ending coordinate"
    )


def add_output_argument(parser, default):

    parser.add_argument(
        "--outdir",
        default=str(ROOT / "outputs" / default),
        help="Output directory"
    )


def main():

    parser = argparse.ArgumentParser(
        prog="GenoFetch",
        description=(
            "GenoFetch v2.0 - Adaptive genomic region "
            "extraction and gene structure visualization. "
            "Uses locally stored reference datasets."
        )
    )

    parser.add_argument(
        "--version",
        action="version",
        version="GenoFetch " + VERSION
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True
    )

    genomes = commands.add_parser(
        "genomes",
        help="List available local reference genomes"
    )

    genomes.set_defaults(func=list_genomes)

    chromosomes = commands.add_parser(
        "chromosomes",
        help="List chromosome identifiers and lengths"
    )

    add_genome_argument(chromosomes)

    chromosomes.set_defaults(func=list_chromosomes)

    extract = commands.add_parser(
        "extract",
        help="Extract a single genomic region"
    )

    add_region_arguments(extract)

    add_output_argument(
        extract,
        "cli_single"
    )

    extract.set_defaults(func=extract_region)

    batch = commands.add_parser(
        "batch",
        help="Process multiple genomic queries from CSV"
    )

    add_genome_argument(batch)

    batch.add_argument(
        "--queries",
        required=True,
        help="Path to input query CSV"
    )

    add_output_argument(
        batch,
        "cli_batch"
    )

    batch.set_defaults(func=batch_extract)

    visualize = commands.add_parser(
        "visualize",
        help="Generate a gene structure figure"
    )

    add_region_arguments(visualize)

    visualize.add_argument(
        "--format",
        choices=["png", "svg"],
        default="png"
    )

    add_output_argument(
        visualize,
        "cli_visualization"
    )

    visualize.set_defaults(func=visualize_region)

    args = parser.parse_args()

    try:

        return args.func(args)

    except Exception as error:

        print(
            "\nGENOFETCH ERROR:",
            error,
            file=sys.stderr
        )

        return 1


if __name__ == "__main__":

    sys.exit(main())
