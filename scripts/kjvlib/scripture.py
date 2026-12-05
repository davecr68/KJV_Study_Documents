"""Parse biblical references from research text.

Confident parses and out-of-range parses stay distinct. The parser does not
infer theological relationships.
"""

from __future__ import annotations

import re

from kjvlib.books import ALIASES, ORDER, alias_forms

_DASH = r"[\-\u2013\u2014]"
_BOOKS = "|".join(re.escape(form) for form in alias_forms())
_REF = re.compile(
    rf"(?<![A-Za-z])(?P<book>{_BOOKS})\.?\s+"
    rf"(?P<a>\d{{1,3}})"
    rf"(?:\s*:\s*(?P<b>\d{{1,3}}))?"
    rf"(?:\s*{_DASH}\s*(?P<c>\d{{1,3}})(?:\s*:\s*(?P<d>\d{{1,3}}))?)?",
    re.IGNORECASE,
)
_EXTRA = re.compile(rf"\s*,\s*(?P<n>\d{{1,3}})(?:\s*{_DASH}\s*(?P<m>\d{{1,3}}))?")
_MAX_VERSE = 176


def _first_letter(book: str) -> str:
    for ch in book:
        if ch.isalpha():
            return ch
    return ""


def _part(chapter: int, verse_start: int | None, chapter_end: int, verse_end: int | None) -> dict:
    return {
        "chapter": chapter,
        "verseStart": verse_start,
        "chapterEnd": chapter_end,
        "verseEnd": verse_end,
    }


def _valid_part(part: dict, chapters: int) -> bool:
    start_c = part["chapter"]
    end_c = part["chapterEnd"]
    if not (1 <= start_c <= chapters and 1 <= end_c <= chapters):
        return False
    if end_c < start_c:
        return False
    for verse in (part["verseStart"], part["verseEnd"]):
        if verse is not None and not (1 <= verse <= _MAX_VERSE):
            return False
    if (
        part["verseStart"] is not None
        and part["verseEnd"] is not None
        and start_c == end_c
        and part["verseEnd"] < part["verseStart"]
    ):
        return False
    return True


def _confidence(alias: str, valid: bool) -> str:
    _canonical, _chapters, short = ALIASES[alias.casefold()]
    if not valid:
        return "low"
    if short:
        return "medium"
    return "high"


def parse_references(text: str) -> list[dict]:
    """Return parsed references in document order.

    Each item keeps the original wording in ``display`` and one or more
    normalized ``parts``. ``confidence`` is ``high``, ``medium``, or ``low``.
    """
    found: list[dict] = []
    pos = 0
    length = len(text)
    while pos < length:
        match = _REF.search(text, pos)
        if not match:
            break
        letter = _first_letter(match.group("book"))
        if not letter or not letter.isupper():
            pos = match.start() + 1
            continue
        canonical, chapters, _short = ALIASES[match.group("book").casefold()]
        a = int(match.group("a"))
        b = int(match.group("b")) if match.group("b") else None
        c = int(match.group("c")) if match.group("c") else None
        d = int(match.group("d")) if match.group("d") else None
        parts: list[dict] = []
        verse_mode = b is not None and d is None
        chapter_mode = b is None and d is None
        if b is None and c is None:
            parts.append(_part(a, None, a, None))
        elif b is None and c is not None and d is None:
            parts.append(_part(a, None, c, None))
        elif b is not None and c is None:
            parts.append(_part(a, b, a, b))
        elif b is not None and c is not None and d is None:
            parts.append(_part(a, b, a, c))
        elif b is not None and c is not None and d is not None:
            parts.append(_part(a, b, c, d))
            verse_mode = False
            chapter_mode = False
        else:
            pos = match.end()
            continue

        end = match.end()
        if verse_mode or chapter_mode:
            while True:
                extra = _EXTRA.match(text, end)
                if not extra:
                    break
                n = int(extra.group("n"))
                m = int(extra.group("m")) if extra.group("m") else None
                if chapter_mode and b is None and c is None:
                    # "Matthew 24, 25" — additional chapters, not verses.
                    parts.append(_part(n, None, m if m is not None else n, None))
                elif verse_mode:
                    parts.append(_part(a, n, a, m if m is not None else n))
                else:
                    break
                end = extra.end()

        if chapters == 1 and not all(_valid_part(part, chapters) for part in parts):
            converted = _single_chapter_verses(parts)
            if converted is not None:
                parts = converted

        valid = all(_valid_part(part, chapters) for part in parts)
        display = text[match.start() : end].strip()
        found.append(
            {
                "display": display,
                "book": canonical,
                "bookOrder": ORDER[canonical],
                "parts": parts,
                "confidence": _confidence(match.group("book"), valid),
                "reason": "" if valid else "Chapter or verse is outside the KJV book range.",
            }
        )
        pos = end
    return found


def _single_chapter_verses(parts: list[dict]) -> list[dict] | None:
    """Read 'Jude 5' as Jude 1:5. Single-chapter books are often cited that way."""
    converted: list[dict] = []
    for part in parts:
        if part["verseStart"] is not None:
            return None
        start_v = part["chapter"]
        end_v = part["chapterEnd"]
        converted.append(_part(1, start_v, 1, end_v))
    if all(_valid_part(part, 1) for part in converted):
        return converted
    return None


def covers(part: dict, chapter: int, verse: int | None = None) -> bool:
    """Whether a normalized part discusses the requested passage."""
    if chapter < part["chapter"] or chapter > part["chapterEnd"]:
        return False
    if verse is None:
        return True
    if part["verseStart"] is None or part["verseEnd"] is None:
        return True
    if part["chapter"] == part["chapterEnd"]:
        return part["verseStart"] <= verse <= part["verseEnd"]
    if chapter == part["chapter"]:
        return verse >= part["verseStart"]
    if chapter == part["chapterEnd"]:
        return verse <= part["verseEnd"]
    return True


def pack_part(book: str, part: dict) -> str:
    verse_start = "" if part["verseStart"] is None else str(part["verseStart"])
    verse_end = "" if part["verseEnd"] is None else str(part["verseEnd"])
    return f"{book}|{part['chapter']}|{verse_start}|{part['chapterEnd']}|{verse_end}"
