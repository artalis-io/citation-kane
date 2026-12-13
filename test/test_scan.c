/*
 * Behavioural tests of the C1 scanner and its failure boundaries.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "csw.h"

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

static csw_context *ctx;

/* Scans text and checks the citations against "span|address" expectations,
 * where span is the expected substring and address the expected key ("" for
 * an unresolved citation). */
static void expect_scan(const char *text, size_t n, const char *const *want) {
    csw_result *r = NULL;
    csw_status st = csw_scan(ctx, text, strlen(text), NULL, &r);
    EXPECT(st == CSW_OK, "scan failed: %s", csw_last_error());
    if (st)
        return;
    EXPECT(csw_result_count(r) == n, "%s: %zu citations, expected %zu", text, csw_result_count(r),
           n);
    for (size_t i = 0; i < n && i < csw_result_count(r); i++) {
        const csw_citation *c = csw_result_get(r, i);
        const char *bar = strchr(want[i], '|');
        size_t span_len = (size_t)(bar - want[i]);
        EXPECT(c->end - c->start == span_len && memcmp(text + c->start, want[i], span_len) == 0,
               "%s: citation %zu is '%.*s', expected '%.*s'", text, i, (int)(c->end - c->start),
               text + c->start, (int)span_len, want[i]);
        const char *addr = bar + 1;
        if (*addr) {
            EXPECT(c->status == CSW_RESOLVED && c->target_count == 1 &&
                       strcmp(c->targets[0].from, addr) == 0 && c->targets[0].to == NULL,
                   "%s: citation %zu address %s, expected %s", text, i,
                   c->target_count ? c->targets[0].from : "(none)", addr);
        } else {
            EXPECT(c->status == CSW_UNRESOLVED && c->target_count == 0,
                   "%s: citation %zu should be unresolved", text, i);
        }
    }
    csw_result_free(r);
}

#define SCAN(text, ...)                                                                            \
    do {                                                                                           \
        static const char *const want_[] = {__VA_ARGS__};                                          \
        expect_scan(text, sizeof want_ / sizeof want_[0], want_);                                  \
    } while (0)

static void expect_none(const char *text) {
    expect_scan(text, 0, NULL);
}

static void test_instruments(void) {
    SCAN("A Polgári Törvénykönyvről szóló 2013. évi V. törvény szerint",
         "2013. évi V. törvény|TV/2013/5");
    SCAN("a 2011. évi CXCV. törvényben", "2011. évi CXCV. törvényben|TV/2011/195");
    SCAN("A 2004. évi CIX. törvénnyel kihirdetett", "2004. évi CIX. törvénnyel|TV/2004/109");
    SCAN("A 338/2011. (XII. 29.) Korm. rendelet 2. §-a", "338/2011. (XII. 29.) Korm. rendelet|R/2011/KORM/338");
    SCAN("A 338/2011.(XII.29.) Korm. rendelet", "338/2011.(XII.29.) Korm. rendelet|R/2011/KORM/338");
    SCAN("90/2026. (V. 13.)\nKorm. rendelet", "90/2026. (V. 13.)\nKorm. rendelet|R/2026/KORM/90");
    SCAN("Az egészségügyi miniszter 13/2026. (XII. 7.) EüM rendelete",
         "13/2026. (XII. 7.) EüM rendelete|R/2026/EUM/13");
    SCAN("A miniszter 27/2026. (XII. 11.) AÉM rendelete", "27/2026. (XII. 11.) AÉM rendelete|R/2026/AEM/27");
    SCAN("1383/2026. (XI. 24.) Korm. határozathoz", "1383/2026. (XI. 24.) Korm. határozathoz|H/2026/KORM/1383");
    SCAN("a 14/2014. (V. 13.) AB határozat szerint", "14/2014. (V. 13.) AB határozat|H/2014/AB/14");
    SCAN("szóló 14/2025. (XI.15.) önkormányzati rendeletét", "14/2025. (XI.15.) önkormányzati rendeletét|");
    SCAN("az Alaptörvény XV. cikk (2) bekezdése", "Alaptörvény|ALAPTV");
    SCAN("[29] Magyarország Alaptörvényének (a továbbiakban: Alaptörvény) 25. cikk",
         "Magyarország Alaptörvényének|ALAPTV", "Alaptörvény|ALAPTV");
    SCAN("az (EU) 2016/679 európai parlamenti és tanácsi rendelet 6. cikk",
         "(EU) 2016/679 európai parlamenti és tanácsi rendelet|EU/32016R0679");
    SCAN("az (EU) 2019/1024 európai parlamenti és tanácsi irányelvet",
         "(EU) 2019/1024 európai parlamenti és tanácsi irányelvet|EU/32019L1024");
    SCAN("a 651/2014/EU bizottsági rendelet 2. cikk", "651/2014/EU bizottsági rendelet|EU/32014R0651");
    SCAN("A 2011/83/EU európai parlamenti és tanácsi irányelv",
         "2011/83/EU európai parlamenti és tanácsi irányelv|EU/32011L0083");
    SCAN("A Büntetõ Törvénykönyvrõl szóló 1978. évi IV. törvény", "1978. évi IV. törvény|TV/1978/4");
}

static void test_negatives(void) {
    expect_none("A 2013. évi beszámolót a közgyűlés elfogadta.");
    expect_none("M A G Y A R K Ö Z L Ö N Y • 2026. évi 175. szám");
    expect_none("A 2013. évi V. számú határozat nem jogszabály.");
    expect_none("A 2013. évi IIII. törvény"); /* not a canonical numeral */
    expect_none("az alaptörvény-ellenesség és az Alaptörvény-ellenes rendelkezés");
    expect_none("12/2026. (XIII. 5.) Korm. rendelet"); /* no thirteenth month */
    expect_none("Az 1990-es években 15 új törvényt fogadtak el.");
    expect_none("a 2023. évi szám 12/2025-ös ügyirata");
    expect_none("x2013. évi V. törvény"); /* not at a word boundary */
}

static void test_offsets_are_original_bytes(void) {
    /* Non-breaking spaces and en dashes are folded in the view; spans must
     * still index the caller's bytes. */
    const char *t = "Lásd: 2013.\xC2\xA0" "évi\xC2\xA0V. törvény.";
    csw_result *r = NULL;
    EXPECT(csw_scan(ctx, t, strlen(t), NULL, &r) == CSW_OK, "scan failed");
    EXPECT(csw_result_count(r) == 1, "expected one citation");
    const csw_citation *c = csw_result_get(r, 0);
    if (c) {
        EXPECT(c->start == 7, "start %zu", c->start);
        EXPECT(c->end == strlen(t) - 1, "end %zu", c->end);
    }
    EXPECT(csw_result_get(r, 1) == NULL, "out-of-range get must be NULL");
    csw_result_free(r);
}

/* An allocator that fails after a budget of calls, to reach every
 * out-of-memory path. */
static size_t budget;
static void *fail_alloc(void *c, size_t n) {
    (void)c;
    return budget-- ? malloc(n ? n : 1) : NULL;
}
static void *fail_realloc(void *c, void *p, size_t n) {
    (void)c;
    return budget-- ? realloc(p, n ? n : 1) : NULL;
}
static void fail_free(void *c, void *p) {
    (void)c;
    free(p);
}

static void test_errors(void) {
    csw_result *r = (csw_result *)&r;
    EXPECT(csw_scan(ctx, "a\xC3", 2, NULL, &r) == CSW_ERROR_INVALID_ARGUMENT && r == NULL,
           "truncated UTF-8 must fail and clear out");
    EXPECT(csw_scan(ctx, "\xED\xA0\x80", 3, NULL, &r) == CSW_ERROR_INVALID_ARGUMENT,
           "a surrogate must fail");
    EXPECT(csw_scan(ctx, NULL, 1, NULL, &r) == CSW_ERROR_INVALID_ARGUMENT, "NULL text");
    EXPECT(csw_scan(ctx, "", CSW_MAX_TEXT_BYTES + 1, NULL, &r) == CSW_ERROR_LIMIT, "limit");
    EXPECT(csw_scan(NULL, "a", 1, NULL, &r) == CSW_ERROR_INVALID_ARGUMENT, "NULL context");
    EXPECT(csw_scan(ctx, NULL, 0, NULL, &r) == CSW_OK && csw_result_count(r) == 0, "empty text");
    csw_result_free(r);
    csw_scan_options small = CSW_SCAN_OPTIONS_INIT;
    small.struct_size = 1;
    EXPECT(csw_scan(ctx, "a", 1, &small, &r) == CSW_ERROR_INVALID_ARGUMENT, "struct_size");
    csw_options o = CSW_OPTIONS_INIT;
    o.api_version = 99;
    csw_context *c2 = NULL;
    EXPECT(csw_context_create(&o, &c2) == CSW_ERROR_INVALID_ARGUMENT && c2 == NULL, "api_version");
    o = (csw_options)CSW_OPTIONS_INIT;
    o.allocator.allocate = fail_alloc; /* only one of three set */
    EXPECT(csw_context_create(&o, &c2) == CSW_ERROR_INVALID_ARGUMENT, "partial allocator");
    csw_result_free(NULL);
    csw_context_free(NULL);
}

static void test_allocation_failures(void) {
    const char *t = "A 2013. évi V. törvény és a 338/2011. (XII. 29.) Korm. rendelet és az "
                    "Alaptörvény, valamint a 2011/83/EU irányelv.";
    int succeeded = 0;
    for (size_t b = 0; b < 64 && !succeeded; b++) {
        csw_options o = CSW_OPTIONS_INIT;
        o.allocator = (csw_allocator){sizeof(csw_allocator), NULL, fail_alloc, fail_realloc,
                                      fail_free};
        budget = b;
        csw_context *c = NULL;
        if (csw_context_create(&o, &c) != CSW_OK) {
            EXPECT(c == NULL, "failed create must leave out NULL");
            continue;
        }
        csw_result *r = NULL;
        csw_status st = csw_scan(c, t, strlen(t), NULL, &r);
        if (st == CSW_OK) {
            EXPECT(csw_result_count(r) == 4, "%zu citations under budget %zu", csw_result_count(r), b);
            succeeded = 1;
        } else {
            EXPECT(st == CSW_ERROR_OUT_OF_MEMORY && r == NULL, "budget %zu: status %u", b, st);
        }
        csw_result_free(r);
        csw_context_free(c);
    }
    EXPECT(succeeded, "no budget up to 64 allocations was enough");
}

int main(void) {
    csw_options o = CSW_OPTIONS_INIT;
    if (csw_context_create(&o, &ctx) != CSW_OK) {
        fprintf(stderr, "context: %s\n", csw_last_error());
        return 1;
    }
    test_instruments();
    test_negatives();
    test_offsets_are_original_bytes();
    test_errors();
    test_allocation_failures();
    csw_context_free(ctx);
    if (failures) {
        fprintf(stderr, "test_scan: %d failure(s)\n", failures);
        return 1;
    }
    printf("test_scan: ok\n");
    return 0;
}
