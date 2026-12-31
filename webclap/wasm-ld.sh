#!/bin/sh
# Blood exports memory on wasm32 cdylibs. WebCLAP also needs the entry pointer,
# the runtime allocator and a growable function table for host callbacks.
set -eu
exec "$RETAKE_WASM_LD" "$@" --export=clap_entry --export=malloc --export=free \
    --export-table --growable-table
