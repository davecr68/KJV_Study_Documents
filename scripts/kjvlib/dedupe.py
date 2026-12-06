"""Recognize the same biblical study when only the title, filename, or properties change."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from kjvlib.docx_meta import read_body
from kjvlib.scripture import parse_references

PRODUCTION_NAME = re.compile(
    r"(audio[_\s-]*prompt|youtube[_\s-]*titles|media[_\s-]*package)",
    re.IGNORECASE,
)
SAME_PAPER = {"same-body", "same-text", "title-only"}


def long_norms(body: dict) -> set[str]:
    return {item["norm"] for item in body["paragraphs"] if len(item["norm"]) > 40}


def scripture_count(body: dict) -> int:
    found = parse_references(body["plain"])
    return len({item["display"] for item in found if item.get("confidence") != "low"})


def is_production_file(body: dict) -> bool:
    return bool(PRODUCTION_NAME.search(body["name"]))


def is_biblical_study(body: dict) -> bool:
    if is_production_file(body):
        return False
    return scripture_count(body) >= 4


def compare_bodies(left: dict, right: dict) -> str:
    """Return how two documents match, or an empty string when they are different studies."""
    if left["documentSha"] == right["documentSha"]:
        return "same-body"
    if left["norms"] == right["norms"]:
        return "same-text"
    if _title_only(left["norms"], right["norms"]):
        return "title-only"
    return ""


def _title_only(left: list[str], right: list[str]) -> bool:
    if not left or not right:
        return False
    left_counts = Counter(left)
    right_counts = Counter(right)
    changed = list((left_counts - right_counts).elements()) + list((right_counts - left_counts).elements())
    if not changed or len(changed) > 8:
        return False
    shared = sum((left_counts & right_counts).values())
    if shared / max(len(left), len(right)) < 0.9:
        return False
    return all(len(item) <= 220 for item in changed)


def containment(candidate: dict, library: dict) -> float:
    candidate_lines = long_norms(candidate)
    library_lines = long_norms(library)
    if not candidate_lines or not library_lines:
        return 0.0
    if len(candidate_lines) > len(library_lines):
        return 0.0
    return len(candidate_lines & library_lines) / len(candidate_lines)


def match_library(candidate: dict, library: list[dict]) -> tuple[str, dict, float]:
    best_inside: tuple[float, dict | None] = (0.0, None)
    for item in library:
        kind = compare_bodies(candidate, item)
        if kind:
            return kind, item, 1.0
        score = containment(candidate, item)
        if score > best_inside[0]:
            best_inside = (score, item)
    score, item = best_inside
    if item is not None and score >= 0.98:
        return "inside", item, score
    return "", item or {}, score


def duplicate_messages(paths: list[Path]) -> list[str]:
    """Describe source files that are the same study with a different title or filename."""
    bodies = [read_body(path) for path in paths]
    messages: list[str] = []
    for index, left in enumerate(bodies):
        for right in bodies[index + 1 :]:
            kind = compare_bodies(left, right)
            if not kind:
                continue
            if kind == "same-body":
                detail = "same study text"
            elif kind == "same-text":
                detail = "same study text after formatting differences"
            else:
                detail = "same study with a different title"
            messages.append(f"{left['name']} and {right['name']} are one paper ({detail}).")
    return messages
