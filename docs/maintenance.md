# Installation and maintenance

## Local build

Install Python 3.12, Pandoc, and LibreOffice. From the repository root:

```text
python scripts/build_library.py
```

The same command is what `scripts/inventory.py` does not do by itself: inventory only prints titles. Conversion, catalog generation, the Scripture index, the site, and validation are all performed by `scripts/build_library.py`. The other scripts in `scripts/` call that build so one command stays the publishing path.

Outputs:

- `publications/` — PDF, Markdown, and HTML fragments
- `site/` — the static portal, including downloads and the search index
- `metadata/library.json` — stable ids and catalog fields
- `metadata/scripture-index.json` — parsed references
- `reports/inventory.md`, `reports/conversion-report.json`, and `reports/validation-summary.md`

Open the portal locally:

```text
python -m http.server 8765 --directory site
```

Then visit `http://127.0.0.1:8765/`.

A document is converted again only when its SHA-256 or the converter version changes. The state file is `.cache/conversion-state.json`.

## Add a paper

Copy the Word file into `research/sources/`, set any known category or audiocast URL in `metadata/overrides.json`, run the build, and commit the Word file plus `metadata/library.json`, `metadata/scripture-index.json`, and `README.md`.

Publishing after that is: **commit to `main` → GitHub Actions converts, indexes, and deploys**.

## GitHub Pages

The site is not published until an administrator turns Pages on. Nothing in this branch enables it.

1. Merge the library branch into `main` only when you want the workflow to run.
2. In the repository settings, open **Pages**.
3. Set **Build and deployment** source to **GitHub Actions**.
4. The workflow `.github/workflows/publish-library.yml` builds on `ubuntu-latest`, installs Pandoc and LibreOffice Writer, runs `python scripts/build_library.py`, and deploys the `site` folder with `actions/upload-pages-artifact` and `actions/deploy-pages`.
5. The first run may ask you to approve the `github-pages` environment.
6. The project URL is `https://davecr68.github.io/KJV_Study_Documents/`.

Links in the site are relative to each page, so the same files work at that project path, at a custom domain, or on a local server. For a custom domain, add the domain in the Pages settings. No paid host is required.

The workflow checks out full history so repository dates can be read from Git. It does not commit back to the repository. Commit `metadata/library.json` with each new paper so ids stay in Git as well as in the build.

## Removal

Do not delete a Word file as a casual cleanup. If a paper must leave the public library:

1. Confirm the decision.
2. Add its `kjv-research-NNN` id to `archivedIds` in `metadata/removals.json`.
3. Remove or keep the Word file according to that decision. If the file is gone and the id is not archived, validation fails and the site is not deployed.
4. The id is not reused.

## What the build will not do

- It will not rewrite Scripture or research conclusions.
- It will not invent authors, audiocast URLs, or dates. Repository dates come from Git. The python-docx default timestamp `2013-12-23T23:15:00Z` is ignored.
- It will not publish an HTML reader when the converted text is under 80% of the source text or when tables disappear.
- It will not file a new paper into a category unless `metadata/overrides.json` says so.
