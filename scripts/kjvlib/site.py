"""Build the static research portal."""

from __future__ import annotations

import html
import json
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

from kjvlib.books import BOOKS
from kjvlib.paths import (
    AUDIOCASTS_JSON,
    CATEGORIES_JSON,
    PUBLICATIONS,
    REPORTS,
    ROOT,
    SCRIPTURE_JSON,
    SITE,
    WEBSITE,
)
from kjvlib.scripture import pack_part

KIND_LABEL = {
    "series": "Same series",
    "edition": "Other edition",
    "approved": "Editor link",
    "suggested": "Shared Scripture references",
}


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def prefix(depth: int) -> str:
    return "" if depth == 0 else "../" * depth


def href(depth: int, path: str) -> str:
    return prefix(depth) + path.lstrip("/")


class _TableWrapper(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.parts: list[str] = []
        self.depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "table" and self.depth == 0:
            self.parts.append('<div class="table-scroll">')
        if tag == "table":
            self.depth += 1
        self.parts.append(self.get_starttag_text())

    def handle_endtag(self, tag: str) -> None:
        self.parts.append(f"</{tag}>")
        if tag == "table":
            self.depth = max(0, self.depth - 1)
            if self.depth == 0:
                self.parts.append("</div>")

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.parts.append(self.get_starttag_text())

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_entityref(self, name: str) -> None:
        self.parts.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.parts.append(f"&#{name};")

    def handle_comment(self, data: str) -> None:
        self.parts.append(f"<!--{data}-->")


def _letters(value: str) -> int:
    return len(re.sub(r"\s+", "", value))


def decorate_html(fragment: str) -> str:
    def quote_class(match: re.Match[str]) -> str:
        attrs = match.group(1)
        if re.search(r'data-custom-style="[^"]*(quote|scripture|prayer)[^"]*"', attrs, re.I):
            if "class=" in attrs:
                attrs = attrs.replace('class="', 'class="doc-quote ', 1)
            else:
                attrs += ' class="doc-quote"'
        return "<div" + attrs + ">"

    marked = re.sub(r"<div\b([^>]*)>", quote_class, fragment)
    parser = _TableWrapper()
    parser.feed(marked)
    wrapped = "".join(parser.parts)
    if _letters(wrapped) < _letters(marked) * 0.99:
        return marked
    return wrapped


def heading_items(fragment: str) -> list[dict]:
    items: list[dict] = []
    for match in re.finditer(r"<h([1-4])\b([^>]*)>(.*?)</h\1>", fragment, flags=re.I | re.S):
        attrs = match.group(2)
        if re.search(r"\bentry\b", attrs, re.I):
            continue
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", match.group(3))).strip()
        text = html.unescape(text)
        if not text:
            continue
        found = re.search(r'id="([^"]+)"', attrs)
        if not found:
            continue
        items.append({"level": int(match.group(1)), "id": found.group(1), "text": text})
    return items


def _categories() -> list[dict]:
    data = json.loads(CATEGORIES_JSON.read_text(encoding="utf-8"))
    return data.get("categories", [])


NAV = [
    ("catalog/", "Library"),
    ("scripture/", "Scripture"),
    ("bible/", "Bible"),
    ("about/", "About"),
]


def _page(title: str, depth: int, body: str, active: str, scripts: list[str] | None = None) -> str:
    root = prefix(depth)
    nav = NAV
    links = []
    for path, label in nav:
        current = ' aria-current="page"' if active == path else ""
        links.append(f'<a href="{esc(href(depth, path))}"{current}>{label}</a>')
    script_tags = "\n".join(
        f'<script src="{esc(href(depth, "assets/js/" + name))}"></script>' for name in (scripts or [])
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<script>
try {{
  var theme = localStorage.getItem("kjv-theme");
  if (theme === "light" || theme === "dark") document.documentElement.setAttribute("data-theme", theme);
  var fontScale = localStorage.getItem("kjv-font");
  if (fontScale) document.documentElement.style.setProperty("--reader-scale", fontScale);
}} catch (error) {{}}
(function () {{
  var tocState = "open";
  var sideState = "open";
  try {{
    var wide = window.matchMedia("(min-width: 861px)").matches;
    var tocStored = localStorage.getItem("kjv-toc");
    var sideStored = localStorage.getItem("kjv-side");
    tocState = tocStored === "open" || tocStored === "closed" ? tocStored : (wide ? "open" : "closed");
    sideState = sideStored === "open" || sideStored === "closed" ? sideStored : (wide ? "open" : "closed");
  }} catch (error) {{}}
  document.documentElement.setAttribute("data-toc", tocState);
  document.documentElement.setAttribute("data-side", sideState);
}})();
</script>
<link rel="stylesheet" href="{esc(href(depth, "assets/css/site.css"))}">
</head>
<body data-root="{esc(root)}">
<a class="skip" href="#content">Skip to content</a>
<header class="site-header">
  <a class="brand" href="{esc(href(depth, ""))}">KJV Bible Research Library</a>
  <nav class="nav" aria-label="Primary">{''.join(links)}</nav>
  <button type="button" class="theme-toggle" id="theme-toggle">Dark theme</button>
</header>
<main id="content">{body}</main>
<footer class="site-footer"><div class="wrap"><span>Research documents are study resources. Scripture quotations remain the King James Version text of the source papers.</span><a href="{esc(href(depth, "about/"))}">Research approach and disclaimer</a></div></footer>
<script src="{esc(href(depth, "assets/js/theme.js"))}"></script>
<script src="{esc(href(depth, "assets/js/player.js"))}"></script>
{script_tags}
</body>
</html>
"""


def _audiocast_anchor(url: str, text: str, label: str, class_name: str = "") -> str:
    class_attr = f' class="{class_name}"' if class_name else ""
    return f'<a{class_attr} href="{esc(url)}" data-audiocast="{esc(label)}">{esc(text)}</a>'


def _format_links(record: dict, depth: int) -> str:
    links = [f'<a href="{esc(href(depth, "downloads/docx/" + record["slug"] + ".docx"))}">Word</a>']
    if record.get("formats", {}).get("pdf"):
        links.append(f'<a href="{esc(href(depth, "downloads/pdf/" + record["slug"] + ".pdf"))}">PDF</a>')
    if record.get("formats", {}).get("markdown"):
        links.append(f'<a href="{esc(href(depth, "downloads/markdown/" + record["slug"] + ".md"))}">Markdown</a>')
    if record.get("formats", {}).get("html"):
        links.append(f'<a href="{esc(href(depth, "documents/" + record["slug"] + "/"))}">Read</a>')
    if record.get("youtubeURL") or record.get("episodes"):
        url = record.get("youtubeURL") or record["episodes"][0]["youtubeURL"]
        label = record.get("audioTitle") or record.get("title") or "Research audiocast"
        links.append(_audiocast_anchor(url, "Audiocast", label))
    return "".join(links)


def _audio_block(record: dict) -> str:
    episodes = record.get("episodes") or []
    url = record.get("youtubeURL") or ""
    if not url and not episodes and not record.get("playlistURL"):
        return ""
    parts: list[str] = []
    if url:
        label = record.get("audioTitle") or record.get("title") or "Research audiocast"
        parts.append(
            f'<p>{_audiocast_anchor(url, "Listen to Research Audiocast", label, "button button-solid")}</p>'
        )
    if record.get("audioTitle") and len(episodes) < 2:
        parts.append(f'<p class="fine">{esc(record["audioTitle"])}</p>')
    if len(episodes) > 1:
        items = "".join(
            f'<li>{_audiocast_anchor(item["youtubeURL"], item["title"], item["title"])}</li>' for item in episodes
        )
        parts.append(f"<ol class=\"episode-list\">{items}</ol>")
    if record.get("playlistURL"):
        parts.append(
            f'<p>{_audiocast_anchor(record["playlistURL"], "Audiocast playlist", "Audiocast playlist")}</p>'
        )
    return "".join(parts)


def _blurb(record: dict) -> str:
    text = record.get("subtitle") or record.get("description") or ""
    return f"<p>{esc(text)}</p>" if text else ""


def _card(record: dict, depth: int) -> str:
    refs = record.get("scriptureReferences") or []
    shown = refs[:3]
    extra = f" +{len(refs) - 3}" if len(refs) > 3 else ""
    ref_line = ""
    if shown:
        ref_line = f'<p class="meta">{esc("; ".join(shown))}{esc(extra)}</p>'
    dates = []
    if record.get("dateUpdated"):
        dates.append("Updated in repository " + record["dateUpdated"])
    elif record.get("dateAdded"):
        dates.append("Added to repository " + record["dateAdded"])
    date_line = f'<p class="fine">{esc(" · ".join(dates))}</p>' if dates else ""
    cats = " ".join(record.get("categories") or [])
    keywords = ", ".join(record.get("keywords") or [])
    packs = []
    for ref in record.get("parsedReferences") or []:
        if ref.get("confidence") == "low":
            continue
        for part in ref.get("parts", []):
            packs.append(pack_part(ref["book"], part))
    search = " ".join(
        [
            record.get("title", ""),
            record.get("subtitle", ""),
            record.get("description", ""),
            record.get("alternateTitle", ""),
            " ".join(record.get("keywords") or []),
            " ".join(refs),
            " ".join(record.get("opening") or []),
        ]
    )
    audio = "yes" if record.get("youtubeURL") or record.get("playlistURL") or record.get("episodes") else "no"
    if record.get("formats", {}).get("html"):
        title_href = href(depth, "documents/" + record["slug"] + "/")
        unavailable = ""
    else:
        title_href = href(depth, "downloads/docx/" + record["slug"] + ".docx")
        unavailable = '<p class="fine">The online reader was withheld because conversion did not verify.</p>'
    return f"""<article class="card" data-doc="{esc(record["id"])}" data-title="{esc(record["title"])}" data-added="{esc(record.get("dateAdded", ""))}" data-updated="{esc(record.get("dateUpdated", ""))}" data-categories="{esc(cats)}" data-keywords="{esc(keywords)}" data-refs="{esc(";".join(packs))}" data-search="{esc(search)}" data-audio="{audio}">
  <p class="meta">{esc(record.get("category") or "Uncategorized")}</p>
  <h3><a href="{esc(title_href)}">{esc(record["title"])}</a></h3>
  {_blurb(record)}
  {ref_line}
  {date_line}
  {unavailable}
  <div class="card-actions">{_format_links(record, depth)}</div>
</article>"""


def _home(records: list[dict], categories: list[dict]) -> str:
    published = [record for record in records if record.get("status") == "Published"]
    count = len(published)
    chips = "".join(
        f'<a class="chip" href="{esc(href(0, "catalog/?category=" + item["id"]))}">{esc(item["title"])}</a>'
        for item in categories
    )
    def cards_for(items: list[dict]) -> str:
        return "".join(_card(item, 0) for item in items)

    recent_updated = sorted(published, key=lambda item: item.get("dateUpdated") or "", reverse=True)[:4]
    recent_added = sorted(published, key=lambda item: item.get("dateAdded") or "", reverse=True)[:4]
    featured = [item for item in published if item.get("featured")]
    featured_html = ""
    if featured:
        featured_html = f'<section><div class="section-head"><h2>Featured research</h2></div><div class="card-grid">{cards_for(featured)}</div></section>'
    body = f"""
<div class="wrap hero">
  <p class="kicker">Scripture · Context · Language · History</p>
  <h1>KJV Bible Research Library</h1>
  <p class="lede">This library contains Bible research studies based primarily on the King James Version. The papers examine Scripture, historical evidence, and interpretive perspectives. The original Word documents remain the authoritative text.</p>
  <form class="search" action="{esc(href(0, "catalog/"))}" method="get" role="search">
    <label class="skip" for="home-q">Search the library</label>
    <input id="home-q" name="q" type="search" placeholder="Search titles, Scripture, or keywords">
    <button class="primary" type="submit">Search</button>
  </form>
  <ul class="stats"><li>{count} published documents</li><li><a href="{esc(href(0, "catalog/"))}">Complete library</a></li></ul>
  <h2>Categories</h2>
  <div class="category-row">{chips}</div>
</div>
<div class="wrap">
  {featured_html}
  <section><div class="section-head"><h2>Recently updated</h2><a href="{esc(href(0, "catalog/?sort=updated"))}">View library</a></div><div class="card-grid">{cards_for(recent_updated)}</div></section>
  <section><div class="section-head"><h2>Recently added</h2><a href="{esc(href(0, "catalog/?sort=added"))}">View library</a></div><div class="card-grid">{cards_for(recent_added)}</div></section>
</div>"""
    return _page("KJV Bible Research Library", 0, body, "")


def _catalog(records: list[dict], categories: list[dict]) -> str:
    options = ['<option value="">All categories</option>']
    options.extend(f'<option value="{esc(item["id"])}">{esc(item["title"])}</option>' for item in categories)
    books = ['<option value="">Any book</option>']
    books.extend(f'<option value="{esc(book["name"])}">{esc(book["name"])}</option>' for book in BOOKS)
    keywords = sorted({keyword for record in records for keyword in record.get("keywords") or []}, key=str.casefold)
    keyword_options = ['<option value="">Any keyword</option>']
    keyword_options.extend(f'<option value="{esc(keyword)}">{esc(keyword)}</option>' for keyword in keywords)
    cards = "".join(_card(record, 1) for record in sorted(records, key=lambda item: item["title"].casefold()))
    body = f"""
<div class="wide" style="margin:1.5rem auto 3rem;">
  <h1>Research catalog</h1>
  <p class="lede">Search and filters run in the browser. Descriptions, when shown, are taken from the document’s own subtitle or subject, not from a generated summary.</p>
  <form id="filters" class="filters">
    <label class="span-2">Search<input name="q" type="search" placeholder="Title, Scripture, keyword, or phrase"></label>
    <label>Category<select name="category">{''.join(options)}</select></label>
    <label>Keyword<select name="keyword">{''.join(keyword_options)}</select></label>
    <label>Book<select name="book">{''.join(books)}</select></label>
    <label>Chapter<input name="chapter" inputmode="numeric" placeholder="24"></label>
    <label>Verse<input name="verse" inputmode="numeric" placeholder="1"></label>
    <label>Audio<select name="audio"><option value="">Any</option><option value="yes">Audiocast linked</option><option value="no">No audiocast</option></select></label>
    <label>Sort<select name="sort"><option value="alpha">Alphabetical</option><option value="updated">Recently updated</option><option value="added">Recently added</option></select></label>
    <button type="button" id="clear-filters">Clear filters</button>
  </form>
  <p id="result-count" class="result-line"></p>
  <p id="empty-state" class="empty" hidden>No studies match these filters.</p>
  <div class="catalog-grid">{cards}</div>
</div>"""
    return _page("Research catalog", 1, body, "catalog/", ["catalog.js"])


def _scripture(records: list[dict], ambiguous: list[dict]) -> str:
    grouped: dict[str, list[str]] = {}
    seen_refs: set[tuple[str, str]] = set()
    for record in records:
        if record.get("status") != "Published":
            continue
        for ref in record.get("parsedReferences") or []:
            if ref.get("confidence") == "low":
                continue
            key = (record["id"], ref["display"])
            if key in seen_refs:
                continue
            seen_refs.add(key)
            packs = [pack_part(ref["book"], part) for part in ref.get("parts", [])]
            confidence = "Abbreviation" if ref["confidence"] == "medium" else ""
            note = f' <span class="fine">{esc(confidence)}</span>' if confidence else ""
            item = (
                f'<li data-parts="{esc(";".join(packs))}"><a href="{esc(href(1, "documents/" + record["slug"] + "/"))}">'
                f'{esc(record["title"])}</a> — {esc(ref["display"])}{note}</li>'
            )
            grouped.setdefault(ref["book"], []).append(item)
    books = ['<option value="">Any book</option>']
    books.extend(f'<option value="{esc(book["name"])}">{esc(book["name"])}</option>' for book in BOOKS)
    sections = []
    for book in BOOKS:
        items = grouped.get(book["name"])
        if not items:
            continue
        sections.append(
            f'<section id="{esc(book["name"].casefold().replace(" ", "-"))}" data-book-section><h2>{esc(book["name"])}</h2><ul class="ref-list">{"".join(items)}</ul></section>'
        )
    ambiguous_html = ""
    if ambiguous:
        rows = "".join(
            f'<li>{esc(item["display"])} <span class="fine">{esc(item["reason"])}</span></li>' for item in ambiguous[:200]
        )
        ambiguous_html = f'<details><summary>References the parser did not accept ({len(ambiguous)})</summary><ul>{rows}</ul></details>'
    body = f"""
<div class="wrap" style="margin:1.5rem auto 3rem;">
  <h1>Scripture index</h1>
  <p>This index lists passages the builder could read as biblical references in the research papers. It does not rank interpretations or add cross-references from outside the documents. Chapter-only citations match a verse search in that chapter.</p>
  <form id="scripture-filters" class="filters">
    <label>Book<select name="book">{''.join(books)}</select></label>
    <label>Chapter<input name="chapter" inputmode="numeric"></label>
    <label>Verse<input name="verse" inputmode="numeric"></label>
    <label>Study or wording<input name="q" type="search"></label>
    <button type="button" id="clear-scripture">Clear filters</button>
  </form>
  {''.join(sections)}
  {ambiguous_html}
</div>"""
    return _page("Scripture index", 1, body, "scripture/", ["scripture.js"])


def _audiocast_notes() -> tuple[str, str]:
    data = json.loads(AUDIOCASTS_JSON.read_text(encoding="utf-8")) if AUDIOCASTS_JSON.exists() else {}
    playlist = (data.get("playlistURL") or "").strip()
    playlist_html = ""
    if playlist:
        title = data.get("playlistTitle") or "Research audiocast playlist"
        playlist_html = f'<p>{_audiocast_anchor(playlist, title, title)} on YouTube.</p>'
    items = []
    for item in data.get("unmatched") or []:
        url = (item.get("youtubeURL") or "").strip()
        title = (item.get("title") or "").strip()
        if url and title:
            items.append(f'<li>{_audiocast_anchor(url, title, title)}</li>')
    unmatched_html = ""
    if items:
        unmatched_html = (
            "<p>These playlist recordings do not have a paper with the same title in this repository:</p>"
            f"<ul>{''.join(items)}</ul>"
        )
    return playlist_html, unmatched_html


def _about() -> str:
    playlist_html, unmatched_html = _audiocast_notes()
    body = f"""
<div class="wrap" style="margin:1.5rem auto 3rem;max-width:74ch;">
  <h1>About this library</h1>
  <p>This repository contains a growing collection of Bible research studies based primarily on the King James Version (KJV) of the Holy Bible. The purpose of the library is to provide accessible research materials for individuals who wish to investigate biblical subjects, compare Scripture with Scripture, and develop a more complete understanding of God's Word.</p>
  <h2>About this research library</h2>
  <p>Each study investigates a particular biblical subject through careful examination of the available evidence.</p>
  <p>Depending on the subject, research may include:</p>
  <ul>
    <li><strong>King James Version (KJV):</strong> Examination of relevant biblical passages and their surrounding context.</li>
    <li><strong>Scripture cross-references:</strong> Comparisons of related passages throughout the Old and New Testaments.</li>
    <li><strong>Original languages:</strong> Hebrew, Aramaic, and Greek word definitions, usage, and linguistic comparisons.</li>
    <li><strong>Strong's Concordance:</strong> References to original-language terms and their appearances throughout Scripture.</li>
    <li><strong>Historical context:</strong> Cultural, geographical, and historical background relevant to the biblical text.</li>
    <li><strong>Ancient manuscripts:</strong> Examination of early textual witnesses when relevant.</li>
    <li><strong>Historical writings:</strong> References to ancient Jewish, Christian, and other historical literature when appropriate.</li>
    <li><strong>The words of Jesus:</strong> Special attention to the direct teachings and statements of Jesus Christ.</li>
    <li><strong>Theological interpretations:</strong> Examination of different perspectives while distinguishing interpretation from what Scripture explicitly states.</li>
  </ul>
  <h2>Our research approach</h2>
  <p>We strive to distinguish between:</p>
  <ol>
    <li>What Scripture explicitly states.</li>
    <li>What can reasonably be understood from its immediate and broader context.</li>
    <li>What historical and linguistic evidence contributes to our understanding.</li>
    <li>What represents theological interpretation, tradition, or speculation.</li>
  </ol>
  <p>The goal is not to impose a predetermined theological conclusion but to encourage careful study and thoughtful consideration of the biblical record.</p>
  <h2>How publication works</h2>
  <p>The Word document in <code>research/sources</code> is the authoritative copy. PDF, Markdown, and the online reader are generated from it. The builder does not rewrite quotations or research conclusions. A generated file that fails conversion checks is left unpublished.</p>
  <p>Catalog dates labeled as repository dates come from Git history. A date is left blank when the document does not contain a reliable one. The python-docx default timestamp of 2013-12-23 is ignored.</p>
  <h2>Scripture index</h2>
  <p>The index recognizes book names, common abbreviations, numbered books, chapters, and verse ranges. Wording in the paper is kept for display. References that fall outside a book's chapter or verse range are kept out of the public index and listed for review. Shared references can suggest another study to read. Those suggestions are not claims that the studies reach the same conclusion.</p>
  <h2>Audiocasts</h2>
  {playlist_html}
  <p>A listen button appears on a paper when a recording on that playlist matches the paper. Choosing a recording opens a small player on this page, so the study stays open. Papers without a matching recording stay in the library. The builder does not invent audio links.</p>
  {unmatched_html}
  <h2>License</h2>
  <p>The research may be downloaded and used freely under the Creative Commons Attribution 4.0 International License. Credit David Cross when you share or adapt it. Scripture quotations remain the King James Version text of the papers.</p>
  <h2>Research disclaimer</h2>
  <p>These documents are provided for educational, informational, and personal Bible study purposes. The research may examine theological questions for which different Christian traditions and scholars offer differing interpretations. Readers are encouraged to verify references and reach their own informed conclusions.</p>
</div>"""
    return _page("About the library", 1, body, "about/")


def _reader(record: dict, fragment: str) -> str:
    decorated = decorate_html(fragment)
    toc = heading_items(decorated)
    toc_html = "".join(
        f'<li class="lvl-{item["level"]}"><a href="#{esc(item["id"])}">{esc(item["text"])}</a></li>' for item in toc
    )
    if not toc_html:
        toc_html = "<li>This document has few heading styles, so there is no contents list.</li>"
    refs = record.get("scriptureReferences") or []
    ref_items = "".join(f"<li>{esc(ref)}</li>" for ref in refs)
    ref_block = f"<h2>Scripture references</h2><ul class='ref-list'>{ref_items}</ul>" if ref_items else ""
    related = []
    by_slug = record.get("_slug_by_id") or {}
    for link in record.get("relatedDocuments") or []:
        slug = by_slug.get(link["id"], "")
        if not slug:
            continue
        label = KIND_LABEL.get(link["kind"], link["kind"])
        related.append(
            f'<li><a href="{esc(href(2, "documents/" + slug + "/"))}">{esc(link["title"])}</a>'
            f'<div class="fine">{esc(label)}. {esc(link.get("basis", ""))}</div></li>'
        )
    related_block = ""
    if related:
        related_block = f"<h2>Related documents</h2><ul class='related-list'>{''.join(related)}</ul>"
    audio = _audio_block(record)
    subtitle = f'<p class="lede">{esc(record["subtitle"])}</p>' if record.get("subtitle") else ""
    description = f'<p>{esc(record["description"])}</p>' if record.get("description") and record.get("description") != record.get("subtitle") else ""
    alternate = ""
    if record.get("alternateTitle"):
        alternate = f'<p class="fine">Also titled: {esc(record["alternateTitle"])}</p>'
    source = href(2, "downloads/docx/" + record["slug"] + ".docx")
    side = f"""<aside class="doc-side" id="doc-side">
      <button type="button" class="frame-tab" data-panel="side" aria-controls="doc-side">Formats</button>
      <div class="frame-body">
        <div class="panel-bar">
          <h2>Formats</h2>
          <button type="button" class="panel-close" data-panel="side" aria-controls="doc-side">Hide</button>
        </div>
        <div class="download-row">{_format_links(record, 2)}</div>
        <p class="fine"><a href="{esc(source)}">Authoritative Word document</a></p>
        {audio}
        {ref_block}
        {related_block}
      </div>
    </aside>"""
    dates = []
    if record.get("dateAdded"):
        dates.append("Added to the repository " + record["dateAdded"])
    if record.get("dateUpdated"):
        dates.append("Last repository update " + record["dateUpdated"])
    if record.get("sourceModified"):
        dates.append("Source property modified " + record["sourceModified"][:10])
    date_line = f'<p class="fine">{esc(" · ".join(dates))}</p>' if dates else ""
    body = f"""
<div class="reader-layout">
  <nav class="toc" id="doc-toc" aria-label="Contents">
    <button type="button" class="frame-tab" data-panel="toc" aria-controls="doc-toc">Contents</button>
    <div class="frame-body">
      <div class="panel-bar">
        <strong>Contents</strong>
        <button type="button" class="panel-close" data-panel="toc" aria-controls="doc-toc">Hide</button>
      </div>
      <ol>{toc_html}</ol>
    </div>
  </nav>
  <div class="reader-main">
    <header class="doc-title">
      <p class="kicker">{esc(record.get("category") or "Research")}</p>
      <h1>{esc(record["title"])}</h1>
      {subtitle}{description}{alternate}{date_line}
    </header>
    <div class="reader-toolbar">
      <button type="button" id="toc-toggle" data-panel="toc" aria-expanded="true" aria-controls="doc-toc">Contents</button>
      <button type="button" id="side-toggle" data-panel="side" aria-expanded="true" aria-controls="doc-side">Formats</button>
      <button type="button" id="font-down" aria-label="Decrease text size">A−</button>
      <button type="button" id="font-up" aria-label="Increase text size">A+</button>
      <button type="button" id="print-doc">Print</button>
    </div>
    {side}
    <article class="document">{decorated}</article>
  </div>
</div>"""
    return _page(record["title"], 2, body, "", ["reader.js"])


def _copy_downloads(records: list[dict]) -> None:
    docx_dir = SITE / "downloads" / "docx"
    pdf_dir = SITE / "downloads" / "pdf"
    md_dir = SITE / "downloads" / "markdown"
    for folder in (docx_dir, pdf_dir, md_dir):
        folder.mkdir(parents=True, exist_ok=True)
    for record in records:
        source = ROOT / record["sourceDocument"]
        shutil.copy2(source, docx_dir / f"{record['slug']}.docx")
        if record.get("formats", {}).get("pdf"):
            shutil.copy2(PUBLICATIONS / "pdf" / f"{record['slug']}.pdf", pdf_dir / f"{record['slug']}.pdf")
        if record.get("formats", {}).get("markdown"):
            shutil.copy2(PUBLICATIONS / "markdown" / f"{record['slug']}.md", md_dir / f"{record['slug']}.md")


def _search_index(records: list[dict]) -> None:
    documents = {
        record["id"]: record.get("plainText", "")
        for record in records
        if record.get("status") == "Published"
    }
    (SITE / "search-index.json").write_text(
        json.dumps({"documents": documents}, ensure_ascii=False),
        encoding="utf-8",
    )


def _scripture_json(records: list[dict], ambiguous: list[dict]) -> None:
    citations = []
    for record in records:
        for ref in record.get("parsedReferences") or []:
            if ref.get("confidence") == "low":
                continue
            citations.append(
                {
                    "documentId": record["id"],
                    "title": record["title"],
                    "slug": record["slug"],
                    "display": ref["display"],
                    "book": ref["book"],
                    "bookOrder": ref["bookOrder"],
                    "confidence": ref["confidence"],
                    "parts": ref["parts"],
                }
            )
    payload = {"citations": citations, "ambiguous": ambiguous}
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    SCRIPTURE_JSON.write_text(text, encoding="utf-8")
    (SITE / "scripture-index.json").write_text(text, encoding="utf-8")


def _place_reader_media(fragment: str, slug: str, page_dir: Path) -> str:
    """Copy pictures out of the publication folder and point the reader at those copies."""
    prefix = f"publications/media/{slug}/"

    def replace(match: re.Match) -> str:
        attr, src = match.group(1), match.group(2)
        if not src.startswith(prefix):
            return match.group(0)
        relative = Path(src[len(prefix):])
        if relative.is_absolute() or ".." in relative.parts:
            return match.group(0)
        source = PUBLICATIONS / "media" / slug / relative
        if not source.is_file():
            return match.group(0)
        target = page_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        return f'{attr}="{relative.as_posix()}"'

    return re.sub(r'\b(src|href)="([^"]+)"', replace, fragment)


def _install_bible() -> None:
    """Publish the self-contained KJV lexical search and keep the library menu on it."""
    source = WEBSITE / "kjv" / "kjv_full_lexical_search_offline.html"
    text = source.read_text(encoding="utf-8")
    links = []
    for path, label in NAV:
        current = ' aria-current="page"' if path == "bible/" else ""
        links.append(f'<a href="../{path}"{current}>{label}</a>')
    bar = (
        '<div class="library-bar"><a class="library-brand" href="../">KJV Bible Research Library</a>'
        f'<nav aria-label="Primary">{"".join(links)}</nav></div>'
    )
    css = """
.library-bar{display:flex;flex-wrap:wrap;align-items:center;gap:.35rem .7rem;min-width:0}
.library-brand{font-weight:700;color:var(--text);text-decoration:none;white-space:nowrap}
.library-bar nav{display:flex;flex-wrap:wrap;gap:.7rem}
.library-bar a{color:var(--text);text-decoration:none;font-weight:650}
.library-bar a[aria-current="page"]{text-decoration:underline;text-underline-offset:.22rem}
@media(min-width:901px){
  .topbar{display:flex;flex-wrap:wrap;align-items:center;gap:.3rem .6rem;padding:.28rem .7rem}
  .library-bar{flex:1 1 auto;width:auto;padding:0;border:0}
  .topbar>.brand{display:none}
  .topbar>.toolbar{margin-left:auto;flex:0 1 auto;flex-wrap:nowrap;gap:.28rem}
  .topbar>.toolbar>.btn{flex-direction:row;align-items:center;gap:.28rem;padding:.22rem .5rem;min-height:0;height:auto;font-size:.86rem;white-space:nowrap}
  .toolbar .toolbar-icon{display:inline;font-size:.95rem;margin:0}
  .sidebar{top:2.7rem;height:calc(100vh - 2.7rem)}
  .reader-toolbar{display:grid!important;grid-template-columns:auto auto auto minmax(7rem,1fr) minmax(8.5rem,13rem) minmax(4.5rem,6.5rem)!important;grid-template-areas:"close read strong title book chapter" "extras extras extras extras extras extras"!important;gap:.3rem .4rem!important;padding:.35rem .6rem!important;align-items:center!important}
  .reader-header-nav{display:contents}
  .reader-header-field{grid-area:book;min-width:0}
  .reader-header-field.chapter{grid-area:chapter}
  .reader-header-field label{display:none}
  .reader-header-field select{padding:.28rem .4rem}
  .reader-toolbar-extras{display:flex!important;flex-wrap:wrap;align-items:center;gap:.3rem .4rem;grid-area:extras;grid-column:1/-1!important}
  .reader-destinations,.reader-settings,.reader-audio-settings{display:flex;flex-wrap:wrap;align-items:center;gap:.28rem}
  .reader-audio-settings{flex:1 1 100%}
  .reader-audio-settings .field{min-width:0}
  .reader-audio-settings label{margin:0 .2rem 0 0;font-size:.72rem}
  .reader-progress{font-size:.78rem;white-space:nowrap}
}
@media(min-width:901px) and (max-width:1180px){
  .library-bar{flex:1 0 100%}
  .topbar>.toolbar{margin-left:0}
  .sidebar{top:4.7rem;height:calc(100vh - 4.7rem)}
}
@media(max-width:900px){
  .topbar>.library-bar{grid-column:1/-1;flex:1 0 100%;width:100%;padding:.1rem .15rem .15rem;border:0}
  .library-brand{display:none}
  .library-bar nav{gap:.65rem}
  .library-bar a{font-size:.9rem}
}
"""
    if "</style>" not in text or '<header class="topbar">' not in text:
        raise RuntimeError("The lexical search page no longer has the expected header.")
    text = text.replace("</style>", css + "\n</style>", 1)
    text = text.replace('<header class="topbar">', '<header class="topbar">' + bar, 1)
    dest = SITE / "bible"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "index.html").write_text(text, encoding="utf-8")


def build_site(records: list[dict], ambiguous: list[dict]) -> None:
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir(parents=True)
    shutil.copytree(WEBSITE / "assets", SITE / "assets")
    categories = _categories()
    slug_by_id = {record["id"]: record["slug"] for record in records}
    for record in records:
        record["_slug_by_id"] = slug_by_id
    (SITE / "index.html").write_text(_home(records, categories), encoding="utf-8")
    catalog_dir = SITE / "catalog"
    catalog_dir.mkdir()
    (catalog_dir / "index.html").write_text(_catalog(records, categories), encoding="utf-8")
    scripture_dir = SITE / "scripture"
    scripture_dir.mkdir()
    (scripture_dir / "index.html").write_text(_scripture(records, ambiguous), encoding="utf-8")
    about_dir = SITE / "about"
    about_dir.mkdir()
    (about_dir / "index.html").write_text(_about(), encoding="utf-8")
    _install_bible()
    for record in records:
        if not record.get("formats", {}).get("html"):
            continue
        fragment_path = PUBLICATIONS / "html" / f"{record['slug']}.html"
        fragment = fragment_path.read_text(encoding="utf-8")
        page_dir = SITE / "documents" / record["slug"]
        page_dir.mkdir(parents=True)
        fragment = _place_reader_media(fragment, record["slug"], page_dir)
        (page_dir / "index.html").write_text(_reader(record, fragment), encoding="utf-8")
    _copy_downloads(records)
    _search_index(records)
    _scripture_json(records, ambiguous)
    (SITE / "404.html").write_text(
        _page("Page not found", 0, '<div class="wrap hero"><h1>Page not found</h1><p><a href="./">Return to the library</a></p></div>', ""),
        encoding="utf-8",
    )
    (SITE / ".nojekyll").write_text("", encoding="utf-8")
    for record in records:
        record.pop("_slug_by_id", None)
    REPORTS.mkdir(parents=True, exist_ok=True)
