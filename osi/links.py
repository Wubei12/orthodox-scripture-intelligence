"""Import explicitly reviewed edges; coordinates are never inferred across editions."""

import hashlib
import sqlite3
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class Endpoint(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    translation: str
    book: str
    chapter: int = Field(gt=0)
    verse: int = Field(gt=0)
    segment: str = ""


class Link(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    origin: Endpoint
    target: Endpoint


class ReviewedLinks(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    kind: Literal["mapping", "cross-reference"]
    source_url: str
    license: str
    permission: Literal["public-domain", "redistribution-permitted", "fixture"]
    reviewed_by: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    status: Literal["verified", "pending"]
    links: list[Link]


def import_links(db: sqlite3.Connection, path: Path) -> int:
    raw = path.read_bytes()
    data = ReviewedLinks.model_validate_json(raw)
    digest = hashlib.sha256(raw).hexdigest()
    existing = db.execute("SELECT sha256 FROM sources WHERE id=?", (data.id,)).fetchone()
    if existing:
        if existing[0] == digest:
            return 0
        raise ValueError("Source ID already exists with different content")

    def resolve(endpoint: Endpoint) -> int:
        rows = db.execute(
            "SELECT id,text FROM verses WHERE translation_id=? AND book_id=? AND chapter=? AND verse=? AND segment=?",
            (endpoint.translation, endpoint.book, endpoint.chapter, endpoint.verse, endpoint.segment),
        ).fetchall()
        if len(rows) != 1 or not rows[0][1].strip():
            raise ValueError("Link endpoint is missing or ambiguous; specify exact edition and segment")
        return int(rows[0][0])

    pairs = [(resolve(link.origin), resolve(link.target)) for link in data.links]
    if len(set(pairs)) != len(pairs):
        raise ValueError("Duplicate relationship")
    table = "verse_mappings" if data.kind == "mapping" else "cross_references"
    for origin, target in pairs:
        if db.execute(f"SELECT 1 FROM {table} WHERE from_id=? AND to_id=?", (origin, target)).fetchone():
            raise ValueError("Relationship already exists; review the existing source instead of overwriting")
    with db:
        db.execute(
            "INSERT INTO sources VALUES(?,?,?,?,?)",
            (
                data.id,
                data.source_url,
                data.license,
                digest,
                f"Reviewed by {data.reviewed_by}: {data.explanation}",
            ),
        )
        db.executemany(
            f"INSERT INTO {table} VALUES(?,?,?,?)", [(a, b, data.id, data.status) for a, b in pairs]
        )
    return len(pairs)
