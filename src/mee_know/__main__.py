"""``python -m mee_know`` is the same entry point as the ``mee-know`` command."""

from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
