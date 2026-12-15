import argparse
from csv_validator_v21 import read_query_csv
import os
import subprocess
import sys

from pathlib import Path
from datetime import datetime
from uuid import uuid4


from genofetch_paths import HOME as ROOT

VERSION = "2.1.0rc1"

OUTPUT_ROOT = ROOT / "outputs" / "v21"




def create_output_directory(command, genome):

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    unique_id = uuid4().hex[:8]

    output = (
        OUTPUT_ROOT
        / f"{command}_{genome}_{timestamp}_{unique_id}"
    )

    output.mkdir(parents=True, exist_ok=False)

    return output


def list_genomes(args):
    from genofetch_core_v20 import REFERENCES
    for alias, (fasta, gff) in REFERENCES.items():
        print(f"\nGenome: {alias}")
        print("FASTA:", fasta, "AVAILABLE" if fasta.is_file() else "MISSING")
        print("GFF3:", gff if gff is not None else "Not registered",
              "AVAILABLE" if gff is not None and gff.is_file() else "")
    return 0


def list_chromosomes(args):
    from genofetch_core_v20 import REFERENCES
    from pyfaidx import Fasta
    with Fasta(str(REFERENCES[args.genome][0])) as genome:
        for chromosome in genome.keys():
            print(chromosome, "| Length:", len(genome[chromosome]), "bp")
    return 0


def execute_combined(species, queries, command):
    from genofetch_core_v20 import run_queries, save_results, print_summary
    result = run_queries(species, queries)
    output = create_output_directory(command, species)
    save_results(result, output)
    print_summary(result)
    for filename in ("sequences.fasta", "annotations.csv", "report.csv"):
        path = output / filename
        print(f"{path} | {path.stat().st_size} bytes")
    print("\nOutput directory:", output)
    for row in result["reports"]:
        if row["status"] != "PASS":
            print(f"Query {row['query_id']}: {row['message']}", file=sys.stderr)
    return int(any(row["status"] != "PASS" for row in result["reports"]))


def extract_region(args):
    return execute_combined(args.genome, [{"query_id": "1", "chromosome": args.chromosome,
        "start": str(args.start), "end": str(args.end)}], "extract")


def batch_extract(args):
    return execute_combined(args.genome, read_query_csv(args.queries), "batch")


def execute_sequence_extraction(
    species,
    queries,
    command
):

    from sequence_engine_v21 import (
        extract_sequences,
        save_sequence_results,
        print_sequence_summary
    )

    result = extract_sequences(
        species,
        queries
    )

    output = create_output_directory(
        command,
        species
    )

    save_sequence_results(
        result,
        output
    )

    print_sequence_summary(result)

    print("\n===== GENERATED OUTPUT FILES =====")

    for filename in [
        "sequences.fasta",
        "report.csv"
    ]:

        path = output / filename

        print(
            f"{path} | "
            f"{path.stat().st_size} bytes"
        )

    print("\nOutput directory:", output)
    for row in result["reports"]:
        if row["status"] != "PASS":
            print(f"Query {row['query_id']}: {row['message']}", file=sys.stderr)

    return int(
        any(
            row["status"] != "PASS"
            for row in result["reports"]
        )
    )


def sequence_region(args):

    queries = [{
        "query_id": "1",
        "chromosome": args.chromosome,
        "start": str(args.start),
        "end": str(args.end)
    }]

    return execute_sequence_extraction(
        args.genome,
        queries,
        "seq"
    )


def batch_sequence(args):

    queries = read_query_csv(
        args.queries
    )

    return execute_sequence_extraction(
        args.genome,
        queries,
        "batch_seq"
    )


def execute_annotation_extraction(
    species,
    queries,
    command
):

    from annotation_engine_v21 import (
        extract_annotations,
        save_annotation_results,
        print_annotation_summary
    )

    result = extract_annotations(
        species,
        queries
    )

    output = create_output_directory(
        command,
        species
    )

    save_annotation_results(
        result,
        output
    )

    print_annotation_summary(result)

    print("\n===== GENERATED OUTPUT FILES =====")

    for filename in [
        "annotations.csv",
        "report.csv"
    ]:

        path = output / filename

        print(
            f"{path} | "
            f"{path.stat().st_size} bytes"
        )

    print("\nOutput directory:", output)
    for row in result["reports"]:
        if row["status"] != "PASS":
            print(f"Query {row['query_id']}: {row['message']}", file=sys.stderr)

    return int(
        any(
            row["status"] != "PASS"
            for row in result["reports"]
        )
    )


def annotation_region(args):

    queries = [{
        "query_id": "1",
        "chromosome": args.chromosome,
        "start": str(args.start),
        "end": str(args.end)
    }]

    return execute_annotation_extraction(
        args.genome,
        queries,
        "ann"
    )


def batch_annotation(args):

    queries = read_query_csv(
        args.queries
    )

    return execute_annotation_extraction(
        args.genome,
        queries,
        "batch_ann"
    )


def plot_region(args):
    from annotation_engine_v21 import (
        extract_annotations, save_annotation_results, print_annotation_summary
    )
    from gene_visualizer_adaptive_v21 import make_adaptive_structure

    queries = [{"query_id": "1", "chromosome": args.chromosome,
                "start": str(args.start), "end": str(args.end)}]
    result = extract_annotations(args.genome, queries)
    output = create_output_directory("plot", args.genome)
    save_annotation_results(result, output)
    print_annotation_summary(result)
    print("\nOutput directory:", output)
    for row in result["reports"]:
        if row["status"] != "PASS":
            print(f"Query {row['query_id']}: {row['message']}", file=sys.stderr)
    if len(result["reports"]) != 1 or result["reports"][0]["status"] != "PASS":
        return 1
    report = result["reports"][0]
    image, mode = make_adaptive_structure(
        chromosome=report["chromosome"], region_start=args.start,
        region_end=args.end, annotations=result["annotations"],
        output_format=args.format, dpi=args.dpi, max_tracks=args.max_tracks
    )
    if image is None:
        print("No gene structure image was generated.")
        return 1
    path = output / ("gene_structure." + args.format)
    path.write_bytes(image)
    print("Visualization mode:", mode)
    print(f"{path} | {path.stat().st_size} bytes")
    return 0


def open_outputs(args):

    OUTPUT_ROOT.mkdir(
        parents=True,
        exist_ok=True
    )

    print("Output directory:", OUTPUT_ROOT)

    if os.name == "nt":

        os.startfile(str(OUTPUT_ROOT))

    return 0


def output_summary(args):
    from output_manager_v21 import show_summary
    return show_summary(OUTPUT_ROOT)


def output_list(args):
    from output_manager_v21 import show_list
    return show_list(OUTPUT_ROOT, args.limit)


def output_latest(args):
    from output_manager_v21 import show_latest
    return show_latest(OUTPUT_ROOT, args.open)


def show_version(args):

    print("GenoFetch", VERSION)
    print("Simplified CLI Development Version")

    return 0


def available_genomes():
    from reference_registry_v21 import RESERVED, load_registry
    return sorted(RESERVED | set(load_registry()))


def register_reference(args):
    import json
    from reference_registry_v21 import register
    entry = register(args.alias, args.fasta, args.gff,
                     args.species, args.assembly)
    print("Registered reference:", args.alias)
    print(json.dumps(entry, indent=2))
    return 0


def inspect_reference(args):
    import json
    from reference_registry_v21 import load_registry
    from genofetch_core_v20 import REFERENCES
    fasta, gff = REFERENCES[args.genome]
    entry = dict(load_registry().get(args.genome, {}))
    entry.update(alias=args.genome, fasta=str(fasta), gff=str(gff) if gff is not None else None,
                 fasta_available=fasta.is_file(), gff_available=gff is not None and gff.is_file())
    print(json.dumps(entry, indent=2))
    return int(not (fasta.is_file() and (gff is None or gff.is_file())))


def add_genome_argument(parser):

    parser.add_argument(
        "genome",
        choices=available_genomes()
    )


def add_region_arguments(parser):

    add_genome_argument(parser)

    parser.add_argument("chromosome")

    parser.add_argument(
        "start",
        type=int
    )

    parser.add_argument(
        "end",
        type=int
    )


def main():

    parser = argparse.ArgumentParser(
        prog="genofetch",
        description=(
            "GenoFetch v2.1 - Simplified genomic "
            "region extraction and visualization"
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

    # Help

    help_parser = commands.add_parser(
        "help",
        help="Display available commands"
    )

    help_parser.set_defaults(
        func=lambda args: (
            parser.print_help() or 0
        )
    )

    # Version

    version_parser = commands.add_parser(
        "version",
        help="Display software version"
    )

    version_parser.set_defaults(
        func=show_version
    )

    # Genomes

    genomes_parser = commands.add_parser(
        "genomes",
        help="List reference genomes"
    )

    genomes_parser.set_defaults(
        func=list_genomes
    )

    # Custom reference registration
    registration = commands.add_parser("register", help="Register FASTA with optional GFF3")
    registration.add_argument("alias")
    registration.add_argument("--fasta", required=True)
    registration.add_argument("--gff", help="Optional matching GFF3 annotation")
    registration.add_argument("--species", default="")
    registration.add_argument("--assembly", default="")
    registration.set_defaults(func=register_reference)

    inspection = commands.add_parser("inspect", help="Inspect registered reference metadata")
    add_genome_argument(inspection)
    inspection.set_defaults(func=inspect_reference)

    # Chromosomes

    chr_parser = commands.add_parser(
        "chr",
        aliases=["chromosomes"],
        help="List chromosome identifiers"
    )

    add_genome_argument(chr_parser)

    chr_parser.set_defaults(
        func=list_chromosomes
    )

    # Combined extraction

    extract_parser = commands.add_parser(
        "extract",
        help="Extract sequences and annotations"
    )

    add_region_arguments(extract_parser)

    extract_parser.set_defaults(
        func=extract_region
    )

    # Combined batch extraction

    batch_parser = commands.add_parser(
        "batch",
        help="Process multiple genomic queries"
    )

    add_genome_argument(batch_parser)

    batch_parser.add_argument("queries")

    batch_parser.set_defaults(
        func=batch_extract
    )

    # Sequence-only extraction

    seq_parser = commands.add_parser(
        "seq",
        help="Extract DNA sequences only"
    )

    add_region_arguments(seq_parser)

    seq_parser.set_defaults(
        func=sequence_region
    )

    # Sequence-only batch extraction

    batch_seq_parser = commands.add_parser(
        "batch-seq",
        help="Extract DNA for multiple queries"
    )

    add_genome_argument(batch_seq_parser)

    batch_seq_parser.add_argument("queries")

    batch_seq_parser.set_defaults(
        func=batch_sequence
    )

    # Annotation-only extraction

    ann_parser = commands.add_parser(
        "ann",
        help="Extract genomic annotations only"
    )
    add_region_arguments(ann_parser)
    ann_parser.set_defaults(func=annotation_region)

    # Annotation-only batch extraction

    batch_ann_parser = commands.add_parser(
        "batch-ann",
        help="Extract annotations for multiple queries"
    )
    add_genome_argument(batch_ann_parser)
    batch_ann_parser.add_argument("queries")
    batch_ann_parser.set_defaults(func=batch_annotation)

    # Visualization

    plot_parser = commands.add_parser(
        "plot",
        help="Generate gene structure diagrams"
    )

    add_region_arguments(plot_parser)

    plot_parser.add_argument(
        "format",
        nargs="?",
        choices=["png", "jpg", "svg"],
        default="png"
    )

    plot_parser.add_argument("--dpi", type=int, choices=range(150, 601),
                             metavar="150-600", default=200)
    plot_parser.add_argument("--max-tracks", type=int, choices=range(1, 31),
                             metavar="1-30", default=30)

    plot_parser.set_defaults(
        func=plot_region
    )

    # Output management
    outputs_parser = commands.add_parser(
        "outputs", help="Open or inspect output directory"
    )
    outputs_parser.set_defaults(func=open_outputs)
    output_commands = outputs_parser.add_subparsers(dest="output_action")
    summary_parser = output_commands.add_parser("summary", help="Show output inventory")
    summary_parser.set_defaults(func=output_summary)
    list_parser = output_commands.add_parser("list", help="List recent CLI runs")
    list_parser.add_argument("--limit", type=int, default=10)
    list_parser.set_defaults(func=output_list)
    latest_parser = output_commands.add_parser("latest", help="Locate latest CLI run")
    latest_parser.add_argument("--open", action="store_true", help="Open latest folder on Windows")
    latest_parser.set_defaults(func=output_latest)

    args = parser.parse_args()

    try:

        return args.func(args)

    except KeyboardInterrupt:

        print("\nOperation cancelled.")

        return 130

    except Exception as error:

        print(
            "\nGENOFETCH ERROR:",
            error,
            file=sys.stderr
        )

        return 1


if __name__ == "__main__":

    sys.exit(main())