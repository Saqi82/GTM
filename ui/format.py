"""Formatting and parsing helpers for dates and whole-rupee amounts."""

import re
from datetime import datetime

_MONEY_PATTERN = re.compile(r"(?:[0-9]+|[1-9][0-9]{0,2}(?:,[0-9]{3})+)\Z")
_ISO_DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
_DISPLAY_DATE_PATTERN = re.compile(r"[0-9]{2}\.[0-9]{2}\.[0-9]{2}\Z")


def format_money(amount: int) -> str:
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise TypeError("amount must be an integer number of rupees")
    return f"{amount:,}"


def parse_money(value: str) -> int:
    if not isinstance(value, str):
        raise TypeError("money input must be a string")
    normalized = value.strip()
    if not _MONEY_PATTERN.fullmatch(normalized):
        raise ValueError("money input must be a whole rupee amount")
    return int(normalized.replace(",", ""))


def format_date(value: str) -> str:
    if not isinstance(value, str) or not _ISO_DATE_PATTERN.fullmatch(value):
        raise ValueError("date must use YYYY-MM-DD")
    parsed = datetime.strptime(value, "%Y-%m-%d")
    return parsed.strftime("%d.%m.%y")


def parse_date(value: str) -> str:
    if not isinstance(value, str) or not _DISPLAY_DATE_PATTERN.fullmatch(value):
        raise ValueError("date must use DD.MM.YY")
    parsed = datetime.strptime(value, "%d.%m.%y")
    if parsed.strftime("%d.%m.%y") != value:
        raise ValueError("date must use DD.MM.YY")
    return parsed.strftime("%Y-%m-%d")
