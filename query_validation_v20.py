def get_valid_queries(
    queries,
    chrom_limits,
    has_fasta
):

    valid_queries = []

    for query in queries:

        try:

            chromosome = (
                query.get("chromosome") or ""
            ).strip()

            start_text = (
                query.get("start") or ""
            ).strip()

            end_text = (
                query.get("end") or ""
            ).strip()

            if chromosome not in chrom_limits:
                continue

            start = int(start_text)
            end = int(end_text)

            if start < 1:
                continue

            if end < start:
                continue

            if (
                has_fasta
                and end > chrom_limits[chromosome]
            ):
                continue

            valid_queries.append({
                "chromosome": chromosome,
                "start": start,
                "end": end
            })

        except (ValueError, TypeError, AttributeError):
            continue

    return valid_queries
