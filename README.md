# GenoFetch v2.0

### Adaptive Genomic Region Extraction and Gene Structure Visualization

![Python](https://img.shields.io/badge/Python-3.13-blue)
![Version](https://img.shields.io/badge/Version-2.0-green)
![Interface](https://img.shields.io/badge/Interface-CLI%20%7C%20Streamlit-orange)
![Status](https://img.shields.io/badge/Status-Under%20Development-yellow)

## Overview

GenoFetch is a Python-based bioinformatics tool developed
for coordinate-based genomic sequence extraction,
annotation retrieval, and gene structure visualization.

The tool integrates indexed FASTA retrieval, genomic
annotation overlap detection, adaptive algorithm
selection, batch processing, and scientific visualization
within a unified workflow.

GenoFetch supports both a command-line interface (CLI)
and a Streamlit-based graphical interface.

## Key Features

- Coordinate-based genomic region extraction
- Single and batch query processing
- Multi-chromosome genomic extraction
- FASTA sequence generation
- GFF3-based annotation retrieval
- Adaptive algorithm selection
- Linear and Interval Tree annotation searching
- Annotation profile caching
- Query validation and error reporting
- Custom query identifier preservation
- Gene and transcript structure visualization
- PNG and SVG image export
- Offline processing using local reference genomes

## Supported Reference Genomes

| Organism | Assembly | CLI Identifier |
|---|---|---|
| Escherichia coli | ASM584v2 | ecoli |
| Saccharomyces cerevisiae | R64 | yeast |
| Arabidopsis thaliana | TAIR10 | arabidopsis |

## Scientific Methodology

### 1. Coordinate-Based Sequence Extraction

GenoFetch uses 1-based inclusive genomic coordinates.

Sequence length:

L = End - Start + 1

For Python-based indexed sequence retrieval, the
coordinates are converted into a 0-based slice:

sequence[start - 1:end]

### 2. Annotation Overlap Detection

A genomic feature overlaps a query when:

Feature_Start <= Query_End

AND

Feature_End >= Query_Start

Supported annotation feature types include:

- gene
- mRNA
- transcript
- exon
- CDS
- five_prime_UTR
- three_prime_UTR

### 3. Adaptive Algorithm Selection

GenoFetch selects between linear annotation searching
and Interval Tree-based searching according to the
estimated annotation workload.

Weighted query workload:

Qw = sum(Qi * Ai) / sum(Ai)

Where:

- Qi = Number of valid queries on chromosome i
- Ai = Number of supported annotation records on chromosome i
- Qw = Annotation-weighted query workload

The current empirical decision threshold is approximately
46.3422. This threshold was derived from development
benchmarking and may require recalibration for new datasets
or computing environments.

## Workflow

```mermaid
flowchart TD
    A[User Input] --> B[Query Validation]
    B --> C[Reference Genome Selection]
    C --> D[Indexed FASTA Extraction]
    C --> E[Annotation Workload Estimation]
    E --> F{Adaptive Algorithm Selection}
    F --> G[Linear Search]
    F --> H[Interval Tree Search]
    G --> I[Annotation Retrieval]
    H --> I
    D --> J[FASTA Output]
    I --> K[Annotation CSV]
    I --> L[Gene Structure Visualization]
    B --> M[Extraction Report]
```

## Installation

The current development environment uses Python 3.13.

Clone the repository after access has been granted:

```bash
git clone https://github.com/rahulnaik1910-del/GenoFetch.git
cd GenoFetch
```

Create a Python virtual environment:

```bash
python -m venv .venv
```

Activate the environment on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install the required Python libraries:

```bash
python -m pip install -r requirements.txt
```

## Reference Data Setup

Reference genome files are not distributed with this
repository because of their size.

The required local reference files must be obtained
from the appropriate genome databases and arranged
using the following directory structure:

```text
data/
    genomes/
        escherichia_coli_asm584v2/
            genome.fa
            annotations.gff3
        saccharomyces_cerevisiae_r64/
            genome.fa
            annotations.gff3
    arabidopsis_TAIR10.fa
    arabidopsis_TAIR10.gff3
```

FASTA and GFF3 files must correspond to the same
reference assembly and chromosome identifiers.

Exact reference download sources and reproducibility
instructions will be documented separately.

## Command-Line Usage

### Display available commands

```bash
python genofetch_cli.py --help
```

### List reference genomes

```bash
python genofetch_cli.py genomes
```

### List chromosomes

```bash
python genofetch_cli.py chromosomes --genome yeast
```

### Extract a single genomic region

```bash
python genofetch_cli.py extract --genome ecoli --chr U00096.3 --start 10000 --end 19000 --outdir outputs/example
```

### Extract multiple genomic regions

```bash
python genofetch_cli.py batch --genome ecoli --queries examples/ecoli_queries.csv --outdir outputs/batch
```

Example input CSV:

```csv
query_id,chromosome,start,end
Q1,U00096.3,10000,19000
Q2,U00096.3,1000,3000
Q3,U00096.3,25000,30000
```

### Generate a gene structure figure

```bash
python genofetch_cli.py visualize --genome ecoli --chr U00096.3 --start 10000 --end 19000 --format png --outdir outputs/visualization
```

## Streamlit Interface

```bash
python -m streamlit run app_v2_0.py
```

## Output Files

| File | Description |
|---|---|
| sequences.fasta | Extracted genomic sequences |
| annotations.csv | Overlapping genomic annotations |
| report.csv | Query-level extraction results |
| gene_structure.png | Gene structure visualization |
| gene_structure.svg | Scalable vector visualization |

## Scientific Validation

GenoFetch has undergone computational validation using
Biopython, SAMtools, and BEDTools.

### Multi-Chromosome Validation

An independent comparison involving 48 genomic queries
across 16 yeast nuclear chromosomes produced:

- 48 successful extractions
- 48,000 extracted nucleotides
- 100% nucleotide agreement after case normalization
- 164 matching supported annotation records
- Zero missing annotation records
- Zero additional annotation records
- Annotation precision: 100%
- Annotation recall: 100%
- Annotation F1 score: 1.0

These results apply to the evaluated dataset and
supported annotation fields.

### Extended Batch Execution Testing

| Queries | Successful | Nucleotides | Annotation Records |
|---:|---:|---:|---:|
| 48 | 48 | 48000 | 164 |
| 160 | 160 | 160000 | 816 |
| 800 | 800 | 800000 | 4152 |
| 1600 | 1600 | 1600000 | 8130 |
| 8000 | 8000 | 8000000 | 40217 |

The extended stress tests demonstrate successful
execution and basic output consistency. Independent
sequence and annotation identity validation of the
larger stress datasets remains pending.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core software development |
| Streamlit | Graphical user interface |
| pyfaidx | Indexed FASTA retrieval |
| IntervalTree | Genomic interval searching |
| Matplotlib | Scientific visualization |
| Biopython | Independent sequence validation |
| Pillow | Image integrity validation |
| SAMtools | External sequence validation |
| BEDTools | External annotation validation |

SAMtools and BEDTools are separate command-line
dependencies used for external validation.

## Current Limitations

- Reference datasets must be available locally.
- Validation is limited to selected reference assemblies.
- Not all GFF3 feature types are supported.
- Sequence soft-masking case is not currently preserved
  in the evaluated extraction workflow.
- Organellar genome validation remains pending.
- Extended stress-test identity validation remains pending.
- Native Linux application testing remains pending.
- The CLI currently uses a transitional backend integration.
- Further performance benchmarking and packaging are planned.

## Future Development

- Permanent shared extraction backend
- Extended reference genome support
- Improved annotation hierarchy handling
- Configurable sequence case preservation
- Linux compatibility testing
- Expanded scientific benchmarking
- Installable Python package
- Comprehensive user documentation

## Academic Information

Developer: Rahul Naik

Programme: M.Sc. Bioinformatics

Research Guide: Dr. Vikash Kumar Yadav

Dissertation Host: Goa University

## Project Status

GenoFetch v2.0 is an ongoing academic software
development project.

Scientific validation, documentation, and software
refinement are in progress.

## License

License and public distribution permissions are
pending academic approval.
