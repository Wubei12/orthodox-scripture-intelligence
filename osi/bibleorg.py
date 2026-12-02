"""Offline import of a user-supplied Bible.org archive; never execute archive content."""

from __future__ import annotations

import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path
import re
import sqlite3
from typing import Any
from zipfile import ZipFile

from .candidates import SCHEMA
from .catalog import NAMES, book_id
from .normalize import normalize

CODES = "gen exo lev num deu jos jdg rut 1sa 2sa 1ki 2ki 1ch 2ch ezr neh est job psa pro ecc sos isa jer lam eze dan hos joe amo oba jon mic nah hab zep hag zec mal mat mar luk joh act rom 1co 2co gal eph php col 1th 2th 1ti 2ti tit phi heb jam 1pe 2pe 1jo 2jo 3jo jud rev".split()
MAPPING = dict(zip(CODES, (book_id(n) for n in NAMES), strict=True))
BASE = "https://bible.org/sites/bible.org/resources/foreign/amharic/"
NOTICE = (
    "Bible.org / Interlitt Amharic edition. Publisher online introduction identifies Ethiopian Bible Society copyright "
    "and permits personal-use downloads; additional permissions must be obtained from the Society. "
    "Local personal-study copy; not MIT-licensed Scripture. Transcription and versification unreviewed; "
    "no cross-edition alignment or complete Orthodox canon coverage is asserted."
)


class Paragraphs(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.paragraphs: list[str] = []
        self.parts: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "p":
            if self.parts is not None:
                self.paragraphs.append("".join(self.parts))
            self.parts = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "p" and self.parts is not None:
            self.paragraphs.append("".join(self.parts))
            self.parts = None

    def handle_data(self, data: str) -> None:
        if self.parts is not None:
            self.parts.append(data)


def parse_chapter(raw: bytes) -> tuple[list[dict[str, Any]], list[str]]:
    # This archive explicitly declares ISO-8859-1; Amharic is represented by HTML entities.
    parser = Paragraphs()
    parser.feed(raw.decode("iso-8859-1"))
    if parser.parts is not None:
        parser.paragraphs.append("".join(parser.parts))
    rows: list[dict[str, Any]] = []
    issues: list[str] = []
    previous = 0
    for paragraph in parser.paragraphs:
        match = re.match(r"^\s*v?(\d+)(?:\s*[-–]\s*(\d+))?(?:፤|[ \t]+)(.*)$", paragraph, re.S)
        if not match:
            if paragraph.strip():
                issues.append("Unnumbered paragraph retained in source reader")
            continue
        start, end = int(match[1]), int(match[2] or match[1])
        if start <= previous or end < start:
            raise ValueError(f"Duplicate/reversed verse labels: {start}-{end}")
        if start != previous + 1:
            issues.append(f"Numbering gap before {start}")
        text = match[3]
        if not text.strip() or "\ufffd" in text:
            if not text.strip():
                issues.append(f"Empty standalone label {start} retained in source reader")
                continue
            raise ValueError(f"Corrupt verse {start}")
        rows.append({"verse": start, "verse_end": end, "text": text})
        previous = end
    if not rows:
        raise ValueError("No numbered verse paragraphs")
    return rows, issues


def import_archive(archive: Path, target: Path) -> dict[str, Any]:
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    target.parent.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {"archive_sha256": digest, "notice": NOTICE, "books": [], "errors": []}
    with ZipFile(archive) as source, sqlite3.connect(target) as db:
        members = source.infolist()
        if len(members) > 5000 or sum(m.file_size for m in members) > 100_000_000:
            raise ValueError("Unexpected archive size")
        if len({m.filename for m in members}) != len(members):
            raise ValueError("Duplicate ZIP members")
        db.executescript(SCHEMA)
        db.execute("CREATE TABLE IF NOT EXISTS archive_identity(sha256 TEXT PRIMARY KEY, notice TEXT)")
        old = db.execute("SELECT sha256 FROM archive_identity").fetchone()
        if old:
            if old[0] != digest:
                raise ValueError("Changed archive requires a new database")
            return {"archive_sha256": digest, "already_imported": True}
        db.execute(
            "CREATE TABLE IF NOT EXISTS candidate_documents(book TEXT PRIMARY KEY,url TEXT,sha256 TEXT,text TEXT,status TEXT)"
        )
        for code, book in MAPPING.items():
            chapters = sorted(
                (int(m[1]), n)
                for n in source.namelist()
                if (m := re.fullmatch(re.escape(code) + r"-(\d+)\.htm", n))
            )
            if not chapters or [c for c, _ in chapters] != list(range(1, len(chapters) + 1)):
                raise ValueError(f"Missing/nonconsecutive chapters for {book}")
            count = 0
            issues: list[str] = []
            blocks: list[str] = []
            for chapter, filename in chapters:
                raw = source.read(filename)
                parser = Paragraphs()
                parser.feed(raw.decode("iso-8859-1"))
                blocks.append(f"ምዕራፍ {chapter}\n" + "\n\n".join(parser.paragraphs))
                try:
                    rows, chapter_issues = parse_chapter(raw)
                except ValueError as error:
                    report["errors"].append({"book": book, "chapter": chapter, "issue": str(error)})
                    issues.append(f"{chapter}: {error}; reader only")
                    continue
                issues.extend(f"{chapter}: {issue}" for issue in chapter_issues)
                sid = "bibleorg-" + filename + "-" + hashlib.sha256(raw).hexdigest()[:16]
                db.execute(
                    "INSERT INTO candidate_sources VALUES(?,?,?,?)",
                    (sid, BASE + filename, hashlib.sha256(raw).hexdigest(), NOTICE),
                )
                db.executemany(
                    "INSERT INTO candidate_verses(source_id,book,chapter,verse,verse_end,text,normalized) VALUES(?,?,?,?,?,?,?)",
                    [
                        (sid, book, chapter, r["verse"], r["verse_end"], r["text"], normalize(r["text"]))
                        for r in rows
                    ],
                )
                count += len(rows)
            status = "Unreviewed local personal-study edition. " + (
                "; ".join(issues)
                if issues
                else "Numbering structurally consecutive; textual accuracy unreviewed."
            )
            db.execute(
                "INSERT INTO candidate_documents VALUES(?,?,?,?,?)",
                (book, BASE + code + "_toc.htm", digest, "\n\n".join(blocks), status),
            )
            report["books"].append(
                {"book": book, "chapters": len(chapters), "indexed_passages": count, "issues": issues}
            )
        db.execute("INSERT INTO archive_identity VALUES(?,?)", (digest, NOTICE))
        # Preserve publisher notice inside the private database without executing HTML.
        db.execute("CREATE TABLE publisher_notice(filename TEXT PRIMARY KEY,raw_html BLOB)")
        db.execute("INSERT INTO publisher_notice VALUES(?,?)", ("intro.htm", source.read("intro.htm")))
    target.with_suffix(".coverage.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    return report
