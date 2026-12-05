"""Reference parser checks. Run: python scripts/tests/test_scripture.py"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kjvlib.scripture import covers, parse_references


def first(text: str) -> dict:
    found = parse_references(text)
    if not found:
        raise AssertionError(f"no reference in {text!r}")
    return found[0]


class ScriptureParserTests(unittest.TestCase):
    def test_examples_from_the_project_brief(self):
        gen = first("In the beginning, Genesis 1:1.")
        self.assertEqual(gen["book"], "Genesis")
        self.assertEqual(gen["confidence"], "high")
        self.assertEqual(gen["parts"][0]["chapter"], 1)
        self.assertEqual(gen["parts"][0]["verseStart"], 1)

        dan = first("See Daniel 9:24–27 for the span.")
        self.assertEqual(dan["display"], "Daniel 9:24–27")
        self.assertEqual(dan["parts"][0]["verseStart"], 24)
        self.assertEqual(dan["parts"][0]["verseEnd"], 27)

        matt = first("Matthew 24")
        self.assertIsNone(matt["parts"][0]["verseStart"])
        self.assertTrue(covers(matt["parts"][0], 24, 1))
        self.assertFalse(covers(matt["parts"][0], 25, 1))

        thess = first("1 Thessalonians 4:16–17")
        self.assertEqual(thess["book"], "1 Thessalonians")
        self.assertEqual(thess["parts"][0]["verseStart"], 16)
        self.assertEqual(thess["parts"][0]["verseEnd"], 17)

        rev = first("Revelation 20:1–6")
        self.assertEqual(rev["book"], "Revelation")
        self.assertEqual(rev["parts"][0]["verseEnd"], 6)

    def test_numbered_books_do_not_collapse_into_john(self):
        self.assertEqual(first("1 John 1:1")["book"], "1 John")
        self.assertEqual(first("John 1:1")["book"], "John")
        self.assertEqual(first("3 John 4")["book"], "3 John")
        self.assertEqual(first("3 John 4")["parts"][0]["verseStart"], 4)

    def test_abbreviations_and_non_references(self):
        short = first("Jn 3:16")
        self.assertEqual(short["book"], "John")
        self.assertEqual(short["confidence"], "medium")
        self.assertEqual(parse_references("Study 26 is a lesson number."), [])
        self.assertEqual(parse_references("the mark of the beast"), [])
        self.assertEqual(parse_references("in the world but not of it"), [])

    def test_out_of_range_is_low_confidence(self):
        bad = first("John 99:1")
        self.assertEqual(bad["confidence"], "low")
        self.assertIn("outside", bad["reason"])

    def test_cross_chapter_and_psalm_alias(self):
        span = first("Matthew 24:29-25:46")
        self.assertEqual(span["parts"][0]["chapter"], 24)
        self.assertEqual(span["parts"][0]["chapterEnd"], 25)
        self.assertTrue(covers(span["parts"][0], 25, 1))
        self.assertFalse(covers(span["parts"][0], 24, 1))
        psalm = first("Psalm 119:18")
        self.assertEqual(psalm["book"], "Psalms")
        self.assertEqual(psalm["confidence"], "high")

    def test_chapter_range(self):
        books = first("BOOK I — PSALMS 1–41")
        self.assertEqual(books["book"], "Psalms")
        self.assertEqual(books["parts"][0]["chapter"], 1)
        self.assertEqual(books["parts"][0]["chapterEnd"], 41)
        self.assertTrue(covers(books["parts"][0], 23, 1))


if __name__ == "__main__":
    unittest.main()
