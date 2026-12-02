"""Private source trials. These records are never promoted to Bible editions automatically."""

from __future__ import annotations

from html.parser import HTMLParser
import hashlib
from pathlib import Path
import re
import sqlite3
from typing import Any

from .catalog import NAMES, book_id
from .normalize import fts_query, normalize
from .references import parse


class _Blocks(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[str] = []
        self.parts: list[str] = []
        self.skip = 0

    def flush(self) -> None:
        if self.parts:
            self.blocks.append("".join(self.parts))
            self.parts = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self.skip += 1
        if tag in ("br", "p"):
            self.flush()

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag == "p":
            self.flush()

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)


def parse_wazema(raw: bytes, book: str) -> list[dict[str, Any]]:
    """Decode only the UTF-8 BODY: some legacy pages have non-UTF-8 META bytes.

    Keep verse text exactly as decoded HTML text nodes, including source spelling,
    internal spaces and Ethiopic punctuation. Raw HTML remains the primary artifact.
    Reject gaps/duplicates instead of guessing coordinates or repairing text.
    """
    if book not in {book_id(n) for n in NAMES}:
        raise ValueError("An explicit known book mapping is required")
    body = re.search(rb"<body\b[^>]*>(.*?)</body\s*>", raw, re.I | re.S)
    if not body:
        raise ValueError("No HTML BODY; a frameset is not a Bible text page")
    parser = _Blocks()
    parser.feed(body.group(1).decode("utf-8", errors="strict"))
    parser.flush()
    chapter = 0
    verse = 0
    rows: list[dict[str, Any]] = []
    for block in parser.blocks:
        heading = re.fullmatch(r"ምዕራፍ፡([0-9]{1,4})[።፤]", block.strip())
        if heading:
            next_chapter = int(heading[1])
            if next_chapter != chapter + 1 or (chapter and verse == 0):
                raise ValueError("Missing or repeated chapter heading")
            chapter, verse = next_chapter, 0
            continue
        match = re.match(r"^\s*([0-9]{1,4})(?:-([0-9]{1,4}))?፤(.*)$", block, re.S)
        if not match:
            continue
        next_verse = int(match[1])
        if chapter == 0 or next_verse != verse + 1:
            raise ValueError(
                f"Verse sequence at chapter {chapter}: expected {verse + 1}, found {next_verse}; {block[:45]!r}"
            )
        end_verse = int(match[2] or match[1])
        if end_verse < next_verse:
            raise ValueError("Reversed source verse range")
        text = match[3]
        # Some source passages use 2፤3፤text instead of 2-3፤text.
        while extra := re.match(r"^([0-9]{1,4})፤(.*)$", text, re.S):
            if int(extra[1]) != end_verse + 1:
                raise ValueError(f"Combined labels after {chapter}:{end_verse}: {text[:45]!r}")
            end_verse = int(extra[1])
            text = extra[2]
        if not text.strip() or "\ufffd" in text:
            raise ValueError("Blank or corrupt source text")
        verse = end_verse
        rows.append(
            {"book": book, "chapter": chapter, "verse": next_verse, "verse_end": end_verse, "text": text}
        )
    if not rows or verse == 0:
        raise ValueError("No complete numbered chapter found")
    return rows


SCHEMA = """
CREATE TABLE IF NOT EXISTS candidate_sources(
 id TEXT PRIMARY KEY,url TEXT NOT NULL,sha256 TEXT NOT NULL,notice TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS candidate_verses(
 id INTEGER PRIMARY KEY,source_id TEXT NOT NULL REFERENCES candidate_sources,
 book TEXT NOT NULL,chapter INTEGER NOT NULL,verse INTEGER NOT NULL,verse_end INTEGER NOT NULL,text TEXT NOT NULL,
 normalized TEXT NOT NULL,UNIQUE(source_id,book,chapter,verse));
CREATE INDEX IF NOT EXISTS candidate_location ON candidate_verses(book,chapter,verse);
CREATE VIRTUAL TABLE IF NOT EXISTS candidate_fts USING fts5(normalized,content='candidate_verses',content_rowid='id');
CREATE TRIGGER IF NOT EXISTS candidate_insert AFTER INSERT ON candidate_verses BEGIN
 INSERT INTO candidate_fts(rowid,normalized) VALUES(new.id,new.normalized); END;
"""
NOTICE = (
    "UNREVIEWED LOCAL SOURCE TRIAL — actual Amharic source text, not a synthetic fixture. "
    "Translation identity, text accuracy and redistribution rights remain unverified. "
    "Wazéma/G’z-Amharic source linked from the EOTC archive; no cross-edition alignment is implied. "
    "Source website credits Welé Negga; source text is not covered by the OSI MIT license. "
    "Do not distribute this private database as an open Bible dataset."
)


def import_candidate(db_path: Path, raw_path: Path, source_url: str, book: str) -> int:
    raw = raw_path.read_bytes()
    rows = parse_wazema(raw, book)
    digest = hashlib.sha256(raw).hexdigest()
    source_id = "wazema-" + book + "-" + digest[:16]
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        if db.execute("SELECT 1 FROM candidate_sources WHERE id=?", (source_id,)).fetchone():
            return 0
        db.execute("INSERT INTO candidate_sources VALUES(?,?,?,?)", (source_id, source_url, digest, NOTICE))
        db.executemany(
            "INSERT INTO candidate_verses(source_id,book,chapter,verse,verse_end,text,normalized) VALUES(?,?,?,?,?,?,?)",
            [
                (
                    source_id,
                    r["book"],
                    r["chapter"],
                    r["verse"],
                    r["verse_end"],
                    r["text"],
                    normalize(r["text"]),
                )
                for r in rows
            ],
        )
    return len(rows)


def query_candidates(
    db_path: Path,
    query: str,
    mode: str = "Keyword",
    limit: int = 50,
    offset: int = 0,
    book: str | None = None,
    testament: str | None = None,
    equivalence: bool = True,
) -> list[dict[str, Any]]:
    if not db_path.is_file():
        return []
    if mode == "Reference":
        r = parse(query)
        condition = "v.book=? AND (v.chapter,v.verse_end)>=(?,?) AND (v.chapter,v.verse)<=(?,?)"
        args: list[Any] = [r.book, r.start_chapter, r.start_verse or 1, r.end_chapter, r.end_verse or 999999]
        join = ""
    else:
        q = fts_query(query, phrase=mode == "Phrase")
        if not q:
            return []
        condition = "candidate_fts MATCH ?"
        args = [q]
        join = "JOIN candidate_fts ON candidate_fts.rowid=v.id"
    if mode == "Topic":
        return []
    if book:
        condition += " AND v.book=?"
        args.append(book)
    if testament:
        names = NAMES[:39] if testament == "OT" else NAMES[39:]
        condition += " AND v.book IN (" + ",".join("?" for _ in names) + ")"
        args.extend(book_id(name) for name in names)
    if not equivalence and mode != "Reference":
        tokens = normalize(query, False).split()
        terms = [" ".join(tokens)] if mode == "Phrase" else tokens
        for term in terms:
            condition += " AND instr(' ' || strict_normalize(v.text) || ' ', ?) > 0"
            args.append(" " + term + " ")
    with sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.create_function("strict_normalize", 1, lambda text: normalize(text, False))
        db.row_factory = sqlite3.Row
        return [
            dict(row)
            for row in db.execute(
                "SELECT v.*,s.url,s.sha256,s.notice FROM candidate_verses v "
                "JOIN candidate_sources s ON s.id=v.source_id "
                + join
                + " WHERE "
                + condition
                + " ORDER BY v.book,v.chapter,v.verse,s.id LIMIT ? OFFSET ?",
                (*args, limit, offset),
            )
        ]


def import_document(db_path: Path, raw_path: Path, url: str, book: str, status: str) -> None:
    """Retain all source blocks even when numbering cannot be safely indexed."""
    raw = raw_path.read_bytes()
    body = re.search(rb"<body\b[^>]*>(.*?)</body\s*>", raw, re.I | re.S)
    if body is None:
        raise ValueError("Missing source BODY")
    parser = _Blocks()
    parser.feed(body[1].decode("utf-8"))
    parser.flush()
    with sqlite3.connect(db_path) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS candidate_documents(book TEXT PRIMARY KEY, url TEXT, sha256 TEXT, text TEXT, status TEXT)"
        )
        db.execute(
            "INSERT OR REPLACE INTO candidate_documents VALUES(?,?,?,?,?)",
            (book, url, hashlib.sha256(raw).hexdigest(), "\n\n".join(parser.blocks), status),
        )


def documents(db_path: Path) -> list[dict[str, Any]]:
    if not db_path.is_file():
        return []
    with sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='candidate_documents'").fetchone():
            return []
        return [dict(row) for row in db.execute("SELECT * FROM candidate_documents ORDER BY book")]
