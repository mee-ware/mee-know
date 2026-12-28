"""mee-know - a proactive, local knowledge base for coding agents.

Notes stay markdown on disk. Before the model answers, a short block with the
entry door, the status and the matching lines is put in front of it. No model
runs to search; the hooks are thin adapters over this package.

Standard library only. Python 3.9 or newer.
"""

from __future__ import annotations

__version__ = "1.9"

#: Shown by `mee-know --version` and used by tests/test_docs.py.
CREDITS_LINE = (
    "notes that follow their source and the byte budget come from "
    "JustVugg/Flint (Apache-2.0); built on Arena.ai"
)
