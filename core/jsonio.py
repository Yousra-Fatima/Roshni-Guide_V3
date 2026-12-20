"""JSON loading that picks up file edits (cache is keyed by modification time).

The returned dict is shared: treat it as read-only.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


@lru_cache(maxsize=32)
def _load(path: str, mtime_ns: int) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def load_json(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    return _load(str(p), p.stat().st_mtime_ns)
