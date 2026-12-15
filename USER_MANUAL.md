# User manual

## Reference registration
```sh
genofetch register mygenome --fasta genome.fa --gff annotations.gff3 --species "Example species" --assembly "Example assembly"
genofetch register dnaonly --fasta genome.fa
genofetch genomes
genofetch inspect mygenome
genofetch chr mygenome
```
Aliases start with a lowercase letter, contain lowercase letters, digits or hyphens, and have at most 64 characters. Duplicate aliases are rejected. Use matching assembly files and exact FASTA identifiers. GFF3 must have nine tab-separated columns and valid reference bounds. Registration does not prove biological assembly identity.

## Single queries
```sh
genofetch seq mygenome chr1 10 50
genofetch ann mygenome chr1 10 50
genofetch extract mygenome chr1 10 50
```
Coordinates are 1-based inclusive, length = end - start + 1. Start must be >=1, end >= start and within the chromosome. DNA is returned uppercase in reference orientation. Annotation overlap includes features touching either boundary. Annotation-only mode uses FASTA for bounds but does not extract DNA.

## Batch queries
Save a UTF-8 CSV named queries.csv:
```csv
query_id,chromosome,start,end
Q1,chr1,10,50
Q2,chr2,20,80
```
Use valid identifiers for your genome. Required columns: chromosome,start,end; query_id is optional (defaults to row index). IDs must be unique and use letters, digits, underscore, dot or hyphen. Malformed CSV, duplicate headers and inconsistent row widths are rejected.
```sh
genofetch batch-seq mygenome queries.csv
genofetch batch-ann mygenome queries.csv
genofetch batch mygenome queries.csv
```
Inspect report.csv for each query; mixed batches may retain successful results while returning a nonzero exit code.

## Visualization
```sh
genofetch plot mygenome chr1 10 50 png
genofetch plot mygenome chr1 10 50 svg --dpi 300 --max-tracks 20
```
Formats: png, jpg, svg. DPI 150–600 (default 200); maximum tracks 1–30 (default 30). Transcript tracks are preferred when present, otherwise gene tracks. Regions may contain no drawable tracks; excessive track counts can be rejected. Plotting requires GFF3.

## Outputs
Sequence: sequences.fasta and report.csv. Annotation: annotations.csv and report.csv. Combined: all three. Plot: annotation outputs and image when drawable. Each run uses a separate folder under GENOFETCH_HOME/outputs/v21 (default ~/.genofetch/outputs/v21).
```sh
genofetch outputs summary
genofetch outputs list --limit 10
genofetch outputs latest
```
On Windows use `genofetch outputs latest --open` to open the latest folder. Latest does not imply success. Review report status and messages. Use `genofetch --help` or `genofetch seq --help` for command syntax; `genofetch version` and `genofetch --version` report version information.
