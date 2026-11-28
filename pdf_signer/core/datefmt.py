import re
from datetime import date

PRESETS = ("iso", "dmy", "mdy", "long_ru", "long_en")
_MONTHS = {
    "ru": "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split(),
    "en": "January February March April May June July August September October November December".split(),
}
_TOKENS = re.compile(r"YYYY|ГГГГ|MMMM|ММММ|YY|ГГ|MM|ММ|DD|ДД")


def validate_pattern(pattern: str) -> bool:
    return 1 <= len(pattern) <= 40 and bool(_TOKENS.search(pattern))


def format_date(day: date, fmt: str, language: str) -> str:
    y, m, d = day.year, day.month, day.day
    match fmt:
        case "dmy":
            return f"{d:02}.{m:02}.{y:04}"
        case "mdy":
            return f"{m:02}/{d:02}/{y:04}"
        case "long_ru":
            return f"{d} {_MONTHS['ru'][m - 1]} {y}"
        case "long_en":
            return f"{_MONTHS['en'][m - 1]} {d}, {y}"
    pattern = fmt.removeprefix("custom:")
    if not fmt.startswith("custom:") or not validate_pattern(pattern):
        return day.isoformat()
    values = {
        "YYYY": f"{y:04}", "YY": f"{y % 100:02}", "MM": f"{m:02}", "DD": f"{d:02}",
        "MMMM": _MONTHS.get(language, _MONTHS["en"])[m - 1],
    }
    latin = str.maketrans("ГМД", "YMD")
    return _TOKENS.sub(lambda match: values[match[0].translate(latin)], pattern)
