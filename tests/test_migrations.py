import sqlite3
import pytest
from osi.db import connect


def test_schema_reopen_and_foreign_keys(tmp_path):
    path = tmp_path / "schema.sqlite"
    db = connect(path)
    assert db.execute("PRAGMA user_version").fetchone()[0] == 1
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO collection_items VALUES(999,999)")
    db.close()
    db = connect(path)
    assert db.execute("SELECT version FROM migrations").fetchall()[0][0] == 1
    db.close()


def test_newer_schema_rejected(tmp_path):
    path = tmp_path / "future.sqlite"
    db = sqlite3.connect(path)
    db.execute("PRAGMA user_version=2")
    db.close()
    with pytest.raises(ValueError, match="newer"):
        connect(path)
