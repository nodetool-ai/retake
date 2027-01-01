#!/bin/sh
# Run from anywhere. Wraps Retake's native CLAP instruments and presets into
# standalone VST3 bundles (build/vst3/Retake.vst3 and build/vst3/Retake-Presets.vst3)
# using free-audio/clap-wrapper and Steinberg's vst3sdk.
# Usage: sh webclap/build-vst3.sh [build|test]
set -eu
cd "$(dirname "$0")/.."
repo="$PWD"

mode="${1:-build}"
case "$mode" in
    build|test) ;;
    *)
        echo "Usage: sh webclap/build-vst3.sh [build|test]" >&2
        exit 1
        ;;
esac

CLAP_WRAPPER_TAG="v0.18.0"
CLAP_TAG="1.2.7"
VST3SDK_TAG="v3.8.0_build_66"

deps_dir="$repo/build/vst3-deps"
build_dir="$repo/build/vst3-build"
out_dir="$repo/build/vst3"

clap_wrapper_dir="$deps_dir/clap-wrapper"
clap_dir="$deps_dir/clap"
vst3sdk_dir="$deps_dir/vst3sdk"

named_lib="$repo/build/clap/.static/libretake-named.a"
presets_lib="$repo/build/clap/.static/libretake-presets.a"
presets_inc="$repo/build/clap/.static/presets.inc"
presets_json="$repo/build/clap/presets.json"

for tool in cmake ninja git; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "VST3 build needs '$tool'. Please install it and retry." >&2
        exit 1
    fi
done

ensure_native_libs() {
    if [ ! -f "$named_lib" ] || [ ! -f "$presets_lib" ] || [ ! -f "$presets_inc" ] || [ ! -f "$presets_json" ]; then
        echo "Native Blood static libraries missing; running sh webclap/build-native.sh ..."
        sh "$repo/webclap/build-native.sh"
    fi
}

fetch_deps() {
    mkdir -p "$deps_dir"

    if [ ! -f "$clap_wrapper_dir/CMakeLists.txt" ]; then
        rm -rf "$clap_wrapper_dir"
        echo "Cloning clap-wrapper ($CLAP_WRAPPER_TAG)..."
        git clone --depth 1 --branch "$CLAP_WRAPPER_TAG" \
            https://github.com/free-audio/clap-wrapper.git "$clap_wrapper_dir"
    fi

    if [ ! -f "$clap_dir/include/clap/clap.h" ]; then
        rm -rf "$clap_dir"
        echo "Cloning clap ($CLAP_TAG)..."
        git clone --depth 1 --branch "$CLAP_TAG" \
            https://github.com/free-audio/clap.git "$clap_dir"
    fi

    if [ ! -f "$vst3sdk_dir/public.sdk/source/main/pluginfactory.cpp" ]; then
        rm -rf "$vst3sdk_dir"
        echo "Cloning vst3sdk ($VST3SDK_TAG, required submodules only)..."
        git clone --depth 1 --branch "$VST3SDK_TAG" \
            https://github.com/steinbergmedia/vst3sdk.git "$vst3sdk_dir"
        git -C "$vst3sdk_dir" submodule update --init --depth 1 \
            base public.sdk pluginterfaces cmake
    fi
}

configure_cmake() {
    cmake -S "$repo/webclap/vst3" -B "$build_dir" -G Ninja \
        -DCMAKE_BUILD_TYPE=Release \
        -DRETAKE_NAMED_LIB="$named_lib" \
        -DRETAKE_PRESETS_LIB="$presets_lib" \
        -DRETAKE_PRESETS_INC="$presets_inc" \
        -DRETAKE_CLAP_WRAPPER_DIR="$clap_wrapper_dir" \
        -DRETAKE_VST3SDK_DIR="$vst3sdk_dir" \
        -DRETAKE_CLAP_DIR="$clap_dir" \
        -DRETAKE_VST3_OUTPUT_DIR="$build_dir/vst3-out"
}

write_licenses() {
    {
        printf 'Retake (MIT)\n\n'
        cat "$repo/LICENSE"
        printf '\nCremona bowed strings (AGPL-3.0-only)\n'
        printf 'https://github.com/georgi/violin/tree/4d498b1\n'
        printf 'Retake adapted the player, waveguides and body to stream audio in Blood.\n'
        printf 'All plugins share this engine.\n\n'
        cat "$repo/licenses/Cremona-AGPL-3.0.txt"
        printf '\nBlood runtime\n\n'
        cat "$repo/webclap/vendor/blood-LICENSE.txt"
        printf '\nCLAP SDK (%s)\n\n' "$CLAP_TAG"
        cat "$clap_dir/LICENSE"
        printf '\nclap-wrapper (%s)\n\n' "$CLAP_WRAPPER_TAG"
        cat "$clap_wrapper_dir/LICENSE"
        printf '\nSteinberg VST 3 SDK (%s)\n\n' "$VST3SDK_TAG"
        cat "$vst3sdk_dir/LICENSE.txt"
    } > "$out_dir/LICENSES.txt"
}

build_vst3() {
    ensure_native_libs
    fetch_deps
    configure_cmake

    cmake --build "$build_dir" --target retake_vst3 retake_presets_vst3

    mkdir -p "$out_dir"
    rm -rf "$out_dir/Retake.vst3" "$out_dir/Retake-Presets.vst3"
    cp -R "$build_dir/vst3-out/Retake.vst3" "$out_dir/Retake.vst3"
    cp -R "$build_dir/vst3-out/Retake-Presets.vst3" "$out_dir/Retake-Presets.vst3"
    cp "$presets_json" "$out_dir/presets.json"
    write_licenses

    named_count=$(grep -c '^MODEL(' "$repo/webclap/models.inc")
    preset_count=$(grep -c '^MODEL(' "$presets_inc")
    printf 'Built build/vst3/Retake.vst3 (%s instruments) and build/vst3/Retake-Presets.vst3 (%s presets).\n' \
        "$named_count" "$preset_count"
}

find_validator() {
    for cand in \
        "$build_dir/validator-build/bin/Release/validator" \
        "$build_dir/validator-build/bin/Debug/validator" \
        "$build_dir/validator-build/bin/validator"
    do
        if [ -x "$cand" ]; then
            printf '%s\n' "$cand"
            return 0
        fi
    done
    return 1
}

scan_classes() {
    bundle="$1"
    # Passing a non-matching -cid makes Steinberg's validator load the bundle,
    # verify bundle structure, and dump Factory Info + all Class Info entries.
    "$validator" -suite "General Tests" -cid 00000000000000000000000000000000 "$bundle"
}

check_audio_suite() {
    bundle="$1"
    cid="$2"
    label="$3"
    log_file="$build_dir/validator-audio-${label}.log"
    "$validator" -suite "Single Precision (32 bit) Tests" -cid "$cid" "$bundle" > "$log_file" 2>&1 || true

    # Verify every 32-bit audio test succeeded, allowing only the known
    # Process Format 1234567.8 Hz failure (Retake caps rate at 768 kHz).
    failed_tests=$(awk '
        /^\[.*\]$/ {
            if ($0 != "[Succeeded]" && $0 != "[XXXXXXX Failed]" && $0 != "[Skipped]") {
                cur = $0
            }
        }
        /^\[XXXXXXX Failed\]$/ { print cur }
    ' "$log_file")

    unexpected=$(printf '%s\n' "$failed_tests" | grep -v '^$' | grep -v '^\[Process Format\]$' || true)
    if [ -n "$unexpected" ]; then
        echo "Unexpected 32-bit audio test failure(s) in $label:" >&2
        printf '%s\n' "$unexpected" >&2
        cat "$log_file" >&2
        exit 1
    fi

    if printf '%s\n' "$failed_tests" | grep -q '^\[Process Format\]$'; then
        if ! grep -q '384000 Hz - processed successfully!' "$log_file"; then
            echo "Process Format failed below 384 kHz in $label!" >&2
            cat "$log_file" >&2
            exit 1
        fi
    fi

    passed=$(grep -c '^\[Succeeded\]$' "$log_file" || true)
    printf '%s (CID %s): %s Single Precision (32-bit) audio tests passed.\n' "$label" "$cid" "$passed"
}

test_vst3() {
    if [ ! -d "$out_dir/Retake.vst3" ] || [ ! -d "$out_dir/Retake-Presets.vst3" ]; then
        build_vst3
    else
        fetch_deps
        if [ ! -f "$build_dir/build.ninja" ]; then
            ensure_native_libs
            configure_cmake
        fi
    fi

    validator=$(find_validator || true)
    if [ -z "$validator" ]; then
        echo "Building Steinberg VST3 validator..."
        cmake --build "$build_dir" --target retake_vst3_validator
        validator=$(find_validator)
    fi

    expected_named=$(grep -c '^MODEL(' "$repo/webclap/models.inc")
    expected_presets=$(grep -c '^MODEL(' "$presets_inc")

    echo "Verifying VST3 bundle structure and factory class counts via Steinberg validator..."
    named_info=$(scan_classes "$out_dir/Retake.vst3")
    named_classes=$(printf '%s\n' "$named_info" | grep -c 'category = Audio Module Class' || true)
    if [ "$named_classes" -ne "$expected_named" ]; then
        echo "Retake.vst3 class count mismatch: got $named_classes expected $expected_named" >&2
        exit 1
    fi
    first_named_cid=$(printf '%s\n' "$named_info" | awk '/cid =/{print $3; exit}')
    printf 'Retake.vst3: %s Audio Module Classes verified.\n' "$named_classes"

    presets_info=$(scan_classes "$out_dir/Retake-Presets.vst3")
    preset_classes=$(printf '%s\n' "$presets_info" | grep -c 'category = Audio Module Class' || true)
    if [ "$preset_classes" -ne "$expected_presets" ]; then
        echo "Retake-Presets.vst3 class count mismatch: got $preset_classes expected $expected_presets" >&2
        exit 1
    fi
    first_preset_cid=$(printf '%s\n' "$presets_info" | awk '/cid =/{print $3; exit}')
    printf 'Retake-Presets.vst3: %s Audio Module Classes verified.\n' "$preset_classes"

    echo "Running Steinberg validator General Tests on all $named_classes instruments in Retake.vst3..."
    if ! "$validator" -q -suite "General Tests" "$out_dir/Retake.vst3" > "$build_dir/validator-retake-general.log" 2>&1; then
        cat "$build_dir/validator-retake-general.log" >&2
        exit 1
    fi
    echo "Retake.vst3: General Tests passed across all $named_classes instruments."

    echo "Running Steinberg validator General Tests on Retake-Presets.vst3 sample class ($first_preset_cid)..."
    if ! "$validator" -q -suite "General Tests" -cid "$first_preset_cid" "$out_dir/Retake-Presets.vst3" > "$build_dir/validator-presets-general.log" 2>&1; then
        cat "$build_dir/validator-presets-general.log" >&2
        exit 1
    fi
    echo "Retake-Presets.vst3: General Tests passed."

    echo "Running Steinberg validator Single Precision (32-bit) audio tests..."
    check_audio_suite "$out_dir/Retake.vst3" "$first_named_cid" "Retake"
    check_audio_suite "$out_dir/Retake-Presets.vst3" "$first_preset_cid" "Retake-Presets"

    echo "VST3 validation passed."
}

case "$mode" in
    build) build_vst3 ;;
    test)  test_vst3 ;;
esac
