# Installation — GenoFetch 2.1.0rc1

## Requirements
Use Python 3.13, pip, a writable local working directory, and uncompressed DNA FASTA files. GFF3 is optional for sequence-only work. Tested on Windows 11 (Python 3.13.12) and Ubuntu WSL (Python 3.13.13). Package metadata declares >=3.10, but other versions and dependency compatibility are not verified.

## Windows PowerShell
In a directory containing the final verified wheel:
```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .\genofetch-2.1.0rc1-py3-none-any.whl
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\genofetch.exe --version
.\.venv\Scripts\genofetch.exe --help
```
Activate with `.\.venv\Scripts\Activate.ps1` if permitted by local policy; otherwise use the explicit executable path above. No execution-policy change is necessary.

## Ubuntu WSL
```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install ./genofetch-2.1.0rc1-py3-none-any.whl
python -m pip check
genofetch --version
```
Use an available Python 3.13 interpreter with venv support. These commands assume the wheel is in the current directory. Dependency installation may require internet access; local extraction does not require a remote service once dependencies and references are present.

## Verified wheel
Filename: genofetch-2.1.0rc1-py3-none-any.whl

SHA256: `46B4E15673195055D47C3D2FD4BACA38F7AB29C028CF0BBC5861E5AE79F4D80B`

Windows: `Get-FileHash .\genofetch-2.1.0rc1-py3-none-any.whl -Algorithm SHA256`

Linux: `sha256sum genofetch-2.1.0rc1-py3-none-any.whl`

Use the final wheel from the developer's dist_final_20261215_113333 directory, not earlier wheels with the same version. This documentation archive does not contain the wheel.

## Data location
Default user data: ~/.genofetch; override with GENOFETCH_HOME before launching the CLI. Registry and outputs are local. Reference paths are stored as absolute paths; keep files accessible. FASTA indexing may require write access alongside the FASTA.
