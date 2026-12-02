from pathlib import Path

from osi.canon import canon_coverage


def test_church_enumeration_and_unresolved_mappings():
    root = Path(__file__).resolve().parents[1]
    manifest, rows = canon_coverage(root)
    slots = manifest["slots"]
    assert len(rows) == len({s["slot"] for s in slots}) == 81
    assert sum(s["testament"] == "OT" for s in slots) == 46
    assert sum(s["testament"] == "NT" for s in slots) == 35
    assert slots[12]["candidate_book_ids"] == ["jubilees"]
    assert slots[19]["candidate_book_ids"] == []  # No Maccabees-to-Meqabyan shortcut.
    assert len([s for s in slots if s["testament"] == "NT" and not s["candidate_book_ids"]]) == 8
    assert all("verified completeness" not in r["status"] for r in rows)
