"""Compare chunking by paragraph with fixed-size chunking. No API calls. Usage: python -m scripts.check_chunking"""

from __future__ import annotations

import json

from rag.chunking import compare_chunking, load_laws
from rag.config import CHUNK_SETTINGS, LAWS_PATH, RESULTS_DIR


def main() -> None:
    rows = compare_chunking(load_laws(LAWS_PATH), CHUNK_SETTINGS)
    print(f"{'strategy':<13} {'size':>5} {'ovl':>4} {'chunks':>6} {'mean':>5} {'max':>5} {'whole%':>7} {'mixed%':>7}")
    for r in rows:
        print(f"{r['strategy']:<13} {r['chunk_size']:>5} {r['overlap']:>4} {r['chunks']:>6} {r['mean_chars']:>5} "
              f"{r['max_chars']:>5} {r['whole_pct']:>7} {r['mixed_pct']:>7}")
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "chunking_experiments.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
