"""
GenoFetch v2.0
Adaptive Gene Structure Visualization

Automatically selects transcript-based or
gene-based visualization using annotations.
"""

from gene_visualizer_transcript_v20 import make_gene_structure
from gene_visualizer_bacterial_v20 import make_bacterial_structure


def make_adaptive_structure(
    chromosome,
    region_start,
    region_end,
    annotations,
    output_format="png"
):
    if output_format not in {"png", "svg"}:
        raise ValueError("Unsupported output format")

    # GF-VIS-003: Validate coordinates before early return.
    region_start = int(region_start)
    region_end = int(region_end)

    if region_start < 1 or region_end < region_start:
        raise ValueError("Invalid genomic coordinates")

    if not annotations:
        return None, "Not available"

    feature_types = {
        row.get("feature_type", "")
        for row in annotations
    }

    # Prefer transcript-based visualization
    if feature_types.intersection({"mRNA", "transcript"}):

        image = make_gene_structure(
            chromosome=chromosome,
            region_start=region_start,
            region_end=region_end,
            annotations=annotations,
            output_format=output_format
        )

        if image is not None:
            return image, "Transcript-based"

    # Gene-based visualization fallback
    if "gene" in feature_types:

        image = make_bacterial_structure(
            annotations=annotations,
            chromosome=chromosome,
            query_start=region_start,
            query_end=region_end,
            output_format=output_format
        )

        if image is not None:
            return image, "Gene-based"

    return None, "Not available"
