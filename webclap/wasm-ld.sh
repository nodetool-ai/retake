#!/bin/sh
# Blood exports memory on wasm32 cdylibs. WebCLAP also needs the entry pointer,
# the runtime allocator and a growable function table for host callbacks.
set -eu
webclap_dir="${RETAKE_WEBCLAP_DIR:-webclap}"
set -- "$@" --export=clap_entry --export=malloc --export=free --export-table --growable-table

# The full preset factory constructs the acoustic instrument state on the
# Wasm stack during activation. The default 1 MiB traps on harpsichord.
case "${RETAKE_CATALOG:-}" in
    */presets.inc) set -- "$@" -z stack-size=16777216 ;;
esac

# Reuse Blood's link inputs for hosts that can only load the first plugin.
# A strong catalog replaces the default one without recompiling the DSP.
if [ -n "${RETAKE_SINGLES:-}" ]; then
    catalog_inc="${RETAKE_CATALOG:-$webclap_dir/models.inc}"
    while IFS= read -r model; do
        case "$model" in MODEL\(*) ;; *) continue ;; esac
        id=${model#*\"}
        id=${id%%\"*}
        "$BLOOD_CC" --target=wasm32-unknown-unknown -O3 -c -I"$webclap_dir/vendor" \
            "-DRETAKE_SINGLE=$model" "$webclap_dir/catalog.c" -o "$RETAKE_SINGLES/catalog.o"
        "$RETAKE_WASM_LD" "$@" "$RETAKE_SINGLES/catalog.o" \
            -o "$RETAKE_SINGLES/Retake-$id.wclap"
    done < "$catalog_inc"
fi

if [ -n "${RETAKE_CATALOG:-}" ]; then
    catalog_obj="${RETAKE_CATALOG_OBJ:-}"
    cleanup_obj=""
    if [ -z "$catalog_obj" ]; then
        catalog_obj=$(mktemp "${TMPDIR:-/tmp}/retake-catalog.XXXXXXXX.o")
        cleanup_obj="$catalog_obj"
        trap 'rm -f "$cleanup_obj"' EXIT
    fi
    "$BLOOD_CC" --target=wasm32-unknown-unknown -O3 -c -I"$webclap_dir/vendor" \
        "-DRETAKE_CATALOG_FILE=\"$RETAKE_CATALOG\"" "$webclap_dir/catalog.c" -o "$catalog_obj"
    "$RETAKE_WASM_LD" "$@" "$catalog_obj"
    exit $?
fi

exec "$RETAKE_WASM_LD" "$@"
