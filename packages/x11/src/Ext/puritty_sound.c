/* puritty's sounds on Linux (docs/sounds.md SN6): the key sounds and the
 * bells, played through PulseAudio's simple API, which PipeWire's Pulse
 * layer and ETX's audio forwarding also take.
 *
 * libpulse-simple is loaded with dlopen when the first sound is played, so
 * that puritty needs no audio library to start and a machine without one
 * plays nothing. A build with nix's C library (the devbox's, app/build.sh)
 * cannot load the system's, whose folder nix's loader does not search and
 * whose libraries it would not find: that build names nix's own
 * (PURITTY_PULSE_SIMPLE), which talks to the system's sound server over
 * its socket all the same. Sounds are played on a thread of their own, the loop only
 * leaving a request: a key sound replaces whatever plays, and a bell asked
 * for while a bell plays is dropped, since bells come in floods (`cat` of
 * a binary file). The stream is opened at the first sound and kept, with a
 * small buffer (20 ms) so that a key's sound is not late; when a write
 * fails, the server has gone (restarted), and the stream is freed and
 * opened again; when it cannot be opened, no sound is taken for 5 s, so
 * that the caller's "not played" is true (X11). The structures and constants
 * are PulseAudio's, written here so that no header is needed. */

#define _GNU_SOURCE
#include <dlfcn.h>
#include <pthread.h>
#include <stdint.h>
#include <string.h>
#include <time.h>

#include "geng.h"
#include "../../../../assets/sounds/puritty_sounds.h"

typedef struct {
    int format;
    uint32_t rate;
    uint8_t channels;
} pa_sample_spec;

typedef struct {
    uint32_t maxlength, tlength, prebuf, minreq, fragsize;
} pa_buffer_attr;

enum { PA_STREAM_PLAYBACK = 1, PA_SAMPLE_S16LE = 3 };

static void *(*pa_new)(const char *, const char *, int, const char *, const char *, const pa_sample_spec *,
                       const void *, const pa_buffer_attr *, int *);
static int (*pa_write)(void *, const void *, size_t, int *);
static int (*pa_flush)(void *, int *);
static void (*pa_free)(void *);

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t asked = PTHREAD_COND_INITIALIZER;
static int wanted = -1;  /* the sound asked for and not yet begun */
static int wanted_volume = 100; /* its volume, 0 to 100 (SN12) */
static int playing = -1; /* the sound being played */
static int started;
/* no audio: the library is not there (for good), or the server would not
 * open a stream (until `retry_at`, CLOCK_MONOTONIC seconds) */
static int broken, gone;
static double retry_at;

static double now_s(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (double) t.tv_sec + (double) t.tv_nsec / 1e9;
}

/* A WAV file's samples: its data chunk. */
static const unsigned char *samples(int id, size_t *length) {
    const unsigned char *w = puritty_sounds[id].wav;
    size_t size = puritty_sounds[id].size, at = 12;
    while (at + 8 <= size) {
        size_t chunk = (size_t) w[at + 4] | (size_t) w[at + 5] << 8 | (size_t) w[at + 6] << 16 | (size_t) w[at + 7] << 24;
        if (memcmp(w + at, "data", 4) == 0) {
            *length = chunk <= size - at - 8 ? chunk : size - at - 8;
            return w + at + 8;
        }
        at += 8 + chunk + (chunk & 1);
    }
    *length = 0;
    return w;
}

static void *player(void *arg) {
    (void) arg;
    void *lib = dlopen("libpulse-simple.so.0", RTLD_NOW | RTLD_LOCAL);
#ifdef PURITTY_PULSE_SIMPLE
    if (lib == NULL) lib = dlopen(PURITTY_PULSE_SIMPLE, RTLD_NOW | RTLD_LOCAL);
#endif
    if (lib != NULL) {
        pa_new = (void *(*)(const char *, const char *, int, const char *, const char *, const pa_sample_spec *,
                            const void *, const pa_buffer_attr *, int *)) dlsym(lib, "pa_simple_new");
        pa_write = (int (*)(void *, const void *, size_t, int *)) dlsym(lib, "pa_simple_write");
        pa_flush = (int (*)(void *, int *)) dlsym(lib, "pa_simple_flush");
        pa_free = (void (*)(void *)) dlsym(lib, "pa_simple_free");
    }
    pthread_mutex_lock(&lock);
    if (pa_new == NULL || pa_write == NULL || pa_flush == NULL || pa_free == NULL) {
        broken = gone = 1;
        wanted = -1;
        pthread_mutex_unlock(&lock);
        return NULL;
    }
    pa_sample_spec spec = {PA_SAMPLE_S16LE, 44100, 1};
    pa_buffer_attr attr = {(uint32_t) -1, 44100 * 2 / 50, (uint32_t) -1, (uint32_t) -1, (uint32_t) -1};
    void *stream = NULL;
    for (;;) {
        if (stream == NULL) {
            /* opened at the first sound, and again after the server went
             * away (a restarted PipeWire): the code review's X11 */
            pthread_mutex_unlock(&lock);
            int error = 0;
            stream = pa_new(NULL, "puritty", PA_STREAM_PLAYBACK, NULL, "bell", &spec, NULL, &attr, &error);
            pthread_mutex_lock(&lock);
            if (stream == NULL) {
                /* no server: sounds are not taken for 5 s, then tried */
                broken = 1;
                retry_at = now_s() + 5;
                wanted = -1;
            }
        }
        while (wanted < 0) pthread_cond_wait(&asked, &lock);
        if (stream == NULL) continue;
        int id = wanted;
        int volume = wanted_volume;
        wanted = -1;
        playing = id;
        pthread_mutex_unlock(&lock);
        size_t length;
        const unsigned char *at = samples(id, &length);
        /* 10 ms at a time, so that a new key's sound cuts in */
        const size_t piece = 44100 * 2 / 100;
        int error = 0;
        /* a piece scaled to the volume: the setting's percent squared, so
         * that 50 sounds about half as loud (SN12) */
        int16_t quiet[44100 / 100];
        const int32_t gain = volume * volume; /* of 10000 */
        while (length > 0) {
            size_t n = length < piece ? length : piece;
            const void *out = at;
            if (gain < 10000) {
                size_t count = n / 2;
                for (size_t i = 0; i < count; i++) {
                    int16_t v = (int16_t) (at[2 * i] | at[2 * i + 1] << 8);
                    quiet[i] = (int16_t) ((int32_t) v * gain / 10000);
                }
                out = quiet;
            }
            if (pa_write(stream, out, n, &error) < 0) {
                /* the server went away: this stream is dead, and the next
                 * sound opens another */
                pa_free(stream);
                stream = NULL;
                break;
            }
            at += n;
            length -= n;
            pthread_mutex_lock(&lock);
            int cut = wanted >= 0;
            pthread_mutex_unlock(&lock);
            if (cut) {
                pa_flush(stream, &error);
                break;
            }
        }
        pthread_mutex_lock(&lock);
        playing = -1;
    }
}

/* Plays a sound (`puritty_sounds`' index) at a volume from 0 to 100, or
 * drops it: a bell while a bell plays or waits, or anything when there is
 * no audio. Answers 1 when it is to be played; at volume 0 nothing is,
 * and the answer is 1, the silence asked for. */
int puritty_sound_play(int id, int volume) {
    if (id < 0 || id >= PURITTY_SOUND_COUNT) return 0;
    if (volume <= 0) return 1;
    if (volume > 100) volume = 100;
    int taken = 0;
    pthread_mutex_lock(&lock);
    int bell = id >= PURITTY_SOUND_FIRST_BELL;
    int busy_with_bell = playing >= PURITTY_SOUND_FIRST_BELL || wanted >= PURITTY_SOUND_FIRST_BELL;
    if (broken && !gone && now_s() >= retry_at) broken = 0;
    if (!broken && !(bell && busy_with_bell)) {
        wanted = id;
        wanted_volume = volume;
        if (!started) {
            started = 1;
            if (geng_thread_start(player, NULL) != 0) {
                broken = 1;
                wanted = -1;
            }
        }
        pthread_cond_signal(&asked);
        taken = !broken;
    }
    pthread_mutex_unlock(&lock);
    return taken;
}
