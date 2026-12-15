import json
import hashlib
import tempfile
from pathlib import Path
from collections import Counter

FEATURES = {
    "gene",
    "mRNA",
    "transcript",
    "exon",
    "CDS",
    "five_prime_UTR",
    "three_prime_UTR"
}

from genofetch_paths import HOME
CACHE_DIR = HOME / "cache/annotation_profiles"



def calculate_payload_checksum(counts):

    serialized = json.dumps(
        counts,
        sort_keys=True,
        separators=(",", ":")
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def get_annotation_profile(
    gff_file,
    features=None
):

    if features is None:
        features = FEATURES

    gff_file = Path(gff_file).resolve()

    if not gff_file.is_file():
        raise FileNotFoundError(gff_file)

    CACHE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    file_info = gff_file.stat()

    identity = {
        "schema_version": 2,
        "path": str(gff_file),
        "size": file_info.st_size,
        "modified_ns": file_info.st_mtime_ns,
        "features": sorted(features)
    }

    cache_key = hashlib.sha256(
        json.dumps(
            identity,
            sort_keys=True
        ).encode("utf-8")
    ).hexdigest()

    cache_file = CACHE_DIR / (
        cache_key + ".json"
    )

    if cache_file.is_file():

        try:

            with cache_file.open(
                encoding="utf-8"
            ) as file:

                cached = json.load(file)

            counts = cached["annotation_counts"]

            if (
                cached["identity"] == identity
                and isinstance(counts, dict)
                and all(
                    type(value) is int
                    and value >= 0
                    for value in counts.values()
                )
                and cached.get("payload_checksum")
                == calculate_payload_checksum(counts)
            ):

                return counts, "HIT"

        except (
            ValueError,
            KeyError,
            TypeError,
            OSError
        ):
            pass

    counts = Counter()

    with gff_file.open(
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

            if columns[2] not in features:
                continue

            try:
                start = int(columns[3])
                end = int(columns[4])
            except ValueError:
                continue

            if end < start:
                continue

            counts[columns[0]] += 1

    final_info = gff_file.stat()

    if (
        final_info.st_size != file_info.st_size
        or final_info.st_mtime_ns
        != file_info.st_mtime_ns
    ):
        raise RuntimeError(
            "GFF3 changed during profiling"
        )

    payload = {
        "identity": identity,
        "annotation_counts": dict(counts),
        "payload_checksum": calculate_payload_checksum(
            dict(counts)
        )
    }

    temporary_file = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=CACHE_DIR,
            prefix=cache_key + "_",
            suffix=".tmp",
            delete=False
        ) as file:

            temporary_file = Path(file.name)

            json.dump(
                payload,
                file,
                indent=2,
                sort_keys=True
            )

        temporary_file.replace(cache_file)

    finally:

        if temporary_file is not None:
            temporary_file.unlink(missing_ok=True)

    return dict(counts), "MISS"
