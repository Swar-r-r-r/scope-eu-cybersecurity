"""The labelled questions."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def load_queries(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
