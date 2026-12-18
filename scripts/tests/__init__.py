"""Fixture-based test suite for the Act B production build package.

Synthetic fixtures only — no corpus ingestion, no IR generation
(Act B boundary). Run from the repository root:

    python3 -m unittest discover -s scripts/tests -t .
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))