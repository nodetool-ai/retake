// Zero-dependency C11 test harness for native CLAP plugins (Retake.clap & Retake-Presets.clap).
// Compile: clang -O2 -pthread -Iwebclap/vendor webclap/test/native.c -ldl -lm
#define _POSIX_C_SOURCE 200809L

#include <ctype.h>
#include <dlfcn.h>
#include <float.h>
#include <math.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include <clap/entry.h>
#include <clap/ext/audio-ports.h>
#include <clap/ext/latency.h>
#include <clap/ext/note-ports.h>
#include <clap/ext/params.h>
#include <clap/ext/state.h>
#include <clap/factory/plugin-factory.h>

#define CHECK(cond, ...)                                                                           \
    do {                                                                                           \
        if (!(cond)) {                                                                             \
            fprintf(stderr, "FAIL (%s:%d): ", __FILE__, __LINE__);                                 \
            fprintf(stderr, __VA_ARGS__);                                                          \
            fprintf(stderr, "\n");                                                                 \
            exit(1);                                                                               \
        }                                                                                          \
    } while (0)

#ifdef __APPLE__
#define RETAKE_CLAP_PATH "build/clap/Retake.clap/Contents/MacOS/Retake"
#define RETAKE_PRESETS_CLAP_PATH "build/clap/Retake-Presets.clap/Contents/MacOS/Retake-Presets"
#else
#define RETAKE_CLAP_PATH "build/clap/Retake.clap"
#define RETAKE_PRESETS_CLAP_PATH "build/clap/Retake-Presets.clap"
#endif

#define RETAKE_PRESETS_JSON_PATH "build/clap/presets.json"

typedef struct {
    const char *slug;
    const char *id;
    const char *name;
    const char *sound;
} model_expect_t;

static const model_expect_t expected_models[] = {
#define MODEL(ID, NAME, SOUND) {ID, "ai.nodetool.retake." ID, "Retake " NAME, SOUND},
#include "../models.inc"
#undef MODEL
};
static const uint32_t expected_model_count =
    (uint32_t)(sizeof(expected_models) / sizeof(expected_models[0]));

// Host stub with atomic rescan counter for thread-safe state round-trip tests.
typedef struct {
    _Atomic uint64_t rescan_calls;
} test_host_ctx_t;

static void CLAP_ABI host_params_rescan(const clap_host_t *host, clap_param_rescan_flags flags) {
    (void)flags;
    test_host_ctx_t *ctx = (test_host_ctx_t *)host->host_data;
    if (ctx)
        atomic_fetch_add_explicit(&ctx->rescan_calls, 1, memory_order_relaxed);
}

static void CLAP_ABI host_params_clear(const clap_host_t *host, clap_id param_id,
                                       clap_param_clear_flags flags) {
    (void)host;
    (void)param_id;
    (void)flags;
}

static void CLAP_ABI host_params_request_flush(const clap_host_t *host) {
    (void)host;
}

static const clap_host_params_t g_host_params = {
    host_params_rescan,
    host_params_clear,
    host_params_request_flush,
};

static const void *CLAP_ABI host_get_extension(const clap_host_t *host, const char *extension_id) {
    (void)host;
    if (extension_id && strcmp(extension_id, CLAP_EXT_PARAMS) == 0)
        return &g_host_params;
    return NULL;
}

static void CLAP_ABI host_noop(const clap_host_t *host) {
    (void)host;
}

static clap_host_t make_host(test_host_ctx_t *ctx) {
    atomic_init(&ctx->rescan_calls, 0);
    return (clap_host_t){
        .clap_version = CLAP_VERSION_INIT,
        .host_data = ctx,
        .name = "Retake Native Test Host",
        .vendor = "Retake",
        .url = "https://github.com/nodetool-ai/retake",
        .version = "0.3.0",
        .get_extension = host_get_extension,
        .request_restart = host_noop,
        .request_process = host_noop,
        .request_callback = host_noop,
    };
}

// Event list helpers
typedef union {
    clap_event_header_t header;
    clap_event_note_t note;
    clap_event_midi_t midi;
    clap_event_param_value_t param;
} any_event_t;

typedef struct {
    any_event_t events[16];
    uint32_t count;
} event_list_t;

static uint32_t CLAP_ABI ev_size(const clap_input_events_t *list) {
    return ((const event_list_t *)list->ctx)->count;
}

static const clap_event_header_t *CLAP_ABI ev_get(const clap_input_events_t *list, uint32_t index) {
    const event_list_t *el = (const event_list_t *)list->ctx;
    return index < el->count ? &el->events[index].header : NULL;
}

static bool CLAP_ABI out_ev_push(const clap_output_events_t *list,
                                 const clap_event_header_t *event) {
    (void)list;
    (void)event;
    return true;
}

static clap_input_events_t as_input_events(event_list_t *el) {
    return (clap_input_events_t){.ctx = el, .size = ev_size, .get = ev_get};
}

static void push_note(event_list_t *el, uint16_t type, uint32_t time, int16_t key, double vel,
                      int32_t note_id) {
    CHECK(el->count < 16, "event_list overflow");
    clap_event_note_t ev = {
        .header =
            {
                .size = sizeof(clap_event_note_t),
                .time = time,
                .space_id = CLAP_CORE_EVENT_SPACE_ID,
                .type = type,
                .flags = 0,
            },
        .note_id = note_id,
        .port_index = 0,
        .channel = 0,
        .key = key,
        .velocity = vel,
    };
    el->events[el->count++].note = ev;
}

static void push_midi(event_list_t *el, uint32_t time, uint8_t b0, uint8_t b1, uint8_t b2) {
    CHECK(el->count < 16, "event_list overflow");
    clap_event_midi_t ev = {
        .header =
            {
                .size = sizeof(clap_event_midi_t),
                .time = time,
                .space_id = CLAP_CORE_EVENT_SPACE_ID,
                .type = CLAP_EVENT_MIDI,
                .flags = 0,
            },
        .port_index = 0,
        .data = {b0, b1, b2},
    };
    el->events[el->count++].midi = ev;
}

static void push_param(event_list_t *el, uint32_t time, clap_id id, double value) {
    CHECK(el->count < 16, "event_list overflow");
    clap_event_param_value_t ev = {
        .header =
            {
                .size = sizeof(clap_event_param_value_t),
                .time = time,
                .space_id = CLAP_CORE_EVENT_SPACE_ID,
                .type = CLAP_EVENT_PARAM_VALUE,
                .flags = 0,
            },
        .param_id = id,
        .cookie = NULL,
        .note_id = -1,
        .port_index = -1,
        .channel = -1,
        .key = -1,
        .value = value,
    };
    el->events[el->count++].param = ev;
}

// Chunked state streams for testing short reads/writes.
typedef struct {
    uint8_t data[256];
    size_t len;
    size_t pos;
    size_t chunk_max;
} mem_stream_t;

static int64_t CLAP_ABI mem_write(const clap_ostream_t *stream, const void *buffer, uint64_t size) {
    mem_stream_t *m = (mem_stream_t *)stream->ctx;
    if (!m || !buffer)
        return -1;
    uint64_t n = size;
    if (m->chunk_max > 0 && n > m->chunk_max)
        n = m->chunk_max;
    if (m->len + n > sizeof(m->data))
        return -1;
    memcpy(m->data + m->len, buffer, (size_t)n);
    m->len += (size_t)n;
    return (int64_t)n;
}

static int64_t CLAP_ABI mem_read(const clap_istream_t *stream, void *buffer, uint64_t size) {
    mem_stream_t *m = (mem_stream_t *)stream->ctx;
    if (!m || !buffer)
        return -1;
    if (m->pos >= m->len)
        return 0;
    uint64_t rem = m->len - m->pos;
    uint64_t n = size < rem ? size : rem;
    if (m->chunk_max > 0 && n > m->chunk_max)
        n = m->chunk_max;
    memcpy(buffer, m->data + m->pos, (size_t)n);
    m->pos += (size_t)n;
    return (int64_t)n;
}

// Key selection matching webclap/test/plugin.mjs
static int16_t key_for_model(const char *slug, const char *sound) {
    if (slug) {
        static const struct {
            const char *slug;
            int16_t key;
        } physical_keys[] = {
            {"grand-piano", 60},  {"trumpet", 60},      {"french-horn", 60}, {"trombone", 48},
            {"tuba", 36},         {"violin", 69},       {"cello", 50},       {"double-bass", 36},
            {"clarinet", 60},     {"tenor-sax", 55},    {"wood-flute", 72},  {"shakuhachi", 62},
            {"ocarina", 72},      {"vocal-tract", 60},  {"marimba", 60},     {"glockenspiel", 72},
            {"taiko", 36},        {"gong", 43},         {"singing-bowl", 60}, {"handpan", 50},
        };
        for (size_t i = 0; i < sizeof(physical_keys) / sizeof(physical_keys[0]); ++i) {
            if (strcmp(slug, physical_keys[i].slug) == 0)
                return physical_keys[i].key;
        }
    }
    if (strncmp(sound, "kit_", 4) == 0)
        return 48;
    if (strcmp(sound, "rt_bs_analog_drum_kit") == 0 || strstr(sound, "bass") || strstr(sound, "_sc_b") || strstr(sound, "_bl1_") ||
        strstr(sound, "_tb303_"))
        return 36;
    return 60;
}

static bool is_valid_sample(float x) {
    if (!isfinite(x))
        return false;
    float ax = fabsf(x);
    return ax == 0.0f || ax >= FLT_MIN;
}

static clap_process_status render_block(const clap_plugin_t *plugin, float *left, float *right,
                                        uint32_t frames, event_list_t *events,
                                        int64_t *steady_time) {
    float *ptrs[2] = {left, right};
    clap_audio_buffer_t out_buf = {
        .data32 = ptrs,
        .data64 = NULL,
        .channel_count = 2,
        .latency = 0,
        .constant_mask = 0,
    };
    event_list_t empty = {.count = 0};
    clap_input_events_t in_ev = as_input_events(events ? events : &empty);
    clap_output_events_t out_ev = {.ctx = NULL, .try_push = out_ev_push};
    clap_process_t proc = {
        .steady_time = *steady_time,
        .frames_count = frames,
        .transport = NULL,
        .audio_inputs = NULL,
        .audio_outputs = &out_buf,
        .audio_inputs_count = 0,
        .audio_outputs_count = 1,
        .in_events = &in_ev,
        .out_events = &out_ev,
    };
    clap_process_status st = plugin->process(plugin, &proc);
    *steady_time += (int64_t)frames;
    return st;
}

static void check_ports_and_params(const clap_plugin_t *plugin, const char *label) {
    const clap_plugin_audio_ports_t *audio =
        (const clap_plugin_audio_ports_t *)plugin->get_extension(plugin, CLAP_EXT_AUDIO_PORTS);
    const clap_plugin_note_ports_t *notes =
        (const clap_plugin_note_ports_t *)plugin->get_extension(plugin, CLAP_EXT_NOTE_PORTS);
    const clap_plugin_params_t *params =
        (const clap_plugin_params_t *)plugin->get_extension(plugin, CLAP_EXT_PARAMS);
    const clap_plugin_latency_t *latency =
        (const clap_plugin_latency_t *)plugin->get_extension(plugin, CLAP_EXT_LATENCY);
    const clap_plugin_state_t *state =
        (const clap_plugin_state_t *)plugin->get_extension(plugin, CLAP_EXT_STATE);

    CHECK(audio != NULL, "%s: missing audio-ports extension", label);
    CHECK(notes != NULL, "%s: missing note-ports extension", label);
    CHECK(params != NULL, "%s: missing params extension", label);
    CHECK(latency != NULL, "%s: missing latency extension", label);
    CHECK(state != NULL, "%s: missing state extension", label);

    CHECK(audio->count(plugin, true) == 0, "%s: expected 0 audio input ports", label);
    CHECK(audio->count(plugin, false) == 1, "%s: expected 1 audio output port", label);
    clap_audio_port_info_t ainfo;
    memset(&ainfo, 0, sizeof(ainfo));
    CHECK(audio->get(plugin, 0, false, &ainfo), "%s: audio_ports->get failed", label);
    CHECK(ainfo.channel_count == 2, "%s: expected stereo output, got %u", label,
          ainfo.channel_count);
    CHECK((ainfo.flags & CLAP_AUDIO_PORT_IS_MAIN) != 0, "%s: output port not main", label);

    CHECK(notes->count(plugin, true) == 1, "%s: expected 1 note input port", label);
    CHECK(notes->count(plugin, false) == 0, "%s: expected 0 note output ports", label);
    clap_note_port_info_t ninfo;
    memset(&ninfo, 0, sizeof(ninfo));
    CHECK(notes->get(plugin, 0, true, &ninfo), "%s: note_ports->get failed", label);
    CHECK((ninfo.supported_dialects & CLAP_NOTE_DIALECT_MIDI) != 0 &&
              (ninfo.supported_dialects & CLAP_NOTE_DIALECT_CLAP) != 0,
          "%s: note port missing MIDI/CLAP dialect", label);

    CHECK(params->count(plugin) == 1, "%s: expected 1 param, got %u", label, params->count(plugin));
    clap_param_info_t pinfo;
    memset(&pinfo, 0, sizeof(pinfo));
    CHECK(params->get_info(plugin, 0, &pinfo), "%s: params->get_info failed", label);
    CHECK(strcmp(pinfo.name, "Level") == 0, "%s: param name '%s' != 'Level'", label, pinfo.name);
    CHECK(pinfo.default_value == 100.0, "%s: default_value %g != 100", label, pinfo.default_value);
    double val = -1.0;
    CHECK(params->get_value(plugin, pinfo.id, &val) && val == 100.0,
          "%s: initial Level %g != 100", label, val);
}

static void check_instrument_at_rate(const clap_plugin_t *plugin, const char *label, int16_t key,
                                     double rate, bool full_checks) {
    const clap_plugin_latency_t *latency =
        (const clap_plugin_latency_t *)plugin->get_extension(plugin, CLAP_EXT_LATENCY);
    const uint32_t block = (rate == 96000.0) ? 511 : 128;
    const uint32_t start_offset = 37;
    const bool swell = strcmp(label, "ai.nodetool.retake.preset.bs-swell") == 0;
    const uint32_t total_frames = (swell ? 2u : 1u) * (uint32_t)rate + start_offset;

    CHECK(plugin->activate(plugin, rate, 1, 512), "%s @ %.0f Hz: activate failed", label, rate);

    uint32_t expected_latency = (rate == 48000.0) ? 0u : (uint32_t)ceil(32.0 * rate / 48000.0);
    uint32_t actual_latency = latency->get(plugin);
    CHECK(actual_latency == expected_latency, "%s @ %.0f Hz: latency %u != expected %u", label,
          rate, actual_latency, expected_latency);

    CHECK(plugin->start_processing(plugin), "%s @ %.0f Hz: start_processing failed", label, rate);

    float left[512];
    float right[512];
    int64_t steady = 0;
    float peak_l = 0.0f;
    float peak_r = 0.0f;

    uint32_t rendered = 0;
    while (rendered < total_frames) {
        uint32_t n = total_frames - rendered;
        if (n > block)
            n = block;
        event_list_t ev = {.count = 0};
        if (rendered == 0)
            push_note(&ev, CLAP_EVENT_NOTE_ON, start_offset, key, 0.8, 1);

        clap_process_status st = render_block(plugin, left, right, n, &ev, &steady);
        CHECK(st == CLAP_PROCESS_CONTINUE, "%s @ %.0f Hz: process returned %d", label, rate, st);

        for (uint32_t i = 0; i < n; ++i) {
            CHECK(is_valid_sample(left[i]) && is_valid_sample(right[i]),
                  "%s @ %.0f Hz: invalid/subnormal sample at frame %u (L=%g R=%g)", label, rate,
                  rendered + i, (double)left[i], (double)right[i]);
            if (rendered + i < start_offset) {
                CHECK(left[i] == 0.0f && right[i] == 0.0f,
                      "%s @ %.0f Hz: non-zero sample before note-on offset at frame %u (L=%g R=%g)",
                      label, rate, rendered + i, (double)left[i], (double)right[i]);
            }
            float al = fabsf(left[i]);
            float ar = fabsf(right[i]);
            if (al > peak_l)
                peak_l = al;
            if (ar > peak_r)
                peak_r = ar;
        }
        rendered += n;
    }

    CHECK(peak_l > 0.001f && peak_l < 1.0f && peak_r > 0.001f && peak_r < 1.0f,
          "%s @ %.0f Hz: peak out of range (L=%g R=%g)", label, rate, (double)peak_l,
          (double)peak_r);

    if (full_checks) {
        // Note-off block must be finite and non-subnormal.
        event_list_t ev_off = {.count = 0};
        push_note(&ev_off, CLAP_EVENT_NOTE_OFF, 5, key, 0.0, 1);
        CHECK(render_block(plugin, left, right, block, &ev_off, &steady) == CLAP_PROCESS_CONTINUE,
              "%s @ %.0f Hz: note-off process failed", label, rate);
        for (uint32_t i = 0; i < block; ++i) {
            CHECK(is_valid_sample(left[i]) && is_valid_sample(right[i]),
                  "%s @ %.0f Hz: invalid sample on note-off", label, rate);
        }

        // Reset must yield exact silence on next block.
        plugin->reset(plugin);
        CHECK(render_block(plugin, left, right, block, NULL, &steady) == CLAP_PROCESS_CONTINUE,
              "%s @ %.0f Hz: post-reset process failed", label, rate);
        for (uint32_t i = 0; i < block; ++i) {
            CHECK(left[i] == 0.0f && right[i] == 0.0f,
                  "%s @ %.0f Hz: non-silent after reset at frame %u (L=%g R=%g)", label, rate, i,
                  (double)left[i], (double)right[i]);
        }

        // MIDI Note-On followed by MIDI CC 120 (All Sound Off).
        uint32_t midi_frames = (uint32_t)(swell ? 2.0 * rate : rate / 4.0);
        uint32_t mpos = 0;
        float mpeak_l = 0.0f;
        float mpeak_r = 0.0f;
        while (mpos < midi_frames) {
            uint32_t n = midi_frames - mpos;
            if (n > block)
                n = block;
            event_list_t mev = {.count = 0};
            if (mpos == 0)
                push_midi(&mev, 13, 0x91, (uint8_t)key, 102);
            CHECK(render_block(plugin, left, right, n, &mev, &steady) == CLAP_PROCESS_CONTINUE,
                  "%s @ %.0f Hz: MIDI process failed", label, rate);
            for (uint32_t i = 0; i < n; ++i) {
                CHECK(is_valid_sample(left[i]) && is_valid_sample(right[i]),
                      "%s @ %.0f Hz: invalid MIDI sample", label, rate);
                float al = fabsf(left[i]);
                float ar = fabsf(right[i]);
                if (al > mpeak_l)
                    mpeak_l = al;
                if (ar > mpeak_r)
                    mpeak_r = ar;
            }
            mpos += n;
        }
        CHECK(mpeak_l > 0.001f && mpeak_l < 1.0f && mpeak_r > 0.001f && mpeak_r < 1.0f,
              "%s @ %.0f Hz: MIDI peak out of range (L=%g R=%g)", label, rate, (double)mpeak_l,
              (double)mpeak_r);

        // MIDI CC 120 at sample 19 must silence [19..block).
        event_list_t cc120 = {.count = 0};
        push_midi(&cc120, 19, 0xb1, 120, 0);
        CHECK(render_block(plugin, left, right, block, &cc120, &steady) == CLAP_PROCESS_CONTINUE,
              "%s @ %.0f Hz: CC 120 process failed", label, rate);
        for (uint32_t i = 19; i < block; ++i) {
            CHECK(left[i] == 0.0f && right[i] == 0.0f,
                  "%s @ %.0f Hz: non-silent after MIDI CC 120 at frame %u (L=%g R=%g)", label, rate,
                  i, (double)left[i], (double)right[i]);
        }
    }

    plugin->stop_processing(plugin);
    plugin->deactivate(plugin);
}

static void check_state_roundtrip(const clap_plugin_factory_t *factory, const clap_host_t *host,
                                  test_host_ctx_t *host_ctx, const clap_plugin_t *plugin,
                                  const char *id) {
    const clap_plugin_params_t *params =
        (const clap_plugin_params_t *)plugin->get_extension(plugin, CLAP_EXT_PARAMS);
    const clap_plugin_state_t *state =
        (const clap_plugin_state_t *)plugin->get_extension(plugin, CLAP_EXT_STATE);

    // Set Level = 35 via flush
    event_list_t ev = {.count = 0};
    push_param(&ev, 0, 1, 35.0);
    clap_input_events_t in_ev = as_input_events(&ev);
    clap_output_events_t out_ev = {.ctx = NULL, .try_push = out_ev_push};
    params->flush(plugin, &in_ev, &out_ev);

    double val = -1.0;
    CHECK(params->get_value(plugin, 1, &val) && val == 35.0, "%s: flush Level=%g != 35", id, val);

    // Save state with 3-byte chunked writes
    mem_stream_t saved = {.len = 0, .pos = 0, .chunk_max = 3};
    clap_ostream_t ostream = {.ctx = &saved, .write = mem_write};
    CHECK(state->save(plugin, &ostream), "%s: state->save failed", id);
    CHECK(saved.len >= 16, "%s: unexpected short state len %zu", id, saved.len);

    // Restore into a second instance with 2-byte chunked reads
    const clap_plugin_t *other = factory->create_plugin(factory, host, id);
    CHECK(other != NULL && other->init(other), "%s: create/init second instance failed", id);
    const clap_plugin_params_t *oparams =
        (const clap_plugin_params_t *)other->get_extension(other, CLAP_EXT_PARAMS);
    const clap_plugin_state_t *ostate =
        (const clap_plugin_state_t *)other->get_extension(other, CLAP_EXT_STATE);

    // Reject truncated state (7 bytes)
    mem_stream_t trunc = saved;
    trunc.len = 7;
    trunc.pos = 0;
    trunc.chunk_max = 2;
    clap_istream_t trunc_in = {.ctx = &trunc, .read = mem_read};
    CHECK(!ostate->load(other, &trunc_in), "%s: truncated state unexpectedly accepted", id);
    double oval = -1.0;
    CHECK(oparams->get_value(other, 1, &oval) && oval == 100.0,
          "%s: truncated load mutated Level to %g", id, oval);

    // Restore full state with 2-byte reads
    uint64_t rescans_before = atomic_load_explicit(&host_ctx->rescan_calls, memory_order_relaxed);
    mem_stream_t full = saved;
    full.pos = 0;
    full.chunk_max = 2;
    clap_istream_t full_in = {.ctx = &full, .read = mem_read};
    CHECK(ostate->load(other, &full_in), "%s: full state->load failed", id);
    CHECK(oparams->get_value(other, 1, &oval) && oval == 35.0,
          "%s: restored Level=%g != 35", id, oval);
    uint64_t rescans_after = atomic_load_explicit(&host_ctx->rescan_calls, memory_order_relaxed);
    CHECK(rescans_after > rescans_before, "%s: state->load did not notify host rescan", id);

    other->destroy(other);
}

// ---- Multi-threaded DAW stress test ----

typedef struct {
    const clap_plugin_t *plugin;
    const char *id;
    int16_t key;
    _Atomic int *ready_count;
    _Atomic bool *go_flag;
    _Atomic int *done_count;
    bool ok;
    char error[256];
} stress_worker_t;

static void *stress_audio_thread(void *arg) {
    stress_worker_t *w = (stress_worker_t *)arg;
    atomic_fetch_add_explicit(w->ready_count, 1, memory_order_acq_rel);
    while (!atomic_load_explicit(w->go_flag, memory_order_acquire)) {
        // spin briefly until all 8 workers are ready
    }

    if (!w->plugin->start_processing(w->plugin)) {
        snprintf(w->error, sizeof(w->error), "%s: start_processing failed", w->id);
        atomic_fetch_add_explicit(w->done_count, 1, memory_order_release);
        return NULL;
    }

    float left[256];
    float right[256];
    int64_t steady = 0;
    float peak_l = 0.0f;
    float peak_r = 0.0f;
    w->ok = true;

    for (int blk = 0; blk < 150; ++blk) {
        event_list_t ev = {.count = 0};
        if (blk == 0) {
            push_midi(&ev, 0, 0xb0, 64, 127); // sustain down
            push_midi(&ev, 16, 0x90, (uint8_t)w->key, 108);
        } else if (blk == 20) {
            push_midi(&ev, 10, 0xe0, 0x00, 0x58); // pitch bend up
        } else if (blk == 40) {
            push_midi(&ev, 10, 0xe0, 0x00, 0x40); // pitch bend center
        } else if (blk == 60) {
            push_midi(&ev, 5, 0xb0, 64, 0); // sustain up
            push_midi(&ev, 10, 0x80, (uint8_t)w->key, 0);
        } else if (blk == 80) {
            push_midi(&ev, 8, 0x90, (uint8_t)w->key, 100);
        } else if (blk == 120) {
            push_midi(&ev, 12, 0x80, (uint8_t)w->key, 0);
        }

        clap_process_status st = render_block(w->plugin, left, right, 256, &ev, &steady);
        if (st != CLAP_PROCESS_CONTINUE) {
            w->ok = false;
            snprintf(w->error, sizeof(w->error), "%s: process returned %d at block %d", w->id, st,
                     blk);
            break;
        }
        for (uint32_t i = 0; i < 256; ++i) {
            if (!is_valid_sample(left[i]) || !is_valid_sample(right[i])) {
                w->ok = false;
                snprintf(w->error, sizeof(w->error),
                         "%s: NaN/Inf/subnormal at block %d frame %u (L=%g R=%g)", w->id, blk, i,
                         (double)left[i], (double)right[i]);
                break;
            }
            float al = fabsf(left[i]);
            float ar = fabsf(right[i]);
            if (al > peak_l)
                peak_l = al;
            if (ar > peak_r)
                peak_r = ar;
        }
        if (!w->ok)
            break;
    }

    if (w->ok && !(peak_l > 0.001f && peak_l < 1.0f && peak_r > 0.001f && peak_r < 1.0f)) {
        w->ok = false;
        snprintf(w->error, sizeof(w->error), "%s: peak out of range (L=%g R=%g)", w->id,
                 (double)peak_l, (double)peak_r);
    }

    atomic_fetch_add_explicit(w->done_count, 1, memory_order_release);
    return NULL;
}

typedef struct {
    const clap_plugin_t *plugin;
    const char *id;
    int16_t key;
    bool ok;
    char error[256];
} lifecycle_worker_t;

static void *cross_thread_render_worker(void *arg) {
    lifecycle_worker_t *w = (lifecycle_worker_t *)arg;
    w->ok = false;
    if (!w->plugin->start_processing(w->plugin)) {
        snprintf(w->error, sizeof(w->error), "%s: start_processing failed on worker", w->id);
        return NULL;
    }
    float left[256];
    float right[256];
    int64_t steady = 0;
    float peak_l = 0.0f;
    float peak_r = 0.0f;
    for (int blk = 0; blk < 30; ++blk) {
        event_list_t ev = {.count = 0};
        if (blk == 0)
            push_note(&ev, CLAP_EVENT_NOTE_ON, 16, w->key, 0.8, 1);
        clap_process_status st = render_block(w->plugin, left, right, 256, &ev, &steady);
        if (st != CLAP_PROCESS_CONTINUE) {
            snprintf(w->error, sizeof(w->error), "%s: worker process returned %d", w->id, st);
            w->plugin->stop_processing(w->plugin);
            return NULL;
        }
        for (uint32_t i = 0; i < 256; ++i) {
            if (!is_valid_sample(left[i]) || !is_valid_sample(right[i])) {
                snprintf(w->error, sizeof(w->error), "%s: invalid sample on worker", w->id);
                w->plugin->stop_processing(w->plugin);
                return NULL;
            }
            float al = fabsf(left[i]);
            float ar = fabsf(right[i]);
            if (al > peak_l)
                peak_l = al;
            if (ar > peak_r)
                peak_r = ar;
        }
    }
    w->plugin->stop_processing(w->plugin);
    if (!(peak_l > 0.001f && peak_l < 1.0f && peak_r > 0.001f && peak_r < 1.0f)) {
        snprintf(w->error, sizeof(w->error), "%s: worker peak out of range (L=%g R=%g)", w->id,
                 (double)peak_l, (double)peak_r);
        return NULL;
    }
    w->ok = true;
    return NULL;
}

static void run_multithreaded_stress_test(const clap_plugin_factory_t *factory,
                                          const clap_host_t *host) {
    static const struct {
        const char *slug;
        const char *id;
        int16_t key;
    } targets[8] = {
        {"grand-piano", "ai.nodetool.retake.grand-piano", 60},
        {"violin", "ai.nodetool.retake.violin", 69},
        {"moogx", "ai.nodetool.retake.moogx", 36},
        {"dxxx", "ai.nodetool.retake.dxxx", 60},
        {"fablesynth", "ai.nodetool.retake.fablesynth", 60},
        {"jupiter8", "ai.nodetool.retake.jupiter8", 60},
        {"sampler", "ai.nodetool.retake.sampler", 60},
        {"tr808", "ai.nodetool.retake.tr808", 48},
    };

    const clap_plugin_t *plugins[8];
    const clap_plugin_params_t *params[8];
    const clap_plugin_state_t *states[8];
    mem_stream_t saved_80[8];
    mem_stream_t saved_100[8];

    // Create and activate all 8 instances simultaneously on the main thread.
    for (int i = 0; i < 8; ++i) {
        plugins[i] = factory->create_plugin(factory, host, targets[i].id);
        CHECK(plugins[i] != NULL && plugins[i]->init(plugins[i]),
              "stress: create/init failed for %s", targets[i].id);
        params[i] = (const clap_plugin_params_t *)plugins[i]->get_extension(plugins[i],
                                                                            CLAP_EXT_PARAMS);
        states[i] =
            (const clap_plugin_state_t *)plugins[i]->get_extension(plugins[i], CLAP_EXT_STATE);

        // Pre-capture valid states at 100% and 80% so concurrent load_state keeps output audible.
        saved_100[i] = (mem_stream_t){.len = 0, .pos = 0, .chunk_max = 0};
        clap_ostream_t os100 = {.ctx = &saved_100[i], .write = mem_write};
        CHECK(states[i]->save(plugins[i], &os100), "stress: save 100 failed");

        event_list_t ev = {.count = 0};
        push_param(&ev, 0, 1, 80.0);
        clap_input_events_t in_ev = as_input_events(&ev);
        clap_output_events_t out_ev = {.ctx = NULL, .try_push = out_ev_push};
        params[i]->flush(plugins[i], &in_ev, &out_ev);

        saved_80[i] = (mem_stream_t){.len = 0, .pos = 0, .chunk_max = 0};
        clap_ostream_t os80 = {.ctx = &saved_80[i], .write = mem_write};
        CHECK(states[i]->save(plugins[i], &os80), "stress: save 80 failed");

        // Restore to 100 before activation.
        mem_stream_t r = saved_100[i];
        r.pos = 0;
        clap_istream_t is = {.ctx = &r, .read = mem_read};
        CHECK(states[i]->load(plugins[i], &is), "stress: restore 100 failed");

        CHECK(plugins[i]->activate(plugins[i], 48000.0, 1, 256), "stress: activate failed for %s",
              targets[i].id);
    }

    _Atomic int ready_count = 0;
    _Atomic bool go_flag = false;
    _Atomic int done_count = 0;
    pthread_t threads[8];
    stress_worker_t workers[8];

    for (int i = 0; i < 8; ++i) {
        workers[i] = (stress_worker_t){
            .plugin = plugins[i],
            .id = targets[i].id,
            .key = targets[i].key,
            .ready_count = &ready_count,
            .go_flag = &go_flag,
            .done_count = &done_count,
            .ok = false,
            .error = {0},
        };
        CHECK(pthread_create(&threads[i], NULL, stress_audio_thread, &workers[i]) == 0,
              "stress: pthread_create %d failed", i);
    }

    while (atomic_load_explicit(&ready_count, memory_order_acquire) < 8) {
    }
    atomic_store_explicit(&go_flag, true, memory_order_release);

    // Concurrently hammer param_get, save_state, and load_state from the main thread.
    uint64_t main_ops = 0;
    while (atomic_load_explicit(&done_count, memory_order_acquire) < 8) {
        for (int i = 0; i < 8; ++i) {
            double v = -1.0;
            CHECK(params[i]->get_value(plugins[i], 1, &v) && v >= 0.0 && v <= 100.0,
                  "stress: concurrent param_get invalid value %g", v);

            mem_stream_t tmp = {.len = 0, .pos = 0, .chunk_max = 0};
            clap_ostream_t os = {.ctx = &tmp, .write = mem_write};
            CHECK(states[i]->save(plugins[i], &os) && tmp.len >= 16,
                  "stress: concurrent save_state failed");

            mem_stream_t src = (main_ops & 1) ? saved_100[i] : saved_80[i];
            src.pos = 0;
            clap_istream_t is = {.ctx = &src, .read = mem_read};
            CHECK(states[i]->load(plugins[i], &is), "stress: concurrent load_state failed");
            main_ops++;
        }
    }

    for (int i = 0; i < 8; ++i) {
        CHECK(pthread_join(threads[i], NULL) == 0, "stress: pthread_join %d failed", i);
        CHECK(workers[i].ok, "stress worker %d failed: %s", i, workers[i].error);
    }

    // Stop, deactivate, and destroy on the main thread.
    for (int i = 0; i < 8; ++i) {
        plugins[i]->stop_processing(plugins[i]);
        plugins[i]->deactivate(plugins[i]);
        plugins[i]->destroy(plugins[i]);
    }

    // 10 rounds of cross-thread activate (main) -> render (worker) -> deactivate (main).
    for (int round = 0; round < 10; ++round) {
        int idx = round % 8;
        const clap_plugin_t *p = factory->create_plugin(factory, host, targets[idx].id);
        CHECK(p != NULL && p->init(p), "cross-thread round %d: create/init failed", round);
        CHECK(p->activate(p, 48000.0, 1, 256), "cross-thread round %d: activate failed", round);

        lifecycle_worker_t lw = {
            .plugin = p,
            .id = targets[idx].id,
            .key = targets[idx].key,
            .ok = false,
            .error = {0},
        };
        pthread_t th;
        CHECK(pthread_create(&th, NULL, cross_thread_render_worker, &lw) == 0,
              "cross-thread round %d: pthread_create failed", round);
        CHECK(pthread_join(th, NULL) == 0, "cross-thread round %d: pthread_join failed", round);
        CHECK(lw.ok, "cross-thread round %d failed: %s", round, lw.error);

        p->deactivate(p);
        p->destroy(p);
    }

    printf("Multi-threaded DAW stress test passed (8 concurrent audio threads x 150 blocks, "
           "%llu concurrent main-thread param/state ops, 10 cross-thread lifecycle rounds)\n",
           (unsigned long long)main_ops);
}

// ---- Minimal zero-dependency parser for build/clap/presets.json ----

typedef struct {
    char *id;
    char *name;
    char *sound;
} preset_entry_t;

static void skip_ws(const char **p) {
    while (**p && isspace((unsigned char)**p))
        (*p)++;
}

static char *parse_json_string(const char **p) {
    skip_ws(p);
    CHECK(**p == '"', "presets.json: expected '\"'");
    (*p)++;
    size_t cap = 64;
    size_t len = 0;
    char *buf = (char *)malloc(cap);
    CHECK(buf != NULL, "out of memory");
    while (**p && **p != '"') {
        char c = *(*p)++;
        if (c == '\\') {
            char esc = *(*p)++;
            switch (esc) {
            case '"': c = '"'; break;
            case '\\': c = '\\'; break;
            case '/': c = '/'; break;
            case 'b': c = '\b'; break;
            case 'f': c = '\f'; break;
            case 'n': c = '\n'; break;
            case 'r': c = '\r'; break;
            case 't': c = '\t'; break;
            default: c = esc; break;
            }
        }
        if (len + 2 > cap) {
            cap *= 2;
            buf = (char *)realloc(buf, cap);
            CHECK(buf != NULL, "out of memory");
        }
        buf[len++] = c;
    }
    CHECK(**p == '"', "presets.json: unterminated string");
    (*p)++;
    buf[len] = '\0';
    return buf;
}

static preset_entry_t *load_presets_json(const char *path, size_t *out_count) {
    FILE *f = fopen(path, "rb");
    CHECK(f != NULL, "failed to open %s", path);
    CHECK(fseek(f, 0, SEEK_END) == 0, "fseek failed");
    long sz = ftell(f);
    CHECK(sz > 0, "empty %s", path);
    rewind(f);
    char *text = (char *)malloc((size_t)sz + 1);
    CHECK(text != NULL, "out of memory");
    CHECK(fread(text, 1, (size_t)sz, f) == (size_t)sz, "fread failed");
    text[sz] = '\0';
    fclose(f);

    const char *p = text;
    skip_ws(&p);
    CHECK(*p == '[', "presets.json: expected '['");
    p++;

    size_t cap = 512;
    size_t count = 0;
    preset_entry_t *entries = (preset_entry_t *)calloc(cap, sizeof(preset_entry_t));
    CHECK(entries != NULL, "out of memory");

    skip_ws(&p);
    while (*p && *p != ']') {
        CHECK(*p == '{', "presets.json: expected '{'");
        p++;
        preset_entry_t item = {NULL, NULL, NULL};
        skip_ws(&p);
        while (*p && *p != '}') {
            char *k = parse_json_string(&p);
            skip_ws(&p);
            CHECK(*p == ':', "presets.json: expected ':'");
            p++;
            char *v = parse_json_string(&p);
            if (strcmp(k, "id") == 0)
                item.id = v;
            else if (strcmp(k, "name") == 0)
                item.name = v;
            else if (strcmp(k, "sound") == 0)
                item.sound = v;
            else
                free(v);
            free(k);
            skip_ws(&p);
            if (*p == ',') {
                p++;
                skip_ws(&p);
            }
        }
        CHECK(*p == '}', "presets.json: expected '}'");
        p++;
        CHECK(item.id && item.name && item.sound, "presets.json: incomplete object at %zu", count);
        if (count == cap) {
            cap *= 2;
            entries = (preset_entry_t *)realloc(entries, cap * sizeof(preset_entry_t));
            CHECK(entries != NULL, "out of memory");
        }
        entries[count++] = item;
        skip_ws(&p);
        if (*p == ',') {
            p++;
            skip_ws(&p);
        }
    }
    CHECK(*p == ']', "presets.json: expected ']'");
    free(text);
    *out_count = count;
    return entries;
}

static const clap_plugin_factory_t *load_clap_factory(const char *path, void **out_handle,
                                                      const clap_plugin_entry_t **out_entry) {
    void *handle = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    CHECK(handle != NULL, "dlopen(%s) failed: %s", path, dlerror());

    const clap_plugin_entry_t *entry =
        (const clap_plugin_entry_t *)dlsym(handle, "clap_entry");
    CHECK(entry != NULL, "dlsym(clap_entry) failed for %s: %s", path, dlerror());
    CHECK(clap_version_is_compatible(entry->clap_version),
          "%s: incompatible clap_version %u.%u.%u", path, entry->clap_version.major,
          entry->clap_version.minor, entry->clap_version.revision);
    CHECK(entry->init(path), "%s: clap_entry->init() returned false", path);
    CHECK(entry->get_factory("invalid.factory.id") == NULL,
          "%s: unknown factory ID should return NULL", path);

    const clap_plugin_factory_t *factory =
        (const clap_plugin_factory_t *)entry->get_factory(CLAP_PLUGIN_FACTORY_ID);
    CHECK(factory != NULL, "%s: missing CLAP_PLUGIN_FACTORY_ID", path);

    *out_handle = handle;
    *out_entry = entry;
    return factory;
}

static double now_seconds(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

int main(void) {
    double t0 = now_seconds();
    test_host_ctx_t host_ctx;
    clap_host_t host = make_host(&host_ctx);

    // ---- 1. Retake.clap (51 named instruments) ----
    void *named_handle = NULL;
    const clap_plugin_entry_t *named_entry = NULL;
    const clap_plugin_factory_t *named_factory =
        load_clap_factory(RETAKE_CLAP_PATH, &named_handle, &named_entry);

    uint32_t named_count = named_factory->get_plugin_count(named_factory);
    CHECK(named_count == 51 && named_count == expected_model_count,
          "Retake.clap plugin count %u != 51", named_count);

    for (uint32_t i = 0; i < named_count; ++i) {
        const clap_plugin_descriptor_t *desc =
            named_factory->get_plugin_descriptor(named_factory, i);
        CHECK(desc != NULL, "descriptor %u is NULL", i);
        CHECK(strcmp(desc->id, expected_models[i].id) == 0,
              "descriptor[%u] id '%s' != '%s'", i, desc->id, expected_models[i].id);
        CHECK(strcmp(desc->name, expected_models[i].name) == 0,
              "descriptor[%u] name '%s' != '%s'", i, desc->name, expected_models[i].name);
    }

    const double rates[3] = {44100.0, 48000.0, 96000.0};
    for (uint32_t i = 0; i < named_count; ++i) {
        const model_expect_t *m = &expected_models[i];
        int16_t key = key_for_model(m->slug, m->sound);
        const clap_plugin_t *plugin = named_factory->create_plugin(named_factory, &host, m->id);
        CHECK(plugin != NULL && plugin->init(plugin), "%s: create/init failed", m->id);
        check_ports_and_params(plugin, m->id);
        for (int r = 0; r < 3; ++r)
            check_instrument_at_rate(plugin, m->id, key, rates[r], true);
        check_state_roundtrip(named_factory, &host, &host_ctx, plugin, m->id);
        plugin->destroy(plugin);
    }
    double t1 = now_seconds();
    printf("Retake.clap passed all %u named instruments at 44.1, 48, and 96 kHz + state round-trip "
           "(%.2fs)\n",
           named_count, t1 - t0);

    // ---- 2. Multi-threaded DAW stress test ----
    run_multithreaded_stress_test(named_factory, &host);
    double t2 = now_seconds();

    named_entry->deinit();
    CHECK(dlclose(named_handle) == 0, "dlclose(Retake.clap) failed");

    // ---- 3. Retake-Presets.clap (all self-contained presets) ----
    size_t preset_json_count = 0;
    preset_entry_t *presets = load_presets_json(RETAKE_PRESETS_JSON_PATH, &preset_json_count);
    CHECK(preset_json_count > 0, "presets.json has 0 entries");

    void *presets_handle = NULL;
    const clap_plugin_entry_t *presets_entry = NULL;
    const clap_plugin_factory_t *presets_factory =
        load_clap_factory(RETAKE_PRESETS_CLAP_PATH, &presets_handle, &presets_entry);

    uint32_t presets_count = presets_factory->get_plugin_count(presets_factory);
    CHECK(presets_count == (uint32_t)preset_json_count,
          "Retake-Presets.clap count %u != presets.json count %zu", presets_count,
          preset_json_count);

    for (uint32_t i = 0; i < presets_count; ++i) {
        const clap_plugin_descriptor_t *desc =
            presets_factory->get_plugin_descriptor(presets_factory, i);
        CHECK(desc != NULL, "preset descriptor %u is NULL", i);
        CHECK(strcmp(desc->id, presets[i].id) == 0, "preset[%u] id '%s' != '%s'", i, desc->id,
              presets[i].id);
        CHECK(strcmp(desc->name, presets[i].name) == 0, "preset[%u] name '%s' != '%s'", i,
              desc->name, presets[i].name);

        int16_t key = key_for_model(NULL, presets[i].sound);
        const clap_plugin_t *plugin =
            presets_factory->create_plugin(presets_factory, &host, presets[i].id);
        CHECK(plugin != NULL && plugin->init(plugin), "%s: create/init failed", presets[i].id);
        check_ports_and_params(plugin, presets[i].id);
        check_instrument_at_rate(plugin, presets[i].id, key, 48000.0, false);
        plugin->destroy(plugin);
    }

    presets_entry->deinit();
    CHECK(dlclose(presets_handle) == 0, "dlclose(Retake-Presets.clap) failed");

    for (size_t i = 0; i < preset_json_count; ++i) {
        free(presets[i].id);
        free(presets[i].name);
        free(presets[i].sound);
    }
    free(presets);

    double t3 = now_seconds();
    printf("Retake-Presets.clap passed all %u presets at 48 kHz (%.2fs)\n", presets_count, t3 - t2);
    printf("ALL NATIVE CLAP TESTS PASSED in %.2fs (%u named x 3 rates + MT stress + %u presets)\n",
           t3 - t0, named_count, presets_count);
    return 0;
}
