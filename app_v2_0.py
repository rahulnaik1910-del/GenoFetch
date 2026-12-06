from intervaltree import IntervalTree
import json
from gene_visualizer_adaptive_v20 import make_adaptive_structure

# ======================================================
# GenoFetch v2.0
# Improved Streamlit Application
# ======================================================

import csv
import io
import time
import hashlib
from pathlib import Path
from collections import defaultdict
from urllib.parse import unquote

import streamlit as st
from pyfaidx import Fasta

st.set_page_config(
    page_title="GenoFetch v2.0",
    page_icon="🧬",
    layout="wide"
)

# GENOFETCH_V16_SPECIES_SELECTOR
SPECIES_CONFIG = Path("config/species.json")

if not SPECIES_CONFIG.exists():
    st.error("Species configuration file is missing.")
    st.stop()

with SPECIES_CONFIG.open("r", encoding="utf-8") as file:
    SPECIES = json.load(file)

if not SPECIES:
    st.error("No species registered.")
    st.stop()

# GENOFETCH_OPTIONAL_COMPLETE

def read_gff_limits(path):
    limits = {}

    with path.open(encoding="utf-8") as file:
        for line in file:
            if line.startswith("##FASTA"):
                break

            if line.startswith("#") or not line.strip():
                continue

            fields = line.rstrip("\n").split("\t")

            if len(fields) != 9:
                raise ValueError("Invalid GFF3 record.")

            start = int(fields[3])
            end = int(fields[4])

            if start < 1 or end < start:
                raise ValueError("Invalid GFF3 coordinates.")

            chrom = fields[0]
            limits[chrom] = max(
                limits.get(chrom, 0), end
            )

    if not limits:
        raise ValueError("No GFF3 features found.")

    return limits


with st.expander("Add New Species"):
    st.info(
        "Upload FASTA, GFF3, or both. "
        "At least one file is required."
    )

    with st.form("add_species_form"):
        new_name = st.text_input("Species name")
        new_assembly = st.text_input("Genome assembly")

        fasta_upload = st.file_uploader(
            "Upload reference FASTA (optional)",
            type=["fa", "fasta", "fna"]
        )

        gff_upload = st.file_uploader(
            "Upload annotation GFF3 (optional)",
            type=["gff3", "gff"]
        )

        submitted = st.form_submit_button(
            "Register Species"
        )

    if submitted:
        import re
        import tempfile
        import shutil

        name = new_name.strip()
        assembly = new_assembly.strip()

        key = re.sub(
            r"[^a-z0-9]+", "_",
            (name + "_" + assembly).lower()
        ).strip("_")

        if not name or not assembly or not key:
            st.error("Enter species name and assembly.")

        elif fasta_upload is None and gff_upload is None:
            st.error("Upload at least one reference file.")

        elif key in SPECIES:
            st.error("This reference is already registered.")

        else:
            try:
                root = Path("data/genomes")
                root.mkdir(parents=True, exist_ok=True)

                destination = root / key

                if destination.exists():
                    raise ValueError(
                        "Reference folder already exists."
                    )

                fasta_limits = {}
                gff_limits = {}

                with tempfile.TemporaryDirectory(
                    dir=root
                ) as temp:

                    temp_path = Path(temp)

                    if fasta_upload is not None:
                        if not 0 < fasta_upload.size <= 200 * 1024 * 1024:
                            raise ValueError(
                                "Invalid FASTA file size."
                            )

                        fasta_path = temp_path / "genome.fa"
                        fasta_path.write_bytes(
                            fasta_upload.getbuffer()
                        )

                        with fasta_path.open("rb") as file:
                            if not file.readline().startswith(b">"):
                                raise ValueError(
                                    "Invalid FASTA header."
                                )

                        genome = Fasta(str(fasta_path))

                        try:
                            fasta_limits = {
                                chrom: len(genome[chrom])
                                for chrom in genome.keys()
                            }
                        finally:
                            genome.close()

                        if not fasta_limits or not all(
                            fasta_limits.values()
                        ):
                            raise ValueError(
                                "Empty FASTA sequence."
                            )

                    if gff_upload is not None:
                        if not 0 < gff_upload.size <= 100 * 1024 * 1024:
                            raise ValueError(
                                "Invalid GFF3 file size."
                            )

                        gff_path = temp_path / "annotations.gff3"

                        gff_path.write_bytes(
                            gff_upload.getbuffer()
                        )

                        gff_limits = read_gff_limits(
                            gff_path
                        )

                    if fasta_limits and gff_limits:
                        for chrom, limit in gff_limits.items():
                            if chrom not in fasta_limits:
                                raise ValueError(
                                    f"Unmatched sequence ID: {chrom}"
                                )

                            if limit > fasta_limits[chrom]:
                                raise ValueError(
                                    f"Annotation exceeds sequence length: {chrom}"
                                )

                    shutil.copytree(
                        temp_path, destination
                    )

                new_registry = dict(SPECIES)

                new_registry[key] = {
                    "name": name,
                    "assembly": assembly,
                    "fasta": str(destination / "genome.fa")
                    if fasta_upload is not None else None,
                    "gff": str(destination / "annotations.gff3")
                    if gff_upload is not None else None
                }

                try:
                    temp_config = SPECIES_CONFIG.with_suffix(
                        ".json.tmp"
                    )

                    temp_config.write_text(
                        json.dumps(new_registry, indent=4),
                        encoding="utf-8"
                    )

                    temp_config.replace(SPECIES_CONFIG)

                except Exception:
                    shutil.rmtree(destination)
                    raise

            except Exception as error:
                st.error(f"Registration failed: {error}")

            else:
                st.session_state["registration_notice"] = (
                    f"{name} registered successfully!"
                )
                st.rerun()


if "registration_notice" in st.session_state:
    st.success(
        st.session_state.pop("registration_notice")
    )


selected_species = st.selectbox(
    "Select Organism",
    options=list(SPECIES.keys()),
    format_func=lambda key: (
        f"{SPECIES[key]['name']} "
        f"({SPECIES[key]['assembly']})"
    )
)

selected_info = SPECIES[selected_species]

REFERENCE = (
    Path(selected_info["fasta"])
    if selected_info.get("fasta") else None
)

GFF_FILE = (
    Path(selected_info["gff"])
    if selected_info.get("gff") else None
)

HAS_FASTA = REFERENCE is not None
HAS_GFF = GFF_FILE is not None

if not HAS_FASTA and not HAS_GFF:
    st.error("No reference files registered.")
    st.stop()

if HAS_FASTA and not REFERENCE.is_file():
    st.error("Reference FASTA is missing.")
    st.stop()

if HAS_GFF and not GFF_FILE.is_file():
    st.error("Annotation GFF3 is missing.")
    st.stop()

try:
    if HAS_FASTA:
        reference_index = Fasta(str(REFERENCE))

        try:
            CHROM_LIMITS = {
                chrom: len(reference_index[chrom])
                for chrom in reference_index.keys()
            }
        finally:
            reference_index.close()

    else:
        CHROM_LIMITS = read_gff_limits(GFF_FILE)

except Exception as error:
    st.error(f"Cannot load reference: {error}")
    st.stop()

if not CHROM_LIMITS:
    st.error("No sequence identifiers found.")
    st.stop()

CHROMOSOMES = list(CHROM_LIMITS.keys())


FEATURES = {
    "gene", "mRNA", "transcript",
    "exon", "CDS",
    "five_prime_UTR", "three_prime_UTR"
}

ANNOTATION_COLUMNS = [
    "query_id", "chromosome", "query_start",
    "query_end", "feature_type", "feature_start",
    "feature_end", "strand", "feature_id",
    "parent", "name", "description"
]

REPORT_COLUMNS = [
    "query_id", "chromosome", "start", "end",
    "length", "annotation_count", "status", "message"
]


def to_csv(rows, columns):
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=columns
    )
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def parse_attributes(text):
    attributes = {}

    for item in text.split(";"):
        if "=" in item:
            key, value = item.split("=", 1)
            attributes[key] = unquote(value)

    return attributes


def extract_data_linear(queries):
    start_time = time.perf_counter()

    fasta_lines = []
    annotations = []
    reports = []
    valid_queries = defaultdict(list)

    genome = Fasta(
        str(REFERENCE),
        as_raw=True,
        sequence_always_upper=True
    ) if HAS_FASTA else None

    try:
        for query_id, query in enumerate(queries, 1):

            chromosome = (
                query.get("chromosome") or ""
            ).strip()

            start_text = (
                query.get("start") or ""
            ).strip()

            end_text = (
                query.get("end") or ""
            ).strip()

            report = {
                "query_id": query_id,
                "chromosome": chromosome,
                "start": start_text,
                "end": end_text,
                "length": 0,
                "annotation_count": 0,
                "status": "PASS",
                "message": "Extraction successful"
            }

            try:
                if chromosome not in CHROM_LIMITS:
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
                        "End must be greater than or equal to start"
                    )

                if HAS_FASTA and end > CHROM_LIMITS[chromosome]:
                    raise ValueError(
                        "End exceeds chromosome length"
                    )

                if HAS_FASTA:
                    sequence = str(
                        genome[chromosome][start - 1:end]
                    )

                    if len(sequence) != end - start + 1:
                        raise ValueError(
                            "Extracted length mismatch"
                        )

                    fasta_lines.append(
                        f">query_{query_id}|"
                        f"{chromosome}:{start}-{end}"
                    )

                    fasta_lines.extend(
                        sequence[i:i + 60]
                        for i in range(0, len(sequence), 60)
                    )

                    report["length"] = len(sequence)

                else:
                    report["length"] = end - start + 1
                    report["message"] = (
                        "Annotation query completed; "
                        "DNA sequence unavailable"
                    )

                valid_queries[chromosome].append({
                    "query_id": query_id,
                    "start": start,
                    "end": end
                })

            except (ValueError, KeyError) as error:
                report["status"] = "FAIL"
                report["message"] = str(error)

            reports.append(report)

    finally:
        if genome is not None:
            genome.close()

    if valid_queries and HAS_GFF:
        with GFF_FILE.open(
            encoding="utf-8"
        ) as file:

            for line in file:

                if line.startswith("##FASTA"):
                    break

                if line.startswith("#") or not line.strip():
                    continue

                columns = line.rstrip("\n").split("\t")

                if len(columns) != 9:
                    continue

                (
                    chrom, source, feature,
                    feature_start, feature_end,
                    score, strand, phase,
                    attributes_text
                ) = columns

                if chrom not in valid_queries:
                    continue

                if feature not in FEATURES:
                    continue

                try:
                    feature_start = int(feature_start)
                    feature_end = int(feature_end)
                except ValueError:
                    continue

                for query in valid_queries[chrom]:

                    overlaps = (
                        feature_start <= query["end"]
                        and feature_end >= query["start"]
                    )

                    if not overlaps:
                        continue

                    attrs = parse_attributes(
                        attributes_text
                    )

                    annotations.append({
                        "query_id": query["query_id"],
                        "chromosome": chrom,
                        "query_start": query["start"],
                        "query_end": query["end"],
                        "feature_type": feature,
                        "feature_start": feature_start,
                        "feature_end": feature_end,
                        "strand": strand,
                        "feature_id": attrs.get("ID", ""),
                        "parent": attrs.get("Parent", ""),
                        "name": attrs.get("Name", ""),
                        "description": attrs.get(
                            "description", ""
                        )
                    })

                    reports[
                        query["query_id"] - 1
                    ]["annotation_count"] += 1

    elapsed = time.perf_counter() - start_time

    fasta_text = "\n".join(fasta_lines)

    if fasta_text:
        fasta_text += "\n"

    return {
        "fasta": fasta_text,
        "annotations": annotations,
        "reports": reports,
        "elapsed": elapsed
    }

def extract_data_indexed(queries):
    start_time = time.perf_counter()

    fasta_lines = []
    annotations = []
    reports = []
    valid_queries = defaultdict(list)

    genome = Fasta(
        str(REFERENCE),
        as_raw=True,
        sequence_always_upper=True
    ) if HAS_FASTA else None

    try:
        for query_id, query in enumerate(queries, 1):

            chromosome = (
                query.get("chromosome") or ""
            ).strip()

            start_text = (
                query.get("start") or ""
            ).strip()

            end_text = (
                query.get("end") or ""
            ).strip()

            report = {
                "query_id": query_id,
                "chromosome": chromosome,
                "start": start_text,
                "end": end_text,
                "length": 0,
                "annotation_count": 0,
                "status": "PASS",
                "message": "Extraction successful"
            }

            try:
                if chromosome not in CHROM_LIMITS:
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
                        "End must be greater than or equal to start"
                    )

                if HAS_FASTA and end > CHROM_LIMITS[chromosome]:
                    raise ValueError(
                        "End exceeds chromosome length"
                    )

                if HAS_FASTA:
                    sequence = str(
                        genome[chromosome][start - 1:end]
                    )

                    if len(sequence) != end - start + 1:
                        raise ValueError(
                            "Extracted length mismatch"
                        )

                    fasta_lines.append(
                        f">query_{query_id}|"
                        f"{chromosome}:{start}-{end}"
                    )

                    fasta_lines.extend(
                        sequence[i:i + 60]
                        for i in range(0, len(sequence), 60)
                    )

                    report["length"] = len(sequence)

                else:
                    report["length"] = end - start + 1
                    report["message"] = (
                        "Annotation query completed; "
                        "DNA sequence unavailable"
                    )

                valid_queries[chromosome].append({
                    "query_id": query_id,
                    "start": start,
                    "end": end
                })

            except (ValueError, KeyError) as error:
                report["status"] = "FAIL"
                report["message"] = str(error)

            reports.append(report)

    finally:
        if genome is not None:
            genome.close()

    if valid_queries and HAS_GFF:

        query_trees = {}
        query_lookup = {}

        for chrom, chrom_queries in valid_queries.items():

            tree = IntervalTree()

            for query in chrom_queries:

                query_id = query["query_id"]
                query_lookup[query_id] = query

                tree.addi(
                    query["start"],
                    query["end"] + 1,
                    query_id
                )

            query_trees[chrom] = tree

        with GFF_FILE.open(
            encoding="utf-8"
        ) as file:

            for line in file:

                if line.startswith("##FASTA"):
                    break

                if line.startswith("#") or not line.strip():
                    continue

                columns = line.rstrip("\n").split("\t")

                if len(columns) != 9:
                    continue

                (
                    chrom, source, feature,
                    feature_start, feature_end,
                    score, strand, phase,
                    attributes_text
                ) = columns

                if chrom not in valid_queries:
                    continue

                if feature not in FEATURES:
                    continue

                try:
                    feature_start = int(feature_start)
                    feature_end = int(feature_end)
                except ValueError:
                    continue

                if feature_end < feature_start:
                    continue

                matches = query_trees[chrom].overlap(
                    feature_start,
                    feature_end + 1
                )

                if not matches:
                    continue

                attrs = parse_attributes(attributes_text)

                for interval in sorted(
                    matches, key=lambda item: item.data
                ):
                    query = query_lookup[interval.data]

                    annotations.append({
                        "query_id": query["query_id"],
                        "chromosome": chrom,
                        "query_start": query["start"],
                        "query_end": query["end"],
                        "feature_type": feature,
                        "feature_start": feature_start,
                        "feature_end": feature_end,
                        "strand": strand,
                        "feature_id": attrs.get("ID", ""),
                        "parent": attrs.get("Parent", ""),
                        "name": attrs.get("Name", ""),
                        "description": attrs.get(
                            "description", ""
                        )
                    })

                    reports[
                        query["query_id"] - 1
                    ]["annotation_count"] += 1

    elapsed = time.perf_counter() - start_time

    fasta_text = "\n".join(fasta_lines)

    if fasta_text:
        fasta_text += "\n"

    return {
        "fasta": fasta_text,
        "annotations": annotations,
        "reports": reports,
        "elapsed": elapsed
    }


HYBRID_THRESHOLD = 350

def extract_data(queries):

    import time

    from query_validation_v20 import get_valid_queries
    from adaptive_engine_v20 import select_algorithm

    overall_start = time.perf_counter()

    valid_queries = get_valid_queries(
        queries,
        CHROM_LIMITS,
        HAS_FASTA
    )

    decision = select_algorithm(
        valid_queries,
        GFF_FILE if HAS_GFF else None,
        features=FEATURES
    )

    decision_seconds = (
        time.perf_counter() - overall_start
    )

    if decision["algorithm"] == "IntervalTree":

        result = extract_data_indexed(queries)

        result["algorithm"] = "IntervalTree"

    else:

        result = extract_data_linear(queries)

        result["algorithm"] = (
            "Not required"
            if decision["algorithm"] == "Not required"
            else "Linear search"
        )

    result["adaptive_decision"] = decision

    result["submitted_queries"] = len(queries)

    result["valid_workload_queries"] = len(
        valid_queries
    )

    result["invalid_workload_queries"] = (
        len(queries) - len(valid_queries)
    )

    result["decision_seconds"] = decision_seconds

    result["engine_elapsed"] = result["elapsed"]

    result["elapsed"] = (
        time.perf_counter() - overall_start
    )

    return result



# ======================================================
# Streamlit User Interface
# ======================================================

st.title("🧬 GenoFetch v2.0")

st.caption(
    "Coordinate-Based Genomic Sequence "
    "and Annotation Extraction"
)

st.write(
    "Extract DNA sequences and genomic annotations "
    "from the selected reference genome."
)

if HAS_FASTA and HAS_GFF:
    st.success("Mode: FASTA + GFF3")
elif HAS_FASTA:
    st.info("Mode: FASTA only - DNA extraction")
else:
    st.info("Mode: GFF3 only - Annotation extraction")
    st.caption(
        "Chromosome lengths are not independently "
        "verified without a reference FASTA."
    )

with st.expander("Reference information"):
    st.write(f"Organism: {selected_info['name']}")
    st.write(f"Genome assembly: {selected_info['assembly']}")
    st.write("Coordinate system: 1-based inclusive")
    st.write("Maximum batch size: 1,000 queries")

input_mode = st.radio(
    "Choose input method",
    ["Manual coordinate entry", "CSV upload"],
    horizontal=True
)

queries = []

if input_mode == "Manual coordinate entry":

    st.subheader("Enter genomic coordinates")

    col1, col2, col3 = st.columns(3)

    with col1:
        chromosome = st.selectbox(
            "Chromosome",
            CHROMOSOMES,
            key=f"chromosome_{selected_species}"
        )

    with col2:
        start = st.number_input(
            "Start coordinate",
            min_value=1,
            value=10000,
            step=1
        )

    with col3:
        end = st.number_input(
            "End coordinate",
            min_value=1,
            value=19000,
            step=1
        )

    queries = [{
        "chromosome": chromosome,
        "start": str(start),
        "end": str(end)
    }]

else:

    st.subheader("Upload coordinate CSV")

    uploaded_file = st.file_uploader(
        "Choose CSV file",
        type=["csv"]
    )

    st.download_button(
        "Download sample CSV",
        data=(
            "chromosome,start,end\n"
            + "".join(
                f"{chrom},1,{min(1000, CHROM_LIMITS[chrom])}\n"
                for chrom in CHROMOSOMES[:3]
            )
        ),
        file_name="genofetch_sample.csv",
        mime="text/csv"
    )

    if uploaded_file is not None:

        try:
            content = uploaded_file.getvalue().decode(
                "utf-8-sig"
            )

            reader = csv.DictReader(
                io.StringIO(content)
            )

            required = {
                "chromosome", "start", "end"
            }

            if not required.issubset(
                reader.fieldnames or []
            ):
                st.error(
                    "CSV must contain chromosome, "
                    "start and end columns."
                )
                st.stop()

            queries = list(reader)

            if not 1 <= len(queries) <= 1000:
                st.error(
                    "Please upload 1 to 1,000 queries."
                )
                st.stop()

            st.success(
                f"{len(queries)} queries loaded."
            )

            st.dataframe(
                queries,
                width="stretch"
            )

        except UnicodeDecodeError:
            st.error(
                "CSV must be UTF-8 encoded."
            )
            st.stop()

# Track input to prevent stale results
input_signature = hashlib.sha256(
    repr((selected_species, input_mode, queries)).encode("utf-8")
).hexdigest()

if st.session_state.get("input_signature") != input_signature:
    st.session_state["input_signature"] = input_signature
    st.session_state.pop("results", None)

if queries:

    if st.button(
        "Run GenoFetch",
        type="primary"
    ):
        with st.spinner(
            "Processing genomic coordinates..."
        ):
            st.session_state["results"] = extract_data(
                queries
            )

if "results" in st.session_state:

    result = st.session_state["results"]

    st.divider()
    st.subheader("Extraction results")

    successful = sum(
        row["status"] == "PASS"
        for row in result["reports"]
    )

    failed = len(result["reports"]) - successful

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Successful queries", successful)
    col2.metric("Failed queries", failed)
    col3.metric(
        "Annotations",
        len(result["annotations"])
    )
    col4.metric(
        "Execution time",
        f"{result['elapsed']:.3f} s"
    )


    st.divider()

    st.subheader("Adaptive extraction engine")

    decision = result["adaptive_decision"]

    algorithm = decision["algorithm"]
    weighted = decision["weighted_queries"]
    threshold = decision["threshold"]
    cache_status = decision["cache_status"]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Selected algorithm",
        algorithm
    )

    col2.metric(
        "Weighted workload",
        f"{weighted:.4f}"
        if algorithm != "Not required"
        else "N/A"
    )

    col3.metric(
        "Adaptive threshold",
        f"{threshold:.4f}"
    )

    st.caption(
        "Algorithm selection uses annotation-weighted "
        "workload rather than submitted query count alone."
    )

    if algorithm == "Not required":

        st.info(decision["reason"])

    elif algorithm == "IntervalTree":

        st.success(
            "IntervalTree selected: weighted workload "
            "is at or above the adaptive threshold."
        )

    else:

        st.info(
            "Linear search selected: weighted workload "
            "is below the adaptive threshold."
        )

    st.caption(
        "The threshold was empirically calibrated using "
        "plant, fungal and bacterial reference genomes. "
        "It does not guarantee the fastest algorithm "
        "for every possible workload."
    )

    st.subheader("Query workload analysis")

    q1, q2, q3 = st.columns(3)

    q1.metric(
        "Submitted queries",
        result["submitted_queries"]
    )

    q2.metric(
        "Valid workload queries",
        result["valid_workload_queries"]
    )

    q3.metric(
        "Invalid workload queries",
        result["invalid_workload_queries"]
    )

    w1, w2, w3 = st.columns(3)

    w1.metric(
        "Active reference sequences",
        decision["active_chromosomes"]
    )

    w2.metric(
        "Active annotations",
        f'{decision["active_annotations"]:,}'
    )

    w3.metric(
        "Estimated linear comparisons",
        f'{decision["estimated_linear_comparisons"]:,}'
    )

    st.subheader("Annotation-profile cache")

    cache_col, schema_col = st.columns(2)

    cache_col.metric(
        "Cache status",
        cache_status
    )

    schema_col.metric(
        "Cache schema",
        "2"
        if cache_status != "NOT_REQUIRED"
        else "N/A"
    )

    if cache_status == "HIT":

        st.success(
            "Validated annotation profile reused."
        )

    elif cache_status == "MISS":

        st.info(
            "Annotation profile generated or rebuilt."
        )

    else:

        st.info(
            "Annotation-profile caching was not required."
        )

    st.caption(
        "Cache profiles use reference identity validation "
        "and SHA-256 payload integrity verification."
    )

    st.subheader("Extraction performance")

    total_seconds = result["elapsed"]
    decision_seconds = result["decision_seconds"]
    engine_seconds = result["engine_elapsed"]

    overhead = (
        decision_seconds / total_seconds * 100
        if total_seconds > 0
        else 0.0
    )

    p1, p2, p3, p4 = st.columns(4)

    p1.metric(
        "Total runtime",
        f"{total_seconds:.4f} s"
    )

    p2.metric(
        "Decision runtime",
        f"{decision_seconds * 1000:.4f} ms"
    )

    p3.metric(
        "Engine runtime",
        f"{engine_seconds:.4f} s"
    )

    p4.metric(
        "Decision overhead",
        f"{overhead:.4f}%"
    )

    st.caption(
        "Runtime includes workload validation, adaptive "
        "decision and extraction. It excludes interface "
        "rendering and download serialization."
    )

    st.divider()

    st.subheader("Query report")

    st.dataframe(
        result["reports"],
        width="stretch"
    )

    if HAS_GFF:
        st.subheader("Annotation preview")

        if result["annotations"]:
            st.dataframe(
                result["annotations"][:100],
                width="stretch"
            )
        else:
            st.info(
                "No overlapping annotations were found."
            )

    st.subheader("Download results")

    if HAS_FASTA:
        st.download_button(
            "Download DNA FASTA",
            data=result["fasta"],
            file_name="genofetch_sequences.fasta",
            mime="text/plain"
        )

    if HAS_GFF:
        st.download_button(
            "Download annotation CSV",
            data=to_csv(
                result["annotations"],
                ANNOTATION_COLUMNS
            ),
            file_name="genofetch_annotations.csv",
            mime="text/csv"
        )

    st.download_button(
        "Download query report CSV",
        data=to_csv(
            result["reports"],
            REPORT_COLUMNS
        ),
        file_name="genofetch_report.csv",
        mime="text/csv"
    )


# GENOFETCH_VISUALIZATION_V142
# ======================================================
# Transcript-Specific Gene Structure Viewer
# ======================================================

if HAS_GFF and "results" in st.session_state:

    result = st.session_state["results"]

    successful_queries = [
        row for row in result["reports"]
        if row["status"] == "PASS"
    ]

    if successful_queries:

        st.divider()
        st.subheader("Gene Structure Visualization")

        st.write(
            "Select a genomic query to visualize "
            "its annotated gene or transcript structure."
        )

        query_options = {
            (
                f"Query {row['query_id']} | "
                f"Chr {row['chromosome']}:"
                f"{row['start']}-{row['end']}"
            ): row
            for row in successful_queries
        }

        selected_label = st.selectbox(
            "Select query",
            options=list(query_options.keys()),
            key="gene_structure_query"
        )

        selected_query = query_options[selected_label]
        query_id = selected_query["query_id"]

        selected_annotations = [
            row for row in result["annotations"]
            if str(row["query_id"]) == str(query_id)
        ]

        if not selected_annotations:

            st.info(
                "No annotations found for this query."
            )

        else:

            image, visualization_mode = make_adaptive_structure(
                chromosome=selected_query["chromosome"],
                region_start=int(selected_query["start"]),
                region_end=int(selected_query["end"]),
                annotations=selected_annotations
            )

            if image is None:

                st.info(
                    "No suitable gene or transcript structures found "
                    "for this genomic region."
                )

            else:

                st.write(
                    f"Visualization mode: {visualization_mode}"
                )

                st.image(
                    image,
                    caption=selected_label,
                    use_container_width=True
                )

                st.download_button(
                    "Download Gene Structure PNG",
                    data=image,
                    file_name=(
                        f"genofetch_gene_structure_"
                        f"query_{query_id}.png"
                    ),
                    mime="image/png"
                )

                # GENOFETCH_V15_STREAMLIT_SVG
                svg_image, svg_mode = make_adaptive_structure(
                    chromosome=selected_query["chromosome"],
                    region_start=int(selected_query["start"]),
                    region_end=int(selected_query["end"]),
                    annotations=selected_annotations,
                    output_format="svg"
                )

                if svg_image is not None and svg_mode == visualization_mode:
                    st.download_button(
                        "Download Gene Structure SVG",
                        data=svg_image,
                        file_name=(
                            f"genofetch_gene_structure_"
                            f"query_{query_id}.svg"
                        ),
                        mime="image/svg+xml"
                    )
