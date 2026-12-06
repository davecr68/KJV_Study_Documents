"""Read titles and text from DOCX files without modifying them."""

from __future__ import annotations

import hashlib
import re
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

from kjvlib.paths import GENERIC_DESCRIPTIONS, SENTINEL_DATE, TOOL_CREATORS

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
DC = "{http://purl.org/dc/elements/1.1/}"
DCT = "{http://purl.org/dc/terms/}"
CP = "{http://schemas.openxmlformats.org/package/2006/metadata/core-properties}"

_SMALL = {"a", "an", "the", "and", "but", "or", "of", "for", "to", "in", "on", "at", "by", "from"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_text(value: str) -> str:
    """Compare study text without quote marks, dashes, or repeated spaces."""
    value = (
        value.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u00a0", " ")
    )
    return re.sub(r"\s+", " ", value).strip().casefold()


def read_body(path: Path) -> dict:
    """Read the study text used to recognize the same paper under another title."""
    with zipfile.ZipFile(path) as zf:
        xml = zf.read("word/document.xml")
        core = _core_properties(zf)
        document = ET.fromstring(xml)
    paragraphs: list[dict[str, str]] = []
    for paragraph in document.iter(W + "p"):
        text = _para_text(paragraph)
        if not text:
            continue
        paragraphs.append({"style": _style(paragraph), "text": text, "norm": normalize_text(text)})
    return {
        "path": path,
        "name": path.name,
        "documentSha": hashlib.sha256(xml).hexdigest(),
        "paragraphs": paragraphs,
        "norms": [item["norm"] for item in paragraphs],
        "coreTitle": core.get("title", ""),
        "opening": [item["text"][:160] for item in paragraphs[:3]],
        "plain": "\n".join(item["text"] for item in paragraphs),
    }


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _para_text(paragraph: ET.Element) -> str:
    parts: list[str] = []
    for node in paragraph.iter():
        if node.tag in {W + "br", W + "cr", W + "tab"}:
            parts.append(" ")
        elif node.tag == W + "t":
            if node.text:
                parts.append(node.text)
            if node.tail:
                parts.append(node.tail)
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def _style(paragraph: ET.Element) -> str:
    props = paragraph.find(W + "pPr")
    if props is None:
        return ""
    style = props.find(W + "pStyle")
    if style is None:
        return ""
    return style.get(W + "val") or ""


def _letters(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _shouting(value: str) -> bool:
    letters = [ch for ch in value if ch.isalpha()]
    if len(letters) < 3:
        return False
    return sum(ch.isupper() for ch in letters) / len(letters) >= 0.8


def _soften_shouting(value: str) -> str:
    if not _shouting(value):
        return value
    words = value.split(" ")
    softened: list[str] = []
    for index, word in enumerate(words):
        bare = re.sub(r"[^A-Za-z0-9]", "", word).casefold()
        if re.fullmatch(r"[IVXLC]+", word):
            softened.append(word.upper())
            continue
        if index and bare in _SMALL:
            softened.append(word.lower())
            continue
        if not word:
            continue
        softened.append(word[:1].upper() + word[1:].lower())
    return " ".join(softened)


def _split_core_title(core_title: str) -> tuple[str, str]:
    for separator in (" — ", " – ", " - ", ": "):
        if separator in core_title:
            left, right = core_title.split(separator, 1)
            return left.strip(), right.strip()
    return core_title.strip(), ""


def _core_properties(zf: zipfile.ZipFile) -> dict[str, str]:
    if "docProps/core.xml" not in zf.namelist():
        return {}
    root = ET.fromstring(zf.read("docProps/core.xml"))
    wanted = {
        "title": DC + "title",
        "subject": DC + "subject",
        "creator": DC + "creator",
        "description": DC + "description",
        "keywords": CP + "keywords",
        "revision": CP + "revision",
        "created": DCT + "created",
        "modified": DCT + "modified",
    }
    values: dict[str, str] = {}
    for key, tag in wanted.items():
        node = root.find(tag)
        values[key] = (node.text or "").strip() if node is not None and node.text else ""
    return values


def _usable_date(value: str) -> str:
    if not value or value.startswith(SENTINEL_DATE[:10]) and SENTINEL_DATE[:19] in value:
        return ""
    if value.startswith(SENTINEL_DATE[:19]):
        return ""
    return value


def extract_document(path: Path) -> dict:
    """Extract catalog fields and plain text. The DOCX is opened read-only."""
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        core = _core_properties(zf)
        document = ET.fromstring(zf.read("word/document.xml"))
        paragraphs: list[dict[str, str]] = []
        style_counts: dict[str, int] = {}
        for paragraph in document.iter(W + "p"):
            text = _para_text(paragraph)
            if not text:
                continue
            style = _style(paragraph)
            style_counts[style or "(none)"] = style_counts.get(style or "(none)", 0) + 1
            paragraphs.append({"style": style, "text": text})
        tables = len(list(document.iter(W + "tbl")))
        hyperlinks = len(list(document.iter(W + "hyperlink")))
        footnotes = len(list(document.iter(W + "footnoteReference")))
        endnotes = len(list(document.iter(W + "endnoteReference")))
        drawings = len(list(document.iter(W + "drawing"))) + len(list(document.iter(W + "pict")))
        media = [name for name in names if name.startswith("word/media/")]
        footnote_notes = 0
        if "word/footnotes.xml" in names:
            footnotes_root = ET.fromstring(zf.read("word/footnotes.xml"))
            for note in footnotes_root.findall(W + "footnote"):
                if note.get(W + "type") not in ("separator", "continuationSeparator"):
                    footnote_notes += 1

    plain = "\n".join(item["text"] for item in paragraphs)
    title_info = _choose_title(path, core, paragraphs)
    keywords = [
        item.strip()
        for item in re.split(r"[,;]", core.get("keywords", ""))
        if item.strip()
    ]
    subject = core.get("subject", "").strip()
    description = ""
    if subject and subject.casefold() not in GENERIC_DESCRIPTIONS and subject != title_info["title"]:
        if subject != title_info["subtitle"]:
            description = subject
    creator = core.get("creator", "").strip()
    if creator.casefold() in TOOL_CREATORS:
        creator = ""
    version = ""
    version_match = re.search(r"\bv\d+(?:-\d+)*\b", path.name, re.IGNORECASE)
    if version_match:
        version = version_match.group(0)

    return {
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
        "title": title_info["title"],
        "subtitle": title_info["subtitle"],
        "alternateTitle": title_info["alternateTitle"],
        "titleReview": title_info["review"],
        "titleNotes": title_info["notes"],
        "description": description,
        "keywords": keywords,
        "creator": creator,
        "sourceCreated": _usable_date(core.get("created", "")),
        "sourceModified": _usable_date(core.get("modified", "")),
        "revisionProperty": core.get("revision", "") if core.get("revision", "") not in {"", "1"} else "",
        "version": version,
        "plainText": plain,
        "textChars": len(re.sub(r"\s+", "", plain)),
        "tables": tables,
        "hyperlinks": hyperlinks,
        "footnotes": footnotes,
        "endnotes": endnotes,
        "footnoteNotes": footnote_notes,
        "drawings": drawings,
        "media": media,
        "styleCounts": style_counts,
        "opening": [item["text"][:180] for item in paragraphs[:4]],
    }


def _choose_title(path: Path, core: dict[str, str], paragraphs: list[dict[str, str]]) -> dict:
    notes: list[str] = []
    review = False
    body_title = next((item["text"] for item in paragraphs if item["style"].lower() == "title"), "")
    body_subtitle = next(
        (
            item["text"]
            for item in paragraphs
            if item["style"].lower() in {"subtitle", "studysubtitle"}
        ),
        "",
    )
    core_title = core.get("title", "").strip()
    cover = [item["text"] for item in paragraphs if item["style"].lower() not in {"heading1", "heading2", "heading3"}][:4]

    title = ""
    subtitle = body_subtitle
    alternate = ""

    core_left, core_right = _split_core_title(core_title) if core_title else ("", "")
    comparable = body_title or (cover[0] if cover else "")

    def _filename_hits(value: str) -> int:
        tokens = [token for token in re.split(r"[^a-z0-9]+", path.stem.casefold()) if len(token) > 2]
        words = set(re.split(r"[^a-z0-9]+", value.casefold()))
        return sum(1 for token in tokens if token in words)

    if (
        core_title
        and comparable
        and _letters(comparable) != _letters(core_title)
        and _letters(comparable) != _letters(core_left)
        and _filename_hits(core_title) > _filename_hits(comparable)
    ):
        title = _soften_shouting(core_title)
        alternate = comparable
        notes.append("The opening title is a series banner. The catalog uses the Word title property because it matches the filename.")
        if body_subtitle and _letters(body_subtitle) not in _letters(title):
            subtitle = body_subtitle
        else:
            subtitle = ""
    elif core_title and comparable and _letters(comparable) == _letters(core_title):
        title = _soften_shouting(core_title)
        if body_title and _letters(body_title) != _letters(title):
            alternate = body_title
    elif core_title and comparable and _letters(comparable) == _letters(core_left):
        title = _soften_shouting(core_left)
        if not subtitle and core_right and _letters(core_right) != _letters(title):
            subtitle = core_right
        if body_title and _letters(body_title) != _letters(title):
            alternate = body_title
    elif body_title:
        title = _soften_shouting(body_title)
        if core_title and _letters(core_title) != _letters(title):
            alternate = core_title
            review = True
            notes.append("The Word title property differs from the title printed in the document.")
    elif core_title and comparable and _letters(comparable) not in _letters(core_title):
        title = _soften_shouting(comparable)
        alternate = core_title
        review = True
        notes.append("The opening line and the Word title property name different titles. The opening line is shown.")
        if len(cover) > 1 and not subtitle and len(cover[1]) <= 160:
            subtitle = cover[1]
    elif core_title:
        title = _soften_shouting(core_left or core_title)
        if not subtitle:
            subtitle = core_right
    elif cover:
        title = _soften_shouting(cover[0])
        review = True
        notes.append("No Title style or Word title property. The catalog title is the opening line.")
        if len(cover) > 1 and len(cover[1]) <= 160 and not cover[1].endswith("."):
            subtitle = cover[1]
    else:
        title = path.stem.replace("_", " ")
        review = True
        notes.append("No title text could be read. The filename is used.")

    # A three-line cover such as "JESUS SAID / STUDY 26 / DOES JESUS KNOW ME?"
    if cover and re.fullmatch(r"study\s+\d+", cover[1] if len(cover) > 1 else "", re.IGNORECASE):
        if len(cover) > 2:
            title = _soften_shouting(cover[2])
            subtitle = cover[3] if len(cover) > 3 and len(cover[3]) <= 180 else subtitle
            alternate = " — ".join(cover[:3])
            if not (core_title and _letters(core_title) == _letters(title)):
                review = True
                notes.append("The cover is a series label, a study number, and a title. The study line is the catalog title.")

    if not subtitle and cover and _letters(title) == _letters(cover[0]) and len(cover) > 1:
        candidate = cover[1].strip()
        if (
            candidate
            and len(candidate) <= 180
            and not candidate.endswith(".")
            and _letters(candidate) != _letters(title)
        ):
            subtitle = candidate
    if subtitle and _letters(subtitle) == _letters(title):
        subtitle = ""
    return {
        "title": title.strip(),
        "subtitle": subtitle.strip(),
        "alternateTitle": alternate.strip(),
        "review": review,
        "notes": notes,
    }


def count_heading_styles(style_counts: dict[str, int]) -> int:
    total = 0
    for name, count in style_counts.items():
        lowered = name.lower()
        if lowered.startswith("heading") or lowered in {"title", "guidepart", "guidesubhead"}:
            total += count
    return total
