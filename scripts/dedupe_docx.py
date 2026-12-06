"""Compare a folder of Word files with the biblical studies already in the library.

A file matches an existing paper when the study text is the same. A different
filename, Word title property, or title line does not make a new paper. Files
that are not biblical studies are reported and left out.

Run: python scripts/dedupe_docx.py PATH
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from kjvlib.dedupe import (  # noqa: E402
    SAME_PAPER,
    compare_bodies,
    is_biblical_study,
    is_production_file,
    match_library,
    scripture_count,
)
from kjvlib.docx_meta import read_body  # noqa: E402
from kjvlib.paths import RESEARCH  # noqa: E402

LABELS = {
    "same-body": "Same study text. The title property, filename, or package differs.",
    "same-text": "Same study text. Formatting differs, and the title may differ.",
    "title-only": "Same study. Only the title text differs.",
    "inside": "The text is already inside a published paper.",
}


def _files(folder: Path) -> list[Path]:
    if folder.is_file():
        return [folder]
    return sorted(folder.glob("*.docx"), key=lambda path: path.name.casefold())


def _print_group(title: str, rows: list[str]) -> None:
    print(f"\n{title} ({len(rows)})")
    if not rows:
        print("  None")
        return
    for row in rows:
        print(f"  {row}")


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/dedupe_docx.py FOLDER")
        return 2
    folder = Path(sys.argv[1])
    if not folder.exists():
        print(f"Folder not found: {folder}")
        return 2
    incoming = [read_body(path) for path in _files(folder)]
    library = [read_body(path) for path in sorted(RESEARCH.glob("*.docx"), key=lambda path: path.name.casefold())]
    same: list[str] = []
    titled: list[str] = []
    inside: list[str] = []
    production: list[str] = []
    fresh: list[dict] = []
    skipped: list[str] = []
    for body in incoming:
        kind, match, score = match_library(body, library)
        if kind in SAME_PAPER:
            line = f"{body['name']} = {match['name']}"
            if body["coreTitle"] and body["coreTitle"] != match["coreTitle"]:
                line += f" | title property {body['coreTitle']!r}"
            (same if kind != "title-only" else titled).append(line)
            continue
        if kind == "inside":
            inside.append(f"{body['name']} is inside {match['name']} ({score:.0%})")
            continue
        if is_production_file(body):
            production.append(body["name"])
            continue
        if is_biblical_study(body):
            fresh.append(body)
            continue
        skipped.append(f"{body['name']} ({scripture_count(body)} scripture references)")

    new_rows: list[str] = []
    used: set[int] = set()
    for index, body in enumerate(fresh):
        if index in used:
            continue
        names = [body["name"]]
        used.add(index)
        for other_index, other in enumerate(fresh[index + 1 :], start=index + 1):
            if other_index in used:
                continue
            if compare_bodies(body, other):
                names.append(other["name"])
                used.add(other_index)
        opening = " | ".join(body["opening"][:2])
        new_rows.append(f"{'; '.join(names)} — {opening}")

    print(f"Checked {len(incoming)} Word files against {len(library)} library papers.")
    _print_group("Already in the library", same)
    _print_group("Already in the library, title text differs", titled)
    _print_group("Already contained in a published paper", inside)
    _print_group("Biblical studies not yet in the library", new_rows)
    _print_group("Study notes, prompts, or title sheets", production)
    _print_group("Not a biblical study", skipped)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
