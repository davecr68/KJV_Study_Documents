"""Build the master catalog. Identifiers are assigned once and then kept."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from kjvlib.docx_meta import count_heading_styles, extract_document
from kjvlib.paths import (
    AUDIOCASTS_JSON,
    CATEGORIES_JSON,
    LIBRARY_JSON,
    METADATA,
    OVERRIDES_JSON,
    RELATIONSHIPS_JSON,
    REMOVALS_JSON,
    RESEARCH,
    ROOT,
)
from kjvlib.scripture import parse_references

_SERIES = (
    (re.compile(r"Psalms_Book_(\d+)", re.I), "psalms-study-guides", "Psalms Study Guides", "series"),
    (re.compile(r"Prayers_of_Scripture_Part_(\d+)", re.I), "prayers-of-scripture", "Prayers of Scripture", "series"),
    (re.compile(r"Jesus_Said_Study_(\d+)", re.I), "jesus-said", "Jesus Said", "series"),
)


def load_json(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def slugify(filename: str) -> str:
    stem = Path(filename).stem.casefold().replace("&", " and ")
    slug = re.sub(r"[^a-z0-9]+", "-", stem).strip("-")
    return slug or "document"


def git_dates(paths: list[str]) -> tuple[str, str]:
    found: set[str] = set()
    for spec in paths:
        try:
            output = subprocess.check_output(
                ["git", "-c", "safe.directory=*", "log", "--follow", "--format=%as", "--", spec],
                cwd=ROOT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        except subprocess.CalledProcessError:
            continue
        found.update(line.strip() for line in output.splitlines() if line.strip())
    if not found:
        return "", ""
    ordered = sorted(found)
    return ordered[0], ordered[-1]


def series_for(filename: str) -> dict | None:
    for pattern, series_id, title, kind in _SERIES:
        match = pattern.search(filename)
        if match:
            return {
                "id": series_id,
                "title": title,
                "order": int(match.group(1)),
                "kind": kind,
                "basis": "filename",
            }
    if filename.lower().startswith("breadcrumbs_to_salvation"):
        return {
            "id": "breadcrumbs-to-salvation",
            "title": "Breadcrumbs to Salvation",
            "order": 2 if "phone" in filename.casefold() else 1,
            "kind": "edition",
            "basis": "filename",
        }
    return None


def _playlist_url() -> str:
    data = load_json(AUDIOCASTS_JSON, {})
    return (data.get("playlistURL") or "").strip()


def _episodes(items: list) -> list[dict]:
    episodes: list[dict] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        url = (item.get("youtubeURL") or "").strip()
        title = (item.get("title") or "").strip()
        if not url or not title:
            continue
        episodes.append(
            {
                "number": str(item.get("number") or len(episodes) + 1),
                "title": title,
                "youtubeURL": url,
            }
        )
    return episodes


def _category_titles() -> dict[str, str]:
    data = load_json(CATEGORIES_JSON, {"categories": []})
    return {item["id"]: item["title"] for item in data.get("categories", [])}


def _previous_documents() -> list[dict]:
    library = load_json(LIBRARY_JSON, {"documents": [], "missing": []})
    return list(library.get("documents", [])) + list(library.get("missing", []))


def _next_number(previous: list[dict]) -> int:
    highest = 0
    for document in previous:
        match = re.fullmatch(r"kjv-research-(\d+)", document.get("id", ""))
        if match:
            highest = max(highest, int(match.group(1)))
    return highest + 1


def discover_sources() -> list[Path]:
    if not RESEARCH.exists():
        return []
    return sorted(RESEARCH.glob("*.docx"), key=lambda path: path.name.casefold())


def build_records() -> tuple[list[dict], list[dict]]:
    """Return current records and records whose source file is no longer present."""
    titles = _category_titles()
    overrides = load_json(OVERRIDES_JSON, {"documents": {}}).get("documents", {})
    previous = _previous_documents()
    by_sha = {item.get("sha256"): item for item in previous if item.get("sha256")}
    by_source = {item.get("sourceDocument"): item for item in previous if item.get("sourceDocument")}
    by_legacy = {item.get("legacyPath"): item for item in previous if item.get("legacyPath")}
    number = _next_number(previous)
    used_slugs = {item.get("slug") for item in previous if item.get("slug")}
    records: list[dict] = []
    seen_sha: set[str] = set()
    seen_source: set[str] = set()

    for path in discover_sources():
        extracted = extract_document(path)
        source = path.relative_to(ROOT).as_posix()
        legacy = path.name
        override = overrides.get(path.name, {})
        prior = by_sha.get(extracted["sha256"]) or by_source.get(source) or by_legacy.get(legacy)
        if not prior:
            for old_name in override.get("previousFilenames") or []:
                prior = by_legacy.get(old_name) or by_source.get(f"research/sources/{old_name}")
                if prior:
                    break
        if prior and prior.get("id"):
            doc_id = prior["id"]
            slug = prior.get("slug") or slugify(path.name)
            if "copy" in slug and "copy" not in path.name.casefold():
                slug = slugify(path.name)
        else:
            doc_id = f"kjv-research-{number:03d}"
            number += 1
            slug = slugify(path.name)
        base_slug = slug
        suffix = 2
        while slug in used_slugs and not (prior and prior.get("slug") == slug):
            slug = f"{base_slug}-{suffix}"
            suffix += 1
        used_slugs.add(slug)
        categories = list(override.get("categories") or [])
        added, updated = git_dates([legacy, source, *(override.get("previousFilenames") or [])])
        notes = list(extracted["titleNotes"])
        if override.get("categoryBasis"):
            notes.append(override["categoryBasis"])
        if " copy" in path.name.casefold():
            notes.append("The filename contains “copy”. No matching file without that word is in the repository. The filename was left unchanged.")
        review = bool(extracted["titleReview"] or override.get("categoryReview") or " copy" in path.name.casefold())
        primary = categories[0] if categories else ""
        episodes = _episodes(override.get("episodes") or [])
        youtube = (override.get("youtubeURL") or "").strip()
        if not youtube and episodes:
            youtube = episodes[0]["youtubeURL"]
        playlist = (override.get("playlistURL") or "").strip()
        if (youtube or episodes) and not playlist:
            playlist = _playlist_url()
        record = {
            "id": doc_id,
            "slug": slug,
            "title": extracted["title"],
            "subtitle": extracted["subtitle"],
            "category": titles.get(primary, primary),
            "categories": categories,
            "description": extracted["description"],
            "scriptureReferences": [],
            "keywords": extracted["keywords"],
            "relatedDocuments": [],
            "sourceDocument": source,
            "legacyPath": legacy,
            "pdfPath": "",
            "markdownPath": "",
            "readerPath": "",
            "youtubeURL": youtube,
            "playlistURL": playlist,
            "audioTitle": override.get("audioTitle", "") or "",
            "audioDescription": override.get("audioDescription", "") or "",
            "episodes": episodes,
            "episodeNumber": override.get("episodeNumber", "") or "",
            "previousFilenames": list(override.get("previousFilenames") or []),
            "seriesTitle": "",
            "dateAdded": added,
            "dateUpdated": updated,
            "dateAddedBasis": "git-first-commit" if added else "",
            "dateUpdatedBasis": "git-last-commit" if updated else "",
            "version": extracted["version"],
            "status": "Pending",
            "sha256": extracted["sha256"],
            "alternateTitle": override["alternateTitle"] if "alternateTitle" in override else (extracted["alternateTitle"] or ""),
            "titleReview": extracted["titleReview"],
            "categoryReview": bool(override.get("categoryReview")),
            "categoryBasis": override.get("categoryBasis", ""),
            "series": series_for(path.name),
            "featured": bool(override.get("featured", False)),
            "reviewNotes": notes,
            "needsReview": review,
            "sourceModified": extracted["sourceModified"],
            "sourceCreated": extracted["sourceCreated"],
            "creator": extracted["creator"],
            "bytes": extracted["bytes"],
            "textChars": extracted["textChars"],
            "tables": extracted["tables"],
            "hyperlinks": extracted["hyperlinks"],
            "footnotes": extracted["footnotes"],
            "endnotes": extracted["endnotes"],
            "drawings": extracted["drawings"],
            "media": extracted["media"],
            "headingStyles": count_heading_styles(extracted["styleCounts"]),
            "opening": extracted["opening"],
            "plainText": extracted["plainText"],
            "parsedReferences": [],
        }
        if record["series"]:
            record["seriesTitle"] = record["series"]["title"]
            if record["series"]["kind"] == "series":
                record["episodeNumber"] = record["episodeNumber"] or str(record["series"]["order"])
        records.append(record)
        seen_sha.add(extracted["sha256"])
        seen_source.add(source)
        for old_name in override.get("previousFilenames") or []:
            seen_source.add(f"research/sources/{old_name}")
            if prior and prior.get("sha256"):
                seen_sha.add(prior["sha256"])

    missing: list[dict] = []
    archived = set(load_json(REMOVALS_JSON, {"archivedIds": []}).get("archivedIds", []))
    for prior in previous:
        if prior.get("sha256") in seen_sha or prior.get("sourceDocument") in seen_source:
            continue
        kept = dict(prior)
        kept.pop("plainText", None)
        kept["missingSource"] = True
        kept["status"] = "Archived" if kept.get("id") in archived else "Source missing"
        kept["readerPath"] = ""
        missing.append(kept)
    return records, missing


def attach_scripture(records: list[dict]) -> dict:
    ambiguous: list[dict] = []
    for record in records:
        parsed = parse_references(record.get("plainText", ""))
        record["parsedReferences"] = parsed
        displays: list[str] = []
        seen: set[str] = set()
        for ref in parsed:
            if ref["confidence"] == "low":
                ambiguous.append(
                    {
                        "documentId": record["id"],
                        "display": ref["display"],
                        "book": ref["book"],
                        "reason": ref["reason"],
                    }
                )
                continue
            if ref["display"] not in seen:
                seen.add(ref["display"])
                displays.append(ref["display"])
        record["scriptureReferences"] = displays
    return {"ambiguous": ambiguous}


def write_library(records: list[dict], missing: list[dict]) -> None:
    METADATA.mkdir(parents=True, exist_ok=True)
    public_records = []
    for record in records:
        item = {key: value for key, value in record.items() if key not in {"plainText", "parsedReferences"}}
        public_records.append(item)
    payload = {
        "notes": "Original DOCX files are authoritative. Dates are repository commit dates unless a sourceModified value was present and was not the python-docx default timestamp. Blank fields were not invented.",
        "documents": public_records,
        "missing": missing,
    }
    LIBRARY_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def relationship_rules() -> dict:
    return load_json(RELATIONSHIPS_JSON, {"approved": [], "rejectedPairs": []})
