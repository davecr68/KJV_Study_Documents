"""Title-only copies of a study are the same paper."""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kjvlib.dedupe import compare_bodies
from kjvlib.docx_meta import read_body

DOCUMENT = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p><w:r><w:t>{title}</w:t></w:r></w:p>
    <w:p><w:r><w:t>In the beginning God created the heaven and the earth.</w:t></w:r></w:p>
    <w:p><w:r><w:t>Genesis 1:1 is the opening of the study and it stays in both copies of this paper.</w:t></w:r></w:p>
    <w:p><w:r><w:t>The study then follows the same evidence through the prophets and the gospels.</w:t></w:r></w:p>
    <w:p><w:r><w:t>John 1:1 remains in the body of both copies.</w:t></w:r></w:p>
    <w:p><w:r><w:t>The conclusion does not change when the cover title changes.</w:t></w:r></w:p>
    <w:p><w:r><w:t>A second section keeps the same scripture and the same argument.</w:t></w:r></w:p>
    <w:p><w:r><w:t>A third section keeps the same scripture and the same argument.</w:t></w:r></w:p>
    <w:p><w:r><w:t>A fourth section keeps the same scripture and the same argument.</w:t></w:r></w:p>
    <w:p><w:r><w:t>A fifth section keeps the same scripture and the same argument.</w:t></w:r></w:p>
  </w:body>
</w:document>
"""

CORE = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">
  <dc:title>{title}</dc:title>
</cp:coreProperties>
"""


def _docx(path: Path, title: str, core_title: str) -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", DOCUMENT.format(title=title))
        archive.writestr("docProps/core.xml", CORE.format(title=core_title))
    path.write_bytes(buffer.getvalue())


class DedupeTests(unittest.TestCase):
    def test_title_property_does_not_create_a_second_paper(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            left = root / "study.docx"
            right = root / "study-retitled.docx"
            _docx(left, "Daniel", "Daniel")
            _docx(right, "Daniel", "Daniel — Faithful in Babylon")
            self.assertEqual(compare_bodies(read_body(left), read_body(right)), "same-body")

    def test_changed_title_line_is_the_same_study(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            left = root / "one.docx"
            right = root / "two.docx"
            _docx(left, "The One", "The One")
            _docx(right, "Breadcrumbs to Salvation", "Breadcrumbs to Salvation")
            self.assertEqual(compare_bodies(read_body(left), read_body(right)), "title-only")


if __name__ == "__main__":
    unittest.main()
