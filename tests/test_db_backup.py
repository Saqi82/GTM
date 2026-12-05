import os, sqlite3, pytest
from datetime import datetime, timezone
import db
from conftest import mk
from services import bilti_service as bs, backup_service as bk


def test_schema_version_and_fk(con):
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.LATEST_VERSION
    assert con.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO payment(bilti_id,amount,date,direction) VALUES(999,1,'2023-01-01','to_driver')")


def test_migrate_is_idempotent(tmp_path):
    p = str(tmp_path / "a.db")
    c = db.connect(p); c.close()
    c = db.connect(p)
    assert c.execute("PRAGMA user_version").fetchone()[0] == db.LATEST_VERSION


def test_v2_migration_allows_duplicate_numbers_and_preserves_payments(tmp_path):
    p = str(tmp_path / "legacy.db")
    legacy = sqlite3.connect(p)
    legacy.executescript(db.SCHEMA_V1)
    legacy.execute("INSERT INTO broker(name,is_own) VALUES('Apna Adda',1)")
    legacy.execute(
        "INSERT INTO bilti(bilti_no,date,broker_id) VALUES(7,'2026-12-01',1)"
    )
    legacy.execute(
        "INSERT INTO payment(bilti_id,amount,date,direction) "
        "VALUES(1,10,'2026-12-01','from_party')"
    )
    legacy.execute("PRAGMA user_version=1")
    legacy.commit()
    legacy.close()

    con = db.connect(p)
    assert con.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    assert con.execute("SELECT COUNT(*) FROM payment WHERE bilti_id=1").fetchone()[0] == 1
    bs.create_bilti(con, mk(7))
    assert con.execute("SELECT COUNT(*) FROM bilti WHERE bilti_no=7").fetchone()[0] == 2
    con.close()


def test_own_broker_once(con):
    assert db.ensure_own_broker(con) == db.ensure_own_broker(con)


def test_db_path_uses_env(monkeypatch, tmp_path):
    monkeypatch.setenv("FLET_APP_STORAGE_DATA", str(tmp_path / "data"))
    assert db.get_db_path() == str(tmp_path / "data" / "gtm.db")


def test_backup_restore_roundtrip(tmp_path):
    live = str(tmp_path / "live.db")
    c = db.connect(live)
    bs.create_bilti(c, mk(1)); bs.create_bilti(c, mk(2))
    bpath = bk.backup(c, str(tmp_path / bk.backup_filename()))
    bs.create_bilti(c, mk(3))            # change after backup
    c.close()
    safety = bk.restore(live, bpath, str(tmp_path / "safety"))
    assert os.path.exists(safety)
    c2 = db.connect(live)
    assert len(bs.search(c2)) == 2       # back to the backed-up state
    c2.close()
    assert len(bs.search(db.connect(safety))) == 3   # safety copy kept the newer data


def test_backup_bytes_are_a_valid_gtm_database(tmp_path, con, own):
    bs.create_bilti(con, mk(1, broker=own))
    last_backup = datetime(2026, 12, 2, tzinfo=timezone.utc)
    data = bk.backup_bytes(con, last_backup)
    path = tmp_path / "backup.db"
    path.write_bytes(data)

    bk.validate_backup(str(path))
    restored = db.connect(str(path))
    assert len(bs.search(restored)) == 1
    assert restored.execute(
        "SELECT value FROM settings WHERE key='last_backup_time'"
    ).fetchone()["value"] == last_backup.isoformat()
    restored.close()


def test_restore_rejects_garbage(tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"this is not sqlite")
    with pytest.raises(ValueError):
        bk.validate_backup(str(bad))
    other = tmp_path / "other.db"
    c = sqlite3.connect(other); c.execute("CREATE TABLE x(a)"); c.commit(); c.close()
    with pytest.raises(ValueError):
        bk.validate_backup(str(other))


def test_restore_rejects_newer_version(tmp_path):
    p = str(tmp_path / "n.db")
    c = db.connect(p); c.execute(f"PRAGMA user_version={db.LATEST_VERSION + 1}"); c.close()
    with pytest.raises(ValueError):
        bk.validate_backup(p)
