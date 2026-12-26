#!/usr/bin/env bash
# Copies your Noita (Steam build 17130612) to the device, where the APK's launcher reads it (runtime/android_main.c):
#   /sdcard/noitadroid-steam/Noita
# and gives the app the all-files access it reads shared storage with.
# Only what the launcher needs: the two binaries it maps (noita.exe, msvcp120.dll; the other DLLs are stood in for
# by the runtime), data/, mods/ and the files tools/setup_game.sh copies.
#   tools/android/push_game.sh [game dir] [--force]   (default: $NOITA_DIR, else .local-deps/noita-gog)
set -euo pipefail
cd "$(dirname "$0")/../.."
force=0 src=
for a in "$@"; do [ "$a" = --force ] && force=1 || src=$a; done
SRC=${src:-${NOITA_DIR:-.local-deps/noita-gog}}
PKG=io.github.zhouwuqi.noitadroid.porthub
DST=/sdcard/noitadroid-steam/Noita
ADB=${ADB:-$(command -v adb || echo /opt/android-sdk/platform-tools/adb)}
[ -f "$SRC/noita.exe" ] && [ -f "$SRC/data/data.wak" ] || { echo "no Noita install at $SRC"; exit 1; }
[ "$(sha256sum "$SRC/noita.exe" | cut -d' ' -f1)" = 808d2a0ab51ea0b46e9ad2aeb3327a4b0ce3feae04f32ba26326bf585b5779bd ] \
    || { echo "$SRC/noita.exe is not the supported build (Steam build 17130612)"; exit 1; }
# One tar stream through adb exec-in: adb push of directories from the NTFS disk fails on the device
# ("secure_mkdirs failed: Operation not permitted", then the client aborts), and a stream is quicker anyway.
# Skipped when the device already has this noita.exe and an equally large data.wak.
files=(noita.exe msvcp120.dll data mods)
for f in config.xml _branch.txt _version_hash.txt _release_notes.txt screenshot_paths.txt; do
    [ -f "$SRC/$f" ] && files+=("$f")
done
have=$("$ADB" shell "sha256sum $DST/noita.exe 2>/dev/null | cut -d' ' -f1; stat -c %s $DST/data/data.wak 2>/dev/null; true" | tr '\n' ' ')
want="808d2a0ab51ea0b46e9ad2aeb3327a4b0ce3feae04f32ba26326bf585b5779bd $(stat -c %s "$SRC/data/data.wak") "
if [ "$have" = "$want" ] && [ $force = 0 ]; then
    echo "already on the device: $DST (--force to copy again)"
else
    echo "copying $(du -shc "${files[@]/#/$SRC/}" | tail -1 | cut -f1) to $DST"
    tar -C "$SRC" -cf - "${files[@]}" | "$ADB" exec-in "mkdir -p $DST && tar -xf - -C $DST"
fi
"$ADB" shell du -sh "$DST"
"$ADB" shell appops set --uid $PKG MANAGE_EXTERNAL_STORAGE allow 2>/dev/null \
    && echo "all-files access: $("$ADB" shell appops get --uid $PKG MANAGE_EXTERNAL_STORAGE)" \
    || echo "install the APK, then grant it all-files access (Settings, or run this again)"
