"""Offline multilingual meaning retrieval. Scores are rankings, not relevance probabilities."""

from __future__ import annotations

from functools import lru_cache
import hashlib
import importlib
import json
from pathlib import Path
import sqlite3
from typing import Any, Callable

from .catalog import NAMES, book_id

MODEL_REVISION = "73908c3438cf03b6a01bcb9611d62b23d0726f08"
MODEL_NAME = "minishlab/potion-multilingual-128M (Model2Vec static multilingual embeddings)"


class Encoder:
    def __init__(self, model_dir: Path):
        try:
            module = importlib.import_module("model2vec")
            self.np = importlib.import_module("numpy")
        except ImportError as error:
            raise ValueError(
                "Meaning search needs the optional local semantic runtime. Run the setup instructions."
            ) from error
        marker = model_dir / "manifest.json"
        if not marker.is_file():
            raise ValueError("Local meaning model is not prepared. Run scripts.setup_semantic once.")
        manifest = json.loads(marker.read_text())
        if manifest["revision"] != MODEL_REVISION:
            raise ValueError("Unexpected semantic model revision")
        for filename, digest in manifest["sha256"].items():
            if hashlib.sha256((model_dir / filename).read_bytes()).hexdigest() != digest:
                raise ValueError("Semantic model integrity check failed: " + filename)
        # A local directory is passed explicitly; no model-hub calls during search.
        self.model = module.StaticModel.from_pretrained(str(model_dir))

    def encode(self, texts: list[str], query: bool = False) -> Any:
        # This static model uses the same encoder for documents and queries; no E5 prefixes.
        vectors = self.np.asarray(
            self.model.encode(texts, max_length=None, use_multiprocessing=False), dtype="float32"
        )
        vectors /= self.np.linalg.norm(vectors, axis=1, keepdims=True).clip(min=1e-12)
        return vectors


@lru_cache(maxsize=1)
def encoder(model_dir: str) -> Encoder:
    return Encoder(Path(model_dir))


def corpus(root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    main = root / "data/osi.sqlite"
    if main.is_file():
        with sqlite3.connect(main.resolve().as_uri() + "?mode=ro", uri=True) as db:
            db.row_factory = sqlite3.Row
            for row in db.execute(
                "SELECT v.*,t.name,t.language,s.url,s.sha256,s.license,s.provenance FROM verses v JOIN translations t ON t.id=v.translation_id JOIN sources s ON s.id=t.source_id WHERE t.is_fixture=0 ORDER BY v.id"
            ):
                r = dict(row)
                if not r["text"].strip():
                    continue
                rows.append(
                    dict(
                        key="catalog-" + str(r["id"]),
                        edition=r["translation_id"],
                        edition_name=r["name"],
                        language=r["language"],
                        book=r["book_id"],
                        chapter=r["chapter"],
                        verse=r["verse"],
                        verse_end=r["verse"],
                        text=r["text"],
                        url=r["url"],
                        sha256=r["sha256"],
                        notice=r["license"] + " · " + r["provenance"],
                    )
                )
    for edition, name, filename in [
        ("private-bibleorg", "Amharic — Bible.org / Interlitt", "bibleorg.sqlite"),
        ("private-wazema", "Amharic — Wazéma", "candidates.sqlite"),
    ]:
        path = root / "data/private-archive" / filename
        if not path.is_file():
            continue
        with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
            db.row_factory = sqlite3.Row
            for row in db.execute(
                "SELECT v.*,s.url,s.sha256,s.notice FROM candidate_verses v JOIN candidate_sources s ON s.id=v.source_id ORDER BY v.id"
            ):
                r = dict(row)
                rows.append(
                    dict(
                        key=edition + "-" + str(r["id"]),
                        edition=edition,
                        edition_name=name,
                        language="am",
                        book=r["book"],
                        chapter=r["chapter"],
                        verse=r["verse"],
                        verse_end=r["verse_end"],
                        text=r["text"],
                        url=r["url"],
                        sha256=r["sha256"],
                        notice=r["notice"],
                    )
                )
    return rows


def fingerprint(rows: list[dict[str, Any]]) -> str:
    return hashlib.sha256(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def source_signature(root: Path) -> list[dict[str, Any]]:
    signatures: list[dict[str, Any]] = []
    for filename, private in [
        ("data/osi.sqlite", False),
        ("data/private-archive/bibleorg.sqlite", True),
        ("data/private-archive/candidates.sqlite", True),
    ]:
        path = root / filename
        if not path.is_file():
            continue
        with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
            if private:
                sources = db.execute("SELECT id,sha256 FROM candidate_sources ORDER BY id").fetchall()
                count = db.execute("SELECT count(*) FROM candidate_verses").fetchone()[0]
            else:
                sources = db.execute(
                    "SELECT s.id,s.sha256 FROM sources s JOIN translations t ON t.source_id=s.id WHERE t.is_fixture=0 ORDER BY s.id"
                ).fetchall()
                count = db.execute(
                    "SELECT count(*) FROM verses v JOIN translations t ON t.id=v.translation_id WHERE t.is_fixture=0"
                ).fetchone()[0]
            signatures.append(dict(path=filename, sources=[list(s) for s in sources], count=count))
    return signatures


def build_index(root: Path, progress: Callable[[str], None] = print, batch_size: int = 512) -> int:
    np = importlib.import_module("numpy")
    sources_before = source_signature(root)
    rows = corpus(root)
    if not rows:
        raise ValueError("No non-fixture source passages are available to index")
    model = encoder(str((root / "data/models/potion-multilingual").resolve()))
    destination = root / "data/private-semantic"
    destination.mkdir(parents=True, exist_ok=True)
    identity = MODEL_REVISION + ":" + fingerprint(rows)
    checkpoint = destination / "checkpoint-potion.sqlite"
    with sqlite3.connect(checkpoint) as db:
        db.execute("CREATE TABLE IF NOT EXISTS identity(value TEXT PRIMARY KEY)")
        db.execute("CREATE TABLE IF NOT EXISTS vectors(position INTEGER PRIMARY KEY,vector BLOB)")
        old = db.execute("SELECT value FROM identity").fetchone()
        if old and old[0] != identity:
            raise ValueError("Corpus changed; move the old semantic checkpoint before rebuilding")
        db.execute("INSERT OR IGNORE INTO identity VALUES(?)", (identity,))
        db.commit()
        start = db.execute("SELECT count(*) FROM vectors").fetchone()[0]
        for offset in range(start, len(rows), batch_size):
            batch = rows[offset : offset + batch_size]
            vectors = model.encode([r["text"] for r in batch])
            with db:
                db.executemany(
                    "INSERT INTO vectors VALUES(?,?)",
                    [(offset + i, v.tobytes()) for i, v in enumerate(vectors)],
                )
            if offset % (batch_size * 20) == 0:
                progress(f"Encoded {min(offset + len(batch), len(rows))}/{len(rows)} passages")
        vectors = np.stack(
            [
                np.frombuffer(row[0], dtype="float32")
                for row in db.execute("SELECT vector FROM vectors ORDER BY position")
            ]
        )
    if sources_before != source_signature(root):
        raise ValueError("Sources changed during indexing; rebuild against a stable corpus")
    np.save(destination / "vectors.pending.npy", vectors)
    vector_file = "vectors-" + hashlib.sha256(identity.encode()).hexdigest()[:16] + ".npy"
    (destination / "vectors.pending.npy").replace(destination / vector_file)
    # Manifest is published last so readers never see a partially built initial index.
    manifest = dict(
        vector_file=vector_file,
        model=MODEL_NAME,
        revision=MODEL_REVISION,
        corpus_sha256=identity,
        max_tokens=None,
        sources=source_signature(root),
        passages=len(rows),
        records=rows,
    )
    temporary = destination / "manifest.pending.json"
    temporary.write_text(json.dumps(manifest, ensure_ascii=False))
    temporary.replace(destination / "manifest.json")
    return len(rows)


@lru_cache(maxsize=1)
def _load(directory: str, modified: int) -> tuple[dict[str, Any], Any]:
    np = importlib.import_module("numpy")
    path = Path(directory)
    manifest = json.loads((path / "manifest.json").read_text())
    vectors = np.load(path / manifest["vector_file"], mmap_mode="r")
    if len(vectors) != len(manifest["records"]):
        raise ValueError("Semantic index is incomplete; rebuild it")
    return manifest, vectors


def meaning_search(
    root: Path,
    query: str,
    edition: str | None = None,
    language: str | None = None,
    book: str | None = None,
    testament: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    if not query.strip():
        return [], 0
    path = root / "data/private-semantic"
    marker = path / "manifest.json"
    if not marker.is_file():
        raise ValueError(
            "Meaning search index is not ready. Run python -m scripts.build_semantic after model setup."
        )
    manifest, vectors = _load(str(path.resolve()), marker.stat().st_mtime_ns)
    if manifest["revision"] != MODEL_REVISION:
        raise ValueError("Semantic index model mismatch; rebuild the index")
    if manifest.get("sources") != source_signature(root):
        raise ValueError("Source texts changed since this meaning index was built. Rebuild before searching.")
    allowed = {book_id(n) for n in (NAMES[:39] if testament == "OT" else NAMES[39:])} if testament else None
    positions = [
        i
        for i, r in enumerate(manifest["records"])
        if (not edition or r["edition"] == edition)
        and (not language or r["language"] == language)
        and (not book or r["book"] == book)
        and (allowed is None or r["book"] in allowed)
    ]
    if not positions:
        return [], 0
    model = encoder(str((root / "data/models/potion-multilingual").resolve()))
    vector = model.encode([query], query=True)[0]
    scores = vectors[positions] @ vector
    order = model.np.argsort(-scores, kind="stable")[offset : offset + limit]
    results = [
        dict(
            manifest["records"][positions[int(i)]],
            similarity=float(scores[i]),
            reason="Multilingual semantic similarity; possible thematic relationship, pending human review",
        )
        for i in order
    ]
    return results, len(positions)


def meaning_context(root: Path, key: str) -> list[dict[str, Any]]:
    """Adjacent source passages within the same edition and chapter, without alignment guesses."""
    path = root / "data/private-semantic"
    marker = path / "manifest.json"
    manifest, _ = _load(str(path.resolve()), marker.stat().st_mtime_ns)
    records = manifest["records"]
    position = next(i for i, r in enumerate(records) if r["key"] == key)
    selected = records[position]
    return [
        r
        for r in records[max(0, position - 2) : position + 3]
        if (r["edition"], r["book"], r["chapter"])
        == (selected["edition"], selected["book"], selected["chapter"])
    ]
