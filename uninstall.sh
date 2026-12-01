#!/usr/bin/env bash
set -euo pipefail

if (( EUID == 0 )); then
    echo "Run this uninstaller as your regular user." >&2
    exit 1
fi

data_home=${XDG_DATA_HOME:-}
[[ $data_home = /* ]] || data_home=$HOME/.local/share
config_home=${XDG_CONFIG_HOME:-}
[[ $config_home = /* ]] || config_home=$HOME/.config
app_dir=$data_home/pdf-signer
desktop_dir=$data_home/applications
icons=$data_home/icons
icon_dir=$icons/hicolor/scalable/apps
config_dir=$config_home/pdf-signer

confirm() {
    local answer
    [[ -t 0 ]] && read -r -p "$1 [y/N] " answer && [[ $answer = [yY] ]]
}

rm -f -- "$HOME/.local/bin/pdf-signer" "$desktop_dir/pdf-signer.desktop" "$icon_dir/pdf-signer.svg"
rm -rf -- "$app_dir/venv"
if [[ -e $app_dir/library.sqlite3 || -e $app_dir/library.json || -e $app_dir/library.json.bad || -d $app_dir/signatures || -d $app_dir/legacy-library ]] && confirm "Delete the signature library?"; then
    rm -f -- "$app_dir/library.sqlite3" "$app_dir/library.sqlite3-journal" "$app_dir/library.json" "$app_dir/library.json.bad"
    rm -rf -- "$app_dir/signatures" "$app_dir/legacy-library"
fi
if [[ -e $config_dir/settings.json || -e $config_dir/settings.json.bad ]] && confirm "Delete settings?"; then
    rm -f -- "$config_dir/settings.json" "$config_dir/settings.json.bad"
fi

if command -v update-desktop-database >/dev/null && [[ -d $desktop_dir ]]; then
    update-desktop-database "$desktop_dir"
    # A generated cache with only its header has no associations to preserve.
    if [[ -f $desktop_dir/mimeinfo.cache ]] && [[ $(cat -- "$desktop_dir/mimeinfo.cache") = '[MIME Cache]' ]]; then
        rm -f -- "$desktop_dir/mimeinfo.cache"
    fi
fi
rmdir -- "$config_dir" "$app_dir" "$icon_dir" "$icons/hicolor/scalable" "$icons/hicolor" "$icons" \
    "$desktop_dir" "$HOME/.local/bin" "$data_home" "$HOME/.local" "$config_home" 2>/dev/null || true
