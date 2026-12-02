"""Retrieval mechanics use controlled vectors; real-model quality is evaluated separately."""

from pathlib import Path
import json

import numpy as np
import pytest

from osi import semantic


class QueryEncoder:
    np = np

    def encode(self, texts, query=False):
        return np.array([[1, 0]], dtype="float32")


def test_meaning_retrieval_without_lexical_overlap_and_filters(tmp_path: Path, monkeypatch):
    destination = tmp_path / "data/private-semantic"
    destination.mkdir(parents=True)
    rows = [
        dict(key="1", edition="en", language="en", book="matthew", text="Release the debt of your neighbor."),
        dict(key="2", edition="am", language="am", book="john", text="ይቅር በሉ።"),
        dict(key="3", edition="en", language="en", book="genesis", text="The horses ran."),
    ]
    manifest = dict(records=rows, revision=semantic.MODEL_REVISION, sources=[], vector_file="vectors.npy")
    (destination / "manifest.json").write_text(json.dumps(manifest))
    np.save(destination / "vectors.npy", np.array([[1, 0], [0.8, 0.6], [0, 1]], dtype="float32"))
    monkeypatch.setattr(semantic, "encoder", lambda _: QueryEncoder())
    monkeypatch.setattr(semantic, "source_signature", lambda _: [])
    semantic._load.cache_clear()
    results, total = semantic.meaning_search(tmp_path, "forgiveness")
    assert total == 3 and results[0]["key"] == "1"
    assert "forgiveness" not in results[0]["text"]
    assert results[0]["similarity"] > results[-1]["similarity"]
    am, total = semantic.meaning_search(tmp_path, "forgiveness", language="am")
    assert total == 1 and am[0]["key"] == "2"
    assert semantic.meaning_search(tmp_path, "forgiveness", book="ruth") == ([], 0)
    page, _ = semantic.meaning_search(tmp_path, "forgiveness", limit=1, offset=1)
    assert page[0]["key"] == "2"
    monkeypatch.setattr(semantic, "source_signature", lambda _: [{"changed": True}])
    with pytest.raises(ValueError, match="Source texts changed"):
        semantic.meaning_search(tmp_path, "forgiveness")


def test_missing_index_does_not_fall_back_to_keyword(tmp_path: Path):
    with pytest.raises(ValueError, match="not ready"):
        semantic.meaning_search(tmp_path, "forgiveness")
