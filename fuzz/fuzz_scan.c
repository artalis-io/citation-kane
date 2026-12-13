/*
 * Fuzz target for csw_scan (libFuzzer entry point; fuzz/standalone.c drives
 * it where libFuzzer is not available). Checks the result invariants.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "csw.h"
#include "redzone.h"

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
    static csw_context *ctx;
    if (!ctx) {
        /* the built-in table plus a caller entry that overrides one */
        static const csw_abbreviation add[] = {{"Mt.", "TV/2012/1", "2012-07-01", NULL},
                                               {"Xtv.", "R/2020/KORM/5", NULL, "2030-12-31"}};
        csw_options o = CSW_OPTIONS_INIT;
        o.allocator = (csw_allocator){sizeof(csw_allocator), NULL, red_allocate, red_reallocate,
                                      red_release};
        o.abbreviations = add;
        o.abbreviation_count = 2;
        require(csw_context_create(&o, &ctx) == CSW_OK);
    }
    /* The size picks a context instrument (bare units, self-references) and a
     * date (the table's periods), so every combination is reached. */
    csw_scan_options so = CSW_SCAN_OPTIONS_INIT;
    so.instrument = size % 2 ? "TV/2012/1" : NULL;
    so.date = (size / 2) % 2 ? "2024-05-10" : NULL;
    csw_result *r = NULL;
    csw_status st = csw_scan(ctx, (const char *)data, size, &so, &r);
    if (st != CSW_OK) {
        require(r == NULL && (st == CSW_ERROR_INVALID_ARGUMENT || st == CSW_ERROR_LIMIT));
        return 0;
    }
    size_t prev_end = 0;
    for (size_t i = 0; i < csw_result_count(r); i++) {
        const csw_citation *c = csw_result_get(r, i);
        require(c && c->struct_size == sizeof(csw_citation));
        require(c->start < c->end && c->end <= size && c->start >= prev_end);
        /* spans begin and end on character boundaries */
        require((data[c->start] & 0xC0) != 0x80);
        require(c->end == size || (data[c->end] & 0xC0) != 0x80);
        /* an instrument has a basis exactly when one is known */
        require((c->basis == CSW_BASIS_NONE) ==
                (c->status == CSW_PARTIAL || c->status == CSW_UNRESOLVED));
        require(c->basis <= CSW_BASIS_CARRIED);
        if (c->status == CSW_UNRESOLVED) {
            require(c->target_count == 0 && c->reading_count == 0);
        } else {
            require(c->status == CSW_RESOLVED || c->status == CSW_PARTIAL ||
                    c->status == CSW_AMBIGUOUS);
            require(c->target_count >= 1 && c->targets);
            if (c->status == CSW_AMBIGUOUS) {
                /* readings of equal length that differ only in the instrument */
                require(c->reading_count >= 2 && c->target_count % c->reading_count == 0);
                size_t per = c->target_count / c->reading_count;
                for (size_t t = per; t < c->target_count; t++) {
                    const char *a = strchr(c->targets[t % per].from, ' ');
                    const char *b = strchr(c->targets[t].from, ' ');
                    require((!a && !b) || (a && b && strcmp(a, b) == 0));
                    require(strcmp(c->targets[t % per].from, c->targets[t].from) != 0);
                }
            } else {
                require(c->reading_count == 1);
            }
            for (size_t t = 0; t < c->target_count; t++) {
                const char *f = c->targets[t].from, *to = c->targets[t].to;
                require(f && f[0] != '\0' && strlen(f) < 128 && (!to || strlen(to) < 128));
                /* partial targets name no instrument; the others do */
                require((f[0] == '?') == (c->status == CSW_PARTIAL));
                /* a range's ends share everything but the last label */
                if (to) {
                    const char *sf = strrchr(f, ' '), *st_ = strrchr(to, ' ');
                    require(sf && st_ && sf - f == st_ - to && memcmp(f, to, (size_t)(sf - f)) == 0);
                }
            }
        }
        prev_end = c->end;
    }
    require(csw_result_get(r, csw_result_count(r)) == NULL);
    csw_result_free(r);
    return 0;
}
