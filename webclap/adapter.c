// WebCLAP ABI and planar audio I/O. Blood owns the DSP and each voice bank.
// Native workspace tests exercise the Blood functions directly.
#if defined(__wasm32__)
#include <clap/entry.h>
#include <clap/factory/plugin-factory.h>
#include <clap/ext/audio-ports.h>
#include <clap/ext/note-ports.h>
#include <clap/ext/latency.h>
#include <clap/ext/params.h>
#include <clap/ext/state.h>

extern uint64_t retake_wc_open(const char *, double);
extern uint32_t retake_wc_latency(uint64_t);
extern void retake_wc_event(uint64_t, int32_t, int32_t, double);
extern void retake_wc_choke(uint64_t, int32_t);
extern void retake_wc_render(uint64_t, float *, size_t, double);
extern void retake_wc_close(uint64_t);

// Blood's freestanding wasm32 runtime already defines both functions.
extern void *malloc(size_t);
extern void free(void *);

static bool eq(const char *a, const char *b) {
    if (!a || !b)
        return false;
    while (*a && *a == *b) {
        ++a;
        ++b;
    }
    return *a == *b;
}

static const char *const features[] = {CLAP_PLUGIN_FEATURE_INSTRUMENT,
                                       CLAP_PLUGIN_FEATURE_SYNTHESIZER, CLAP_PLUGIN_FEATURE_STEREO,
                                       NULL};
typedef struct {
    clap_plugin_descriptor_t desc;
    const char *sound;
} model_t;
#define MODEL(ID, NAME, SOUND)                                                                     \
    {{.clap_version = CLAP_VERSION_INIT,                                                           \
      .id = "ai.nodetool.retake." ID,                                                              \
      .name = "Retake " NAME,                                                                      \
      .vendor = "Retake",                                                                          \
      .version = "0.1.0",                                                                          \
      .description = "Retake physical model",                                                      \
      .features = features},                                                                       \
     SOUND}
static const model_t models[] = {
    MODEL("grand-piano", "Grand Piano", "rt_grand_piano"),
    MODEL("trumpet", "Trumpet", "rt_trumpet"),
    MODEL("french-horn", "French Horn", "rt_french_horn"),
    MODEL("trombone", "Trombone", "rt_trombone"),
    MODEL("tuba", "Tuba", "rt_tuba"),
};
#define COUNT (sizeof models / sizeof models[0])
typedef struct {
    clap_plugin_t plugin;
    const clap_host_t *host;
    double level;
    const char *sound;
    uint64_t player;
    // The physical player retriggers a key in place. Keep the latest owner
    // through release so even a sustained note can still receive a choke.
    struct {
        int16_t channel;
        int32_t id;
    } owner[128];
    float scratch[256];
} instance_t;
static instance_t *state(const clap_plugin_t *p) {
    return p->plugin_data;
}
// One host-controlled fader, independent of the player's MIDI CC7 volume.
static uint32_t param_count(const clap_plugin_t *p) {
    return 1;
}
static bool param_info(const clap_plugin_t *p, uint32_t index, clap_param_info_t *info) {
    if (index || !info)
        return false;
    *info = (clap_param_info_t){.id = 1,
                                .name = "Level",
                                .min_value = 0,
                                .max_value = 100,
                                .default_value = 100,
                                .flags = CLAP_PARAM_IS_AUTOMATABLE | CLAP_PARAM_REQUIRES_PROCESS};
    return true;
}
static bool param_get(const clap_plugin_t *p, clap_id id, double *out) {
    if (id != 1 || !out)
        return false;
    *out = state(p)->level;
    return true;
}
static bool param_text(const clap_plugin_t *p, clap_id id, double value, char *out, uint32_t size) {
    if (id != 1 || !out || !(value >= 0 && value <= 100))
        return false;
    int x = (int)(value * 10 + 0.5);
    char text[7];
    int i = 0;
    if (x == 1000)
        text[i++] = '1';
    if (x >= 100)
        text[i++] = '0' + x / 100 % 10;
    text[i++] = '0' + x / 10 % 10;
    text[i++] = '.';
    text[i++] = '0' + x % 10;
    text[i++] = '%';
    text[i++] = 0;
    if (size < (uint32_t)i)
        return false;
    for (int j = 0; j < i; ++j)
        out[j] = text[j];
    return true;
}
static bool param_parse(const clap_plugin_t *p, clap_id id, const char *text, double *out) {
    if (id != 1 || !text || !out || *text < '0' || *text > '9')
        return false;
    double v = 0;
    while (*text >= '0' && *text <= '9')
        v = v * 10 + (*text++ - '0');
    if (*text == '.') {
        text++;
        double f = 0.1;
        while (*text >= '0' && *text <= '9') {
            v += f * (*text++ - '0');
            f *= 0.1;
        }
    }
    if (*text == '%')
        text++;
    if (*text || v > 100)
        return false;
    *out = v;
    return true;
}
static void param_event(instance_t *s, const clap_event_header_t *e) {
    if (!e || e->space_id != CLAP_CORE_EVENT_SPACE_ID || e->type != CLAP_EVENT_PARAM_VALUE ||
        e->size < sizeof(clap_event_param_value_t))
        return;
    const clap_event_param_value_t *pv = (const void *)e;
    if (pv->param_id == 1 && pv->value >= 0 && pv->value <= 100)
        s->level = pv->value;
}
static void flush(const clap_plugin_t *p, const clap_input_events_t *in,
                  const clap_output_events_t *out) {
    if (!in)
        return;
    uint32_t count = in->size(in);
    for (uint32_t i = 0; i < count; ++i)
        param_event(state(p), in->get(in, i));
}
typedef struct {
    uint32_t tag, version;
    double level;
} saved_t;
static bool save_state(const clap_plugin_t *p, const clap_ostream_t *out) {
    const saved_t data = {0x52545048, 1, state(p)->level};
    size_t i = 0;
    while (i < sizeof data) {
        int64_t n = out->write(out, (const char *)&data + i, sizeof data - i);
        if (n <= 0 || n > (int64_t)(sizeof data - i))
            return false;
        i += (size_t)n;
    }
    return true;
}
static bool load_state(const clap_plugin_t *p, const clap_istream_t *in) {
    saved_t data;
    size_t i = 0;
    while (i < sizeof data) {
        int64_t n = in->read(in, (char *)&data + i, sizeof data - i);
        if (n <= 0 || n > (int64_t)(sizeof data - i))
            return false;
        i += (size_t)n;
    }
    if (data.tag != 0x52545048 || data.version != 1 || !(data.level >= 0 && data.level <= 100))
        return false;
    instance_t *s = state(p);
    s->level = data.level;
    const clap_host_params_t *params = s->host->get_extension(s->host, CLAP_EXT_PARAMS);
    if (params && params->rescan)
        params->rescan(s->host, CLAP_PARAM_RESCAN_VALUES);
    return true;
}

static void forget_notes(instance_t *s) {
    for (int k = 0; k < 128; k++)
        s->owner[k].channel = -1;
}

static bool init(const clap_plugin_t *p) {
    return true;
}
static bool activate(const clap_plugin_t *p, double rate, uint32_t min_frames,
                     uint32_t max_frames) {
    instance_t *s = state(p);
    if (s->player || !min_frames || min_frames > max_frames)
        return false;
    forget_notes(s);
    s->player = retake_wc_open(s->sound, rate);
    return s->player != 0;
}
static void deactivate(const clap_plugin_t *p) {
    instance_t *s = state(p);
    if (s->player)
        retake_wc_close(s->player);
    s->player = 0;
}
static void destroy(const clap_plugin_t *p) {
    deactivate(p);
    free(state(p));
}
static bool start(const clap_plugin_t *p) {
    return state(p)->player != 0;
}
static void noop(const clap_plugin_t *p) {
}
static void reset(const clap_plugin_t *p) {
    instance_t *s = state(p);
    if (s->player)
        retake_wc_event(s->player, 0xb0, 120, 0);
    forget_notes(s);
}

static void strike(instance_t *s, int channel, int key, int32_t id, double velocity) {
    s->owner[key].channel = channel;
    s->owner[key].id = id;
    retake_wc_event(s->player, 0x90, key, velocity);
}

// -1 matches any channel, key or note ID. An off for an older strike must
// never release a newer voice on the same key.
static void release(instance_t *s, int channel, int key, int32_t id, bool choke) {
    int first = key < 0 ? 0 : key, last = key < 0 ? 127 : key;
    for (int k = first; k <= last; k++) {
        if (s->owner[k].channel < 0)
            continue;
        if (channel >= 0 && channel != s->owner[k].channel)
            continue;
        if (id >= 0 && id != s->owner[k].id)
            continue;
        if (choke) {
            retake_wc_choke(s->player, k);
            s->owner[k].channel = -1;
        } else {
            retake_wc_event(s->player, 0x80, k, 0);
        }
    }
}

static void event(instance_t *s, const clap_event_header_t *e) {
    if (e->space_id != CLAP_CORE_EVENT_SPACE_ID)
        return;
    if (e->type == CLAP_EVENT_MIDI && e->size >= sizeof(clap_event_midi_t)) {
        const clap_event_midi_t *m = (const void *)e;
        const uint8_t *d = m->data;
        int kind = d[0] & 0xf0, channel = d[0] & 15;
        if (m->port_index != 0 || d[1] > 127 || (kind != 0xd0 && d[2] > 127))
            return;
        if (kind == 0x90 && d[2] > 0)
            strike(s, channel, d[1], -1, d[2] / 127.0);
        else if (kind == 0x80 || kind == 0x90)
            release(s, channel, d[1], -1, false);
        else if (kind == 0xe0)
            retake_wc_event(s->player, kind, 0, (d[1] + 128 * d[2] - 8192) / 8192.0);
        else if (kind == 0xd0)
            retake_wc_event(s->player, kind, 0, d[1] / 127.0);
        else {
            if (kind == 0xb0 && (d[1] == 120 || d[1] == 123))
                forget_notes(s);
            retake_wc_event(s->player, kind, d[1], d[2] / 127.0);
        }
    } else if (e->type <= CLAP_EVENT_NOTE_CHOKE && e->size >= sizeof(clap_event_note_t)) {
        const clap_event_note_t *n = (const void *)e;
        if (n->port_index < -1 || n->port_index > 0 || n->key < -1 || n->key > 127 ||
            n->channel < -1 || n->channel > 15 || n->note_id < -1)
            return;
        if (e->type == CLAP_EVENT_NOTE_ON) {
            if (n->port_index < 0 || n->channel < 0 || n->key < 0 ||
                !(n->velocity >= 0.0 && n->velocity <= 1.0))
                return;
            // Velocity zero starts a voice in CLAP, but releases one in MIDI.
            strike(s, n->channel, n->key, n->note_id, n->velocity == 0 ? 1.0 / 127 : n->velocity);
        } else {
            release(s, n->channel, n->key, n->note_id, e->type == CLAP_EVENT_NOTE_CHOKE);
        }
    }
}

// Render up to the next event, preserving sample offsets. No allocation of output buffers here.
static void render(instance_t *s, float **channels, uint32_t at, uint32_t end) {
    while (at < end) {
        uint32_t n = end - at > 128 ? 128 : end - at;
        retake_wc_render(s->player, s->scratch, n * 2, s->level * 0.01);
        for (uint32_t j = 0; j < n; ++j) {
            channels[0][at + j] = s->scratch[j * 2];
            channels[1][at + j] = s->scratch[j * 2 + 1];
        }
        at += n;
    }
}
static clap_process_status process(const clap_plugin_t *p, const clap_process_t *block) {
    instance_t *s = state(p);
    if (!s->player || block->audio_outputs_count != 1 || !block->audio_outputs)
        return CLAP_PROCESS_ERROR;
    clap_audio_buffer_t *out = block->audio_outputs;
    if (out->channel_count != 2 || !out->data32 || !out->data32[0] || !out->data32[1])
        return CLAP_PROCESS_ERROR;
    out->constant_mask = 0;
    const clap_input_events_t *in = block->in_events;
    uint32_t count = in ? in->size(in) : 0, at = 0;
    for (uint32_t i = 0; i < count; ++i) {
        const clap_event_header_t *e = in->get(in, i);
        if (!e || e->time < at || e->time >= block->frames_count)
            continue;
        render(s, out->data32, at, e->time);
        at = e->time;
        if (e->type == CLAP_EVENT_PARAM_VALUE)
            param_event(s, e);
        else
            event(s, e);
    }
    render(s, out->data32, at, block->frames_count);
    return CLAP_PROCESS_CONTINUE;
}

static uint32_t audio_count(const clap_plugin_t *p, bool input) {
    return input ? 0 : 1;
}
static uint32_t note_count(const clap_plugin_t *p, bool input) {
    return input ? 1 : 0;
}
static bool audio_get(const clap_plugin_t *p, uint32_t i, bool input,
                      clap_audio_port_info_t *info) {
    if (input || i || !info)
        return false;
    *info = (clap_audio_port_info_t){.id = 0,
                                     .name = "Stereo",
                                     .flags = CLAP_AUDIO_PORT_IS_MAIN,
                                     .channel_count = 2,
                                     .port_type = CLAP_PORT_STEREO,
                                     .in_place_pair = CLAP_INVALID_ID};
    return true;
}
static bool note_get(const clap_plugin_t *p, uint32_t i, bool input, clap_note_port_info_t *info) {
    if (!input || i || !info)
        return false;
    *info = (clap_note_port_info_t){.id = 0,
                                    .name = "Keys",
                                    .supported_dialects =
                                        CLAP_NOTE_DIALECT_MIDI | CLAP_NOTE_DIALECT_CLAP,
                                    .preferred_dialect = CLAP_NOTE_DIALECT_MIDI};
    return true;
}
static uint32_t get_latency(const clap_plugin_t *p) {
    return state(p)->player ? retake_wc_latency(state(p)->player) : 0;
}
static const void *extension(const clap_plugin_t *p, const char *id) {
    static const clap_plugin_audio_ports_t audio = {audio_count, audio_get};
    static const clap_plugin_note_ports_t notes = {note_count, note_get};
    static const clap_plugin_latency_t latency = {get_latency};
    static const clap_plugin_params_t params = {param_count, param_info,  param_get,
                                                param_text,  param_parse, flush};
    static const clap_plugin_state_t persistence = {save_state, load_state};
    if (eq(id, CLAP_EXT_PARAMS))
        return &params;
    if (eq(id, CLAP_EXT_STATE))
        return &persistence;
    if (eq(id, CLAP_EXT_LATENCY))
        return &latency;
    if (eq(id, CLAP_EXT_AUDIO_PORTS))
        return &audio;
    if (eq(id, CLAP_EXT_NOTE_PORTS))
        return &notes;
    return NULL;
}
static uint32_t count(const clap_plugin_factory_t *f) {
    return COUNT;
}
static const clap_plugin_descriptor_t *descriptor(const clap_plugin_factory_t *f, uint32_t i) {
    return i < COUNT ? &models[i].desc : NULL;
}
static const clap_plugin_t *create(const clap_plugin_factory_t *f, const clap_host_t *h,
                                   const char *id) {
    if (!h || !clap_version_is_compatible(h->clap_version))
        return NULL;
    for (uint32_t i = 0; i < COUNT; i++) {
        if (!eq(id, models[i].desc.id))
            continue;
        instance_t *s = malloc(sizeof *s);
        if (!s)
            return NULL;
        s->player = 0;
        s->host = h;
        s->level = 100.0;
        s->sound = models[i].sound;
        s->plugin = (clap_plugin_t){&models[i].desc, s,    init,  destroy, activate,  deactivate,
                                    start,           noop, reset, process, extension, noop};
        return &s->plugin;
    }
    return NULL;
}
static const void *factory(const char *id) {
    static const clap_plugin_factory_t f = {count, descriptor, create};
    return eq(id, CLAP_PLUGIN_FACTORY_ID) ? &f : NULL;
}
static bool entry_init(const char *path) {
    return true;
}
static void entry_deinit(void) {
}
CLAP_EXPORT const clap_plugin_entry_t clap_entry = {CLAP_VERSION_INIT, entry_init, entry_deinit,
                                                    factory};

#endif // __wasm32__
