"""Write openapi.json, the contract the frontend types are generated from.

uv run python -m scripts.export_openapi          # write
uv run python -m scripts.export_openapi --check  # fail if it is out of date
"""

import json
import sys
from pathlib import Path

from app.main import app

TARGET = Path(__file__).resolve().parents[1] / "openapi.json"


def main() -> int:
    current = json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"
    if "--check" in sys.argv:
        if not TARGET.exists() or TARGET.read_text() != current:
            print("openapi.json is out of date. Run: python -m scripts.export_openapi")
            return 1
        return 0
    TARGET.write_text(current)
    print(f"Wrote {TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
