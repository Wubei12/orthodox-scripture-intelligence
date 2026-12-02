import hashlib
import json
import logging
import sqlite3
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .catalog import NAMES, EXTRA, book_id
from .normalize import normalize


class Verse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    book: str
    chapter: int = Field(gt=0)
    verse: int = Field(gt=0)
    segment: str = ""
    text: str = Field(min_length=1)
    fragments: list[str] = Field(default_factory=list)


class Dataset(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    name: str
    language: str
    versification: str
    source_url: str
    license: str
    permission: Literal["public-domain", "redistribution-permitted", "fixture"]
    provenance: str
    verses: list[Verse]


def import_json(db: sqlite3.Connection, path: Path) -> int:
    raw = path.read_bytes()
    data = Dataset.model_validate_json(raw)
    digest = hashlib.sha256(raw).hexdigest()
    known = {book_id(n) for n in NAMES + EXTRA}
    if any(v.book not in known for v in data.verses):
        raise ValueError("Unmapped book; explicit canonical mapping required")
    if any(v.fragments and "".join(v.fragments) != v.text for v in data.verses):
        raise ValueError("Verse text differs from its original fragments")
    identities = [(v.book, v.chapter, v.verse, v.segment) for v in data.verses]
    if len(set(identities)) != len(identities):
        raise ValueError("Duplicate verse coordinates")
    old = db.execute("SELECT sha256 FROM sources WHERE id=?", (data.id,)).fetchone()
    if old:
        if old[0] == digest:
            return 0
        raise ValueError("Edition already exists with different content; use a new edition ID")
    with db:
        db.execute(
            "INSERT OR IGNORE INTO canons VALUES('eotc','Ethiopian Orthodox target canon','enumeration pending theological review')"
        )
        for i, name in enumerate(NAMES + EXTRA):
            bid = book_id(name)
            status = "working inventory" if name in NAMES else "uncertain grouping/order"
            db.execute(
                "INSERT OR IGNORE INTO books VALUES(?,?,?,?)",
                (bid, name, "NT" if name in NAMES[39:] or name in EXTRA[11:] else "OT", status),
            )
            db.execute("INSERT OR IGNORE INTO canon_books VALUES('eotc',?,?,?)", (bid, i + 1, status))
        db.execute(
            "INSERT INTO sources VALUES(?,?,?,?,?)",
            (data.id, data.source_url, data.license, digest, data.provenance),
        )
        db.execute("INSERT OR IGNORE INTO versifications VALUES(?,?)", (data.versification, data.provenance))
        db.execute(
            "INSERT INTO translations VALUES(?,?,?,?,?,?)",
            (
                data.id,
                data.name,
                data.language,
                data.versification,
                data.id,
                int(data.permission == "fixture"),
            ),
        )
        db.executemany(
            "INSERT INTO verses(translation_id,book_id,chapter,verse,segment,text,normalized,normalized_strict) VALUES(?,?,?,?,?,?,?,?)",
            [
                (
                    data.id,
                    v.book,
                    v.chapter,
                    v.verse,
                    v.segment,
                    v.text,
                    normalize(v.text),
                    normalize(v.text, False),
                )
                for v in data.verses
            ],
        )
        for v in data.verses:
            if v.fragments:
                row = db.execute(
                    "SELECT id FROM verses WHERE translation_id=? AND book_id=? AND chapter=? AND verse=? AND segment=?",
                    (data.id, v.book, v.chapter, v.verse, v.segment),
                ).fetchone()
                db.executemany(
                    "INSERT INTO verse_segments VALUES(?,?,?)",
                    [(row[0], i + 1, text) for i, text in enumerate(v.fragments)],
                )
    logging.info(
        "import_complete %s", json.dumps({"edition": data.id, "verses": len(data.verses), "sha256": digest})
    )
    return len(data.verses)
