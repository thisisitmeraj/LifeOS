import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from app import config


def test_intake_upgrade_index_rollback_and_downgrade(tmp_path, monkeypatch):
    database = tmp_path / "intake.db"
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite:///{database.as_posix()}")
    migrations = Config()
    migrations.set_main_option("script_location", str(Path(__file__).parents[1] / "migrations"))
    command.upgrade(migrations, "031201000001")
    with closing(sqlite3.connect(database)) as db:
        db.execute(
            "INSERT INTO area (name, type, color, active) VALUES ('Keep', 'personal', '#336699', 1)"
        )
        db.commit()

    command.upgrade(migrations, "head")
    command.check(migrations)
    with closing(sqlite3.connect(database)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("INSERT INTO source (type, display_name) VALUES ('pasted', 'Paste')")
        assert db.execute("SELECT allow_external_ai FROM source").fetchone() == (0,)
        insert = (
            "INSERT INTO source_item (source_id, content_hash, title, raw_path, mime) "
            "VALUES (1, ?, 'Sample', 'sample.txt', 'text/plain')"
        )
        db.execute(insert, ("a" * 64,))
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            db.execute(insert, ("a" * 64,))
        db.execute(
            "INSERT INTO document (source_item_id, extracted_text, extraction_method) "
            "VALUES (1, 'original', 'native')"
        )
        db.execute(
            "INSERT INTO document_chunk (document_id, ordinal, text, locator) "
            """VALUES (1, 0, 'original', '{"start_line":1,"end_line":1}')"""
        )
        db.commit()

        def matches(term):
            return db.execute(
                "SELECT rowid FROM document_chunk_fts WHERE document_chunk_fts MATCH ?", (term,)
            ).fetchall()

        assert matches("original") == [(1,)]
        db.execute("UPDATE document_chunk SET text='replacement'")
        assert matches("original") == []
        assert matches("replacement") == [(1,)]
        db.rollback()
        assert matches("original") == [(1,)]
        assert matches("replacement") == []
        db.execute("DELETE FROM document")
        assert matches("original") == []
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        db.commit()

    command.downgrade(migrations, "031201000001")
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT name FROM area").fetchall() == [("Keep",)]
        assert (
            db.execute(
                "SELECT name FROM sqlite_master WHERE name LIKE 'document%' OR name LIKE 'source%'"
            ).fetchall()
            == []
        )
