"""King James Version book names, abbreviations, and chapter counts.

Aliases normalize citations. They do not add or alter Scripture text.
"""

from __future__ import annotations

# canonical name, aliases, chapter count. Order is the KJV order.
_BOOK_SPECS: list[tuple[str, list[str], int]] = [
    ("Genesis", ["Genesis", "Gen", "Ge"], 50),
    ("Exodus", ["Exodus", "Exod", "Exo", "Ex"], 40),
    ("Leviticus", ["Leviticus", "Lev", "Le"], 27),
    ("Numbers", ["Numbers", "Num", "Nu"], 36),
    ("Deuteronomy", ["Deuteronomy", "Deut", "Dt"], 34),
    ("Joshua", ["Joshua", "Josh"], 24),
    ("Judges", ["Judges", "Judg", "Jdg"], 21),
    ("Ruth", ["Ruth"], 4),
    ("1 Samuel", ["1 Samuel", "1 Sam", "I Samuel", "I Sam", "1st Samuel", "First Samuel"], 31),
    ("2 Samuel", ["2 Samuel", "2 Sam", "II Samuel", "II Sam", "2nd Samuel", "Second Samuel"], 24),
    ("1 Kings", ["1 Kings", "1 Kgs", "I Kings", "I Kgs", "1st Kings", "First Kings"], 22),
    ("2 Kings", ["2 Kings", "2 Kgs", "II Kings", "II Kgs", "2nd Kings", "Second Kings"], 25),
    ("1 Chronicles", ["1 Chronicles", "1 Chron", "1 Chr", "I Chronicles", "First Chronicles"], 29),
    ("2 Chronicles", ["2 Chronicles", "2 Chron", "2 Chr", "II Chronicles", "Second Chronicles"], 36),
    ("Ezra", ["Ezra"], 10),
    ("Nehemiah", ["Nehemiah", "Neh"], 13),
    ("Esther", ["Esther", "Esth", "Est"], 10),
    ("Job", ["Job"], 42),
    ("Psalms", ["Psalms", "Psalm", "Psa", "Ps"], 150),
    ("Proverbs", ["Proverbs", "Prov", "Pr"], 31),
    ("Ecclesiastes", ["Ecclesiastes", "Eccles", "Eccl"], 12),
    ("Song of Solomon", ["Song of Solomon", "Song of Songs", "Canticles"], 8),
    ("Isaiah", ["Isaiah", "Isa"], 66),
    ("Jeremiah", ["Jeremiah", "Jer"], 52),
    ("Lamentations", ["Lamentations", "Lam"], 5),
    ("Ezekiel", ["Ezekiel", "Ezek", "Ezk"], 48),
    ("Daniel", ["Daniel", "Dan", "Dn"], 12),
    ("Hosea", ["Hosea", "Hos"], 14),
    ("Joel", ["Joel"], 3),
    ("Amos", ["Amos", "Am"], 9),
    ("Obadiah", ["Obadiah", "Obad"], 1),
    ("Jonah", ["Jonah", "Jnh"], 4),
    ("Micah", ["Micah", "Mic"], 7),
    ("Nahum", ["Nahum", "Nah"], 3),
    ("Habakkuk", ["Habakkuk", "Hab"], 3),
    ("Zephaniah", ["Zephaniah", "Zeph"], 3),
    ("Haggai", ["Haggai", "Hag"], 2),
    ("Zechariah", ["Zechariah", "Zech", "Zec"], 14),
    ("Malachi", ["Malachi", "Mal"], 4),
    ("Matthew", ["Matthew", "Matt", "Mt"], 28),
    ("Mark", ["Mark", "Mrk", "Mk"], 16),
    ("Luke", ["Luke", "Lk"], 24),
    ("John", ["John", "Jn"], 21),
    ("Acts", ["Acts"], 28),
    ("Romans", ["Romans", "Rom"], 16),
    ("1 Corinthians", ["1 Corinthians", "1 Cor", "I Corinthians", "I Cor", "1st Corinthians", "First Corinthians"], 16),
    ("2 Corinthians", ["2 Corinthians", "2 Cor", "II Corinthians", "II Cor", "2nd Corinthians", "Second Corinthians"], 13),
    ("Galatians", ["Galatians", "Gal"], 6),
    ("Ephesians", ["Ephesians", "Eph"], 6),
    ("Philippians", ["Philippians", "Phil"], 4),
    ("Colossians", ["Colossians", "Col"], 4),
    ("1 Thessalonians", ["1 Thessalonians", "1 Thess", "1 Thes", "I Thessalonians", "First Thessalonians"], 5),
    ("2 Thessalonians", ["2 Thessalonians", "2 Thess", "2 Thes", "II Thessalonians", "Second Thessalonians"], 3),
    ("1 Timothy", ["1 Timothy", "1 Tim", "I Timothy", "I Tim", "First Timothy"], 6),
    ("2 Timothy", ["2 Timothy", "2 Tim", "II Timothy", "II Tim", "Second Timothy"], 4),
    ("Titus", ["Titus", "Tit"], 3),
    ("Philemon", ["Philemon", "Philem", "Phm"], 1),
    ("Hebrews", ["Hebrews", "Heb"], 13),
    ("James", ["James", "Jas"], 5),
    ("1 Peter", ["1 Peter", "1 Pet", "I Peter", "I Pet", "First Peter"], 5),
    ("2 Peter", ["2 Peter", "2 Pet", "II Peter", "II Pet", "Second Peter"], 3),
    ("1 John", ["1 John", "1 Jn", "I John", "I Jn", "First John"], 5),
    ("2 John", ["2 John", "2 Jn", "II John", "II Jn", "Second John"], 1),
    ("3 John", ["3 John", "3 Jn", "III John", "III Jn", "Third John"], 1),
    ("Jude", ["Jude"], 1),
    ("Revelation", ["Revelation", "Rev", "Rv"], 22),
]

BOOKS: list[dict] = []
CHAPTERS: dict[str, int] = {}
ORDER: dict[str, int] = {}
# casefolded alias -> (canonical, chapters, short_abbreviation)
ALIASES: dict[str, tuple[str, int, bool]] = {}


def _alpha_len(alias: str) -> int:
    return sum(1 for ch in alias if ch.isalpha())


for _index, (_name, _aliases, _chapters) in enumerate(_BOOK_SPECS, start=1):
    BOOKS.append({"name": _name, "chapters": _chapters, "order": _index})
    CHAPTERS[_name] = _chapters
    ORDER[_name] = _index
    for _alias in _aliases:
        ALIASES[_alias.casefold()] = (_name, _chapters, _alpha_len(_alias) <= 2)


def alias_forms() -> list[str]:
    """Alias spellings, longest first, in the capitalization used for matching."""
    forms: list[str] = []
    seen: set[str] = set()
    for _name, aliases, _chapters in _BOOK_SPECS:
        for alias in aliases:
            key = alias.casefold()
            if key in seen:
                continue
            seen.add(key)
            forms.append(alias)
    forms.sort(key=len, reverse=True)
    return forms
