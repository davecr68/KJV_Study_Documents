# Phase 1 discovery

Recorded before the files were reorganized, on 5 December 2026. The inspection used a fresh clone of `git@github.com:davecr68/KJV_Study_Documents.git`.

## Repository

- Remote: `git@github.com:davecr68/KJV_Study_Documents.git`
- Default branch: `main` at `76a07a47e5b71ee263c4403f06c1448b9f505c1d` (`Ezekiel Study Docs`, 5 December 2026)
- Visibility: public
- History at discovery: five commits, beginning 16 November 2026
- GitHub Pages: not enabled (`has_pages` is false, and the Pages API returns 404)
- Homepage URL: none
- Description: “This repository contains the Word documents used to generate the KJV Bible Study Guides in my Personal Playlist”

Access used the deploy key at `C:\Users\David\.ssh\kjv_study_ed25519`. The public key is `kjv_study_ed25519.pub`.

## What was in the tree

The repository was flat. It contained `README.md` and 25 Word documents. There were no PDF, Markdown, HTML, or image files, no `.github` workflows, and no existing website.

`README.md` is a substantive introduction. It said both “24 research studies” and “42 studies.” The clone contained 25 `.docx` files. Those sentences were left intact until the generated catalog replaced the contradictory counts with a pointer to the catalog. The research approach, method, and disclaimer were kept.

No license file was present. None was added.

Pandoc and LibreOffice were not installed on this machine at discovery. They were installed afterward so the conversion pipeline could run. Python 3.12 was already available. The GitHub CLI was not installed. Pages status was read from the public GitHub API.

## Documents

Every file below was at the repository root. SHA-256 values differ for every file, so none is a byte-for-byte duplicate. No embedded images, footnotes, or endnotes were found. Tables and custom paragraph styles are common. Hyperlinks are concentrated in the Rapture paper and the stillness paper.

| File | Bytes | Notable structure |
| --- | ---: | --- |
| Breadcrumbs_to_Salvation.docx | 85269 | 4 tables. Opening title “BREADCRUMBS TO SALVATION.” Word title property is a different title, “The One: An Investigation into Jesus of Nazareth and the Direction of History.” |
| Breadcrumbs_to_Salvation_Phone_v3-1.docx | 82722 | Phone edition. No tables. Word modified timestamp is the python-docx default and is not used as a date. |
| Desire_and_Lust_The_Battle_for_the_Heart_Final_Study.docx | 77862 | ScriptureQuote styles. |
| Discernment_Complete_Study.docx | 55112 | Title style “Discernment.” |
| ENOCH_Master_Study_Guide_Parts_1-14.docx | 89191 | 40 tables. The file says 1 Enoch is an ancient witness and Scripture governs. |
| Eyes_Opened_Eyes_Closed_Complete_Bible_Study.docx | 58862 | 17 tables. Contains the KJV line “Open thou mine eyes…” |
| Ezekiel_101_Complete_Research_Paper.docx | 192331 | 139 tables, 410 heading paragraphs. Largest paper. |
| From_Kings_to_Nations_Complete_Study.docx | 91560 | 38 tables. Many MatrixText paragraphs. |
| Hearing_the_Father_Full_Bible_Study_Guide.docx | 71811 | 37 tables. No Word title property. Opening line “HEARING THE FATHER.” |
| In_the_World_But_Not_of_the_World_Complete_Study.docx | 57728 | Title style. Subtitle “The Christian’s Responsibility in a Secular Age.” |
| Jesus_Said_Study_26_Does_Jesus_Know_Me.docx | 49505 | 17 tables. Cover is three lines: “JESUS SAID,” “STUDY 26,” “DOES JESUS KNOW ME?” No Word title property. |
| KJ_Bible_Research_Stillness_Complete_Parts_I-VIII copy.docx | 135208 | 25 tables, 159 hyperlinks. Filename contains “copy.” No pair without that word is in the repository. Filename kept. |
| Look_and_Live_The_Thief_and_the_Cross.docx | 47249 | Title style. |
| Prayers_of_Scripture_Part_1_Torah.docx | 50166 | 7 tables. |
| Prayers_of_Scripture_Part_2_Israels_History.docx | 53734 | 11 tables. |
| Psalms_Book_1_Study_Guide.docx | 44512 | Book I, Psalms 1–41. One table. |
| Psalms_Book_2_Study_Guide.docx | 43215 | Book II. |
| Psalms_Book_3_Study_Guide.docx | 42553 | Book III. |
| Psalms_Book_4_Study_Guide.docx | 42680 | Book IV. |
| Psalms_Book_5_Study_Guide.docx | 45346 | Book V. |
| Rapture_Research_Complete.docx | 184044 | 471 hyperlinks. Title and subtitle styles, including a Date paragraph “November 9, 2026.” |
| The_153_Fish_Completed_Study_Guide.docx | 65017 | 35 tables. Subject names Ezekiel 34–47 and John 21. |
| The_222_Thread_Biblical_Study.docx | 60832 | 21 tables. Subject names Strong’s 222. |
| The_King_and_the_Heart_Solomon_Study.docx | 45510 | Title style “Solomon.” |
| Words_That_Changed_Complete_Guide.docx | 106348 | Guide Part, Guide Subhead, and Guide Entry styles rather than a full heading outline. No tables. |

## Decisions recorded at discovery

- Preserve Git history by renaming with `git mv` onto `feature/research-library`. Do not commit to `main` and do not enable Pages from this work.
- Keep originals in one folder, `research/sources`, instead of guessing a single category folder for papers that carry more than one label.
- Keep every filename, including the stillness file that contains “copy.”
- Treat Word core dates of `2013-12-23T23:15:00Z` as the python-docx default, not as a publication date.
- Do not invent audiocast URLs. None were stored in the documents.
