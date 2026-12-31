#!/bin/sh
# Blood exports memory on wasm32 cdylibs. WebCLAP also needs the entry pointer,
# the runtime allocator and a growable function table for host callbacks.
set -eu
set -- "$@" --export=clap_entry --export=malloc --export=free --export-table --growable-table

# Reuse Blood's link inputs for hosts that can only load the first plugin.
# A strong catalog replaces the default one without recompiling the DSP.
if [ -n "${RETAKE_SINGLES:-}" ]; then
    while IFS= read -r model; do
        case "$model" in MODEL\(*) ;; *) continue ;; esac
        id=${model#*\"}
        id=${id%%\"*}
        "$BLOOD_CC" --target=wasm32-unknown-unknown -O3 -c -Iwebclap/vendor \
            "-DRETAKE_SINGLE=$model" webclap/catalog.c -o "$RETAKE_SINGLES/catalog.o"
        "$RETAKE_WASM_LD" "$@" "$RETAKE_SINGLES/catalog.o" \
            -o "$RETAKE_SINGLES/Retake-$id.wclap"
    done < webclap/models.inc
fi
exec "$RETAKE_WASM_LD" "$@"
