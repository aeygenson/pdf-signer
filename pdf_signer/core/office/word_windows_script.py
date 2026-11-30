"""Define the constant PowerShell program for a private Word COM instance."""

from typing import Final

SCRIPT: Final = r"""
$ErrorActionPreference = 'Stop'
Write-Output 'PDFSIGNER:started'
$word = $null
$doc = $null
$owned = $false
$status = 'unavailable'
try {
    $before = @(Get-CimInstance Win32_Process -Filter "Name = 'WINWORD.EXE'" |
        ForEach-Object { $_.ProcessId })
    $word = New-Object -ComObject Word.Application
    $new = @(Get-CimInstance Win32_Process -Filter "Name = 'WINWORD.EXE'" |
        Where-Object { $_.ProcessId -notin $before -and $_.CommandLine -match '/Automation\b' })
    if ($new.Count -eq 1) {
        $owned = $true
        $server = Get-Process -Id $new[0].ProcessId
        if ($server.ProcessName -ne 'WINWORD') { throw 'Word process unavailable' }
        $created = $server.StartTime.ToFileTimeUtc()
        [IO.File]::WriteAllText($env:PDFSIGNER_PID, "$($server.Id):$created")
        $word.Visible = $false
        $word.DisplayAlerts = 0
        $word.AutomationSecurity = 3
        if ($word.AutomationSecurity -eq 3) {
            $status = 'failed'
            $missing = [Type]::Missing
            $doc = $word.Documents.Open($env:PDFSIGNER_SRC, $false, $true, $false,
                'x', 'x', $false, 'x', 'x', $missing, $missing, $false, $false,
                $missing, $true)
            $doc.ExportAsFixedFormat($env:PDFSIGNER_OUT, 17)
            $status = 'ok'
        }
    }
} catch {
    # Keep the current status. COM errors can include document paths.
} finally {
    if ($null -ne $doc) {
        try { $doc.Close(0) } catch { $status = 'failed' }
        [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc)
    }
    if ($null -ne $word) {
        if ($owned) {
            try { $word.Quit(0) } catch { $status = 'failed' }
        }
        [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($word)
    }
}
Write-Output "PDFSIGNER:$status"
"""
