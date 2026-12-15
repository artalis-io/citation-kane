/*
 * Address-construction failure (A2b): built only with a small
 * SEG_ADDRESS_MAX (tools/amend_mutants.py compiles the library with
 * -DSEG_ADDRESS_MAX=24), so that ordinary addresses overflow. An address
 * either builds in full or fails explicitly; the failure is inherited by
 * every address built on it, and acceptance refuses every edit that holds
 * one (address_failed). No overflowed address may lose its failure and be
 * accepted, by inheritance or otherwise. A short-address control must still
 * be accepted, so the test is not vacuous.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/amend/amend.h"

#if SEG_ADDRESS_MAX > 32
#error "test_overflow needs a small SEG_ADDRESS_MAX (-DSEG_ADDRESS_MAX=24)"
#endif

static int failures;

#define EXPECT(cond, ...)                                                                          \
    do {                                                                                           \
        if (!(cond)) {                                                                             \
            failures++;                                                                            \
            fprintf(stderr, "%s:%d: ", __FILE__, __LINE__);                                        \
            fprintf(stderr, __VA_ARGS__);                                                          \
            fputc('\n', stderr);                                                                   \
        }                                                                                          \
    } while (0)

#define CLOSING "\n9. § Ez a törvény a kihirdetését követő napon lép hatályba.\n"

/* Parses text as instrument key; returns the edit count, and the counts of
 * supported edits and of edits refused for a failed address. */
static size_t run(const char *text, const char *key, size_t *supported, size_t *failed) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    seg_units s;
    cik_context *ctx = NULL;
    cik_result *res = NULL;
    am_edits e;
    memset(&e, 0, sizeof e);
    cik_options o = CIK_OPTIONS_INIT;
    cik_scan_options so = CIK_SCAN_OPTIONS_INIT;
    so.instrument = key;
    so.date = "2020-01-10";
    size_t n = strlen(text);
    *supported = *failed = 0;
    if (cik_seg_build(&a, (const unsigned char *)text, n, key, &s) ||
        cik_context_create(&o, &ctx) || cik_scan(ctx, text, n, &so, &res) ||
        cik_amend_build(&a, (const unsigned char *)text, n, key, "2020-01-10", &s, res, &e)) {
        failures++;
        fprintf(stderr, "parse failed: %s\n", cik_last_error());
        return 0;
    }
    size_t count = e.n;
    for (size_t i = 0; i < e.n; i++) {
        *supported += e.e[i].support == AM_SUPPORTED;
        *failed += (e.e[i].refusal & AC_ADDRESS_FAILED) != 0;
        if (e.e[i].support == AM_SUPPORTED)
            for (uint32_t k = 0; k < e.e[i].target_count; k++)
                EXPECT(!strchr(e.e[i].targets[k].from, SEG_ADDRESS_FAILED[0]) &&
                           e.e[i].targets[k].from[0] &&
                           !strchr(e.e[i].carrier, SEG_ADDRESS_FAILED[0]),
                       "an accepted edit holds a failed address");
    }
    cik_amend_free(&a, &e);
    cik_result_free(res);
    cik_context_free(ctx);
    cik_seg_free(&a, &s);
    return count;
}

int main(void) {
    size_t sup, fail, n;
    /* a target too long: "TV/2012/1 § 294 (1) g) gd)" is 26 bytes */
    n = run("1. § Az Mt. 294. § (1) bekezdés g) pont gd) alpontja helyébe a következő rendelkezés "
            "lép:\n„gd) új szöveg.”" CLOSING,
            "TV/2099/1", &sup, &fail);
    EXPECT(n >= 1 && sup == 0 && fail == n, "long target: %zu edits, %zu supported, %zu failed", n,
           sup, fail);

    /* a carrier too long, and every unit built on it: "R/2099/IM-BM-PM/1 § 1 (1)"
     * fails, its point inherits the failure */
    n = run("1. § (1) Hatályát veszti az Mt.\na) 5. §-a,\nb) 6. §-a." CLOSING, "R/2099/IM-BM-PM/1",
            &sup, &fail);
    EXPECT(n >= 2 && sup == 0 && fail == n, "long carrier: %zu edits, %zu supported, %zu failed", n,
           sup, fail);

    /* the control: short addresses are accepted (the short name declared, as the verifier
     * binds only declared names, C2) */
    n = run("1. § A munka törvénykönyvéről szóló 2012. évi I. törvény (a továbbiakban: Mt.) 5. §-a "
            "hatályát veszti." CLOSING,
            "TV/2099/1", &sup, &fail);
    EXPECT(n == 1 && sup == 1 && fail == 0, "control: %zu edits, %zu supported, %zu failed", n, sup,
           fail);

    if (failures) {
        fprintf(stderr, "test_overflow: %d failures\n", failures);
        return 1;
    }
    printf("test_overflow: all passed\n");
    return 0;
}
