import json
import socket
from pathlib import Path
import pytest
from osi.db import connect
from osi.ingest import import_json
from osi.normalize import normalize
from osi.search import search, context, parallel, crossrefs, coverage, reference_status
from osi.topics import seed, SEEDS
from osi.references import parse
from osi.collections import save, load, export


@pytest.fixture
def db(tmp_path):
    conn = connect(tmp_path / "test.sqlite")
    import_json(conn, Path("data/editions/am-fixture.json"))
    english = json.loads(Path("data/editions/am-fixture.json").read_text())
    english.update(id="en-test", language="en", versification="en-test-system", name="English test fixture")
    for v in english["verses"]:
        v["text"] = "TEST FIXTURE love and death, exact phrase."
    path = tmp_path / "en.json"
    path.write_text(json.dumps(english))
    import_json(conn, path)
    seed(conn)
    yield conn
    conn.close()


@pytest.mark.parametrize(
    "mode,query", [("Keyword", "love"), ("Phrase", "exact phrase"), ("Keyword", "ፍቅር"), ("Keyword", "ስላሴ")]
)
def test_search(db, mode, query):
    rows = search(db, query, mode)
    assert rows and rows[0]["source_url"] and rows[0]["sha256"]


def test_normalize():
    assert normalize("ሥላሴ።") == normalize("ስላሴ")
    assert normalize("ሥላሴ", False) != normalize("ስላሴ", False)
    assert normalize("ፍቅር፡ሞት") == "ፍቅር ሞት"


@pytest.mark.parametrize("en,am,refs", SEEDS)
def test_topics(db, en, am, refs):
    rows = search(db, en, "Topic", translation="en-test")
    assert rows
    assert search(db, am, "Topic", translation="en-test") == rows
    assert all(r["review_status"] == "pending human review" for r in rows)
    assert all(r["versification_id"] == "en-test-system" for r in rows)


def test_reference(db):
    assert search(db, "John 3:16", "Reference")
    assert not search(db, "John 999:1", "Reference")
    assert reference_status(db, "John 3:16", "en-test").startswith("coordinates present")
    assert reference_status(db, "John 3:16-18", "en-test").startswith("incomplete")
    assert parse("Job 1–2").end_chapter == 2
    assert parse("John 3:16-4:2").end_chapter == 4


@pytest.mark.parametrize(
    "bad",
    [
        "John 0:1",
        "John 3:0",
        "John 3:20-2",
        "1 Maccabees 1:1",
        "John 3:1-0:2",
        "DROP TABLE verses",
        "John " + ("9" * 100) + ":1",
    ],
)
def test_bad_references(bad):
    with pytest.raises(ValueError):
        parse(bad)


def test_preservation_idempotency(db):
    fixture = Path("data/editions/am-fixture.json")
    original = json.loads(fixture.read_text())["verses"][0]["text"]
    assert (
        db.execute("SELECT text FROM verses WHERE translation_id='am-search-fixture' ORDER BY id").fetchone()[
            0
        ]
        == original
    )
    assert import_json(db, fixture) == 0
    assert len(search(db, "love", translation="en-test", limit=100)) == 9
    assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_rollback(db, tmp_path):
    data = json.loads(Path("data/editions/am-fixture.json").read_text())
    data["id"] = "bad"
    data["verses"][1]["book"] = "maccabees"
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        import_json(db, path)
    assert not db.execute("SELECT 1 FROM sources WHERE id='bad'").fetchone()


def test_changed_and_duplicate_editions(db, tmp_path):
    data = json.loads(Path("data/editions/am-fixture.json").read_text())
    data["name"] = "Changed"
    path = tmp_path / "changed.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        import_json(db, path)
    data["id"] = "duplicate"
    data["verses"].append(data["verses"][0])
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        import_json(db, path)


def test_filters_and_ranking(db):
    assert all(r["language"] == "am" for r in search(db, "ፍቅር", language="am"))
    assert all(r["testament"] == "OT" for r in search(db, "death", testament="OT"))
    assert all(r["book_id"] == "john" for r in search(db, "love", book="john"))
    assert search(db, "love") == search(db, "love")
    assert not search(db, '" OR * DROP TABLE verses --')


def test_context_alignment_crossrefs(db):
    verse = search(db, "John 3:16", "Reference", translation="en-test")[0]
    assert context(db, verse["id"])
    assert not parallel(db, verse["id"])  # identical coordinates alone are not alignment
    assert not crossrefs(db, verse["id"])
    target = search(db, "John 3:16", "Reference", translation="am-search-fixture")[0]
    with db:
        db.execute(
            "INSERT INTO verse_mappings VALUES(?,?,?,?)", (verse["id"], target["id"], "en-test", "pending")
        )
    assert not parallel(db, verse["id"])
    with db:
        db.execute("UPDATE verse_mappings SET status='verified'")
    assert parallel(db, verse["id"])[0]["id"] == target["id"]
    assert parallel(db, verse["id"])[0]["link_source_url"] == "urn:osi:synthetic-fixture"


def test_coverage_collections(db):
    report = coverage(db, "en-test")
    assert next(x for x in report if x["name"] == "Enoch")["coverage"] == "missing"
    verse = search(db, "love")[0]
    save(db, "Research", verse["id"])
    save(db, "Research", verse["id"])
    rows = load(db, "Research")
    assert len(rows) == 1
    assert "TEST FIXTURE" in export(rows) and "Source:" in export(rows, True)


def test_offline(db, monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("Network used")

    monkeypatch.setattr(socket, "socket", fail)
    assert search(db, "love")


def test_reviewed_link_import(db, tmp_path):
    from osi.links import import_links

    origin = {"translation": "en-test", "book": "john", "chapter": 3, "verse": 16}
    target = {**origin, "translation": "am-search-fixture"}
    data = {
        "id": "reviewed-fixture",
        "kind": "mapping",
        "source_url": "urn:test:review",
        "license": "MIT",
        "permission": "fixture",
        "reviewed_by": "Test reviewer",
        "explanation": "Synthetic review test, not real Scripture alignment",
        "status": "pending",
        "links": [{"origin": origin, "target": target}],
    }
    path = tmp_path / "links.json"
    path.write_text(json.dumps(data))
    assert import_links(db, path) == 1
    assert import_links(db, path) == 0
    verse = search(db, "John 3:16", "Reference", translation="en-test")[0]
    assert not parallel(db, verse["id"])
    data["id"] = "missing-endpoint"
    data["links"][0]["target"]["verse"] = 999
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        import_links(db, path)
    assert not db.execute("SELECT 1 FROM sources WHERE id='missing-endpoint'").fetchone()


def test_configurable_equivalence(db):
    assert search(db, "ስላሴ", equivalence=True)
    assert not search(db, "ስላሴ", equivalence=False)
    assert search(db, "ሥላሴ", equivalence=False)


def test_counts_and_pagination(db):
    from osi.search import count

    assert count(db, "love", translation="en-test") == 9
    assert len(search(db, "love", translation="en-test", limit=3)) == 3
    assert search(db, "love", translation="en-test", limit=3, offset=3) != search(
        db, "love", translation="en-test", limit=3
    )
    assert count(db, "!!!") == 0
    assert count(db, "John 3:16", "Reference", translation="en-test") == 1
    assert count(db, "Love", "Topic", translation="en-test") == 1
