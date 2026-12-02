from pathlib import Path

import pytest

from osi.candidates import import_candidate, parse_wazema, query_candidates

RAW = "<body><p>ምዕራፍ፡1።<br>1፤ሙከራ፡  ቃል&#4962;<br>2-3፤ሌላ፡ሙከራ።</p></body>".encode()


def test_source_text_and_ranges():
    rows = parse_wazema(RAW, "john")
    assert rows[0]["text"] == "ሙከራ፡  ቃል።"
    assert (rows[1]["verse"], rows[1]["verse_end"]) == (2, 3)
    with pytest.raises(ValueError):
        parse_wazema(RAW.replace(b"2-3", b"3-4"), "john")
    with pytest.raises(ValueError):
        parse_wazema(b"<frameset></frameset>", "john")


def test_private_import_and_range_lookup(tmp_path: Path):
    raw = tmp_path / "source.html"
    raw.write_bytes(RAW)
    db = tmp_path / "private.sqlite"
    assert import_candidate(db, raw, "http://example.test/source", "john") == 2
    assert import_candidate(db, raw, "http://example.test/source", "john") == 0
    assert query_candidates(db, "John 1:3", "Reference")[0]["verse"] == 2
    assert len(query_candidates(db, "ሙከራ")) == 2


def test_raw_reader_retains_unparseable_source(tmp_path: Path):
    from osi.candidates import documents, import_document

    raw = tmp_path / "raw.html"
    raw.write_bytes(RAW.replace(b"2-3", b"5-6"))
    db = tmp_path / "private.sqlite"
    import_document(db, raw, "http://example.test/raw", "john", "numbering pending")
    rows = documents(db)
    assert rows[0]["status"] == "numbering pending"
    assert "5-6፤" in rows[0]["text"]
    assert rows[0]["sha256"]


def test_repeated_combined_labels():
    rows = parse_wazema(RAW.replace(b"2-3", "2፤3".encode()), "john")
    assert rows[1]["verse_end"] == 3
    assert rows[1]["text"] == "ሌላ፡ሙከራ።"


def test_private_search_filters_and_pagination(tmp_path: Path):
    raw = tmp_path / "source.html"
    raw.write_bytes(RAW)
    db = tmp_path / "private.sqlite"
    import_candidate(db, raw, "http://example.test/source", "john")
    assert not query_candidates(db, "ሙከራ", book="ruth")
    assert not query_candidates(db, "ሙከራ", testament="OT")
    assert len(query_candidates(db, "ሙከራ", testament="NT", limit=1, offset=1)) == 1
    assert not query_candidates(db, "ሙከራ", mode="Topic")
    assert len(query_candidates(db, "ሙከራ ቃል", mode="Phrase", equivalence=False)) == 1
