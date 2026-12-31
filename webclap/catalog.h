#pragma once
#include <clap/plugin.h>

typedef struct {
    clap_plugin_descriptor_t desc;
    const char *sound;
} model_t;

extern const model_t retake_models[];
extern const uint32_t retake_model_count;
