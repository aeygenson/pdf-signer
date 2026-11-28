"""Format dates for document overlays."""

import re
from datetime import date

PRESETS = ("iso", "dmy", "mdy", "long_ru", "long_en")
_MONTHS = {
    "ru": [
        "января",
        "февраля",
        "марта",
        "апреля",
        "мая",
        "июня",
        "июля",
        "августа",
        "сентября",
        "октября",
        "ноября",
        "декабря",
    ],
    "en": [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ],
}
_TOKENS = re.compile(r"YYYY|ГГГГ|MMMM|ММММ|YY|ГГ|MM|ММ|DD|ДД")  # noqa: RUF001  # PY-PRJ-3: Accept Cyrillic date tokens.


def validate_pattern(pattern: str) -> bool:
    """Return whether the custom pattern contains at least one date token."""
    return 1 <= len(pattern) <= 40 and bool(_TOKENS.search(pattern))


def format_date(day: date, fmt: str, language: str | None) -> str:
    """Format a day using a preset or a validated custom pattern."""
    year, month, day_number = day.year, day.month, day.day
    match fmt:
        case "dmy":
            return f"{day_number:02}.{month:02}.{year:04}"
        case "mdy":
            return f"{month:02}/{day_number:02}/{year:04}"
        case "long_ru":
            return f"{day_number} {_MONTHS['ru'][month - 1]} {year}"
        case "long_en":
            return f"{_MONTHS['en'][month - 1]} {day_number}, {year}"
    pattern = fmt.removeprefix("custom:")
    if not fmt.startswith("custom:") or not validate_pattern(pattern):
        return day.isoformat()
    values = {
        "YYYY": f"{year:04}",
        "YY": f"{year % 100:02}",
        "MM": f"{month:02}",
        "DD": f"{day_number:02}",
        "MMMM": _MONTHS.get(language or "en", _MONTHS["en"])[month - 1],
    }
    latin = str.maketrans("ГМД", "YMD")
    return _TOKENS.sub(lambda match: values[match[0].translate(latin)], pattern)
