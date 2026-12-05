/* glprobe: what a GLES 3 renderer would pay for puritty's frames
 * (survey only). Off screen (EGL surfaceless, an FBO the size of the
 * screen's cells), no window: the target is retained, as X11's pixmap is.
 *
 *   glprobe COLS ROWS CW CH FRAMES MODE [window INTERVAL]
 *
 * With `window`, each frame is also shown: the target blitted whole to an
 * X window's back buffer (EGL_EXT_platform_xcb) and swapped, at the swap
 * interval given. Built with (docs/gpu.md GP3):
 *
 *   cc -O2 -o glprobe glprobe.c $(pkg-config --cflags --libs egl glesv2 freetype2 xcb)
 *
 * MODE full: every cell changes every frame (blastx's frames).
 * MODE rows: 1 row changes a frame (typing, a status line).
 * MODE scroll: the target moves up a row (a copy within the FBO) and the
 * last row is drawn (cat of a long file).
 *
 * A cell is one instance: x, y, glyph slot, fg, bg (12 bytes). The atlas
 * holds FreeType's DejaVu Sans Mono glyphs, one cell-sized slot each. Each
 * frame: the changed cells' instances written into the buffer
 * (glBufferSubData), one instanced draw into the FBO, then glFinish. CPU
 * time per frame is measured around the calls before glFinish; GPU time
 * by GL_EXT_disjoint_timer_query when there is one, else the wall time of
 * the glFinish too. */
#define _GNU_SOURCE
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES3/gl3.h>
#include <GLES2/gl2ext.h>
#include <ft2build.h>
#include FT_FREETYPE_H
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <xcb/xcb.h>

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}
static double cpu(void) {
    struct timespec t;
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t);
    return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}

static const char *VS =
    "#version 300 es\n"
    "layout(location=0) in uvec2 cell;\n"   /* x, y */
    "layout(location=1) in uint slot;\n"
    "layout(location=2) in uvec4 fg;\n"
    "layout(location=3) in uvec4 bg;\n"
    "uniform vec2 cellpx, target, atlascells;\n"
    "out vec2 uv; flat out vec4 vfg; flat out vec4 vbg;\n"
    "void main(){\n"
    "  vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1);\n"
    "  vec2 px = (vec2(cell) + corner) * cellpx;\n"
    "  gl_Position = vec4(px / target * 2.0 - 1.0, 0.0, 1.0);\n"
    "  vec2 s = vec2(float(slot % uint(atlascells.x)), float(slot / uint(atlascells.x)));\n"
    "  uv = (s + corner) / atlascells;\n"
    "  vfg = vec4(fg) / 255.0; vbg = vec4(bg) / 255.0;\n"
    "}\n";
static const char *FS =
    "#version 300 es\n"
    "precision mediump float;\n"
    "uniform sampler2D atlas;\n"
    "in vec2 uv; flat in vec4 vfg; flat in vec4 vbg;\n"
    "out vec4 o;\n"
    "void main(){ float a = texture(atlas, uv).r; o = vec4(mix(vbg.rgb, vfg.rgb, a), 1.0); }\n";

static GLuint shader(GLenum kind, const char *src) {
    GLuint s = glCreateShader(kind);
    glShaderSource(s, 1, &src, NULL);
    glCompileShader(s);
    GLint ok;
    glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
    if (!ok) {
        char log[2048];
        glGetShaderInfoLog(s, sizeof log, NULL, log);
        fprintf(stderr, "shader: %s\n", log);
        exit(1);
    }
    return s;
}

typedef struct {
    uint16_t x, y;
    uint16_t slot, pad;
    uint8_t fg[4], bg[4];
} Inst; /* 16 bytes */

int main(int argc, char **argv) {
    if (argc < 7) {
        fprintf(stderr, "usage: glprobe COLS ROWS CW CH FRAMES full|rows|scroll\n");
        return 1;
    }
    int cols = atoi(argv[1]), rows = atoi(argv[2]), cw = atoi(argv[3]), ch = atoi(argv[4]), frames = atoi(argv[5]);
    const char *mode = argv[6];
    int W = cols * cw, H = rows * ch;

    double t_init = now();
    /* argv[7]: "window" (swap interval argv[8]) shows each frame in an X window */
    int win = argc > 7 && strcmp(argv[7], "window") == 0, interval = argc > 8 ? atoi(argv[8]) : 0;
    xcb_connection_t *xc = NULL;
    xcb_window_t xw = 0;
    EGLDisplay dpy;
    if (win) {
        xc = xcb_connect(NULL, NULL);
        xcb_screen_t *scr = xcb_setup_roots_iterator(xcb_get_setup(xc)).data;
        xw = xcb_generate_id(xc);
        xcb_create_window(xc, XCB_COPY_FROM_PARENT, xw, scr->root, 0, 0, (uint16_t) W, (uint16_t) H, 0, XCB_WINDOW_CLASS_INPUT_OUTPUT,
                          scr->root_visual, 0, NULL);
        xcb_map_window(xc, xw);
        xcb_flush(xc);
        EGLAttrib sa[] = {EGL_PLATFORM_XCB_SCREEN_EXT, 0, EGL_NONE};
        dpy = eglGetPlatformDisplay(EGL_PLATFORM_XCB_EXT, xc, sa);
    } else
        dpy = eglGetPlatformDisplay(EGL_PLATFORM_SURFACELESS_MESA, EGL_DEFAULT_DISPLAY, NULL);
    EGLint maj, min;
    if (!eglInitialize(dpy, &maj, &min)) { fprintf(stderr, "eglInitialize failed\n"); return 1; }
    eglBindAPI(EGL_OPENGL_ES_API);
    EGLint cfga[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_SURFACE_TYPE, win ? EGL_WINDOW_BIT : 0, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_NONE};
    EGLConfig cfg;
    EGLint n;
    eglChooseConfig(dpy, cfga, &cfg, 1, &n);
    EGLint ctxa[] = {EGL_CONTEXT_MAJOR_VERSION, 3, EGL_CONTEXT_MINOR_VERSION, 0, EGL_NONE};
    EGLContext ctx = eglCreateContext(dpy, n ? cfg : EGL_NO_CONFIG_KHR, EGL_NO_CONTEXT, ctxa);
    EGLSurface surf = EGL_NO_SURFACE;
    if (win) surf = eglCreatePlatformWindowSurface(dpy, cfg, &xw, NULL);
    if (ctx == EGL_NO_CONTEXT || !eglMakeCurrent(dpy, surf, surf, ctx)) {
        fprintf(stderr, "context failed 0x%x\n", eglGetError());
        return 1;
    }
    double t_ctx = now() - t_init;
    if (win) eglSwapInterval(dpy, interval);
    usleep(500000);
    printf("renderer %s | %s\n", glGetString(GL_RENDERER), glGetString(GL_VERSION));

    /* the target: an RGBA8 texture the size of the cells, in an FBO */
    GLuint tex, fbo;
    glGenTextures(1, &tex);
    glBindTexture(GL_TEXTURE_2D, tex);
    glTexStorage2D(GL_TEXTURE_2D, 1, GL_RGBA8, W, H);
    glGenFramebuffers(1, &fbo);
    glBindFramebuffer(GL_FRAMEBUFFER, fbo);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0);
    /* a second for the scroll's copy: GLES has no copy within one image
     * that overlaps, so a scroll is a blit to the other and back, or (as
     * here) a ping-pong of two targets */
    GLuint tex2, fbo2;
    glGenTextures(1, &tex2);
    glBindTexture(GL_TEXTURE_2D, tex2);
    glTexStorage2D(GL_TEXTURE_2D, 1, GL_RGBA8, W, H);
    glGenFramebuffers(1, &fbo2);
    glBindFramebuffer(GL_FRAMEBUFFER, fbo2);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex2, 0);
    glViewport(0, 0, W, H);

    /* the atlas: 94 printable ASCII glyphs, one cell-sized slot each */
    FT_Library ft;
    FT_Face face;
    FT_Init_FreeType(&ft);
    if (FT_New_Face(ft, "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 0, &face)) return 1;
    FT_Set_Pixel_Sizes(face, 0, (FT_UInt) (ch * 0.8));
    int across = 16, down = 8;
    int AW = across * cw, AH = down * ch;
    uint8_t *apix = calloc((size_t) AW * AH, 1);
    double t_raster = now();
    for (int g = 0; g < 94; g++) {
        FT_Load_Char(face, (FT_ULong) ('!' + g), FT_LOAD_RENDER);
        FT_Bitmap *b = &face->glyph->bitmap;
        int ox = (g % across) * cw + face->glyph->bitmap_left, oy = (g / across) * ch + (int) (ch * 0.8) - face->glyph->bitmap_top;
        for (unsigned y = 0; y < b->rows; y++)
            for (unsigned x = 0; x < b->width; x++) {
                int X = ox + (int) x, Y = oy + (int) y;
                if (X >= 0 && Y >= 0 && X < AW && Y < AH) apix[Y * AW + X] = b->buffer[y * b->pitch + x];
            }
    }
    t_raster = now() - t_raster;
    GLuint atlas;
    glGenTextures(1, &atlas);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, atlas);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_R8, AW, AH, 0, GL_RED, GL_UNSIGNED_BYTE, apix);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);

    GLuint prog = glCreateProgram();
    glAttachShader(prog, shader(GL_VERTEX_SHADER, VS));
    glAttachShader(prog, shader(GL_FRAGMENT_SHADER, FS));
    glLinkProgram(prog);
    glUseProgram(prog);
    glUniform2f(glGetUniformLocation(prog, "cellpx"), (float) cw, (float) ch);
    glUniform2f(glGetUniformLocation(prog, "target"), (float) W, (float) H);
    glUniform2f(glGetUniformLocation(prog, "atlascells"), (float) across, (float) down);
    glUniform1i(glGetUniformLocation(prog, "atlas"), 0);

    size_t ncells = (size_t) cols * rows;
    Inst *inst = malloc(ncells * sizeof *inst);
    GLuint vao, vbo;
    glGenVertexArrays(1, &vao);
    glBindVertexArray(vao);
    glGenBuffers(1, &vbo);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr) (ncells * sizeof *inst), NULL, GL_DYNAMIC_DRAW);
    glVertexAttribIPointer(0, 2, GL_UNSIGNED_SHORT, sizeof(Inst), (void *) 0);
    glVertexAttribIPointer(1, 1, GL_UNSIGNED_SHORT, sizeof(Inst), (void *) 4);
    glVertexAttribIPointer(2, 4, GL_UNSIGNED_BYTE, sizeof(Inst), (void *) 8);
    glVertexAttribIPointer(3, 4, GL_UNSIGNED_BYTE, sizeof(Inst), (void *) 12);
    for (int a = 0; a < 4; a++) {
        glEnableVertexAttribArray((GLuint) a);
        glVertexAttribDivisor((GLuint) a, 1);
    }

    int timer = strstr((const char *) glGetString(GL_EXTENSIONS), "GL_EXT_disjoint_timer_query") != NULL;
    PFNGLGENQUERIESEXTPROC genq = (void *) eglGetProcAddress("glGenQueriesEXT");
    PFNGLBEGINQUERYEXTPROC beginq = (void *) eglGetProcAddress("glBeginQueryEXT");
    PFNGLENDQUERYEXTPROC endq = (void *) eglGetProcAddress("glEndQueryEXT");
    PFNGLGETQUERYOBJECTUI64VEXTPROC getq = (void *) eglGetProcAddress("glGetQueryObjectui64vEXT");
    GLuint q = 0;
    if (timer) genq(1, &q);

    glFinish();
    double cpu_sum = 0, wall_sum = 0, gpu_sum = 0;
    int cur = 0;
    for (int f = 0; f < frames; f++) {
        double c0 = cpu(), w0 = now();
        size_t k = 0;
        int y0 = 0, y1 = rows;
        if (strcmp(mode, "rows") == 0) { y0 = f % rows; y1 = y0 + 1; }
        if (strcmp(mode, "scroll") == 0) { y0 = rows - 1; y1 = rows; }
        for (int y = y0; y < y1; y++)
            for (int x = 0; x < cols; x++) {
                Inst *I = &inst[k++];
                I->x = (uint16_t) x;
                I->y = (uint16_t) y;
                I->slot = (uint16_t) ((f + x + y) % 94);
                int c = 16 + (f + y) % 216;
                I->fg[0] = (uint8_t) (c * 37), I->fg[1] = (uint8_t) (c * 91), I->fg[2] = (uint8_t) (c * 13), I->fg[3] = 255;
                I->bg[0] = I->bg[1] = I->bg[2] = (uint8_t) (8 + (f + y) % 24 * 10), I->bg[3] = 255;
            }
        if (timer) beginq(GL_TIME_ELAPSED_EXT, q);
        if (strcmp(mode, "scroll") == 0) {
            /* the target moved up a row into the other, which becomes the target */
            GLuint src = cur ? fbo2 : fbo, dst = cur ? fbo : fbo2;
            glBindFramebuffer(GL_READ_FRAMEBUFFER, src);
            glBindFramebuffer(GL_DRAW_FRAMEBUFFER, dst);
            glBlitFramebuffer(0, 0, W, H - ch, 0, ch, W, H, GL_COLOR_BUFFER_BIT, GL_NEAREST);
            cur = !cur;
            glBindFramebuffer(GL_FRAMEBUFFER, dst);
        } else {
            glBindFramebuffer(GL_FRAMEBUFFER, fbo);
        }
        glBufferSubData(GL_ARRAY_BUFFER, 0, (GLsizeiptr) (k * sizeof *inst), inst);
        glDrawArraysInstanced(GL_TRIANGLE_STRIP, 0, 4, (GLsizei) k);
        if (win) {
            /* the target shown: blitted whole to the window's back buffer, swapped */
            glBindFramebuffer(GL_READ_FRAMEBUFFER, strcmp(mode, "scroll") == 0 ? (cur ? fbo2 : fbo) : fbo);
            glBindFramebuffer(GL_DRAW_FRAMEBUFFER, 0);
            glBlitFramebuffer(0, 0, W, H, 0, 0, W, H, GL_COLOR_BUFFER_BIT, GL_NEAREST);
        }
        if (timer) endq(GL_TIME_ELAPSED_EXT);
        if (win) eglSwapBuffers(dpy, surf);
        double c1 = cpu();
        glFinish();
        double w1 = now();
        cpu_sum += c1 - c0;
        wall_sum += w1 - w0;
        if (timer) {
            GLuint64 ns = 0;
            getq(q, GL_QUERY_RESULT_EXT, &ns);
            gpu_sum += ns / 1e6;
        }
    }
    /* one read back, to be sure the work was done and to check a pixel */
    uint8_t px[4];
    glReadPixels(W / 2, H / 2, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, px);
    if (win) printf("window, swap interval %d: ", interval);
    printf("%s %dx%d cells (%dx%d px), %d frames: context %.1f ms, raster 94 glyphs %.2f ms; per frame cpu %.3f ms, wall to finish %.3f ms, gpu %s%.3f ms (pixel %d,%d,%d)\n",
           mode, cols, rows, W, H, frames, t_ctx, t_raster, cpu_sum / frames, wall_sum / frames, timer ? "" : "n/a ", gpu_sum / frames,
           px[0], px[1], px[2]);
    return 0;
}
