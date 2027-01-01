#!/bin/sh
# Run from anywhere. Builds native CLAP plugins (Retake.clap and Retake-Presets.clap)
# and keeps Blood static libraries in build/clap/.static/ for VST3 linking.
# Usage: sh webclap/build-native.sh
set -eu
cd "$(dirname "$0")/.."
repo="$PWD"

export BLOOD_TOOLCHAIN=0.0.25
# Respect BLOOD_CPU if set by the caller; leave unset for native host default.

find_tool() {
    for candidate do
        if command -v "$candidate" >/dev/null 2>&1; then
            command -v "$candidate"
            return
        fi
    done
    echo "Native CLAP build needs $1. Install LLVM Clang or set BLOOD_CC." >&2
    exit 1
}

if [ -n "${BLOOD_CC:-}" ]; then
    BLOOD_CC=$(find_tool "$BLOOD_CC")
else
    BLOOD_CC=$(find_tool clang-23 clang-22 clang-21 clang-20 clang-19 clang)
fi
export BLOOD_CC

os=$(uname -s)

mkdir -p "$repo/build"
scratch=$(mktemp -d "$repo/build/.clap.XXXXXXXX")
trap 'rm -rf "$scratch"' EXIT

ws="$scratch/ws"
mkdir -p "$ws"
cat > "$ws/workspace.blood" <<'EOF'
Workspace { members: ["song", "engine", "physical", "instruments", "webclap"], toolchain: "0.0.25" }
EOF
cat > "$ws/package.lock" <<'EOF'
Lock {
  deps: []
}
EOF

# Blood requires real directories inside the staged workspace (no symlinks).
for pkg in song engine physical instruments; do
    mkdir -p "$ws/$pkg"
    for item in "$repo/$pkg"/*.blood; do
        [ -f "$item" ] || continue
        name=$(basename "$item")
        case "$name" in
            *_tests.blood|local_*.blood) continue ;;
        esac
        cp -p "$item" "$ws/$pkg/$name"
    done
done

stage_webclap() {
    rm -rf "$ws/webclap"
    mkdir -p "$ws/webclap"
    for item in "$repo/webclap"/*; do
        name=$(basename "$item")
        case "$name" in
            node_modules|local|local_*.blood|vst3) continue ;;
        esac
        cp -R "$item" "$ws/webclap/$name"
    done
    rm -f "$ws/webclap"/local_*.blood
}

stage_webclap
(cd "$ws" && blood run --frozen retake.webclap.main) > "$scratch/voices.txt"

python3 -B "$repo/webclap/export.py" presets-catalog \
    "$scratch/voices.txt" "$scratch/presets.inc" "$scratch/presets.json"

# 1. Slim named engine: only sampler, breakbeat drums, and drum machines for KeyBank.
cat > "$ws/webclap/renderer.blood" <<'EOF'
namespace retake.webclap

/// Render a factory key with Retake's own preset, at plugin activation.
/// Named instruments only need sampler, breakbeat drums, and drum machines.
fn render_source(t: retake.engine.Trigger) -> Option<retake.engine.Sound> {
    if t.sound.starts_with("rt_sampler_") { return retake.instruments.play_sampler(t) }
    if t.sound.starts_with("rt_brk_") { return retake.instruments.breakbeat.play_drum(t) }
    retake.instruments.play_drum(t)
}
EOF
(cd "$ws" && blood build --frozen --release --emit staticlib \
    retake.webclap.open -o "$scratch/libretake-named.a")

# 2. Full preset engine: all self-contained registry presets.
cp "$repo/webclap/renderer.blood" "$ws/webclap/renderer.blood"
(cd "$ws" && blood build --frozen --release --emit staticlib \
    retake.webclap.open -o "$scratch/libretake-presets.a")

# Compile CLAP adapter and catalogs with hidden visibility and native atomics.
cflags="-O3 -fPIC -fvisibility=hidden -ffunction-sections -fdata-sections -DRETAKE_CLAP_NATIVE"
"$BLOOD_CC" $cflags -I"$ws/webclap" -I"$ws/webclap/vendor" \
    -c "$ws/webclap/adapter.c" -o "$scratch/adapter.o"
"$BLOOD_CC" $cflags -I"$ws/webclap" -I"$ws/webclap/vendor" \
    -c "$ws/webclap/catalog.c" -o "$scratch/catalog-named.o"
"$BLOOD_CC" $cflags -I"$ws/webclap" -I"$ws/webclap/vendor" \
    -DRETAKE_CATALOG_FILE="\"$scratch/presets.inc\"" \
    -c "$ws/webclap/catalog.c" -o "$scratch/catalog-presets.o"

cat > "$scratch/clap.ver" <<'EOF'
{
  global:
    clap_entry;
  local:
    *;
};
EOF

link_clap() {
    name="$1"
    bundle_id="$2"
    catalog_obj="$3"
    static_lib="$4"
    out_path="$5"
    if [ "$os" = "Darwin" ]; then
        rm -rf "$out_path"
        mkdir -p "$out_path/Contents/MacOS"
        "$BLOOD_CC" -bundle -O3 \
            -Wl,-exported_symbol,_clap_entry -Wl,-dead_strip \
            "$scratch/adapter.o" "$catalog_obj" "$static_lib" \
            -lm -lpthread \
            -o "$out_path/Contents/MacOS/$name"
        cat > "$out_path/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key>
  <string>English</string>
  <key>CFBundleExecutable</key>
  <string>${name}</string>
  <key>CFBundleIdentifier</key>
  <string>${bundle_id}</string>
  <key>CFBundleName</key>
  <string>${name}</string>
  <key>CFBundlePackageType</key>
  <string>BNDL</string>
  <key>CFBundleShortVersionString</key>
  <string>0.3.0</string>
  <key>CFBundleSignature</key>
  <string>????</string>
  <key>CFBundleVersion</key>
  <string>0.3.0</string>
</dict>
</plist>
EOF
    else
        rm -rf "$out_path"
        "$BLOOD_CC" -shared -O3 \
            -Wl,--version-script="$scratch/clap.ver" \
            -Wl,--gc-sections \
            -Wl,--exclude-libs,ALL \
            "$scratch/adapter.o" "$catalog_obj" "$static_lib" \
            -lm -lpthread \
            -o "$out_path"
    fi
}

link_clap "Retake" "ai.nodetool.retake.clap" \
    "$scratch/catalog-named.o" "$scratch/libretake-named.a" \
    "$scratch/Retake.clap"
link_clap "Retake-Presets" "ai.nodetool.retake.presets.clap" \
    "$scratch/catalog-presets.o" "$scratch/libretake-presets.a" \
    "$scratch/Retake-Presets.clap"

mkdir -p "$repo/build/clap/.static"
rm -rf "$repo/build/clap/Retake.clap" "$repo/build/clap/Retake-Presets.clap"
mv "$scratch/Retake.clap" "$scratch/Retake-Presets.clap" "$scratch/presets.json" "$repo/build/clap/"
mv "$scratch/libretake-named.a" "$scratch/libretake-presets.a" "$scratch/presets.inc" "$repo/build/clap/.static/"

{
    printf 'Retake (MIT)\n\n'
    cat "$repo/LICENSE"
    printf '\nCremona bowed strings (AGPL-3.0-only)\n'
    printf 'https://github.com/georgi/violin/tree/4d498b1\n'
    printf 'Retake adapted the player, waveguides and body to stream audio in Blood.\n'
    printf 'All plugins share this engine.\n\n'
    cat "$repo/licenses/Cremona-AGPL-3.0.txt"
    printf '\nCLAP headers\n\n'
    cat "$repo/webclap/vendor/clap/LICENSE"
    printf '\nBlood runtime\n\n'
    cat "$repo/webclap/vendor/blood-LICENSE.txt"
} > "$repo/build/clap/LICENSES.txt"

named_count=$(grep -c '^MODEL(' "$repo/webclap/models.inc")
preset_count=$(grep -c '^MODEL(' "$repo/build/clap/.static/presets.inc")
printf 'Built build/clap/Retake.clap (%s instruments) and Retake-Presets.clap (%s presets).\n' \
    "$named_count" "$preset_count"
