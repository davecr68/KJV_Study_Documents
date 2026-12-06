# Contributing research

The Word document is the research. Add it, commit it with the updated catalog, and let the build publish the derived copies.

## Add a paper

1. Run `python scripts/dedupe_docx.py FOLDER` before adding files from a backup folder. The check compares the study text. A copy with a different filename, Word title property, or title line is the same paper and stays out. Files that are not biblical studies stay out, including notes and exports such as Zapier files.
2. Put the `.docx` file in `research/sources/`. Keep the filename stable. The document id follows the paper already in the library when the file hash matches. A second file of the same study is rejected by the build.
3. If the category is not obvious from the title, add an entry in `metadata/overrides.json` with `categories`, `categoryReview`, and a short `categoryBasis` taken from the document. Leave the category blank rather than guessing.
4. Audiocast fields are optional. Set `youtubeURL` or `playlistURL` only when the recording exists. Do not invent a URL.
5. Run `python scripts/build_library.py`.
6. Commit the Word file and the updated files in `metadata/` and `README.md`.

The build assigns the next `kjv-research-NNN` id, keeps that id in `metadata/library.json`, and reuses it when the file hash matches. Generated PDF, Markdown, and HTML are not committed. GitHub Actions builds them and deploys the site.

## Requirements

- Python 3.12 or newer. The scripts use the standard library.
- [Pandoc](https://pandoc.org/) for Markdown and HTML.
- [LibreOffice](https://www.libreoffice.org/) (`soffice`) for PDF.

`PANDOC` and `SOFFICE` may point at the executables if they are not on `PATH`.

## Do not

- Edit a generated PDF, Markdown file, or reader page in place. Change the Word document and rebuild.
- Delete a paper from the catalog by removing its registry entry while the file still exists.
- Remove a paper from `research/sources` without a decision. The next build keeps the old id and fails validation until the id is listed in `metadata/removals.json` under `archivedIds`. That file is the deliberate archive step. The build never deletes an original.

## Corrections

Category and title questions are listed in `reports/inventory.md` after a build. Correct a category in `metadata/overrides.json`. To dismiss a shared-Scripture suggestion, add the two ids to `rejectedPairs` in `metadata/relationships.json`. To record an editor-approved link, add it to `approved` as `{"source": "id", "target": "id", "note": "why"}`.

## Research approach

The section **Our Research Approach** in `README.md` is the library's statement of method. The About page repeats it. If that statement changes, change both places together. Do not replace it with a summary.

## License

The research is licensed under Creative Commons Attribution 4.0 International. See `LICENSE`. Anyone may download and use it, including commercially, and may adapt it. Credit David Cross, link to the license, and note changes when you share or adapt a paper.

This license covers the author's research and the library's explanatory text. It does not add a copyright claim to the King James Version text quoted in the papers.
