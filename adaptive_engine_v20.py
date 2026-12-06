from collections import Counter
from annotation_profile_v20 import get_annotation_profile

ADAPTIVE_THRESHOLD = 46.3422081738


def select_algorithm(
    queries,
    gff_file=None,
    features=None
):

    query_counts = Counter(
        query["chromosome"]
        for query in queries
    )

    result = {
        "algorithm": "Linear",
        "total_queries": len(queries),
        "active_chromosomes": len(query_counts),
        "active_annotations": 0,
        "estimated_linear_comparisons": 0,
        "weighted_queries": 0.0,
        "threshold": ADAPTIVE_THRESHOLD,
        "cache_status": "NOT_REQUIRED",
        "reason": ""
    }

    if gff_file is None:

        result["algorithm"] = "Not required"
        result["reason"] = (
            "No annotation reference supplied"
        )

        return result

    if not query_counts:

        result["algorithm"] = "Not required"
        result["reason"] = "No valid queries"

        return result

    annotation_counts, cache_status = (
        get_annotation_profile(
            gff_file,
            features=features
        )
    )

    active_annotations = sum(
        annotation_counts.get(chrom, 0)
        for chrom in query_counts
    )

    comparisons = sum(
        count * annotation_counts.get(chrom, 0)
        for chrom, count in query_counts.items()
    )

    weighted_queries = (
        comparisons / active_annotations
        if active_annotations > 0
        else 0.0
    )

    algorithm = (
        "IntervalTree"
        if weighted_queries >= ADAPTIVE_THRESHOLD
        else "Linear"
    )

    result.update({
        "algorithm": algorithm,
        "active_annotations": active_annotations,
        "estimated_linear_comparisons": comparisons,
        "weighted_queries": weighted_queries,
        "cache_status": cache_status,
        "reason": (
            "Weighted workload is at or above threshold"
            if algorithm == "IntervalTree"
            else "Weighted workload is below threshold"
        )
    })

    return result
