"""Define the macOS Word scripts without interpolation of document paths."""

from typing import Final

PROBE_SCRIPT: Final = """on run argv
    if application "Microsoft Word" is not running then return "PDFSIGNER:state:stopped:0"
    tell application "Microsoft Word" to set savedSecurity to automation security as integer
    return "PDFSIGNER:state:running:" & savedSecurity
end run"""

CONVERT_SCRIPT: Final = """on run argv
    set sourceFile to POSIX file (item 1 of argv)
    set outputFile to POSIX file (item 2 of argv)
    set sourceAlias to sourceFile as alias
    set ownedDoc to missing value
    set savedSecurity to missing value
    set statusText to "unavailable"
    try
        tell application "Microsoft Word"
            set savedSecurity to automation security as integer
            set automation security to 3
            if (automation security as integer) is 3 then
                set statusText to "failed"
                set openedDoc to open file name (sourceFile as text) with read only ¬
                    without add to recent files
                if ((full name of openedDoc) as alias) is not sourceAlias then error number -1700
                set ownedDoc to openedDoc
                save as ownedDoc file name (outputFile as text) file format format PDF without add to recent files
                set statusText to "ok"
            end if
        end tell
    on error number n
        if n is -1743 or n is -600 or n is -10810 then set statusText to "unavailable"
    end try
    try
        tell application "Microsoft Word"
            if ownedDoc is not missing value then close ownedDoc saving no
        end tell
    end try
    try
        if savedSecurity is not missing value and application "Microsoft Word" is running then
            tell application "Microsoft Word" to set automation security to savedSecurity
        end if
    end try
    return "PDFSIGNER:" & statusText
end run"""
