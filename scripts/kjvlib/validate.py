"""Check the catalog, conversions, originals, and generated site."""

from __future__ import annotations

import hashlib
import html
import io
import json
import re
import subprocess
import zipfile
from html.parser import HTMLParser
from pathlib import Path

from kjvlib.dedupe import duplicate_messages
from kjvlib.paths import LIBRARY_JSON, PUBLICATIONS, REPORTS, ROOT, SITE


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        values = dict(attrs)
        for key in ("href", "src"):
            if values.get(key):
                self.hrefs.append(values[key])


def _git(*args: str) -> str:
    return subprocess.check_output(
        ["git", "-c", "safe.directory=*", *args],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _blob(spec: str) -> str:
    if not spec:
        return ""
    listing = _git("ls-tree", "HEAD", "--", spec)
    parts = listing.split()
    if len(parts) < 3 or parts[1] != "blob":
        return ""
    return parts[2]


def _historical_blob(record: dict) -> str:
    specs = [record.get("sourceDocument", ""), record.get("legacyPath", "")]
    specs.extend(record.get("previousFilenames") or [])
    for spec in specs:
        blob = _blob(spec)
        if blob:
            return blob
    return ""


def _document_xml(data: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return archive.read("word/document.xml")


def _body_preserved(source: Path, blob: str) -> bool:
    current = source.read_bytes()
    committed = subprocess.check_output(
        ["git", "-c", "safe.directory=*", "cat-file", "blob", blob],
        cwd=ROOT,
    )
    if current == committed:
        return True
    try:
        return _document_xml(current) == _document_xml(committed)
    except (KeyError, zipfile.BadZipFile):
        return False


def validate(records: list[dict], missing: list[dict]) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    sources = list((ROOT / "research" / "sources").glob("*.docx"))
    if len(sources) != len(records):
        errors.append(f"Source count {len(sources)} does not match catalog count {len(records)}.")
    ids = [record["id"] for record in records]
    if len(ids) != len(set(ids)):
        errors.append("Document ids are not unique.")
    slugs = [record["slug"] for record in records]
    if len(slugs) != len(set(slugs)):
        errors.append("Document slugs are not unique.")
    errors.extend(duplicate_messages(sources))
    library = json.loads(LIBRARY_JSON.read_text(encoding="utf-8"))
    if [item["id"] for item in library.get("documents", [])] != ids:
        errors.append("metadata/library.json does not match the records just built.")

    quotes = {
        "Eyes_Opened_Eyes_Closed_Complete_Bible_Study.docx": "Open thou mine eyes, that I may behold wondrous things out of thy law.",
        "The_222_Thread_Biblical_Study.docx": "He revealeth the deep and secret things",
        "Ezekiel_101_Complete_Research_Paper.docx": "The heavens were opened, and I saw visions of God.",
    }
    for record in records:
        if not re.fullmatch(r"kjv-research-\d{3,}", record["id"]):
            errors.append(f"{record['id']} is not a stable kjv-research id.")
        if not record.get("title"):
            errors.append(f"{record['sourceDocument']} has no title.")
        source = ROOT / record["sourceDocument"]
        if not source.exists():
            errors.append(f"Missing original {record['sourceDocument']}.")
            continue
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if digest != record.get("sha256"):
            errors.append(f"Hash changed for {record['sourceDocument']}.")
        blob = _historical_blob(record)
        if blob and not _body_preserved(source, blob):
            errors.append(f"Original research text no longer matches Git history for {record['legacyPath']}.")
        if record.get("needsReview"):
            warnings.append(f"Review {record['title']}: {'; '.join(record.get('reviewNotes') or [])}")
        formats = record.get("formats") or {}
        if record.get("status") == "Published":
            reader = SITE / "documents" / record["slug"] / "index.html"
            if not formats.get("html") or not reader.exists():
                errors.append(f"Published record has no reader: {record['title']}.")
            else:
                page = reader.read_text(encoding="utf-8")
                if 'name="viewport"' not in page:
                    errors.append(f"Reader is missing a viewport tag: {record['title']}.")
                escaped_title = html.escape(record["title"], quote=False)
                if record["title"] not in page and escaped_title not in page:
                    errors.append(f"Reader is missing the catalog title: {record['title']}.")
                expected = quotes.get(record["legacyPath"])
                if expected and expected not in record.get("plainText", ""):
                    errors.append(f"Expected quotation was not in the source text: {record['legacyPath']}.")
                if expected and expected not in page:
                    errors.append(f"Quotation was not preserved in the reader: {record['legacyPath']}.")
        else:
            errors.append(f"Reader withheld for {record['title']}: {'; '.join(record.get('conversionErrors') or [])}")
        for kind, folder, suffix in (("pdf", "pdf", ".pdf"), ("markdown", "markdown", ".md")):
            path = PUBLICATIONS / folder / f"{record['slug']}{suffix}"
            if formats.get(kind):
                if not path.exists() or path.stat().st_size < 100:
                    errors.append(f"Missing {kind} for {record['title']}.")
            elif path.exists() and kind == "pdf" and path.stat().st_size < 1000:
                errors.append(f"PDF for {record['title']} is too small to publish.")
        download = SITE / "downloads" / "docx" / f"{record['slug']}.docx"
        if download.exists():
            if hashlib.sha256(download.read_bytes()).hexdigest() != digest:
                errors.append(f"Site Word download does not match the original: {record['title']}.")
        else:
            errors.append(f"Site is missing the Word download for {record['title']}.")

    for item in missing:
        if item.get("status") != "Archived":
            errors.append(f"Source missing for {item.get('id')} and it is not archived in metadata/removals.json.")

    search_path = SITE / "search-index.json"
    if not search_path.exists():
        errors.append("search-index.json was not generated.")
    else:
        index = json.loads(search_path.read_text(encoding="utf-8"))
        blob = "\n".join(index.get("documents", {}).values())
        if "Open thou mine eyes, that I may behold wondrous things out of thy law." not in blob:
            errors.append("Full-text search index is missing a known KJV quotation.")
        if len(index.get("documents", {})) != sum(1 for record in records if record.get("status") == "Published"):
            errors.append("Search index document count does not match published records.")

    checked = 0
    for page in SITE.rglob("*.html"):
        parser = _Links()
        parser.feed(page.read_text(encoding="utf-8"))
        for link in parser.hrefs:
            if link.startswith(("#", "mailto:", "http://", "https://", "data:", "javascript:")):
                continue
            target = (page.parent / link.split("#", 1)[0].split("?", 1)[0]).resolve()
            if target.exists():
                checked += 1
                continue
            message = f"Missing target {link} from {page.relative_to(SITE).as_posix()}"
            if any(part in link for part in ("downloads/", "documents/", "assets/", "catalog/", "scripture/", "bible/", "about/")):
                errors.append(message)
            else:
                warnings.append(message)

    css = (SITE / "assets" / "css" / "site.css").read_text(encoding="utf-8")
    if "@media (max-width: 860px)" not in css or "minmax(0, 74ch)" not in css:
        errors.append("Site CSS is missing the expected reading-width and mobile layout rules.")

    summary = {
        "documents": len(records),
        "published": sum(1 for record in records if record.get("status") == "Published"),
        "errors": errors,
        "warnings": warnings,
        "linksChecked": checked,
    }
    REPORTS.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Validation summary",
        "",
        f"- Documents: {summary['documents']}",
        f"- Published readers: {summary['published']}",
        f"- Internal links resolved: {checked}",
        f"- Errors: {len(errors)}",
        f"- Warnings: {len(warnings)}",
        "",
        "## Errors",
        "",
    ]
    lines.extend(f"- {item}" for item in errors)
    if not errors:
        lines.append("- None")
    lines.extend(["", "## Warnings", ""])
    lines.extend(f"- {item}" for item in warnings[:80])
    if not warnings:
        lines.append("- None")
    if len(warnings) > 80:
        lines.append(f"- {len(warnings) - 80} additional warnings omitted from this summary.")
    (REPORTS / "validation-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary
