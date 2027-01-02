#!/bin/sh
# Run from anywhere. Blood compiles the adapter and the same DSP as the desktop app.
# Usage: sh webclap/build.sh [public|local]
set -eu
cd "$(dirname "$0")/.."
repo="$PWD"
mode="${1:-public}"
case "$mode" in
    public|local) ;;
    *)
        echo "Usage: sh webclap/build.sh [public|local]" >&2
        exit 1
        ;;
esac

export BLOOD_TOOLCHAIN=0.0.29
unset BLOOD_CPU  # A native desktop CPU override is not a wasm32 CPU.

# Debian/Ubuntu install versioned executables. Keep the driver's wasm-ld name
# intact (resolving a symlink to lld would select the wrong linker frontend).
find_tool() {
    for candidate do
        if command -v "$candidate" >/dev/null 2>&1; then
            command -v "$candidate"
            return
        fi
    done
    echo "WebCLAP needs $1. Install LLVM Clang and LLD or set BLOOD_CC and WASM_LD." >&2
    exit 1
}

if [ -n "${BLOOD_CC:-}" ]; then
    BLOOD_CC=$(find_tool "$BLOOD_CC")
else
    BLOOD_CC=$(find_tool clang-23 clang-22 clang-21 clang-20 clang-19 clang)
fi
export BLOOD_CC
major=$("$BLOOD_CC" -dumpversion | cut -d. -f1)

wasm_ld_wrapper="$repo/webclap/wasm-ld.sh"
if [ -n "${RETAKE_WASM_LD:-}" ]; then
    RETAKE_WASM_LD=$(find_tool "$RETAKE_WASM_LD")
elif [ -n "${WASM_LD:-}" ]; then
    RETAKE_WASM_LD=$(find_tool "$WASM_LD")
elif [ -n "${BLOOD_WASM_LD:-}" ] \
    && [ "$BLOOD_WASM_LD" != "$wasm_ld_wrapper" ] \
    && [ "$(basename "$BLOOD_WASM_LD")" != "wasm-ld.sh" ]; then
    RETAKE_WASM_LD=$(find_tool "$BLOOD_WASM_LD")
else
    RETAKE_WASM_LD=$(find_tool "$(dirname "$BLOOD_CC")/wasm-ld" "wasm-ld-$major" wasm-ld \
        wasm-ld-23 wasm-ld-22 wasm-ld-21 wasm-ld-20 wasm-ld-19 "$repo/build/tools/wasm-ld")
fi
export RETAKE_WASM_LD
export BLOOD_WASM_LD="$wasm_ld_wrapper"

mkdir -p "$repo/build"
scratch=$(mktemp -d "$repo/build/.webclap.XXXXXXXX")
trap 'rm -rf "$scratch"' EXIT

ws="$scratch/ws"
mkdir -p "$ws"
python3 "$repo/webclap/export.py" workspace "$ws"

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
            node_modules|local|local_*.blood) continue ;;
        esac
        cp -R "$item" "$ws/webclap/$name"
    done
    rm -f "$ws/webclap"/local_*.blood
}

export RETAKE_WEBCLAP_DIR="$ws/webclap"
export RETAKE_CATALOG_OBJ="$scratch/catalog.o"

stage_webclap
(cd "$ws" && blood --db .db run --frozen retake.webclap.main) > "$scratch/voices.txt"

if [ "$mode" = "local" ]; then
    python3 -B "$repo/webclap/local/generate.py" "$repo" "$scratch/local-src" > "$scratch/banks.txt"
    # Verify exact coverage of local registry IDs before compiling all banks.
    # shellcheck disable=SC2046
    python3 -B "$repo/webclap/export.py" local-catalog \
        "$scratch/voices.txt" "$scratch/local-presets.json" $(cat "$scratch/banks.txt")

    mkdir -p "$scratch/local-out"
    bank_count=0
    while IFS= read -r bank_dir; do
        [ -n "$bank_dir" ] || continue
        bank=$(basename "$bank_dir")
        stage_webclap
        cp "$bank_dir/renderer.blood" "$ws/webclap/renderer.blood"
        cp "$bank_dir/models.inc" "$ws/webclap/models.inc"
        cp "$bank_dir"/local_*.blood "$ws/webclap/"
        (
            cd "$ws"
            export RETAKE_CATALOG="$bank_dir/models.inc"
            export RETAKE_SINGLES=""
            blood --db .db build --frozen --release --target wasm32-unknown-unknown --emit cdylib \
                retake.webclap.open -o "$scratch/local-out/Retake-$bank.wclap"
        )
        bank_count=$((bank_count + 1))
    done < "$scratch/banks.txt"

    mkdir -p "$repo/build/webclap-local"
    rm -f "$repo/build/webclap-local"/Retake-*.wclap
    mv "$scratch/local-out"/Retake-*.wclap "$repo/build/webclap-local/"
    mv "$scratch/local-presets.json" "$repo/build/webclap-local/presets.json"
    printf 'Built %s local WebCLAP banks in build/webclap-local/.\n' "$bank_count"
    exit 0
fi

# Public mode: partition registry and emit presets.inc + presets.json.
python3 -B "$repo/webclap/export.py" presets-catalog \
    "$scratch/voices.txt" "$scratch/presets.inc" "$scratch/presets.json"

# 1. Slim named build: Retake.wclap + 51 individual/Retake-<slug>.wclap.
# Named models only need sampler, breakbeat drums, and drum machines for KeyBank.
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

mkdir -p "$scratch/singles"
(
    cd "$ws"
    export RETAKE_CATALOG="$ws/webclap/models.inc"
    export RETAKE_SINGLES="$scratch/singles"
    blood --db .db build --frozen --release --target wasm32-unknown-unknown --emit cdylib \
        retake.webclap.open -o "$scratch/Retake.wclap"
)

expected_singles=$(grep -c '^MODEL(' "$repo/webclap/models.inc")
set -- "$scratch/singles"/Retake-*.wclap
if [ ! -s "$1" ] || [ "$#" -ne "$expected_singles" ]; then
    echo "Missing individual WebCLAP exports: got $# expected $expected_singles" >&2
    exit 1
fi
singles_count=$#

# 2. Full preset build: Retake-Presets.wclap (all self-contained registry entries).
cp "$repo/webclap/renderer.blood" "$ws/webclap/renderer.blood"
(
    cd "$ws"
    export RETAKE_CATALOG="$scratch/presets.inc"
    export RETAKE_SINGLES=""
    blood --db .db build --frozen --release --target wasm32-unknown-unknown --emit cdylib \
        retake.webclap.open -o "$scratch/Retake-Presets.wclap"
)

mkdir -p "$repo/build/webclap/individual"
rm -f "$repo/build/webclap/individual"/Retake-*.wclap
mv "$scratch/singles"/Retake-*.wclap "$repo/build/webclap/individual/"
mv "$scratch/Retake.wclap" "$scratch/Retake-Presets.wclap" "$scratch/presets.json" "$repo/build/webclap/"

{
    printf 'Retake\n\n'
    cat "$repo/LICENSE"
    printf '\nblood-sound\n\n'
    cat "$repo/licenses/blood-sound-LICENSE.txt" "$repo/licenses/blood-sound-THIRD-PARTY-NOTICES.md"
    printf '\nCremona bowed strings (AGPL-3.0-only)\n'
    printf 'https://github.com/georgi/violin/tree/4d498b1\n'
    printf 'Retake adapted the player, waveguides and body to stream audio in Blood.\n'
    printf 'All modules share this engine. See Retake-source.zip for the source and build scripts.\n\n'
    cat "$repo/licenses/Cremona-AGPL-3.0.txt"
    printf '\nCLAP headers\n\n'
    cat "$repo/webclap/vendor/clap/LICENSE"
    printf '\nBlood runtime\n\n'
    cat "$repo/webclap/vendor/blood-LICENSE.txt"
} > "$repo/build/webclap/LICENSES.txt"

preset_count=$(grep -c '^MODEL(' "$scratch/presets.inc")
printf 'Built build/webclap/Retake.wclap, %s individual instruments, and Retake-Presets.wclap (%s presets).\n' \
    "$singles_count" "$preset_count"
