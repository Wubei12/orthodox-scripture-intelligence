"""Church-published target enumeration, separate from text-edition book identifiers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .candidates import documents


def canon_coverage(root: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    manifest = json.loads((root / "data/canon/eotc81.json").read_text())
    sources: dict[str, list[str]] = {}
    for name, path in [("Bible.org", "bibleorg.sqlite"), ("Wazéma", "candidates.sqlite")]:
        for doc in documents(root / "data/private-archive" / path):
            sources.setdefault(doc["book"], []).append(name)
    rows = []
    for slot in manifest["slots"]:
        ids = slot["candidate_book_ids"]
        found = [f"{bid}: {', '.join(sources[bid])}" for bid in ids if bid in sources]
        status = (
            "Candidate text present; extent and completeness unverified" if found else "Missing local text"
        )
        if not ids:
            status = "Mapping unresolved; missing mapped local text"
        if slot["slot"] == "OT-13" and not found:
            status = "Missing locally; Nehemiah Jubilees candidate (site paused)"
        rows.append(
            {
                "slot": slot["slot"],
                "Church list title": slot["title"],
                "local sources": "; ".join(found) or "—",
                "status": status,
            }
        )
    return manifest, rows
