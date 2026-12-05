"""Print the current research-document inventory."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from kjvlib.catalog import build_records


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    records, missing = build_records()
    for record in records:
        print(f"{record['id']}\t{record['title']}\t{', '.join(record['categories'])}")
    print(f"{len(records)} documents, {len(missing)} missing")
