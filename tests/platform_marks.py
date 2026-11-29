import os
import sys
from typing import NoReturn

import pytest


def posix_only(reason: str) -> pytest.MarkDecorator:
    return pytest.mark.skipif(os.name != "posix", reason=reason)


windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Requires Windows")
macos_only = pytest.mark.skipif(sys.platform != "darwin", reason="Requires macOS")


def needs_libreoffice() -> NoReturn:
    reason = "LibreOffice Writer is not installed"
    if os.environ.get("PDF_SIGNER_REQUIRE_LIBREOFFICE") == "1":
        pytest.fail(reason)
    pytest.skip(reason)
