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


def test_backup_due_logic(con):
    assert ss.backup_is_due(con, days=3)
    now = datetime(2026, 12, 2, tzinfo=timezone.utc)
    ss.set_last_backup_time(con, now - timedelta(days=2))
    assert not ss.backup_is_due(con, days=3, now=now)
    ss.set_last_backup_time(con, now - timedelta(days=3))
    assert ss.backup_is_due(con, days=3, now=now)
