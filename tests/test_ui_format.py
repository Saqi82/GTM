import pytest

from ui.format import format_date, format_money, parse_date, parse_money


def test_money_format_and_parser_use_whole_rupees():
    assert format_money(58000) == "58,000"
    assert parse_money("58,000") == 58000
    assert parse_money(" 0058 ") == 58
    with pytest.raises(ValueError):
        parse_money("58.50")
    with pytest.raises(ValueError):
        parse_money("58,00")
    with pytest.raises(TypeError):
        format_money(58.5)


def test_date_format_and_parser_round_trip():
    assert format_date("2026-12-02") == "02.12.26"
    assert parse_date("02.12.26") == "2026-12-02"
    with pytest.raises(ValueError):
        format_date("2026-02-30")
    with pytest.raises(ValueError):
        parse_date("2.12.26")
    with pytest.raises(ValueError):
        parse_date("31.02.26")
