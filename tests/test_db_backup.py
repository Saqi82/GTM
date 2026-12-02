import os, sqlite3, pytest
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
