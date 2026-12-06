from io import BytesIO
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Patch
from matplotlib.ticker import StrMethodFormatter


def make_bacterial_structure(
    annotations,
    chromosome,
    query_start,
    query_end,
    output_format="png"
):
    query_start = int(query_start)
    query_end = int(query_end)

    if query_start < 1 or query_end < query_start:
        raise ValueError("Invalid query coordinates")

    if output_format not in {"png", "svg"}:
        raise ValueError("Unsupported output format")

    genes = []
    cds_by_parent = defaultdict(list)

    for row in annotations:
        if str(row["chromosome"]) != str(chromosome):
            continue

        start = int(row["feature_start"])
        end = int(row["feature_end"])

        if end < start:
            continue

        if start > query_end or end < query_start:
            continue

        if row["feature_type"] == "gene":
            genes.append(row)

        elif row["feature_type"] == "CDS":
            for parent in str(row.get("parent", "")).split(","):
                cds_by_parent[parent].append(row)

    if not genes:
        return None

    genes.sort(
        key=lambda row: int(row["feature_start"])
    )

    fig, ax = plt.subplots(
        figsize=(13, max(3, len(genes) * 0.8 + 2))
    )

    region_length = query_end - query_start + 1

    labels = []
    label_colors = []

    for index, gene in enumerate(genes):

        y = len(genes) - index - 1

        start = int(gene["feature_start"])
        end = int(gene["feature_end"])

        strand = gene.get("strand", ".")
        gene_id = gene.get("feature_id", "")
        name = gene.get("name") or gene_id or "Unnamed gene"

        left = max(start, query_start)
        right = min(end, query_end)

        clipped_left = start < query_start
        clipped_right = end > query_end

        if clipped_left and clipped_right:
            status = "PARTIAL (both)"
        elif clipped_left:
            status = "PARTIAL (left)"
        elif clipped_right:
            status = "PARTIAL (right)"
        else:
            status = "COMPLETE"

        labels.append(
            f"{name} ({strand})\n{status}"
        )

        label_colors.append(
            "#c2410c" if clipped_left or clipped_right
            else "#15803d"
        )

        ax.add_patch(
            Rectangle(
                (left, y - 0.22),
                right - left + 1,
                0.44,
                facecolor="#93c5fd",
                edgecolor="#64748b"
            )
        )

        for cds in cds_by_parent.get(gene_id, []):

            cds_start = max(
                int(cds["feature_start"]),
                query_start
            )

            cds_end = min(
                int(cds["feature_end"]),
                query_end
            )

            if cds_start <= cds_end:
                ax.add_patch(
                    Rectangle(
                        (cds_start, y - 0.17),
                        cds_end - cds_start + 1,
                        0.34,
                        facecolor="#2563eb",
                        edgecolor="none"
                    )
                )

        if strand in {"+", "-"}:
            ax.text(
                (left + right) / 2,
                y - 0.35,
                ">" if strand == "+" else "<",
                ha="center",
                va="center",
                fontsize=12,
                color="#475569"
            )

        if clipped_left:
            ax.scatter(
                query_start, y,
                marker="<",
                color="#dc2626",
                s=65,
                zorder=5
            )

        if clipped_right:
            ax.scatter(
                query_end, y,
                marker=">",
                color="#dc2626",
                s=65,
                zorder=5
            )

    ax.set_yticks(
        list(range(len(genes) - 1, -1, -1))
    )

    ax.set_yticklabels(labels)

    for label, color in zip(
        ax.get_yticklabels(), label_colors
    ):
        label.set_color(color)

    ax.set_xlim(query_start, query_end + 1)
    ax.set_ylim(-0.7, len(genes) - 0.3)

    ax.xaxis.set_major_formatter(
        StrMethodFormatter("{x:,.0f}")
    )

    ax.set_xlabel("Genomic coordinate (bp)")

    ax.set_title(
        "GenoFetch v2.0 | Bacterial Gene Structure\n"
        f"{chromosome}: {query_start:,}-{query_end:,}"
    )

    ax.grid(axis="x", alpha=0.2)
    ax.set_axisbelow(True)

    ax.legend(
        handles=[
            Patch(color="#93c5fd", label="Gene"),
            Patch(color="#2563eb", label="CDS"),
            Patch(color="#dc2626", label="Clipped boundary")
        ],
        loc="upper left",
        bbox_to_anchor=(1.02, 1)
    )

    fig.tight_layout()

    buffer = BytesIO()

    try:
        fig.savefig(
            buffer,
            format=output_format,
            dpi=200,
            bbox_inches="tight"
        )
        buffer.seek(0)
        return buffer.getvalue()

    finally:
        plt.close(fig)
