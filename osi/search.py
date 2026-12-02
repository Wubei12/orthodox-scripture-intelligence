import sqlite3
from typing import Any
from .normalize import fts_query, normalize
from .references import parse

SELECT = """SELECT v.*, b.name AS book_name,b.testament,t.name AS translation,t.language,t.is_fixture,
t.versification_id,s.url AS source_url,s.license,s.sha256,s.provenance
FROM verses v JOIN books b ON b.id=v.book_id JOIN translations t ON t.id=v.translation_id
JOIN sources s ON s.id=t.source_id """


def _statement(
    query: str,
    mode: str = "Keyword",
    translation: str | None = None,
    book: str | None = None,
    testament: str | None = None,
    language: str | None = None,
    equivalence: bool = True,
    include_fixtures: bool = True,
) -> tuple[str, list[Any], str]:
    conditions: list[str] = []
    args: list[Any] = []
    extra = ""
    order = "b.rowid,v.chapter,v.verse,v.segment,t.id"
    if mode == "Reference":
        r = parse(query)
        conditions += ["v.book_id=?", "(v.chapter,v.verse)>=(?,?)", "(v.chapter,v.verse)<=(?,?)"]
        args += [r.book, r.start_chapter, r.start_verse or 1, r.end_chapter, r.end_verse or 999999]
    elif mode == "Topic":
        extra = """ JOIN passage_ranges pr ON pr.book_id=v.book_id
        AND (v.chapter,v.verse)>=(pr.start_chapter,COALESCE(pr.start_verse,1))
        AND (v.chapter,v.verse)<=(pr.end_chapter,COALESCE(pr.end_verse,999999))
        JOIN passages p ON p.id=pr.passage_id AND p.versification_id=t.versification_id
        JOIN topic_passages tp ON tp.passage_id=p.id """
        conditions.append("tp.topic_id IN (SELECT topic_id FROM topic_aliases WHERE alias=?)")
        args.append(normalize(query))
    else:
        q = fts_query(query, mode == "Phrase", equivalence)
        if not q:
            return SELECT + " WHERE 0", [], order
        extra = " JOIN verse_fts ON verse_fts.rowid=v.id "
        conditions.append("verse_fts MATCH ?")
        column = "normalized" if equivalence else "normalized_strict"
        args.append(column + " : (" + q + ")")
        order = "bm25(verse_fts)," + order
    for col, value in (
        ("t.id", translation),
        ("v.book_id", book),
        ("b.testament", testament),
        ("t.language", language),
    ):
        if value:
            conditions.append(col + "=?")
            args.append(value)
    if not include_fixtures:
        conditions.append("t.is_fixture=0")
    extra_fields = (
        ",tp.relationship,tp.review_status,tp.explanation,p.label AS passage" if mode == "Topic" else ""
    )
    sql = (
        SELECT.replace("FROM verses", extra_fields + " FROM verses")
        + extra
        + " WHERE "
        + " AND ".join(conditions)
    )
    return sql, args, order


def search(
    db: sqlite3.Connection,
    query: str,
    mode: str = "Keyword",
    translation: str | None = None,
    book: str | None = None,
    testament: str | None = None,
    language: str | None = None,
    limit: int = 100,
    offset: int = 0,
    equivalence: bool = True,
    include_fixtures: bool = True,
) -> list[dict[str, Any]]:
    sql, args, order = _statement(
        query, mode, translation, book, testament, language, equivalence, include_fixtures
    )
    rows = db.execute(sql + " ORDER BY " + order + " LIMIT ? OFFSET ?", (*args, limit, offset)).fetchall()
    return [dict(row) for row in rows]


def count(
    db: sqlite3.Connection,
    query: str,
    mode: str = "Keyword",
    translation: str | None = None,
    book: str | None = None,
    testament: str | None = None,
    language: str | None = None,
    equivalence: bool = True,
    include_fixtures: bool = True,
) -> int:
    sql, args, _ = _statement(
        query, mode, translation, book, testament, language, equivalence, include_fixtures
    )
    return int(db.execute("SELECT COUNT(*) FROM (" + sql + ")", args).fetchone()[0])


def context(db: sqlite3.Connection, verse_id: int) -> list[dict[str, Any]]:
    return [
        dict(r)
        for r in db.execute(
            SELECT
            + " WHERE (v.translation_id,v.book_id,v.chapter)=(SELECT translation_id,book_id,chapter FROM verses WHERE id=?) ORDER BY v.verse,v.segment",
            (verse_id,),
        )
    ]


def _link_select() -> str:
    fields = ",ls.url AS link_source_url,ls.license AS link_license,ls.provenance AS link_provenance,ls.sha256 AS link_sha256 "
    return SELECT.replace("FROM verses", fields + "FROM verses")


def parallel(db: sqlite3.Connection, verse_id: int) -> list[dict[str, Any]]:
    return [
        dict(r)
        for r in db.execute(
            _link_select()
            + " JOIN verse_mappings m ON m.to_id=v.id JOIN sources ls ON ls.id=m.source_id WHERE m.from_id=? AND m.status='verified'",
            (verse_id,),
        )
    ]


def crossrefs(db: sqlite3.Connection, verse_id: int) -> list[dict[str, Any]]:
    return [
        dict(r)
        for r in db.execute(
            _link_select()
            + " JOIN cross_references x ON x.to_id=v.id JOIN sources ls ON ls.id=x.source_id WHERE x.from_id=? AND x.status='verified'",
            (verse_id,),
        )
    ]


def coverage(db: sqlite3.Connection, translation: str) -> list[dict[str, Any]]:
    return [
        dict(r)
        for r in db.execute(
            """SELECT b.id,b.name,b.status,COUNT(v.id) AS verses, SUM(CASE WHEN v.id IS NOT NULL AND length(trim(v.text, char(9)||char(10)||char(13)||' '))=0 THEN 1 ELSE 0 END) AS blank_verses,
    CASE WHEN COUNT(v.id)=0 THEN 'missing' ELSE 'present; completeness unverified' END AS coverage
    FROM books b LEFT JOIN verses v ON v.book_id=b.id AND v.translation_id=?
    GROUP BY b.id ORDER BY b.rowid""",
            (translation,),
        )
    ]


def reference_status(db: sqlite3.Connection, label: str, translation: str) -> str:
    r = parse(label)
    rows = search(db, label, "Reference", translation=translation, limit=100000)
    if not rows:
        return "missing"
    if any(not row["text"].strip() for row in rows):
        return "incomplete: source contains blank verse text"
    coords = {(v["chapter"], v["verse"]) for v in rows}
    if r.start_verse is not None and (r.start_chapter, r.start_verse) not in coords:
        return "incomplete: missing start"
    if r.end_verse is not None and (r.end_chapter, r.end_verse) not in coords:
        return "incomplete: missing end"
    if r.start_chapter == r.end_chapter and r.start_verse and r.end_verse:
        if any((r.start_chapter, v) not in coords for v in range(r.start_verse, r.end_verse + 1)):
            return "incomplete: verse gap"
        return "coordinates present; edition versification requires review"
    return "chapter/range present; completeness requires source validation"
