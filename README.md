# GenoFetch 2.1.0rc1

Coordinate-based genomic sequence and annotation extraction.

Developed by Rahul Naik, an MSc Bioinformatics student, as a bioinformatics software development project. This is a private release candidate, not a public stable release.

## Purpose
Retrieve DNA from local reference FASTA files using chromosome identifiers and genomic coordinates. Optional matching GFF3 files enable annotation extraction and gene structure visualization. The CLI supports single and batch queries, custom references, independent sequence and annotation workflows, and output management.

## Quick start
Install the verified wheel using Python 3.13 (see INSTALLATION.md). Supply your own uncompressed reference files; genomes are not bundled.

```sh
genofetch register mygenome --fasta genome.fa --gff annotations.gff3
genofetch chr mygenome
genofetch seq mygenome chr1 10 50
genofetch extract mygenome chr1 10 50
genofetch plot mygenome chr1 10 50 png
genofetch outputs latest
```
Replace chr1 and coordinates with valid values from your reference. Coordinates are 1-based inclusive; 10–50 contains 41 bases. For sequence-only work omit --gff during registration.

## Documentation
- INSTALLATION.md: setup and verified wheel fingerprint.
- USER_MANUAL.md: commands and input/output conventions.
- VALIDATION_REPORT.md: selected recorded evidence.
- LIMITATIONS.md: scope and caveats.
- CHANGELOG.md: development milestones.
- CITATION.cff: suggested academic citation metadata.
- requirements.txt: pinned direct runtime dependencies.

Public distribution and licensing remain subject to approval. No public license is asserted here.
