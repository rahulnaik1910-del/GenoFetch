import os
from pathlib import Path
HOME = Path(os.environ.get("GENOFETCH_HOME", str(Path.home() / ".genofetch"))).expanduser().resolve()
