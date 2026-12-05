"""Link documents by explicit metadata and shared Scripture references.

A shared citation is not treated as a theological conclusion.
"""

from __future__ import annotations


def _chapter_keys(record: dict) -> set[tuple[str, int]]:
    keys: set[tuple[str, int]] = set()
    for ref in record.get("parsedReferences", []):
        if ref.get("confidence") != "high":
            continue
        for part in ref.get("parts", []):
            for chapter in range(part["chapter"], part["chapterEnd"] + 1):
                keys.add((ref["book"], chapter))
    return keys


def _rejected(rules: dict) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for pair in rules.get("rejectedPairs", []):
        if len(pair) == 2:
            pairs.add(tuple(sorted(pair)))
    return pairs


def assign_related(records: list[dict], rules: dict) -> None:
    by_id = {record["id"]: record for record in records}
    chapters = {record["id"]: _chapter_keys(record) for record in records}
    blocked = _rejected(rules)
    series_groups: dict[str, list[dict]] = {}
    for record in records:
        series = record.get("series")
        if series:
            series_groups.setdefault(series["id"], []).append(record)

    for record in records:
        links: list[dict] = []
        series = record.get("series")
        mates: set[str] = set()
        if series:
            for other in series_groups.get(series["id"], []):
                if other["id"] == record["id"]:
                    continue
                mates.add(other["id"])
                links.append(
                    {
                        "id": other["id"],
                        "title": other["title"],
                        "kind": series["kind"],
                        "basis": "The filenames place these documents in the same named set.",
                        "order": other["series"]["order"],
                        "books": [],
                    }
                )
        for approved in rules.get("approved", []):
            if approved.get("source") != record["id"]:
                continue
            target = by_id.get(approved.get("target", ""))
            if not target:
                continue
            links.append(
                {
                    "id": target["id"],
                    "title": target["title"],
                    "kind": "approved",
                    "basis": approved.get("note") or "Recorded in metadata/relationships.json.",
                    "order": None,
                    "books": [],
                }
            )
        scored: list[tuple[int, str, list[str]]] = []
        for other in records:
            if other["id"] == record["id"] or other["id"] in mates:
                continue
            pair = tuple(sorted((record["id"], other["id"])))
            if pair in blocked:
                continue
            shared = chapters[record["id"]] & chapters[other["id"]]
            if len(shared) < 2:
                continue
            books = sorted({book for book, _chapter in shared})
            scored.append((len(shared), other["id"], books))
        scored.sort(key=lambda item: (-item[0], by_id[item[1]]["title"].casefold()))
        for _count, other_id, books in scored[:5]:
            other = by_id[other_id]
            links.append(
                {
                    "id": other_id,
                    "title": other["title"],
                    "kind": "suggested",
                    "basis": "These documents both cite passages in " + ", ".join(books) + ". This is a shared-reference suggestion, not a theological conclusion.",
                    "order": None,
                    "books": books,
                }
            )
        links.sort(key=lambda item: ({"approved": 0, "series": 1, "edition": 1, "suggested": 2}.get(item["kind"], 3), item.get("order") or 0, item["title"].casefold()))
        record["relatedDocuments"] = links
