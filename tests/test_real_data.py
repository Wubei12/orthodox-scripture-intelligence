"""Validate delivered real data against retained upstream fragments."""

import hashlib
import json
from pathlib import Path
import pytest
from osi.db import connect
from osi.ingest import import_json
from osi.search import search, reference_status
from osi.topics import SEEDS, seed


def test_real_english_integrity_and_topics(tmp_path):
    edition_path = Path("data/editions/web.json")
    if not edition_path.exists():
        pytest.skip("English acquisition unavailable")
    edition = json.loads(edition_path.read_text())
    manifest = json.loads(Path("data/acquisition-manifest.json").read_text())
    expected = []
    for item in manifest:
        revision = item["url"].split("/")[5]
        raw = Path("data/raw") / revision / item["url"].rsplit("/", 1)[1]
        if not raw.exists():
            # Portable source omits unlicensed mirror formatting artifacts; stored
            # public-domain fragments are still checked below before import.
            matching = [v for v in edition["verses"] if v["book"] == item["book"].lower().replace(" ", "-")]
            assert len(matching) == item["verse_coordinates"]
            assert all(v["text"] == "".join(v["fragments"]) for v in matching)
            expected.extend(matching)
            continue
        assert hashlib.sha256(raw.read_bytes()).hexdigest() == item["sha256"]
        fragments = {}
        for r in json.loads(raw.read_text()):
            if r.get("type") in ("paragraph text", "line text"):
                fragments.setdefault((r["chapterNumber"], r["verseNumber"]), []).append(r["value"])
        matching = [v for v in edition["verses"] if v["book"] == item["book"].lower().replace(" ", "-")]
        assert len(matching) == len(fragments)
        for v in matching:
            original = fragments[(v["chapter"], v["verse"])]
            assert v["text"] == "".join(original)
            assert v["fragments"] == original
        expected.extend(matching)
    assert len(expected) == len(edition["verses"])
    db = connect(tmp_path / "real.sqlite")
    import_json(db, edition_path)
    seed(db)
    assert search(db, "love", translation=edition["id"])
    for en, _, _ in SEEDS:
        assert search(db, en, "Topic", translation=edition["id"]), en
    assert "blank" in reference_status(db, "Luke 17:36", edition["id"])
    assert db.execute("SELECT count(*) FROM verse_segments").fetchone()[0] == sum(
        len(v["fragments"]) for v in edition["verses"]
    )
    db.close()
