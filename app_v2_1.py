import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="GenoFetch v2.1 - Genomic Extraction Portal",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
)


def run_genofetch(args):
    cmd = [sys.executable, "-m", "genofetch_cli_v21_visualization", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    output_dir = None
    match = re.search(r"Output directory:\s*(.+)", proc.stdout)
    if match:
        output_dir = Path(match.group(1).strip())
    return proc.returncode, proc.stdout, proc.stderr, output_dir


@st.cache_resource
def ensure_demo_genome_registered():
    repo_dir = Path(__file__).resolve().parent
    examples_dir = repo_dir / "examples"
    fasta_file = examples_dir / "demo_genome.fa"
    gff_file = examples_dir / "demo_genome.gff3"

    if not fasta_file.exists():
        return f"Missing file: {fasta_file}"

    cmd = [
        "register",
        "demo-genome",
        "--fasta",
        str(fasta_file),
        "--species",
        "Demo Organism",
        "--assembly",
        "demo-v1",
    ]
    if gff_file.exists():
        cmd.extend(["--gff", str(gff_file)])

    code, out, err, _ = run_genofetch(cmd)
    return f"code={code} | stdout={out.strip()} | stderr={err.strip()}"


ensure_demo_genome_registered()

# Subtle adaptive CSS that respects both Light & Dark Streamlit themes
st.markdown(
    """
    <style>
        .block-container { max-width: 1200px; }
        .hero-box {
            background: linear-gradient(135deg, #0F172A 0%, #0F766E 60%, #14B8A6 100%);
            padding: 1.85rem 2.1rem;
            border-radius: 16px;
            color: #FFFFFF;
            margin-bottom: 1.35rem;
            box-shadow: 0 10px 25px rgba(15, 23, 42, 0.14);
        }
        .hero-badge {
            display: inline-block;
            background: rgba(255, 255, 255, 0.18);
            border: 1px solid rgba(255, 255, 255, 0.3);
            padding: 0.2rem 0.7rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            margin-bottom: 0.55rem;
        }
        .hero-title { font-size: 2.1rem; font-weight: 800; margin: 0; line-height: 1.15; }
        .hero-sub { font-size: 0.98rem; color: #E2E8F0; margin-top: 0.45rem; max-width: 760px; }
        .dna-box {
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.88rem;
            line-height: 1.65;
            letter-spacing: 0.06em;
            padding: 0.9rem 1rem;
            border-radius: 10px;
            border: 1px solid rgba(148, 163, 184, 0.35);
            overflow-x: auto;
            word-break: break-all;
        }
        .nt-A { color: #059669; font-weight: 700; }
        .nt-T { color: #E11D48; font-weight: 700; }
        .nt-G { color: #D97706; font-weight: 700; }
        .nt-C { color: #2563EB; font-weight: 700; }
        .pill-ok {
            display: inline-block; background: #CCFBF1; color: #0F766E;
            padding: 0.15rem 0.55rem; border-radius: 999px;
            font-size: 0.74rem; font-weight: 600;
        }
        .pill-miss {
            display: inline-block; background: #FEF3C7; color: #92400E;
            padding: 0.15rem 0.55rem; border-radius: 999px;
            font-size: 0.74rem; font-weight: 600;
        }
        .genome-card {
            border: 1px solid rgba(148, 163, 184, 0.35);
            border-left: 4px solid #0F766E;
            border-radius: 12px;
            padding: 0.95rem 1.2rem;
            margin-bottom: 0.8rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

GENOMES = ["demo-fasta", "demo-genome", "ecoli"]


def parse_metrics(stdout: str):
    metrics = {}
    for key, pattern in [
        ("Passed Queries", r"Passed queries:\s*(\d+)"),
        ("Nucleotides", r"Extracted nucleotides:\s*(\d+)"),
        ("Records", r"Annotation records:\s*(\d+)"),
        ("Time (s)", r"Processing time:\s*([\d.]+)"),
        ("Algorithm", r"(?:Selected algorithm|Algorithm):\s*(.+)"),
    ]:
        m = re.search(pattern, stdout)
        if m:
            metrics[key] = m.group(1).strip()
    return metrics


def parse_fasta_stats(fasta_text: str):
    seq = "".join(
        line.strip().upper()
        for line in fasta_text.splitlines()
        if line.strip() and not line.startswith(">")
    )
    if not seq:
        return None
    length = len(seq)
    counts = {b: seq.count(b) for b in "ATGC"}
    gc = ((counts["G"] + counts["C"]) / length) * 100
    return {"seq": seq, "length": length, "gc": gc, "counts": counts}


def colorize_dna(seq: str, max_len: int = 1200):
    snippet = seq[:max_len]
    html = "".join(
        f'<span class="nt-{ch}">{ch}</span>' if ch in "ATGC" else ch
        for ch in snippet
    )
    if len(seq) > max_len:
        html += f' <span style="opacity:0.65;">... (+{len(seq) - max_len:,} bp truncated in preview)</span>'
    return f'<div class="dna-box">{html}</div>'


def parse_genomes(stdout: str):
    blocks = [b.strip() for b in stdout.strip().split("\n\n") if b.strip()]
    parsed = []
    for block in blocks:
        name = re.search(r"Genome:\s*(.+)", block)
        fasta = re.search(r"FASTA:\s*(.+)", block)
        gff = re.search(r"GFF3:\s*(.+)", block)
        if name:
            parsed.append({
                "name": name.group(1).strip(),
                "fasta": fasta.group(1).strip() if fasta else "Not available",
                "gff": gff.group(1).strip() if gff else "Not registered",
            })
    return parsed


def show_cli_box(args):
    cli_str = "genofetch " + " ".join(args)
    st.markdown("**Reproducible CLI Command**")
    st.code(cli_str, language="bash")


def show_outputs(output_dir: Path, stdout: str):
    metrics = parse_metrics(stdout)
    if metrics:
        mcols = st.columns(len(metrics))
        for col, (k, v) in zip(mcols, metrics.items()):
            col.metric(k, v)

    if not output_dir or not output_dir.exists():
        return

    files = sorted(output_dir.iterdir())
    if files:
        st.markdown("#### Download Outputs")
        dcols = st.columns(min(len(files), 3))
        for idx, f in enumerate(files):
            data = f.read_bytes()
            mime = (
                "image/png" if f.suffix.lower() == ".png"
                else "text/plain" if f.suffix.lower() in {".fasta", ".fa"}
                else "text/csv"
            )
            with dcols[idx % len(dcols)]:
                st.download_button(
                    label=f"⬇ {f.name}",
                    data=data,
                    file_name=f.name,
                    mime=mime,
                    key=f"dl_{output_dir.name}_{f.name}",
                    width="stretch",
                )

    fasta_file = output_dir / "sequences.fasta"
    if fasta_file.exists():
        fasta_text = fasta_file.read_text(encoding="utf-8")
        stats = parse_fasta_stats(fasta_text)
        if stats:
            st.markdown("#### Sequence Composition & Preview")
            scols = st.columns(6)
            scols[0].metric("Length (bp)", f"{stats['length']:,}")
            scols[1].metric("GC %", f"{stats['gc']:.2f}%")
            scols[2].metric("A", f"{stats['counts']['A']:,}")
            scols[3].metric("T", f"{stats['counts']['T']:,}")
            scols[4].metric("G", f"{stats['counts']['G']:,}")
            scols[5].metric("C", f"{stats['counts']['C']:,}")
            st.markdown(colorize_dna(stats["seq"]), unsafe_allow_html=True)
        with st.expander("Raw FASTA Text"):
            st.text_area("sequences.fasta", fasta_text, height=160, label_visibility="collapsed")

    ann_file = output_dir / "annotations.csv"
    if ann_file.exists():
        st.markdown("#### Extracted Annotations")
        st.dataframe(pd.read_csv(ann_file), width="stretch")

    for png in output_dir.glob("*.png"):
        st.markdown(f"#### Visualization: `{png.name}`")
        st.image(str(png), width="stretch")

    rep_file = output_dir / "report.csv"
    if rep_file.exists():
        with st.expander("View Execution Report (`report.csv`)"):
            st.dataframe(pd.read_csv(rep_file), width="stretch")


# Sidebar
with st.sidebar:
    st.markdown("### 🧬 GenoFetch v2.1")
    st.caption("Tip: Switch Light / Dark mode from the top-right **⋮** menu.")
    st.divider()
    st.markdown("**Engine Highlights**")
    st.markdown(
        "- **GFF3-independent** FASTA extraction\n"
        "- **Adaptive indexing** (Linear / IntervalTree)\n"
        "- **Batch cap:** Max **100** queries/run\n"
        "- **Clean outputs:** Separate FASTA, CSV & PNG"
    )
    st.divider()
    st.markdown("**Quick Test CSV**")
    sample_csv = "chromosome,start,end\nchr1,1,100\nchr1,1,50\n"
    st.download_button(
        label="📄 Download Sample Batch CSV",
        data=sample_csv,
        file_name="genofetch_sample_queries.csv",
        mime="text/csv",
        width="stretch",
    )
    st.divider()
    st.caption("Workspace: `GenoFetch_Release` (`2.1.0rc1`)")

# Hero Banner
st.markdown(
    """
    <div class="hero-box">
        <div class="hero-badge">v2.1.0rc1 • CLI + WEB PORTAL</div>
        <div class="hero-title">🧬 GenoFetch Genomic Portal</div>
        <div class="hero-sub">
            Fast, coordinate-based DNA sequence extraction, annotation lookup, and gene structure plotting—built for students, educators, and bioinformatics researchers.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Tabs
tab_single, tab_batch, tab_plot, tab_genomes, tab_history, tab_about = st.tabs([
    "🔍 Single Region",
    "📦 Batch CSV (Max 100)",
    "📊 Gene Plot",
    "🗂 Genomes",
    "🕒 Recent Runs",
    "ℹ About & Citation",
])

# 1. Single Region
with tab_single:
    with st.container(border=True):
        st.markdown("#### Extract a Specific Genomic Region")
        c1, c2, c3, c4 = st.columns([1.3, 1.2, 1, 1])
        genome = c1.selectbox("Reference Genome", GENOMES, index=1, key="s_genome")
        chrom = c2.text_input("Chromosome", value="chr1", key="s_chrom")
        start = c3.number_input("Start Coordinate", min_value=1, value=1, step=1, key="s_start")
        end = c4.number_input("End Coordinate", min_value=1, value=100, step=1, key="s_end")

        if start > end:
            st.warning("Start coordinate is greater than End coordinate. Please adjust before running.")

        mode = st.radio(
            "Extraction Mode",
            ["Sequence only (seq)", "Annotation only (ann)"],
            horizontal=True,
        )
        run_single = st.button("🚀 Run Extraction", type="primary", disabled=(start > end))

    if run_single:
        subcmd = "seq" if "seq" in mode else "ann"
        args = [subcmd, genome, chrom.strip(), str(int(start)), str(int(end))]
        with st.spinner("Running GenoFetch v2.1 engine..."):
            code, out, err, out_dir = run_genofetch(args)
        if code == 0:
            st.success("Extraction completed successfully.")
        else:
            st.error(f"GenoFetch exited with code {code}.")
        show_cli_box(args)
        if out_dir:
            show_outputs(out_dir, out)
        with st.expander("View Raw CLI Output"):
            st.code((out or "") + (err or ""), language="text")

# 2. Batch CSV
with tab_batch:
    with st.container(border=True):
        st.markdown("#### Batch Coordinate Extraction")
        st.caption("Upload a CSV with columns `chromosome,start,end` (maximum **100 queries** per batch).")
        b1, b2 = st.columns([1, 1.5])
        b_genome = b1.selectbox("Reference Genome", GENOMES, index=1, key="b_genome")
        b_mode = b2.radio(
            "Batch Mode",
            ["Batch Sequences (batch-seq)", "Batch Annotations (batch-ann)"],
            horizontal=True,
        )
        uploaded = st.file_uploader("Upload Query CSV", type=["csv"])

    if uploaded is not None:
        df_preview = pd.read_csv(uploaded)
        row_count = len(df_preview)
        if row_count > 100:
            st.error(f"This file has **{row_count} rows**. GenoFetch enforces a maximum of **100 queries** per batch.")
        else:
            st.info(f"Ready to process **{row_count}** queries (within the 100-query limit).")
        st.dataframe(df_preview.head(10), width="stretch")

        if st.button("🚀 Run Batch Extraction", type="primary"):
            subcmd = "batch-seq" if "batch-seq" in b_mode else "batch-ann"
            with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
                tmp.write(uploaded.getvalue())
                tmp_path = tmp.name
            with st.status("Running GenoFetch batch pipeline...", expanded=False) as status:
                st.write("Validating CSV structure & 100-query limit...")
                st.write("Executing indexed extraction...")
                code, out, err, out_dir = run_genofetch([subcmd, b_genome, tmp_path])
                status.update(
                    label="Batch completed!" if code == 0 else f"Batch exited with code {code}",
                    state="complete" if code == 0 else "error",
                )
            Path(tmp_path).unlink(missing_ok=True)
            show_cli_box([subcmd, b_genome, uploaded.name])
            if out_dir:
                show_outputs(out_dir, out)
            with st.expander("View Raw CLI Output"):
                st.code((out or "") + (err or ""), language="text")

# 3. Gene Structure Plot
with tab_plot:
    with st.container(border=True):
        st.markdown("#### Visualize Gene Structure")
        st.caption("Generates a publication-ready gene structure PNG using `genofetch plot`.")
        p1, p2, p3, p4 = st.columns([1.3, 1.2, 1, 1])
        p_genome = p1.selectbox("Reference Genome", ["demo-genome", "ecoli"], index=0, key="p_genome")
        p_chrom = p2.text_input("Chromosome", value="chr1", key="p_chrom")
        p_start = p3.number_input("Start", min_value=1, value=1, step=1, key="p_start")
        p_end = p4.number_input("End", min_value=1, value=100, step=1, key="p_end")
        run_plot = st.button("📈 Generate Plot", type="primary", disabled=(p_start > p_end))

    if run_plot:
        args = ["plot", p_genome, p_chrom.strip(), str(int(p_start)), str(int(p_end))]
        with st.spinner("Rendering gene structure diagram..."):
            code, out, err, out_dir = run_genofetch(args)
        if code == 0:
            st.success("Plot generated.")
        else:
            st.error(f"Plot exited with code {code}.")
        show_cli_box(args)
        if out_dir:
            show_outputs(out_dir, out)
        with st.expander("View Raw CLI Output"):
            st.code((out or "") + (err or ""), language="text")

# 4. Registered Genomes
with tab_genomes:
    st.markdown("#### Registered Reference Genomes")
    st.caption(f"Auto-register status: {ensure_demo_genome_registered()}")
    code, out, err, _ = run_genofetch(["genomes"])
    items = parse_genomes(out) if code == 0 else []
    if items:
        for g in items:
            f_badge = '<span class="pill-ok">FASTA AVAILABLE</span>' if "AVAILABLE" in g["fasta"] else '<span class="pill-miss">FASTA MISSING</span>'
            a_badge = '<span class="pill-ok">GFF3 AVAILABLE</span>' if "AVAILABLE" in g["gff"] else '<span class="pill-miss">GFF3 NOT REGISTERED</span>'
            st.markdown(
                f"""
                <div class="genome-card">
                    <div style="font-size:1.08rem;font-weight:700;margin-bottom:0.35rem;">{g['name']} &nbsp; {f_badge} &nbsp; {a_badge}</div>
                    <div style="font-size:0.84rem;opacity:0.85;"><strong>FASTA:</strong> {g['fasta']}</div>
                    <div style="font-size:0.84rem;opacity:0.85;"><strong>GFF3:</strong> {g['gff']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.code(out or err, language="text")

# 5. Recent Runs
with tab_history:
    st.markdown("#### Recent Output History")
    if st.button("🔄 Refresh Recent Runs"):
        pass
    code, out, err, _ = run_genofetch(["outputs", "list", "--limit", "10"])
    if code == 0 and out.strip():
        st.code(out, language="text")
    else:
        out_root = Path.home() / ".genofetch" / "outputs" / "v21"
        if out_root.exists():
            dirs = sorted([d for d in out_root.iterdir() if d.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True)[:10]
            for d in dirs:
                files = ", ".join(f.name for f in d.iterdir())
                st.markdown(f"- **`{d.name}`** — {files}")
        else:
            st.info("No previous runs found yet.")

# 6. About & Citation
with tab_about:
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### Why GenoFetch?")
        st.write(
            "Instead of downloading entire chromosomes, GenoFetch extracts exact coordinate windows "
            "using indexed FASTA retrieval and adaptive IntervalTree annotation queries—keeping both "
            "CLI pipelines and browser workflows fast and reproducible."
        )
    with c2:
        st.markdown("#### Quick CLI Reference")
        st.code(
            "genofetch seq demo-fasta chr1 1 100\n"
            "genofetch ann demo-genome chr1 1 100\n"
            "genofetch batch-ann demo-genome queries.csv\n"
            "genofetch plot demo-genome chr1 1 100\n"
            "genofetch genomes",
            language="bash",
        )
    cff = Path(__file__).parent / "CITATION.cff"
    if cff.exists():
        st.markdown("#### Cite This Tool (`CITATION.cff`)")
        st.code(cff.read_text(encoding="utf-8"), language="yaml")