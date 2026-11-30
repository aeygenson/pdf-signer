#!/usr/bin/env bash
set -euo pipefail

base=https://download.documentfoundation.org/libreoffice/stable
app=/Applications/LibreOffice.app
soffice=$app/Contents/MacOS/soffice
version_pattern='^[0-9]+\.[0-9]+\.[0-9]+$'

if [[ $(uname -m) != arm64 ]]; then
    echo "::error::The macOS LibreOffice installer requires Apple Silicon."
    exit 1
fi
for attempt in 1 2; do
    if HOMEBREW_NO_AUTO_UPDATE=1 brew install --cask libreoffice && [[ -x $soffice ]]; then
        exit 0
    fi
    if [[ $attempt == 1 ]] && ! brew update; then
        echo "::warning::Homebrew metadata refresh failed."
    fi
done

download() {
    curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
        --tlsv1.2 --retry 3 --retry-max-time 180 --connect-timeout 15 --max-time 120 "$@"
}

verified_dmg() {
    local url=$1 work=$2 expected actual attempt
    if ! download -o "$work/sha256" "$url.sha256"; then
        echo "official SHA-256 download failed"
        return 1
    fi
    if ! expected=$(awk 'NR == 1 {print tolower($1)}' "$work/sha256") ||
        [[ ! $expected =~ ^[0-9a-f]{64}$ ]]; then
        echo "official SHA-256 has an invalid format"
        return 1
    fi
    for attempt in 1 2; do
        if download -o "$work/office.dmg" "$url" &&
            actual=$(shasum -a 256 "$work/office.dmg") &&
            [[ ${actual%% *} == "$expected" ]]; then
            return 0
        fi
        echo "LibreOffice download attempt $attempt failed or did not match its SHA-256" >&2
    done
    echo "DMG download or SHA-256 verification failed"
    return 1
}

install_version() (
    version=$1
    work=$(mktemp -d "${RUNNER_TEMP:?}/libreoffice.XXXXXX") || return 1
    mounted=false
    cleanup() {
        if $mounted && ! hdiutil detach "$work/mnt" >&2; then
            echo "::warning::Could not detach the LibreOffice disk image."
            return
        fi
        rm -rf -- "$work"
    }
    trap cleanup EXIT
    url="$base/$version/mac/aarch64/LibreOffice_${version}_MacOS_aarch64.dmg"
    verified_dmg "$url" "$work" || return 1
    if ! mkdir "$work/mnt" ||
        ! hdiutil attach -nobrowse -readonly -mountpoint "$work/mnt" "$work/office.dmg" >&2; then
        echo "verified DMG could not be mounted"
        return 1
    fi
    mounted=true
    source_app="$work/mnt/LibreOffice.app"
    if [[ ! -x $source_app/Contents/MacOS/soffice ]]; then
        echo "verified DMG does not contain the expected application"
        return 1
    fi
    if ! (rm -rf -- "$app" && ditto "$source_app" "$app") >&2 &&
        ! (sudo rm -rf -- "$app" && sudo ditto "$source_app" "$app") >&2; then
        echo "copy into /Applications failed"
        return 1
    fi
    if [[ ! -x $soffice ]]; then
        echo "installed soffice is missing or is not executable"
        return 1
    fi
)

cask=$(brew info --cask libreoffice --json=v2 | jq -r '.casks[0].version // empty' | cut -d, -f1) || cask=
if ! listing=$(download "$base/"); then
    echo "::warning::Could not retrieve the official LibreOffice release listing."
fi
stable=$(sed -nE 's/.*href="([0-9]+\.[0-9]+\.[0-9]+)\/".*/\1/p' <<< "$listing" |
    sort -t. -k1,1nr -k2,2nr -k3,3nr -u | sed -n '1,2p')
newest=$(sed -n '1p' <<< "$stable")
previous=$(sed -n '2p' <<< "$stable")
if [[ $cask =~ $version_pattern ]]; then
    candidates=("$cask" "$previous" "$newest")
else
    candidates=("$newest" "$previous")
fi

attempted=" "
failures=()
for version in "${candidates[@]}"; do
    if [[ ! $version =~ $version_pattern || $attempted == *" $version "* ]]; then
        continue
    fi
    attempted+="$version "
    if reason=$(install_version "$version"); then
        exit 0
    fi
    failures+=("$version: ${reason:-installer or temporary directory setup failed}")
done
echo "::error::LibreOffice cask failed and no verified official DMG installed. ${failures[*]:-No release versions found.}"
exit 1
