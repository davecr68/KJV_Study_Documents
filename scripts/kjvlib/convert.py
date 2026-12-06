"""Convert authoritative DOCX files into PDF, Markdown, and HTML.

Generated files are derived. A failed conversion is omitted rather than published
as a partial document.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from html import unescape
from pathlib import Path

from kjvlib.paths import CACHE, CONVERTER_VERSION, PUBLICATIONS, ROOT, STATE_JSON

HTML_RATIO_MIN = 0.8


def find_tool(env_name: str, executable: str, extra: list[Path]) -> str | None:
    override = os.environ.get(env_name)
    if override and Path(override).exists():
        return override
    found = shutil.which(executable)
    if found:
        return found
    for candidate in extra:
        if candidate.exists():
            return str(candidate)
    return None


def find_pandoc() -> str | None:
    local = Path.home() / "AppData" / "Local" / "Pandoc" / "pandoc.exe"
    return find_tool("PANDOC", "pandoc", [local, Path(r"C:\Program Files\Pandoc\pandoc.exe")])


def find_soffice() -> str | None:
    """Prefer the Windows soffice.exe. soffice.com opens a console and waits for a key."""
    windows = [
        Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
        Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
    ]
    if os.name == "nt":
        override = os.environ.get("SOFFICE")
        if override and Path(override).exists():
            chosen = Path(override)
            if chosen.suffix.lower() == ".com":
                exe = chosen.with_suffix(".exe")
                if exe.exists():
                    return str(exe)
            return str(chosen)
        for candidate in windows:
            if candidate.exists():
                return str(candidate)
    found = find_tool("SOFFICE", "soffice", windows)
    if found and os.name == "nt" and found.lower().endswith(".com"):
        exe = Path(found).with_suffix(".exe")
        if exe.exists():
            return str(exe)
    return found


def _libreoffice_version(executable: str) -> str:
    """Read the installed version from disk. Launching soffice for --version waits for a key on Windows."""
    program = Path(executable).parent
    product = ""
    build = ""
    bootstrap = program / "bootstrap.ini"
    version = program / "version.ini"
    if bootstrap.exists():
        for line in bootstrap.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("ProductKey="):
                product = line.split("=", 1)[1].strip()
    if version.exists():
        for line in version.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("buildid="):
                build = line.split("=", 1)[1].strip()
    return " ".join(part for part in (product, build) if part)


def tool_version(executable: str) -> str:
    name = Path(executable).name.lower()
    if name in {"soffice", "soffice.exe", "soffice.com"}:
        return _libreoffice_version(executable)
    try:
        completed = _run([executable, "--version"], timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    line = (completed.stdout or completed.stderr or "").splitlines()
    return line[0].strip() if line else ""


def html_letter_count(html: str) -> int:
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", html, flags=re.I | re.S)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = unescape(text)
    return len(re.sub(r"\s+", "", text))


def _run(command: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    """Run a converter without a console window or a keypress prompt."""
    kwargs: dict = {
        "cwd": ROOT,
        "check": False,
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": timeout,
        "stdin": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
        kwargs["startupinfo"] = startup
    return subprocess.run(command, **kwargs)


def _soffice_command(soffice: str, profile: Path, outdir: Path, sources: list[Path]) -> list[str]:
    return [
        soffice,
        f"-env:UserInstallation={profile.as_uri()}",
        "--headless",
        "--nologo",
        "--nofirststartwizard",
        "--norestore",
        "--nolockcheck",
        "--nodefault",
        "--convert-to",
        "pdf:writer_pdf_Export",
        "--outdir",
        str(outdir),
        *[str(path) for path in sources],
    ]


def load_state() -> dict:
    if not STATE_JSON.exists():
        return {"documents": {}}
    return json.loads(STATE_JSON.read_text(encoding="utf-8"))


def save_state(state: dict) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    STATE_JSON.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _outputs(slug: str) -> dict[str, Path]:
    return {
        "html": PUBLICATIONS / "html" / f"{slug}.html",
        "markdown": PUBLICATIONS / "markdown" / f"{slug}.md",
        "pdf": PUBLICATIONS / "pdf" / f"{slug}.pdf",
        "media": PUBLICATIONS / "media" / slug,
    }


def _fresh(record: dict, state: dict, pandoc_version: str, soffice_version: str) -> bool:
    prior = state.get("documents", {}).get(record["sha256"])
    if not prior:
        return False
    if prior.get("converterVersion") != CONVERTER_VERSION:
        return False
    if prior.get("pandocVersion") != pandoc_version or prior.get("sofficeVersion") != soffice_version:
        return False
    paths = _outputs(record["slug"])
    if record.get("expectPdf") and not paths["pdf"].exists():
        return False
    if record.get("expectHtml") and not paths["html"].exists():
        return False
    return prior.get("htmlOk") is True and (prior.get("pdfOk") is True or not record.get("expectPdf"))


def convert_document(record: dict, pandoc: str | None, soffice: str | None, state: dict, include_pdf: bool = True) -> dict:
    paths = _outputs(record["slug"])
    for folder in (paths["html"].parent, paths["markdown"].parent, paths["pdf"].parent, paths["media"]):
        folder.mkdir(parents=True, exist_ok=True)
    pandoc_version = tool_version(pandoc) if pandoc else ""
    soffice_version = tool_version(soffice) if soffice else ""
    record["expectPdf"] = bool(include_pdf and soffice)
    record["expectHtml"] = pandoc is not None
    if _fresh(record, state, pandoc_version, soffice_version):
        prior = state["documents"][record["sha256"]]
        return {**prior, "skipped": True, "html": str(paths["html"]), "markdown": str(paths["markdown"]), "pdf": str(paths["pdf"])}

    report: dict = {
        "id": record["id"],
        "source": record["sourceDocument"],
        "sha256": record["sha256"],
        "converterVersion": CONVERTER_VERSION,
        "pandocVersion": pandoc_version,
        "sofficeVersion": soffice_version,
        "warnings": [],
        "errors": [],
        "htmlOk": False,
        "markdownOk": False,
        "pdfOk": False,
        "htmlRatio": None,
        "tablesExpected": record.get("tables", 0),
        "tablesFound": 0,
        "media": record.get("media") or [],
        "skipped": False,
    }
    source = ROOT / record["sourceDocument"]
    work = Path(tempfile.mkdtemp(prefix="kjv-convert-"))
    local_source = work / source.name
    shutil.copy2(source, local_source)
    source = local_source
    if pandoc is None:
        report["errors"].append("Pandoc is not installed, so Markdown and HTML were not generated.")
    else:
        media_dir = paths["media"]
        html_cmd = [
            pandoc,
            "-f",
            "docx+styles",
            "-t",
            "html",
            "--wrap=none",
            "--eol=lf",
            f"--extract-media={media_dir.relative_to(ROOT).as_posix()}",
            str(source),
            "-o",
            str(paths["html"]),
        ]
        md_cmd = [
            pandoc,
            "-f",
            "docx+styles",
            "-t",
            "gfm",
            "--wrap=none",
            "--eol=lf",
            f"--extract-media={media_dir.relative_to(ROOT).as_posix()}",
            str(source),
            "-o",
            str(paths["markdown"]),
        ]
        for label, command, dest, flag in (
            ("HTML", html_cmd, paths["html"], "htmlOk"),
            ("Markdown", md_cmd, paths["markdown"], "markdownOk"),
        ):
            try:
                completed = _run(command, timeout=180)
            except subprocess.TimeoutExpired:
                report["errors"].append(f"{label} conversion timed out.")
                dest.unlink(missing_ok=True)
                continue
            stderr = (completed.stderr or "").strip()
            if stderr:
                report["warnings"].append(f"{label}: {stderr[:1000]}")
            if completed.returncode != 0 or not dest.exists() or dest.stat().st_size == 0:
                report["errors"].append(f"{label} conversion failed.")
                dest.unlink(missing_ok=True)
                continue
            report[flag] = True
        if report["htmlOk"]:
            html = paths["html"].read_text(encoding="utf-8")
            produced = html_letter_count(html)
            source_letters = max(int(record.get("textChars") or 0), 1)
            ratio = produced / source_letters
            report["htmlRatio"] = round(ratio, 3)
            report["tablesFound"] = len(re.findall(r"<table\b", html, flags=re.I))
            if ratio < HTML_RATIO_MIN:
                report["htmlOk"] = False
                report["markdownOk"] = False
                report["errors"].append(
                    f"HTML text is {ratio:.0%} of the source text, so the reader and Markdown were withheld."
                )
                paths["html"].unlink(missing_ok=True)
                paths["markdown"].unlink(missing_ok=True)
            elif record.get("tables", 0) >= 3 and report["tablesFound"] == 0:
                report["htmlOk"] = False
                report["markdownOk"] = False
                report["errors"].append("The source has tables, but the HTML reader contains none. The reader was withheld.")
                paths["html"].unlink(missing_ok=True)
                paths["markdown"].unlink(missing_ok=True)
            elif record.get("headingStyles", 0) <= 1:
                report["warnings"].append("The source uses few Word heading styles. The reader contents list may be short.")

    if not include_pdf:
        pass
    elif soffice is None:
        report["errors"].append("LibreOffice is not installed, so the PDF was not generated.")
    else:
        profile = Path(tempfile.gettempdir()) / "kjv-lo-profile"
        profile.mkdir(parents=True, exist_ok=True)
        command = _soffice_command(soffice, profile, work, [source])
        try:
            completed = _run(command, timeout=240)
        except subprocess.TimeoutExpired:
            report["errors"].append("PDF conversion timed out.")
            completed = None
        produced = work / f"{source.stem}.pdf"
        if completed is not None and completed.returncode == 0 and produced.exists() and produced.stat().st_size > 1000:
            paths["pdf"].parent.mkdir(parents=True, exist_ok=True)
            paths["pdf"].unlink(missing_ok=True)
            shutil.move(str(produced), paths["pdf"])
            report["pdfOk"] = True
        else:
            stderr = ""
            if completed is not None:
                stderr = (completed.stderr or completed.stdout or "").strip()
            report["errors"].append("PDF conversion failed." + (f" {stderr[:500]}" if stderr else ""))
            paths["pdf"].unlink(missing_ok=True)
            if produced.exists():
                produced.unlink(missing_ok=True)

    shutil.rmtree(work, ignore_errors=True)
    state.setdefault("documents", {})[record["sha256"]] = {
        key: report[key]
        for key in (
            "converterVersion",
            "pandocVersion",
            "sofficeVersion",
            "htmlOk",
            "markdownOk",
            "pdfOk",
            "htmlRatio",
        )
    }
    report["html"] = str(paths["html"]) if report["htmlOk"] else ""
    report["markdown"] = str(paths["markdown"]) if report["markdownOk"] else ""
    report["pdf"] = str(paths["pdf"]) if report["pdfOk"] else ""
    return report


def convert_pdfs(records: list[dict], soffice: str | None, state: dict) -> dict[str, dict]:
    """Convert every pending DOCX to PDF in one LibreOffice process."""
    results: dict[str, dict] = {}
    if soffice is None:
        for record in records:
            results[record["id"]] = {"pdfOk": False, "errors": ["LibreOffice is not installed, so the PDF was not generated."]}
        return results

    pending: list[dict] = []
    for record in records:
        dest = PUBLICATIONS / "pdf" / f"{record['slug']}.pdf"
        prior = state.get("documents", {}).get(record["sha256"], {})
        if (
            dest.exists()
            and dest.stat().st_size > 1000
            and prior.get("pdfOk")
            and prior.get("converterVersion") == CONVERTER_VERSION
            and prior.get("sofficeVersion") == tool_version(soffice)
        ):
            results[record["id"]] = {"pdfOk": True, "errors": [], "skipped": True}
            continue
        pending.append(record)
    if not pending:
        return results

    work = Path(tempfile.mkdtemp(prefix="kjv-pdf-"))
    try:
        for record in pending:
            shutil.copy2(ROOT / record["sourceDocument"], work / f"{record['slug']}.docx")
        profile = Path(tempfile.gettempdir()) / "kjv-lo-profile"
        profile.mkdir(parents=True, exist_ok=True)
        command = _soffice_command(
            soffice,
            profile,
            work,
            [work / f"{record['slug']}.docx" for record in pending],
        )
        try:
            completed = _run(command, timeout=900)
        except subprocess.TimeoutExpired:
            completed = None
        stderr = ""
        if completed is not None:
            stderr = (completed.stderr or completed.stdout or "").strip()[:500]
        version = tool_version(soffice)
        for record in pending:
            produced = work / f"{record['slug']}.pdf"
            dest = PUBLICATIONS / "pdf" / f"{record['slug']}.pdf"
            ok = completed is not None and completed.returncode == 0 and produced.exists() and produced.stat().st_size > 1000
            if ok:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.unlink(missing_ok=True)
                shutil.move(str(produced), dest)
                results[record["id"]] = {"pdfOk": True, "errors": []}
            else:
                dest.unlink(missing_ok=True)
                results[record["id"]] = {
                    "pdfOk": False,
                    "errors": ["PDF conversion failed." + (f" {stderr}" if stderr else "")],
                }
            state.setdefault("documents", {}).setdefault(record["sha256"], {}).update(
                {"pdfOk": ok, "sofficeVersion": version, "converterVersion": CONVERTER_VERSION}
            )
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return results
