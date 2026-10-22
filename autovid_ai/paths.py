"""Keep generated files and credentials separate from application code."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("AUTOVID_HOME", str(ROOT / "data"))).resolve()


def initialize():
    """Create only application-owned directories."""
    for folder in ("config", "output", "temp", "logs"):
        (DATA / folder).mkdir(parents=True, exist_ok=True)
    return DATA
