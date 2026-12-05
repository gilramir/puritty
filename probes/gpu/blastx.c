/* blastx: whole screens of colored text, one every PACE ms so that each
 * is drawn, timed from inside the terminal (Linux twin of WS26's blast;
 * docs/gpu.md GP2). blastx N PACE RESULT START */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
int main(int argc, char **argv) {
    int n = atoi(argv[1]), pace = atoi(argv[2]), start = atoi(argv[4]);
    sleep(start);
    struct winsize ws; int cols = 80, rows = 24;
    if (ioctl(1, TIOCGWINSZ, &ws) == 0) { cols = ws.ws_col; rows = ws.ws_row; }
    /* DENSE set: each cell an upper half block in colors of its own */
    int dense = getenv("DENSE") != NULL;
    char *buf = malloc((size_t) rows * (dense ? cols * 48 : cols + 40) + 64);
    double t0 = now();
    for (int fr = 0; fr < n; fr++) {
        size_t len = (size_t) sprintf(buf, "\x1b[H");
        for (int r = 0; r < rows; r++) {
            if (dense) {
                /* every cell its own colors, as chafa's or timg's pictures */
                for (int c = 0; c < cols; c++) {
                    int v = fr * 7 + r * 13 + c * 29;
                    len += (size_t) sprintf(buf + len, "\x1b[38;2;%d;%d;%dm\x1b[48;2;%d;%d;%dm\xe2\x96\x80", v % 256, (v / 3) % 256,
                                            (v * 5) % 256, (v * 3) % 256, (v / 2) % 256, (v * 11) % 256);
                }
            } else {
                len += (size_t) sprintf(buf + len, "\x1b[38;5;%dm\x1b[48;5;%dm", 16 + (fr + r) % 216, 232 + (fr + r) % 24);
                for (int c = 0; c < cols; c++) buf[len++] = (char) ('!' + (fr + r + c) % 94);
            }
            if (r < rows - 1) len += (size_t) sprintf(buf + len, "\r\n");
        }
        for (size_t o = 0; o < len;) { ssize_t w = write(1, buf + o, len - o); if (w <= 0) return 2; o += (size_t) w; }
        if (pace) usleep(pace * 1000);
    }
    double ms = now() - t0;
    FILE *f = fopen(argv[3], "a");
    fprintf(f, "%sframes %d pace %d cols %d rows %d ms %.1f\n", dense ? "dense " : "", n, pace, cols, rows, ms);
    fclose(f);
    return 0;
}
