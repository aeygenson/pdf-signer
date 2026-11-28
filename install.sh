#!/usr/bin/env bash
set -euo pipefail

if (( EUID == 0 )); then
    echo "Run this installer as your regular user." >&2
    exit 1
fi
if ! command -v python3.14 >/dev/null; then
    echo "Python 3.14 is required." >&2
    exit 1
fi

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
data_home=${XDG_DATA_HOME:-}
[[ $data_home = /* ]] || data_home=$HOME/.local/share
app_dir=$data_home/pdf-signer
launcher=$HOME/.local/bin/pdf-signer
desktop_dir=$data_home/applications
icon_dir=$data_home/icons/hicolor/scalable/apps

mkdir -p -- "$app_dir"
chmod 700 -- "$app_dir"
python3.14 -I -m venv "$app_dir/venv"
# The build dependency installer inherits this setting too.
PIP_NO_CACHE_DIR=1 "$app_dir/venv/bin/python" -I -m pip install "$source_dir"

mkdir -p -- "$desktop_dir" "$icon_dir" "$(dirname -- "$launcher")"
install -m 644 -- "$source_dir/packaging/pdf-signer.svg" "$icon_dir/pdf-signer.svg"
printf '#!/usr/bin/env bash\nexec %q -I -m pdf_signer "$@"\n' "$app_dir/venv/bin/python" > "$launcher"
chmod 755 -- "$launcher"
python3.14 -I - "$source_dir/packaging/pdf-signer.desktop.in" "$desktop_dir/pdf-signer.desktop" "$launcher" <<'PY'
import sys
from pathlib import Path

template, desktop, launcher = sys.argv[1:]
launcher = "".join("\\" + c if c in '\\"$`' else c for c in launcher)
launcher = launcher.replace("%", "%%").replace("\\", "\\\\").replace("\n", "\\n")
Path(desktop).write_text(Path(template).read_text().replace("@LAUNCHER@", launcher))
PY

if command -v update-desktop-database >/dev/null; then
    update-desktop-database "$desktop_dir"
fi
