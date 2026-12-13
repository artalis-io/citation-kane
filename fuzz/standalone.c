/*
 * A small mutation driver for fuzz targets where libFuzzer is unavailable
 * (Apple clang). Seeds are the lines of the given files; each iteration
 * mutates a seed (byte flips, splices, inserted citation fragments,
 * truncation) and calls LLVMFuzzerTestOneInput. Deterministic: same seed
 * files and count, same inputs.
 *
 *   fuzz_scan ITERATIONS SEEDFILE...
 *
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);

static uint64_t rng = 0x9E3779B97F4A7C15ull;

static uint64_t next(void) {
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return rng;
}

static const char *const fragments[] = {"2013. évi V. törvény",
                                        "338/2011. (XII. 29.) Korm. rendelet",
                                        " évi ",
                                        "törvény",
                                        "törvénnyel",
                                        "Alaptörvény",
                                        "Magyarország ",
                                        "(EU) 2016/679 ",
                                        "rendelet",
                                        "irányelv",
                                        "/EU ",
                                        "határozat",
                                        "(XII. 29.)",
                                        "(XIII.",
                                        "MMMCMXCIX. ",
                                        "IIII.",
                                        "\xC2\xA0",
                                        "\xE2\x80\x93",
                                        "\xC3\xB5",
                                        "\xC3\xBB",
                                        "\n",
                                        " ",
                                        ".",
                                        "/",
                                        "(",
                                        ")",
                                        "0",
                                        "9",
                                        "2026",
                                        "\xC3",
                                        "\xED\xA0\x80"};

typedef struct {
    char *b;
    size_t n;
} seed;

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: %s ITERATIONS SEEDFILE...\n", argv[0]);
        return 2;
    }
    long iterations = strtol(argv[1], NULL, 10);
    seed *seeds = NULL;
    size_t nseeds = 0, cap = 0;
    for (int f = 2; f < argc; f++) {
        FILE *fp = fopen(argv[f], "rb");
        if (!fp) {
            fprintf(stderr, "cannot open %s\n", argv[f]);
            return 1;
        }
        char line[1 << 16];
        while (fgets(line, sizeof line, fp)) {
            if (nseeds == cap) {
                cap = cap ? cap * 2 : 256;
                seeds = realloc(seeds, cap * sizeof *seeds);
                if (!seeds)
                    return 1;
            }
            size_t n = strlen(line);
            seeds[nseeds].b = malloc(n + 1);
            if (!seeds[nseeds].b)
                return 1;
            memcpy(seeds[nseeds].b, line, n);
            seeds[nseeds++].n = n;
        }
        fclose(fp);
    }
    if (!nseeds)
        return 1;

    enum { MAX = 1 << 17 };

    uint8_t *buf = malloc(MAX);
    if (!buf)
        return 1;
    for (long it = 0; it < iterations; it++) {
        const seed *s = &seeds[next() % nseeds];
        size_t n = s->n < MAX ? s->n : MAX;
        memcpy(buf, s->b, n);
        unsigned ops = 1 + (unsigned)(next() % 6);
        for (unsigned k = 0; k < ops; k++) {
            unsigned op = (unsigned)(next() % 5);
            size_t pos = n ? (size_t)(next() % (n + 1)) : 0;
            if (op == 0 && n) { /* flip a byte */
                buf[pos % n] = (uint8_t)next();
            } else if (op == 1) { /* insert a fragment */
                const char *frag = fragments[next() % (sizeof fragments / sizeof *fragments)];
                size_t fl = strlen(frag);
                if (n + fl < MAX) {
                    memmove(buf + pos + fl, buf + pos, n - pos);
                    memcpy(buf + pos, frag, fl);
                    n += fl;
                }
            } else if (op == 2) { /* truncate */
                n = pos;
            } else if (op == 3 && n) { /* delete a run */
                size_t len = (size_t)(next() % 8);
                if (pos + len > n)
                    len = n - pos;
                memmove(buf + pos, buf + pos + len, n - pos - len);
                n -= len;
            } else { /* splice another seed */
                const seed *t = &seeds[next() % nseeds];
                size_t take = t->n ? (size_t)(next() % t->n) : 0;
                if (pos + take < MAX) {
                    memcpy(buf + pos, t->b, take);
                    n = pos + take;
                }
            }
        }
        LLVMFuzzerTestOneInput(buf, n);
    }
    printf("fuzz: %ld iterations over %zu seeds, no invariant failures\n", iterations, nseeds);
    for (size_t i = 0; i < nseeds; i++)
        free(seeds[i].b);
    free(seeds);
    free(buf);
    return 0;
}
