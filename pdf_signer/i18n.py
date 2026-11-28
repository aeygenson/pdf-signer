"""Select and format translated application strings."""

import logging

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QObject, QTranslator, Signal

from .strings import en, ru

log = logging.getLogger(__name__)
TABLES = {"ru": ru.STRINGS, "en": en.STRINGS}


class Translator(QObject):
    """Track the current language and notify Qt widgets of language changes."""

    qt_catalog: QTranslator | None
    changed = Signal()
    language = "en"


translator = Translator()
translator.qt_catalog = None


def tr(key: str, **fmt: object) -> str:
    """Translate a key and substitute its named format arguments."""
    table = TABLES[translator.language]
    if key not in table:
        log.warning("Missing translation: %s", key)
    return table.get(key, en.STRINGS.get(key, key)).format(**fmt)


def set_language(lang: str) -> None:
    """Select the language and update the corresponding Qt catalog."""
    if lang not in TABLES:
        raise ValueError("Unsupported language")
    app = QCoreApplication.instance()
    if app is not None:
        if translator.qt_catalog is not None:
            app.removeTranslator(translator.qt_catalog)
            translator.qt_catalog = None
        if lang == "ru":
            catalog = QTranslator()
            folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
            if catalog.load("qtbase_ru", folder):
                app.installTranslator(catalog)
                translator.qt_catalog = catalog
    if lang != translator.language:
        translator.language = lang
        translator.changed.emit()


def plural(lang: str, n: int) -> str:
    """Return the plural category for a count in the selected language."""
    if lang == "ru":
        if n % 10 == 1 and n % 100 != 11:
            return "one"
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
            return "few"
        return "many"
    return "one" if n == 1 else "other"
