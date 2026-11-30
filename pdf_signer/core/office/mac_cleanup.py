"""Run independent AppleScript cleanup for shared macOS applications."""

from enum import StrEnum
from pathlib import Path
from typing import Final

from pdf_signer.core.share.runner import run

from .script_run import last_line

OSASCRIPT: Final = Path("/usr/bin/osascript")
_CLEANUP_TIMEOUT: Final = 5


class MacOfficeApp(StrEnum):
    """Identify the fixed AppleScript targets."""

    WORD = "Microsoft Word"
    PAGES = "Pages"


def script_argv(script: str, *args: str) -> list[str]:
    """Pass each script line and each data argument separately to osascript."""
    return [
        str(OSASCRIPT),
        *(item for line in script.splitlines() for item in ("-e", line)),
        *args,
    ]


_WORD_CLEANUP: Final = """on run argv
    if application "Microsoft Word" is not running then return "PDFSIGNER:ok"
    set closeFailed to false
    tell application "Microsoft Word"
        try
            set sourceFile to POSIX file (item 3 of argv)
            set sourceAlias to sourceFile as alias
            repeat with candidate in (get documents)
                set candidateAlias to missing value
                try
                    set candidateAlias to (full name of candidate) as alias
                end try
                if candidateAlias is sourceAlias then
                    close candidate saving no
                    exit repeat
                end if
            end repeat
        on error
            set closeFailed to true
        end try
        if item 1 of argv is "running" then
            set savedSecurity to (item 2 of argv) as integer
            set automation security to savedSecurity
            if (automation security as integer) is not savedSecurity then return "PDFSIGNER:failed"
        else if (count of documents) is 0 then
            quit saving no
        else
            return "PDFSIGNER:failed"
        end if
    end tell
    if closeFailed then return "PDFSIGNER:failed"
    return "PDFSIGNER:ok"
end run"""

_PAGES_CLEANUP: Final = """on run argv
    if application "Pages" is not running then return "PDFSIGNER:ok"
    set sourceFile to POSIX file (item 3 of argv)
    set sourceAlias to sourceFile as alias
    tell application "Pages"
        repeat with candidate in (get documents)
            if file of candidate is not missing value then
                if (file of candidate as alias) is sourceAlias then
                    close candidate saving no
                    exit repeat
                end if
            end if
        end repeat
        if item 1 of argv is "stopped" and (count of documents) is 0 then quit
    end tell
    return "PDFSIGNER:ok"
end run"""


def run_cleanup(app: MacOfficeApp, state: str, value: int, name: str) -> bool:
    """Restore shared state without cancellation, retrying once on failure."""
    script = _WORD_CLEANUP if app is MacOfficeApp.WORD else _PAGES_CLEANUP
    argv = script_argv(script, state, str(value), name)
    for _ in range(2):
        result = run(argv, timeout=_CLEANUP_TIMEOUT)
        if result.returncode == 0 and last_line(result.stdout) == "PDFSIGNER:ok":
            return True
    return False
