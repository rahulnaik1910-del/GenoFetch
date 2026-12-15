# Known limitations

- Release candidate CLI only; experimental web interface is not included.
- Local uncompressed DNA FASTA and optional matching GFF3; no automatic remote genome retrieval, GTF/BED input, or protein extraction in this release.
- 1-based inclusive linear coordinates; no circular wraparound or strand-specific reverse-complement request. Uppercase output does not preserve soft masking.
- Annotation extraction covers gene, mRNA, transcript, exon, CDS, five_prime_UTR and three_prime_UTR; not every GFF3 feature type. Overlap is not a functional consequence prediction.
- Registry validation checks structure and bounds, not assembly provenance or complete GFF3 semantics. Absolute reference paths must remain valid; no automatic source-change fingerprint enforcement or concurrent registry locking.
- Visualization is a regional representation, not a full annotation validator. Missing parents or unsupported features can affect rendering. Track limit 30; no pixel-equivalence guarantee across platforms.
- Tested Python 3.13 on Windows 11 and Ubuntu WSL only. Declared >=3.10 is not a verified compatibility matrix; pinned dependencies may impose stricter requirements. Native Linux and macOS not independently tested.
- Batch performance depends on reference size, query distribution, hardware and storage. No peak-memory guarantee. Earlier benchmark results are not final-wheel benchmarks.
- Latest output may be failed or incomplete; inspect reports. Automatic folder opening is Windows-specific.
- No public license or DOI assigned. Public distribution requires approval.
