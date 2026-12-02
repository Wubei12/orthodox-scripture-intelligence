from pathlib import Path
from zipfile import ZipFile

import pytest

from osi.bibleorg import MAPPING, import_archive, parse_chapter


def test_entities_whitespace_and_ranges():
    raw = b"<p>1&#4964; &#4704;  &#4962;</p><p>2-3 text &amp; exact </p>"
    rows, issues = parse_chapter(raw)
    assert rows[0]["text"] == " በ  ።"
    assert rows[1]["verse_end"] == 3
    assert rows[1]["text"] == "text & exact "
    assert not issues
    with pytest.raises(ValueError, match="Duplicate"):
        parse_chapter(b"<p>1 one</p><p>1 other</p>")


def test_gaps_are_reported_without_inventing_text():
    rows, issues = parse_chapter(b"<p>1 first</p><p>3 third</p>")
    assert [r["verse"] for r in rows] == [1, 3]
    assert issues == ["Numbering gap before 3"]


def test_import_transaction_identity_and_reader(tmp_path: Path):
    from osi.candidates import documents, query_candidates

    archive = tmp_path / "source.zip"
    with ZipFile(archive, "w") as source:
        for code in MAPPING:
            source.writestr(code + "-01.htm", "<p>1&#4964; &#4704;&#4962;</p>")
        source.writestr("intro.htm", "publisher notice")
        source.writestr("../escape.txt", "must never be extracted")
    db = tmp_path / "trial.sqlite"
    report = import_archive(archive, db)
    assert len(report["books"]) == 66
    assert len(documents(db)) == 66
    assert query_candidates(db, "John 1:1", "Reference")[0]["text"] == " በ።"
    assert import_archive(archive, db)["already_imported"]
    assert not (tmp_path.parent / "escape.txt").exists()
    with ZipFile(archive, "a") as source:
        source.writestr("extra.txt", "changed")
    with pytest.raises(ValueError, match="new database"):
        import_archive(archive, db)


def test_legacy_v_prefix_and_empty_standalone_label():
    rows, issues = parse_chapter(b"<p>v1&#4964; first</p><p>2 </p><p>2&#4964; second</p>")
    assert [r["verse"] for r in rows] == [1, 2]
    assert rows[1]["text"] == " second"
    assert any("Empty standalone label 2" in issue for issue in issues)
