from datetime import datetime, timedelta, timezone

import pytest

from services import settings_service as ss


def test_correct_and_wrong_pin(con):
    ss.set_pin(con, "1234")
    assert ss.verify_pin(con, "1234")
    assert not ss.verify_pin(con, "9999")


def test_no_pin_set(con):
    assert not ss.has_pin(con)
    assert not ss.verify_pin(con, "1234")


def test_pin_must_be_exactly_four_digits(con):
    for pin in ("123", "12345", "12a4", None):
        with pytest.raises(ValueError):
            ss.set_pin(con, pin)


def test_salt_differs_when_pin_is_reset(con):
    ss.set_pin(con, "1234")
    first = ss.get(con, ss.PIN_KEY)
    ss.set_pin(con, "1234")
    second = ss.get(con, ss.PIN_KEY)
    assert first != second
    assert ss.verify_pin(con, "1234")


def test_generic_settings(con):
    assert ss.get(con, "missing", "fallback") == "fallback"
    ss.set(con, "theme", "light")
    assert ss.get(con, "theme") == "light"


def test_language_setting_persists(con):
    ss.set(con, "app_language", "en")
    assert ss.get(con, "app_language", "ur") == "en"


def test_backup_due_logic(con):
    assert ss.backup_is_due(con, days=3)
    now = datetime(2026, 12, 2, tzinfo=timezone.utc)
    ss.set_last_backup_time(con, now - timedelta(days=2))
    assert not ss.backup_is_due(con, days=3, now=now)
    ss.set_last_backup_time(con, now - timedelta(days=3))
    assert ss.backup_is_due(con, days=3, now=now)


def test_about_info_reports_database_size_count_and_backup_time(con, tmp_path, own):
    from conftest import mk
    from services import bilti_service

    bilti_service.create_bilti(con, mk(1, broker=own))
    db_file = tmp_path / "gtm.db"
    db_file.write_bytes(b"database")
    ss.set_last_backup_time(con, datetime(2026, 12, 2, tzinfo=timezone.utc))

    info = ss.get_about_info(con, str(db_file))

    assert info == {
        "db_size": 8,
        "bilti_count": 1,
        "last_backup": "2026-12-02T00:00:00+00:00",
    }


def test_pin_and_backup_validation_edges(con):
    with pytest.raises(ValueError):
        ss.set_pin(con, True)
    ss.set(con, ss.PIN_KEY, "not-a-valid-pin-record")
    assert not ss.verify_pin(con, "1234")
    ss.set(con, ss.PIN_KEY, "pbkdf2_sha256$abc$!!!!$!!!!")
    assert not ss.verify_pin(con, "1234")

    for days in (True, -1):
        with pytest.raises(ValueError):
            ss.backup_is_due(con, days=days)
    ss.set(con, ss.LAST_BACKUP_KEY, "bad-date")
    assert ss.backup_is_due(con, days=3)

    ss.set_last_backup_time(con, "2026-12-02T00:00:00")
    assert ss.backup_is_due(con, days=1, now="2026-12-03T00:00:00+00:00")
    with pytest.raises(ValueError):
        ss.backup_is_due(con, now="bad-now")
