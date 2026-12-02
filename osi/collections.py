import sqlite3
from typing import Any
from .search import SELECT


def save(db: sqlite3.Connection, name: str, verse_id: int) -> None:
    if not name.strip():
        raise ValueError("Collection name is required")
    with db:
        db.execute("INSERT OR IGNORE INTO collections(name) VALUES(?)", (name.strip(),))
        db.execute(
            "INSERT OR IGNORE INTO collection_items VALUES((SELECT id FROM collections WHERE name=?),?)",
            (name.strip(), verse_id),
        )


def load(db: sqlite3.Connection, name: str) -> list[dict[str, Any]]:
    return [
        dict(r)
        for r in db.execute(
            SELECT
            + " JOIN collection_items ci ON ci.verse_id=v.id JOIN collections c ON c.id=ci.collection_id WHERE c.name=? ORDER BY b.rowid,v.chapter,v.verse",
            (name,),
        )
    ]


def export(rows: list[dict[str, Any]], markdown: bool = False) -> str:
    chunks = []
    for r in rows:
        label = f"{r['book_name']} {r['chapter']}:{r['verse']} ({r['translation']})"
        if r["segment"]:
            label += f" [segment {r['segment']}]"
        chunks.append(
            (f"### {label}" if markdown else label)
            + f"\n{r['text']}\nSource: {r['source_url']} | {r['license']} | SHA256: {r['sha256']}"
            + ("\nTEST FIXTURE — NOT SCRIPTURE" if r["is_fixture"] else "")
        )
    return "\n\n".join(chunks)
