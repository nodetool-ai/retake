#!/bin/sh
# Run from anywhere. Blood compiles the adapter and the same DSP as the desktop app.
set -eu
cd "$(dirname "$0")/.."
export BLOOD_TOOLCHAIN=0.0.25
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
if [ -n "${WASM_LD:-${BLOOD_WASM_LD:-}}" ]; then
    RETAKE_WASM_LD=$(find_tool "${WASM_LD:-$BLOOD_WASM_LD}")
else
    RETAKE_WASM_LD=$(find_tool "$(dirname "$BLOOD_CC")/wasm-ld" "wasm-ld-$major" wasm-ld \
        wasm-ld-23 wasm-ld-22 wasm-ld-21 wasm-ld-20 wasm-ld-19 "$PWD/build/tools/wasm-ld")
fi
export RETAKE_WASM_LD
export BLOOD_WASM_LD="$PWD/webclap/wasm-ld.sh"

# Blood verifies the entire workspace lockfile, even for this local-only package.
blood pkg fetch
mkdir -p build/webclap/individual
# An output path private to this build ensures a cached collection cannot
# skip the link step that also produces the single-instrument factories.
scratch=$(mktemp -d "$PWD/build/.webclap.XXXXXXXX")
trap 'rm -rf "$scratch"' EXIT
export RETAKE_SINGLES="$scratch"
blood build --frozen --release --target wasm32-unknown-unknown --emit cdylib \
    retake.webclap.open -o "$scratch/Retake.wclap"
set -- "$scratch"/Retake-*.wclap
if [ ! -s "$1" ] || [ "$#" -ne "$(grep -c '^MODEL(' webclap/models.inc)" ]; then
    echo "Missing individual WebCLAP exports" >&2
    exit 1
fi
mv "$@" build/webclap/individual/
mv "$scratch/Retake.wclap" build/webclap/
printf 'Built build/webclap/Retake.wclap and %s individual instruments.\n' "$#"
{
    printf 'Retake\n\n'
    cat LICENSE
    printf '\nCremona bowed strings (AGPL-3.0-only)\n'
    printf 'https://github.com/georgi/violin/tree/4d498b1\n'
    printf 'Retake adapted the player, waveguides and body to stream audio in Blood.\n'
    printf 'All modules share this engine. See Retake-source.zip for the source and build scripts.\n\n'
    cat licenses/Cremona-AGPL-3.0.txt
    printf '\nCLAP headers\n\n'
    cat webclap/vendor/clap/LICENSE
    printf '\nBlood runtime\n\n'
    cat webclap/vendor/blood-LICENSE.txt
} > build/webclap/LICENSES.txt
