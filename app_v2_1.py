import re
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="GenoFetch v2.1 - Genomic Extraction Portal",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
)

GITHUB_REPO_URL = "https://github.com/rahulnaik1910-del/GenoFetch"
DEMO_GENOME_ID = "demo-genome"
_REGISTER_LOCK = threading.Lock()


def run_genofetch(args):
    cmd = [sys.executable, "-m", "genofetch_cli_v21_visualization", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    output_dir = None
    match = re.search(r"Output directory:\s*(.+)", proc.stdout)
    if match:
        output_dir = Path(match.group(1).strip())
    return proc.returncode, proc.stdout, proc.stderr, output_dir


def parse_genomes(stdout: str):
    blocks = [b.strip() for b in stdout.strip().split("\n\n") if b.strip()]
    parsed = []
    for block in blocks:
        name = re.search(r"Genome:\s*(.+)", block)
        fasta = re.search(r"FASTA:\s*(.+)", block)
        gff = re.search(r"GFF3:\s*(.+)", block)
        if name:
            g_name = name.group(1).strip()
            fasta_raw = fasta.group(1).strip() if fasta else "Not available"
            gff_raw = gff.group(1).strip() if gff else "Not registered"
            fasta_path = fasta_raw.replace(" AVAILABLE", "").replace(" MISSING", "").strip()
            gff_path = gff_raw.replace(" AVAILABLE", "").replace(" MISSING", "").strip()
            parsed.append(
                {
                    "name": g_name,
                    "fasta": fasta_raw,
                    "gff": gff_raw,
                    "fasta_path": fasta_path if Path(fasta_path).exists() else None,
                    "gff_path": gff_path if Path(gff_path).exists() else None,
                    "has_fasta": "AVAILABLE" in fasta_raw,
                    "has_gff": "AVAILABLE" in gff_raw,
                    "is_demo": g_name == DEMO_GENOME_ID,
                }
            )
    return parsed


def get_registered_genomes():
    code, out, err, _ = run_genofetch(["genomes"])
    if code != 0:
        return [], err or out
    return parse_genomes(out), ""


def get_fasta_chrom_lengths(fasta_path: str | None):
    if not fasta_path:
        return {}
    p = Path(fasta_path)
    if not p.exists():
        return {}
    lengths = {}
    current_chrom = None
    current_len = 0
    try:
        with p.open("r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                s = line.strip()
                if not s:
                    continue
                if s.startswith(">"):
                    if current_chrom is not None:
                        lengths[current_chrom] = current_len
                    current_chrom = s[1:].split()[0]
                    current_len = 0
                else:
                    current_len += len(s)
        if current_chrom is not None:
            lengths[current_chrom] = current_len
    except OSError:
        return {}
    return lengths


def ensure_demo_genome_registered():
    """Thread-safe, idempotent demo-genome registration with live verification."""
    with _REGISTER_LOCK:
        genomes, _ = get_registered_genomes()
        if any(g["name"] == DEMO_GENOME_ID and g["has_fasta"] for g in genomes):
            return True, ""

        repo_dir = Path(__file__).resolve().parent
        examples_dir = repo_dir / "examples"
        fasta_file = examples_dir / "demo_genome.fa"
        gff_file = examples_dir / "demo_genome.gff3"

        if not fasta_file.exists():
            return False, f"Demo FASTA missing at {fasta_file}"

        cmd = [
            "register",
            DEMO_GENOME_ID,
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
        if code != 0:
            return False, (err or out or f"Exit code {code}").strip()

        genomes_after, _ = get_registered_genomes()
        if any(g["name"] == DEMO_GENOME_ID and g["has_fasta"] for g in genomes_after):
            return True, ""
        return False, "Registration returned exit code 0, but demo-genome was not listed afterward."


demo_ok, demo_err = ensure_demo_genome_registered()

if "run_history" not in st.session_state:
    st.session_state["run_history"] = []


def record_run(genome: str, region: str, operation: str, status: str, output_dir: Path | None):
    st.session_state["run_history"].insert(
        0,
        {
            "Timestamp (UTC)": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            "Genome": genome,
            "Region": region,
            "Operation": operation,
            "Status": status,
            "Output Dir": str(output_dir) if output_dir else "—",
        },
    )


# ─────────────────────────────────────────────────────────────────────────────
# Custom Design System (inspired by GenoFetch Dashboard mockup)
# ─────────────────────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
        /* Layout & base background */
        .block-container {
            max-width: 1240px;
            padding-top: 1.4rem;
            padding-bottom: 2rem;
        }

        /* Deep Navy-Teal Sidebar */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #052028 0%, #072F39 68%, #0A3E4A 100%);
            border-right: 1px solid rgba(20, 184, 166, 0.22);
            min-width: 240px !important;
            max-width: 245px !important;
        }
        @media (max-width: 900px) {
            [data-testid="stSidebar"] {
                min-width: auto !important;
                max-width: 100% !important;
            }
            .hero-banner { padding: 1.25rem 1.25rem !important; }
            .hero-title { font-size: 1.8rem !important; }
            .hero-svg { opacity: 0.25 !important; width: 220px !important; }
        }
        [data-testid="stSidebar"] * {
            color: #E2F1F3 !important;
        }
        [data-testid="stSidebar"] .stDownloadButton button {
            background: rgba(13, 148, 136, 0.22) !important;
            border: 1px solid rgba(45, 212, 191, 0.45) !important;
            color: #F0FDFA !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
        }
        [data-testid="stSidebar"] .stDownloadButton button:hover {
            background: #0D9488 !important;
            border-color: #2DD4BF !important;
        }
        .sidebar-brand {
            text-align: center;
            padding: 0.25rem 0 0.75rem 0;
        }
        .sidebar-brand-title {
            font-size: 1.45rem;
            font-weight: 800;
            color: #FFFFFF !important;
            margin: 0.2rem 0 0 0;
            letter-spacing: -0.02em;
        }
        .sidebar-brand-sub {
            font-size: 0.78rem;
            color: #5EEAD4 !important;
            font-weight: 600;
            letter-spacing: 0.04em;
            margin-top: 0.15rem;
        }
        .sidebar-highlights {
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(94, 234, 212, 0.22);
            border-radius: 12px;
            padding: 0.85rem 0.95rem;
            margin: 0.65rem 0 0.85rem 0;
            font-size: 0.83rem;
            line-height: 1.55;
        }
        .sidebar-highlights-title {
            font-weight: 700;
            font-size: 0.88rem;
            color: #FFFFFF !important;
            margin-bottom: 0.45rem;
        }
        .sidebar-check {
            display: flex;
            gap: 0.45rem;
            align-items: flex-start;
            margin-bottom: 0.35rem;
            color: #CCFBF1 !important;
        }
        .sidebar-check-icon {
            color: #2DD4BF !important;
            font-weight: 800;
            flex-shrink: 0;
        }
        .sidebar-repo-link {
            display: inline-block;
            margin-top: 0.35rem;
            padding: 0.45rem 0.85rem;
            border-radius: 8px;
            background: rgba(255, 255, 255, 0.07);
            border: 1px solid rgba(255, 255, 255, 0.18);
            color: #FFFFFF !important;
            text-decoration: none !important;
            font-size: 0.82rem;
            font-weight: 600;
            width: 100%;
            text-align: center;
        }
        .sidebar-repo-link:hover {
            background: rgba(20, 184, 166, 0.28);
            border-color: #2DD4BF;
        }

        /* Ice-Teal Hero Banner with SVG DNA Helix */
        .hero-banner {
            position: relative;
            overflow: hidden;
            background: linear-gradient(110deg, #F0FDFA 0%, #E0F7F5 52%, #C9F0EC 100%);
            border: 1px solid rgba(13, 148, 136, 0.18);
            border-radius: 18px;
            padding: 1.85rem 2.2rem;
            margin-bottom: 1.15rem;
            box-shadow: 0 8px 26px rgba(15, 23, 42, 0.06);
        }
        .hero-content {
            position: relative;
            z-index: 2;
            border-left: 4px solid #0D9488;
            padding-left: 1.2rem;
            max-width: 620px;
        }
        .hero-title {
            font-size: 2.35rem;
            font-weight: 800;
            color: #0B1F2E;
            margin: 0;
            line-height: 1.12;
            letter-spacing: -0.025em;
        }
        .hero-ver {
            color: #0D9488;
            font-weight: 800;
        }
        .hero-sub {
            font-size: 0.99rem;
            color: #1E3A4C;
            margin-top: 0.45rem;
            line-height: 1.48;
        }
        .hero-svg {
            position: absolute;
            right: -10px;
            top: -12px;
            width: 390px;
            height: 175px;
            z-index: 1;
            opacity: 0.92;
            pointer-events: none;
        }

        /* Pill-Style Tabs */
        button[data-baseweb="tab"] {
            border-radius: 10px !important;
            padding: 0.45rem 1.05rem !important;
            font-weight: 600 !important;
            font-size: 0.89rem !important;
            margin-right: 0.3rem !important;
            transition: all 0.15s ease;
        }
        div[data-testid="stTabs"] [role="tab"][aria-selected="true"],
        div[data-testid="stTabs"] button[aria-selected="true"],
        button[data-baseweb="tab"][aria-selected="true"] {
            background: linear-gradient(135deg, #0D9488 0%, #0F766E 100%) !important;
            color: #FFFFFF !important;
            border-radius: 10px !important;
            box-shadow: 0 4px 12px rgba(13, 148, 136, 0.28) !important;
        }
        div[data-testid="stTabs"] button[aria-selected="true"] p,
        button[data-baseweb="tab"][aria-selected="true"] p {
            color: #FFFFFF !important;
        }
        div[data-baseweb="tab-highlight"] {
            display: none !important;
        }
        div[data-baseweb="tab-list"] {
            gap: 0.25rem;
            border-bottom: none !important;
            margin-bottom: 0.65rem;
        }

        /* Right-side Visual Status Card on Single Region */
        .stage-side-card {
            background: linear-gradient(160deg, #F0FDFA 0%, #E6FFFA 100%);
            border: 1px solid rgba(13, 148, 136, 0.22);
            border-radius: 16px;
            padding: 1.2rem 1.25rem;
            height: 100%;
            text-align: center;
        }
        .stage-stat-row {
            display: flex;
            justify-content: space-between;
            border-bottom: 1px dashed rgba(13, 148, 136, 0.25);
            padding: 0.42rem 0;
            font-size: 0.85rem;
            color: #0F2933;
        }
        .stage-stat-row:last-child { border-bottom: none; }
        .stage-stat-val { font-weight: 700; color: #0F766E; }

        /* Feature cards row */
        .feat-card {
            border: 1px solid rgba(148, 163, 184, 0.28);
            border-radius: 12px;
            padding: 0.75rem 0.95rem;
            display: flex;
            gap: 0.65rem;
            align-items: center;
            background: rgba(148, 163, 184, 0.08);
            height: 100%;
            margin-top: 0.75rem;
        }
        .feat-icon {
            font-size: 1.05rem;
            width: 32px;
            height: 32px;
            border-radius: 8px;
            background: #CCFBF1;
            color: #0F766E;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }
        .feat-title { font-weight: 700; font-size: 0.9rem; margin: 0; color: inherit; }
        .feat-desc { font-size: 0.79rem; opacity: 0.78; margin: 0.1rem 0 0 0; line-height: 1.3; color: inherit; }

        /* Sequence Preview & Pills */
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
            font-size: 0.73rem; font-weight: 600;
        }
        .pill-miss {
            display: inline-block; background: #FEF3C7; color: #92400E;
            padding: 0.15rem 0.55rem; border-radius: 999px;
            font-size: 0.73rem; font-weight: 600;
        }
        .pill-demo {
            display: inline-block; background: #E0F2FE; color: #0369A1;
            padding: 0.15rem 0.55rem; border-radius: 999px;
            font-size: 0.73rem; font-weight: 600;
        }
        .pill-user {
            display: inline-block; background: #EDE9FE; color: #5B21B6;
            padding: 0.15rem 0.55rem; border-radius: 999px;
            font-size: 0.73rem; font-weight: 600;
        }
        .genome-card {
            border: 1px solid rgba(148, 163, 184, 0.35);
            border-left: 4px solid #0D9488;
            border-radius: 12px;
            padding: 0.95rem 1.2rem;
            margin-bottom: 0.8rem;
        }
        .summary-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 0.6rem;
            margin: 0.6rem 0 1rem 0;
        }
        .summary-item {
            border: 1px solid rgba(148, 163, 184, 0.3);
            border-radius: 10px;
            padding: 0.6rem 0.8rem;
        }
        .summary-label { font-size: 0.74rem; opacity: 0.72; }
        .summary-val { font-size: 0.96rem; font-weight: 700; margin-top: 0.1rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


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


def show_cli_box(args):
    cli_str = "genofetch " + " ".join(args)
    st.markdown("**Reproducible CLI Command**")
    st.code(cli_str, language="bash")


def show_summary_card(genome: str, chrom: str, start: int, end: int, status: str, extracted_len: int | None, ann_count: int | None):
    len_text = f"{extracted_len:,} bp" if extracted_len is not None else "—"
    ann_text = f"{ann_count:,}" if ann_count is not None else "—"
    st.markdown(
        f"""
        <div class="summary-grid">
            <div class="summary-item"><div class="summary-label">Genome</div><div class="summary-val">{genome}</div></div>
            <div class="summary-item"><div class="summary-label">Chromosome</div><div class="summary-val">{chrom}</div></div>
            <div class="summary-item"><div class="summary-label">Requested (1-based)</div><div class="summary-val">{start:,}–{end:,}</div></div>
            <div class="summary-item"><div class="summary-label">Extracted Length</div><div class="summary-val">{len_text}</div></div>
            <div class="summary-item"><div class="summary-label">Annotation Features</div><div class="summary-val">{ann_text}</div></div>
            <div class="summary-item"><div class="summary-label">Status</div><div class="summary-val">{status}</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def show_outputs(output_dir: Path | None, stdout: str, expected_mode: str = ""):
    metrics = parse_metrics(stdout)
    if metrics:
        mcols = st.columns(len(metrics))
        for col, (k, v) in zip(mcols, metrics.items()):
            col.metric(k, v)

    extracted_len = None
    ann_count = None

    if not output_dir or not output_dir.exists():
        return extracted_len, ann_count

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
            extracted_len = stats["length"]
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
        df_ann = pd.read_csv(ann_file)
        ann_count = len(df_ann)
        st.markdown("#### Extracted Annotations")
        if df_ann.empty:
            st.info("No annotation features overlap the selected genomic region.")
        else:
            st.dataframe(df_ann, width="stretch")
    elif expected_mode == "ann":
        ann_count = 0
        st.info("No annotation features were found for the selected genomic region.")

    for png in output_dir.glob("*.png"):
        st.markdown(f"#### Visualization: `{png.name}`")
        st.image(str(png), width="stretch")

    rep_file = output_dir / "report.csv"
    if rep_file.exists():
        with st.expander("View Execution Report (`report.csv`)"):
            st.dataframe(pd.read_csv(rep_file), width="stretch")

    return extracted_len, ann_count


# Load registered genomes live for dropdowns & validation
registered_genomes, reg_err = get_registered_genomes()
genome_map = {g["name"]: g for g in registered_genomes}
genome_names = [g["name"] for g in registered_genomes] or [DEMO_GENOME_ID]
gff_genome_names = [g["name"] for g in registered_genomes if g["has_gff"]] or genome_names

# ─────────────────────────────────────────────────────────────────────────────
# Deep Navy-Teal Sidebar
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        """
        <div class="sidebar-brand">
            <div style="font-size:2.3rem;line-height:1;">🧬</div>
            <div class="sidebar-brand-title">GenoFetch</div>
            <div class="sidebar-brand-sub">v2.1 • Extract • Visualize • Explore</div>
        </div>
        <div class="sidebar-highlights">
            <div class="sidebar-highlights-title">Engine Highlights</div>
            <div class="sidebar-check"><span class="sidebar-check-icon">✔</span><span>GFF3-independent FASTA extraction</span></div>
            <div class="sidebar-check"><span class="sidebar-check-icon">✔</span><span>Adaptive indexing (Linear / IntervalTree)</span></div>
            <div class="sidebar-check"><span class="sidebar-check-icon">✔</span><span>Batch cap: Max 100 queries/run</span></div>
            <div class="sidebar-check"><span class="sidebar-check-icon">✔</span><span>Separate FASTA, CSV &amp; PNG</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    sample_csv = "chromosome,start,end\nchr1,1,100\nchr1,1,50\n"
    st.download_button(
        label="📄 Download Sample Batch CSV",
        data=sample_csv,
        file_name="genofetch_sample_queries.csv",
        mime="text/csv",
        width="stretch",
    )
    st.markdown(
        f"""
        <a class="sidebar-repo-link" href="{GITHUB_REPO_URL}" target="_blank">
            GitHub Repository ↗
        </a>
        <div style="text-align:center;font-size:0.74rem;opacity:0.65;margin-top:0.65rem;">
            Version 2.1.0rc1 • CLI + Web Portal<br>
            Tip: Switch Light / Dark via top-right ⋮
        </div>
        """,
        unsafe_allow_html=True,
    )

# ─────────────────────────────────────────────────────────────────────────────
# Hero Banner (Ice-Teal with Vector DNA Double Helix)
# ─────────────────────────────────────────────────────────────────────────────
st.markdown(
    """
    <div class="hero-banner">
        <div class="hero-content">
            <div class="hero-title">GenoFetch <span class="hero-ver">v2.1</span></div>
            <div class="hero-sub">
                A modern bioinformatics tool for coordinate-based genome sequence extraction,
                annotation lookup, and gene structure visualization.
            </div>
        </div>
        <svg class="hero-svg" viewBox="0 0 420 180" fill="none" xmlns="http://www.w3.org/2000/svg">
            <circle cx="340" cy="115" r="78" fill="#5EEAD4" fill-opacity="0.20"/>
            <circle cx="255" cy="40" r="32" fill="#99F6E4" fill-opacity="0.28"/>
            <line x1="52" y1="114.2" x2="52" y2="69.8" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="74" y1="137.5" x2="74" y2="46.5" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="96" y1="124.9" x2="96" y2="59.1" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="118" y1="86.2" x2="118" y2="97.8" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="140" y1="52.2" x2="140" y2="131.8" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="162" y1="49.6" x2="162" y2="134.4" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="184" y1="80.6" x2="184" y2="103.4" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="206" y1="120.6" x2="206" y2="63.4" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="228" y1="138.0" x2="228" y2="46.0" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="250" y1="119.0" x2="250" y2="65.0" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="272" y1="78.7" x2="272" y2="105.3" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="294" y1="48.9" x2="294" y2="135.1" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="316" y1="53.2" x2="316" y2="130.8" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="360" y1="126.2" x2="360" y2="57.8" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <line x1="382" y1="137.2" x2="382" y2="46.8" stroke="#0F766E" stroke-width="3" stroke-linecap="round" opacity="0.52"/>
            <polyline points="40,92.0 44,99.7 48,107.1 52,114.2 56,120.6 60,126.2 64,130.8 68,134.4 72,136.8 76,137.9 80,137.7 84,136.3 88,133.6 92,129.8 96,124.9 100,119.0 104,112.5 108,105.3 112,97.8 116,90.1 120,82.4 124,75.1 128,68.2 132,61.9 136,56.6 140,52.2 144,48.9 148,46.8 152,46.0 156,46.5 160,48.3 164,51.2 168,55.4 172,60.5 176,66.5 180,73.3 184,80.6 188,88.2 192,95.8 196,103.4 200,110.7 204,117.5 208,123.5 212,128.6 216,132.8 220,135.7 224,137.5 228,138.0 232,137.2 236,135.1 240,131.8 244,127.4 248,122.1 252,115.8 256,108.9 260,101.6 264,93.9 268,86.2 272,78.7 276,71.5 280,65.0 284,59.1 288,54.2 292,50.4 296,47.7 300,46.3 304,46.1 308,47.2 312,49.6 316,53.2 320,57.8 324,63.4 328,69.8 332,76.9 336,84.3 340,92.0 344,99.7 348,107.1 352,114.2 356,120.6 360,126.2 364,130.8 368,134.4 372,136.8 376,137.9 380,137.7 384,136.3 388,133.6 392,129.8 396,124.9 400,119.0 404,112.5 408,105.3" stroke="#0D9488" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" opacity="0.80"/>
            <polyline points="40,92.0 44,84.3 48,76.9 52,69.8 56,63.4 60,57.8 64,53.2 68,49.6 72,47.2 76,46.1 80,46.3 84,47.7 88,50.4 92,54.2 96,59.1 100,65.0 104,71.5 108,78.7 112,86.2 116,93.9 120,101.6 124,108.9 128,115.8 132,122.1 136,127.4 140,131.8 144,135.1 148,137.2 152,138.0 156,137.5 160,135.7 164,132.8 168,128.6 172,123.5 176,117.5 180,110.7 184,103.4 188,95.8 192,88.2 196,80.6 200,73.3 204,66.5 208,60.5 212,55.4 216,51.2 220,48.3 224,46.5 228,46.0 232,46.8 236,48.9 240,52.2 244,56.6 248,61.9 252,68.2 256,75.1 260,82.4 264,90.1 268,97.8 272,105.3 276,112.5 280,119.0 284,124.9 288,129.8 292,133.6 296,136.3 300,137.7 304,137.9 308,136.8 312,134.4 316,130.8 320,126.2 324,120.6 328,114.2 332,107.1 336,99.7 340,92.0 344,84.3 348,76.9 352,69.8 356,63.4 360,57.8 364,53.2 368,49.6 372,47.2 376,46.1 380,46.3 384,47.7 388,50.4 392,54.2 396,59.1 400,65.0 404,71.5 408,78.7" stroke="#14B8A6" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" opacity="0.72"/>
            <circle cx="52" cy="114.2" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="52" cy="69.8" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="74" cy="137.5" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="74" cy="46.5" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="96" cy="124.9" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="96" cy="59.1" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="118" cy="86.2" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="118" cy="97.8" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="140" cy="52.2" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="140" cy="131.8" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="162" cy="49.6" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="162" cy="134.4" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="184" cy="80.6" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="184" cy="103.4" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="206" cy="120.6" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="206" cy="63.4" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="228" cy="138.0" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="228" cy="46.0" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="250" cy="119.0" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="250" cy="65.0" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="272" cy="78.7" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="272" cy="105.3" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="294" cy="48.9" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="294" cy="135.1" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="316" cy="53.2" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="316" cy="130.8" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="338" cy="88.2" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="338" cy="95.8" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="360" cy="126.2" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="360" cy="57.8" r="3.4" fill="#14B8A6" opacity="0.85"/>
            <circle cx="382" cy="137.2" r="3.4" fill="#0D9488" opacity="0.85"/>
            <circle cx="382" cy="46.8" r="3.4" fill="#14B8A6" opacity="0.85"/>
        </svg>
    </div>
    """,
    unsafe_allow_html=True,
)

if not demo_ok:
    st.warning(f"Demo genome auto-registration could not be confirmed: {demo_err}")

# ─────────────────────────────────────────────────────────────────────────────
# Pill Navigation Tabs
# ─────────────────────────────────────────────────────────────────────────────
tab_single, tab_batch, tab_plot, tab_genomes, tab_history, tab_about = st.tabs([
    "🔍 Single Region",
    "📄 Batch CSV (Max 100)",
    "📊 Gene Plot",
    "🗄 Genomes",
    "🕒 Recent Runs",
    "ℹ About & Citation",
])

# 1. Single Region (2-column mockup layout + live status side card)
with tab_single:
    col_form, col_side = st.columns([2.25, 1])

    with col_form:
        with st.container(border=True):
            st.markdown("#### 🔍 Extract a Specific Genomic Region")
            c1, c2, c3, c4 = st.columns([1.3, 1.1, 1, 1])
            genome = c1.selectbox("Genome", genome_names, index=0, key="s_genome")

            sel_info = genome_map.get(genome, {})
            chrom_lengths = get_fasta_chrom_lengths(sel_info.get("fasta_path"))
            chrom_options = list(chrom_lengths.keys()) if chrom_lengths else ["chr1"]
            chrom = c2.selectbox("Chromosome", chrom_options, key="s_chrom")
            max_len = chrom_lengths.get(chrom)

            start = c3.number_input("Start Position", min_value=1, value=1, step=1, key="s_start")
            default_end = min(100, max_len) if max_len else 100
            end = c4.number_input(
                "End Position",
                min_value=1,
                max_value=int(max_len) if max_len else None,
                value=int(default_end),
                step=1,
                key="s_end",
            )

            if max_len:
                st.info(f"Coordinates are **1-based and inclusive**. Chromosome length of **`{chrom}`**: **{max_len:,} bp**.")
            else:
                st.info("Coordinates are **1-based and inclusive** (Start ≥ 1, End ≥ Start).")

            validation_error = None
            if start < 1:
                validation_error = "Start coordinate must be at least 1."
            elif start > end:
                validation_error = "End coordinate must be greater than or equal to Start coordinate."
            elif max_len and end > max_len:
                validation_error = f"End coordinate ({end:,}) exceeds `{chrom}` length ({max_len:,} bp)."

            if validation_error:
                st.error(validation_error)

            mode = st.radio(
                "Mode",
                ["Sequence only (seq)", "Annotation only (ann)"],
                horizontal=True,
            )
            if "ann" in mode and sel_info and not sel_info.get("has_gff"):
                st.warning(
                    f"No GFF3 annotation file is registered for `{genome}`. "
                    "Sequence extraction (`seq`) works independently without GFF3."
                )
            run_single = st.button(
                "▶ Run Extraction",
                type="primary",
                disabled=bool(validation_error),
            )

    with col_side:
        gff_label = "Available" if sel_info.get("has_gff") else "Not registered"
        len_label = f"{max_len:,} bp" if max_len else "—"
        st.markdown(
            f"""
            <div class="stage-side-card">
                <div style="font-size:3.1rem;line-height:1.1;">🧬</div>
                <div style="font-weight:800;font-size:1.02rem;color:#0F2933;margin-top:0.25rem;">Active Reference</div>
                <div style="font-size:0.78rem;color:#0D9488;margin-bottom:0.85rem;font-weight:600;">Ready for indexed extraction</div>
                <div class="stage-stat-row"><span>Genome</span><span class="stage-stat-val">{genome}</span></div>
                <div class="stage-stat-row"><span>Chromosome</span><span class="stage-stat-val">{chrom}</span></div>
                <div class="stage-stat-row"><span>Length</span><span class="stage-stat-val">{len_label}</span></div>
                <div class="stage-stat-row"><span>FASTA</span><span class="stage-stat-val">{"Available" if sel_info.get("has_fasta") else "Missing"}</span></div>
                <div class="stage-stat-row"><span>GFF3</span><span class="stage-stat-val">{gff_label}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if run_single:
        subcmd = "seq" if "seq" in mode else "ann"
        args = [subcmd, genome, chrom.strip(), str(int(start)), str(int(end))]
        with st.spinner("Running GenoFetch v2.1 engine..."):
            code, out, err, out_dir = run_genofetch(args)
        status_label = "Success" if code == 0 else f"Failed (code {code})"
        if code == 0:
            st.success("Extraction completed successfully.")
        else:
            st.error(f"GenoFetch exited with code {code}.")
        est_len = (int(end) - int(start) + 1) if subcmd == "seq" and code == 0 else None
        est_ann = None
        if out_dir and (out_dir / "annotations.csv").exists():
            try:
                est_ann = len(pd.read_csv(out_dir / "annotations.csv"))
            except Exception:
                est_ann = None
        show_summary_card(genome, chrom, int(start), int(end), status_label, est_len, est_ann)
        extracted_len, ann_count = show_outputs(out_dir, out, expected_mode=subcmd)
        show_cli_box(args)
        record_run(genome, f"{chrom}:{int(start)}-{int(end)}", subcmd, status_label, out_dir)
        with st.expander("View Raw CLI Output"):
            st.code((out or "") + (err or ""), language="text")

    # Three bottom feature cards (from mockup)
    f1, f2, f3 = st.columns(3)
    f1.markdown(
        """
        <div class="feat-card">
            <div class="feat-icon">⚡</div>
            <div>
                <p class="feat-title">Fast &amp; Efficient</p>
                <p class="feat-desc">Indexed FASTA & IntervalTree queries.</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    f2.markdown(
        """
        <div class="feat-card">
            <div class="feat-icon">🛡</div>
            <div>
                <p class="feat-title">Accurate &amp; Reliable</p>
                <p class="feat-desc">1-based inclusive coordinate validation.</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    f3.markdown(
        """
        <div class="feat-card">
            <div class="feat-icon">📊</div>
            <div>
                <p class="feat-title">Research Ready</p>
                <p class="feat-desc">FASTA, CSV & PNG with CLI commands.</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# 2. Batch CSV
with tab_batch:
    with st.container(border=True):
        st.markdown("#### Batch Coordinate Extraction")
        col_desc, col_sample = st.columns([2.2, 1])
        with col_desc:
            st.caption(
                "Upload a CSV with required columns **`chromosome,start,end`** (1-based inclusive coordinates, "
                "maximum **100 queries** per batch)."
            )
        with col_sample:
            st.download_button(
                label="📄 Sample CSV Format",
                data="chromosome,start,end\nchr1,1,100\nchr1,1,50\n",
                file_name="genofetch_sample_queries.csv",
                mime="text/csv",
                key="batch_inline_sample",
                width="stretch",
            )
        b1, b2 = st.columns([1, 1.5])
        b_genome = b1.selectbox("Reference Genome", genome_names, index=0, key="b_genome")
        b_mode = b2.radio(
            "Batch Mode",
            ["Batch Sequences (batch-seq)", "Batch Annotations (batch-ann)"],
            horizontal=True,
        )
        uploaded = st.file_uploader("Upload Query CSV", type=["csv"])

    if uploaded is not None:
        df_preview = pd.read_csv(uploaded)
        required_cols = {"chromosome", "start", "end"}
        missing_cols = required_cols - set(df_preview.columns)
        row_count = len(df_preview)
        if missing_cols:
            st.error(f"Missing required column(s): {', '.join(sorted(missing_cols))}")
        elif row_count > 100:
            st.error(f"This file has **{row_count} rows**. GenoFetch enforces a maximum of **100 queries** per batch.")
        else:
            st.info(f"Ready to process **{row_count}** queries (within the 100-query limit).")
        st.dataframe(df_preview.head(10), width="stretch")

        if st.button("▶ Run Batch Extraction", type="primary", disabled=bool(missing_cols)):
            subcmd = "batch-seq" if "batch-seq" in b_mode else "batch-ann"
            with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
                tmp.write(uploaded.getvalue())
                tmp_path = tmp.name
            with st.status("Running GenoFetch batch pipeline...", expanded=False) as status:
                st.write("Validating CSV structure & 100-query limit...")
                st.write("Executing indexed extraction...")
                code, out, err, out_dir = run_genofetch([subcmd, b_genome, tmp_path])
                status_label = "Success" if code == 0 else f"Failed (code {code})"
                status.update(
                    label="Batch completed!" if code == 0 else f"Batch exited with code {code}",
                    state="complete" if code == 0 else "error",
                )
            Path(tmp_path).unlink(missing_ok=True)
            show_cli_box([subcmd, b_genome, uploaded.name])
            show_outputs(out_dir, out)
            record_run(b_genome, f"{row_count} queries ({uploaded.name})", subcmd, status_label, out_dir)
            with st.expander("View Raw CLI Output"):
                st.code((out or "") + (err or ""), language="text")

# 3. Gene Structure Plot
with tab_plot:
    with st.container(border=True):
        st.markdown("#### Visualize Gene Structure")
        st.caption("Generates a publication-ready gene structure PNG using `genofetch plot`.")
        p1, p2, p3, p4 = st.columns([1.3, 1.2, 1, 1])
        p_genome = p1.selectbox("Reference Genome", gff_genome_names, index=0, key="p_genome")
        p_info = genome_map.get(p_genome, {})
        p_chroms = get_fasta_chrom_lengths(p_info.get("fasta_path"))
        p_chrom = p2.selectbox("Chromosome", list(p_chroms.keys()) if p_chroms else ["chr1"], key="p_chrom")
        p_max = p_chroms.get(p_chrom)
        p_start = p3.number_input("Start", min_value=1, value=1, step=1, key="p_start")
        p_end = p4.number_input(
            "End",
            min_value=1,
            max_value=int(p_max) if p_max else None,
            value=int(min(100, p_max) if p_max else 100),
            step=1,
            key="p_end",
        )
        run_plot = st.button("📈 Generate Plot", type="primary", disabled=(p_start > p_end))

    if run_plot:
        args = ["plot", p_genome, p_chrom.strip(), str(int(p_start)), str(int(p_end))]
        with st.spinner("Rendering gene structure diagram..."):
            code, out, err, out_dir = run_genofetch(args)
        status_label = "Success" if code == 0 else f"Failed (code {code})"
        if code == 0:
            st.success("Plot generated.")
        else:
            st.error(f"Plot exited with code {code}.")
        show_cli_box(args)
        show_outputs(out_dir, out)
        record_run(p_genome, f"{p_chrom}:{int(p_start)}-{int(p_end)}", "plot", status_label, out_dir)
        with st.expander("View Raw CLI Output"):
            st.code((out or "") + (err or ""), language="text")

# 4. Registered Genomes
with tab_genomes:
    st.markdown("#### Registered Reference Genomes")
    if registered_genomes:
        for g in registered_genomes:
            type_badge = '<span class="pill-demo">DEMO</span>' if g["is_demo"] else '<span class="pill-user">USER</span>'
            f_badge = '<span class="pill-ok">FASTA AVAILABLE</span>' if g["has_fasta"] else '<span class="pill-miss">FASTA MISSING</span>'
            a_badge = '<span class="pill-ok">GFF3 AVAILABLE</span>' if g["has_gff"] else '<span class="pill-miss">GFF3 NOT REGISTERED</span>'
            st.markdown(
                f"""
                <div class="genome-card">
                    <div style="font-size:1.06rem;font-weight:700;margin-bottom:0.35rem;">
                        {g['name']} &nbsp; {type_badge} &nbsp; {f_badge} &nbsp; {a_badge}
                    </div>
                    <div style="font-size:0.84rem;opacity:0.85;"><strong>FASTA:</strong> {g['fasta']}</div>
                    <div style="font-size:0.84rem;opacity:0.85;"><strong>GFF3:</strong> {g['gff']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.warning("No genomes are currently registered.")
        if reg_err:
            st.code(reg_err, language="text")

    with st.expander("➕ Register a Custom Genome (FASTA + optional GFF3)"):
        st.caption(
            "Upload your own FASTA file to enable coordinate-based sequence extraction immediately. "
            "GFF3 annotation is optional and only needed for `ann` / `plot`."
        )
        with st.form("register_genome_form"):
            rc1, rc2, rc3 = st.columns(3)
            new_id = rc1.text_input("Genome ID (no spaces)", placeholder="e.g., ecoli-k12")
            new_species = rc2.text_input("Species", placeholder="e.g., Escherichia coli")
            new_assembly = rc3.text_input("Assembly", placeholder="e.g., ASM584v2")
            up_fa = st.file_uploader("FASTA File (required)", type=["fa", "fasta", "fna"])
            up_gff = st.file_uploader("GFF3 Annotation File (optional)", type=["gff", "gff3"])
            submitted = st.form_submit_button("Register Genome", type="primary")

        if submitted:
            clean_id = new_id.strip()
            if not clean_id or " " in clean_id:
                st.error("Please enter a valid Genome ID without spaces.")
            elif up_fa is None:
                st.error("A FASTA file is required.")
            else:
                user_dir = Path.home() / ".genofetch" / "uploads" / clean_id
                user_dir.mkdir(parents=True, exist_ok=True)
                fa_path = user_dir / up_fa.name
                fa_path.write_bytes(up_fa.getvalue())
                cmd = ["register", clean_id, "--fasta", str(fa_path)]
                if new_species.strip():
                    cmd.extend(["--species", new_species.strip()])
                if new_assembly.strip():
                    cmd.extend(["--assembly", new_assembly.strip()])
                if up_gff is not None:
                    gff_path = user_dir / up_gff.name
                    gff_path.write_bytes(up_gff.getvalue())
                    cmd.extend(["--gff", str(gff_path)])
                code, out, err, _ = run_genofetch(cmd)
                if code == 0:
                    st.success(f"Registered `{clean_id}` successfully. Refreshing view...")
                    st.rerun()
                else:
                    st.error(f"Registration failed (exit code {code}): {err or out}")

# 5. Recent Runs
with tab_history:
    st.markdown("#### Recent Runs")
    st.caption(
        "Session history tracks runs executed during this browser session. "
        "On Streamlit Community Cloud, container storage is ephemeral and does not persist permanently across restarts."
    )
    if st.session_state["run_history"]:
        df_hist = pd.DataFrame(st.session_state["run_history"])
        st.dataframe(
            df_hist[["Timestamp (UTC)", "Genome", "Region", "Operation", "Status"]],
            width="stretch",
            hide_index=True,
        )
        latest_dir = Path(st.session_state["run_history"][0]["Output Dir"])
        if latest_dir.exists():
            st.markdown("**Latest Run Downloads**")
            for f in sorted(latest_dir.iterdir()):
                st.download_button(
                    label=f"⬇ {f.name}",
                    data=f.read_bytes(),
                    file_name=f.name,
                    key=f"hist_dl_{latest_dir.name}_{f.name}",
                )
    else:
        st.info("No runs executed in this session yet.")

# 6. About & Citation
with tab_about:
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### About GenoFetch v2.1")
        st.write(
            "GenoFetch is a coordinate-based biological sequence retrieval, annotation lookup, and gene structure "
            "visualization platform. Instead of loading entire chromosomes into memory, it uses indexed FASTA "
            "retrieval and adaptive IntervalTree annotation queries."
        )
        st.markdown("**Supported Formats & Conventions**")
        st.markdown(
            "- **FASTA:** `.fa`, `.fasta`, `.fna` (required)\n"
            "- **Annotations:** `.gff`, `.gff3` (optional; FASTA extraction is GFF3-independent)\n"
            "- **Batch queries:** `.csv` with columns `chromosome,start,end` (max **100** rows/run)\n"
            "- **Coordinates:** **1-based, inclusive** (`start >= 1`, `start <= end <= chromosome length`)"
        )
        st.markdown("**Limitations**")
        st.markdown(
            "- Batch runs are capped at 100 queries per request in this release.\n"
            "- Hosted cloud storage on Streamlit Community Cloud is ephemeral across container restarts."
        )
    with c2:
        st.markdown("#### Installation & CLI Reference")
        st.code(
            f"git clone {GITHUB_REPO_URL}.git\n"
            "cd GenoFetch\n"
            "pip install -e .\n"
            "streamlit run app_v2_1.py",
            language="bash",
        )
        st.code(
            "genofetch seq demo-genome chr1 1 100\n"
            "genofetch ann demo-genome chr1 1 100\n"
            "genofetch batch-seq demo-genome queries.csv\n"
            "genofetch plot demo-genome chr1 1 100\n"
            "genofetch genomes",
            language="bash",
        )
        st.markdown(f"**Source Code:** [{GITHUB_REPO_URL}]({GITHUB_REPO_URL})")
        st.caption("Version `2.1.0rc1` • Release: December 2026")

    cff = Path(__file__).parent / "CITATION.cff"
    if cff.exists():
        st.markdown("#### Cite This Tool (`CITATION.cff`)")
        st.code(cff.read_text(encoding="utf-8"), language="yaml")