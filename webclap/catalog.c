// The regular Blood build links the full catalog. Each individual export
// overrides just these two symbols at link time with a one-entry catalog.
#if defined(__wasm32__) || defined(RETAKE_CLAP_NATIVE)
#include "catalog.h"

static const char *const features[] = {CLAP_PLUGIN_FEATURE_INSTRUMENT,
                                       CLAP_PLUGIN_FEATURE_SYNTHESIZER,
                                       CLAP_PLUGIN_FEATURE_STEREO, NULL};

#define MODEL(ID, NAME, SOUND)                                                                     \
    {{.clap_version = CLAP_VERSION_INIT,                                                           \
      .id = "ai.nodetool.retake." ID,                                                              \
      .name = "Retake " NAME,                                                                      \
      .vendor = "Retake",                                                                          \
      .version = "0.3.0",                                                                          \
      .description = "Retake instrument",                                                          \
      .features = features},                                                                       \
     SOUND},

#if defined(RETAKE_SINGLE) || defined(RETAKE_CATALOG_FILE)
#define DEFAULT_CATALOG
#else
#define DEFAULT_CATALOG __attribute__((weak))
#endif

DEFAULT_CATALOG const model_t retake_models[] = {
#ifdef RETAKE_SINGLE
    RETAKE_SINGLE
#elif defined(RETAKE_CATALOG_FILE)
#include RETAKE_CATALOG_FILE
#else
#include "models.inc"
#endif
};
DEFAULT_CATALOG const uint32_t retake_model_count = sizeof retake_models / sizeof retake_models[0];
#endif
