/*
 * Behavioural tests of the check API (C4): every verdict, the boundary dates,
 * quote normalisation, and the failure boundaries. The source is the
 * synthetic fixture test/fixtures/check_source.tsv.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../cli/file_source.h"
#include "cik.h"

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

static cik_context *ctx;
static cik_source src;

static cik_verdict fresh(void) {
    cik_verdict v;
    memset(&v, 0, sizeof v);
    v.struct_size = sizeof v;
    return v;
}

#define NEW_ACT "a 2090. évi I. törvény "

/* Scans text with an optional context instrument, checks citation `which` on
 * date with quote (NULL for none) and returns the verdict. */
static cik_verdict check_in(const cik_context *cx, const cik_source *s, const char *context,
                            const char *text, size_t which, const char *date, const char *quote) {
    cik_verdict v;
    memset(&v, 0xAB, sizeof v);
    v.struct_size = sizeof v;
    cik_scan_options o = CIK_SCAN_OPTIONS_INIT;
    o.instrument = context;
    o.date = date;
    cik_result *r = NULL;
    if (cik_scan(cx, text, strlen(text), &o, &r) != CIK_OK || cik_result_count(r) <= which) {
        EXPECT(0, "%s: scan gave no citation %zu", text, which);
        cik_result_free(r);
        v.verdict = 99;
        return v;
    }
    cik_status st =
        cik_check(cx, s, cik_result_get(r, which), date, quote, quote ? strlen(quote) : 0, &v);
    EXPECT(st == CIK_OK, "%s: check failed: %s", text, cik_last_error());
    cik_result_free(r);
    return v;
}

static cik_verdict check(const char *text, const char *date, const char *quote) {
    return check_in(ctx, &src, NULL, text, 0, date, quote);
}

#define EXPECT_VERDICT(v, kind, why)                                                               \
    EXPECT((v).verdict == (kind) && (v).reason == (why), "verdict %s/%s, expected %s/%s",          \
           cik_verdict_string((v).verdict), cik_reason_string((v).reason),                         \
           cik_verdict_string(kind), cik_reason_string(why))

static void test_existence_and_force(void) {
    cik_verdict v;
    /* in force inside the interval and on both boundary days */
    v = check(NEW_ACT "12. § (1) bekezdése", "2092-05-01", NULL);
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    v = check(NEW_ACT "14. §-a", "2091-01-01", NULL);
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    v = check(NEW_ACT "14. §-a", "2093-12-31", NULL);
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    /* repealed: not in force from the next day, with its interval */
    v = check(NEW_ACT "14. §-a", "2094-01-01", NULL);
    EXPECT_VERDICT(v, CIK_NOT_IN_FORCE, CIK_CHECKED);
    EXPECT(strcmp(v.in_force_from, "2091-01-01") == 0 && strcmp(v.in_force_to, "2093-12-31") == 0,
           "interval %s..%s", v.in_force_from, v.in_force_to);
    /* before the act came into force */
    v = check(NEW_ACT "1. §-a", "2090-12-31", NULL);
    EXPECT_VERDICT(v, CIK_NOT_IN_FORCE, CIK_CHECKED);
    EXPECT(strcmp(v.in_force_from, "2091-01-01") == 0 && v.in_force_to[0] == '\0',
           "interval %s..%s", v.in_force_from, v.in_force_to);
    /* inserted later: not yet, then in force */
    v = check(NEW_ACT "15/A. §-a", "2094-12-31", NULL);
    EXPECT_VERDICT(v, CIK_NOT_IN_FORCE, CIK_CHECKED);
    v = check(NEW_ACT "15/A. §-a", "2095-01-01", NULL);
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    /* the whole instrument, cited without units */
    v = check("a 2090. évi I. törvénnyel", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    v = check("a 2080. évi VII. törvény", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CIK_NOT_IN_FORCE, CIK_CHECKED);
    EXPECT(strcmp(v.in_force_to, "2090-12-31") == 0, "old act ends %s", v.in_force_to);
    /* no such provision in a covered instrument; no data for another one */
    v = check(NEW_ACT "99. §-a", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CIK_NO_SUCH_PROVISION, CIK_CHECKED);
    v = check(NEW_ACT "12. § (7) bekezdése", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CIK_NO_SUCH_PROVISION, CIK_CHECKED);
    v = check("a 2090. évi II. törvény 1. §-a", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CIK_UNCHECKED, CIK_REASON_NO_DATA);
}

static void test_lists_and_ranges(void) {
    cik_verdict v;
    /* the second target of a list is repealed */
    v = check(NEW_ACT "12. § (1) bekezdése és 14. §-a", "2094-02-01", NULL);
    EXPECT_VERDICT(v, CIK_NOT_IN_FORCE, CIK_CHECKED);
    EXPECT(v.target == 1 && v.range_end == 0, "target %zu end %u", v.target, v.range_end);
    /* no such provision outranks not in force, whatever the order */
    v = check(NEW_ACT "14. §-a és 99. §-a", "2094-02-01", NULL);
    EXPECT_VERDICT(v, CIK_NO_SUCH_PROVISION, CIK_CHECKED);
    EXPECT(v.target == 1, "target %zu", v.target);
    /* not in force outranks no data (a citation built by hand: the scanner
     * splits a list across acts) */
    static const cik_target across[] = {{"TV/2090/2 § 1", NULL}, {"TV/2090/1 § 14", NULL}};
    cik_citation c = {sizeof c, 0, 0, CIK_RESOLVED, 2, across, 1, CIK_BASIS_WRITTEN};
    v = fresh();
    EXPECT(cik_check(ctx, &src, &c, "2094-02-01", NULL, 0, &v) == CIK_OK, "%s", cik_last_error());
    EXPECT_VERDICT(v, CIK_NOT_IN_FORCE, CIK_CHECKED);
    EXPECT(v.target == 1, "target %zu", v.target);
    v = fresh();
    EXPECT(cik_check(ctx, &src, &c, "2093-02-01", NULL, 0, &v) == CIK_OK, "%s", cik_last_error());
    EXPECT_VERDICT(v, CIK_UNCHECKED, CIK_REASON_NO_DATA);
    EXPECT(v.target == 0, "target %zu", v.target);
    /* a range checks both ends: here the `to` end is repealed */
    v = check(NEW_ACT "12–14. §-a", "2093-06-01", NULL);
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    v = check(NEW_ACT "12–14. §-a", "2094-02-01", NULL);
    EXPECT_VERDICT(v, CIK_NOT_IN_FORCE, CIK_CHECKED);
    EXPECT(v.target == 0 && v.range_end == 1, "target %zu end %u", v.target, v.range_end);
    /* a quote cannot be compared with a range */
    v = check(NEW_ACT "12–14. §-a", "2093-06-01", "nyilvánosan");
    EXPECT_VERDICT(v, CIK_UNCHECKED, CIK_REASON_RANGE);
    /* with a list, the quote may come from any single target */
    v = check(NEW_ACT "12. § (1) bekezdése és 14. §-a", "2093-06-01", "nyilvánosan kell");
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
}

static void test_resolution(void) {
    cik_verdict v;
    /* a bare unit is partial without context: not checked, source not asked */
    v = check("a 12. § (1) bekezdése", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CIK_UNCHECKED, CIK_REASON_NOT_RESOLVED);
    v = check_in(ctx, &src, "TV/2090/1", "a 12. § (1) bekezdése", 0, "2092-01-01", NULL);
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    /* an abbreviation with two acts valid on the date is ambiguous */
    static const cik_abbreviation two[] = {{"Ptv.", "TV/2090/1", NULL, NULL},
                                           {"Ptv.", "TV/2080/7", NULL, NULL}};
    cik_options o = CIK_OPTIONS_INIT;
    o.abbreviations = two;
    o.abbreviation_count = 2;
    cik_context *c2 = NULL;
    EXPECT(cik_context_create(&o, &c2) == CIK_OK, "context: %s", cik_last_error());
    v = check_in(c2, &src, NULL, "a Ptv. 12. §-a", 0, "2092-01-01", NULL);
    EXPECT_VERDICT(v, CIK_UNCHECKED, CIK_REASON_AMBIGUOUS);
    cik_context_free(c2);
    /* one entry per period: the date picks the act, then the check runs */
    static const cik_abbreviation dated[] = {{"Ptv.", "TV/2080/7", NULL, "2090-12-31"},
                                             {"Ptv.", "TV/2090/1", "2091-01-01", NULL}};
    o.abbreviations = dated;
    EXPECT(cik_context_create(&o, &c2) == CIK_OK, "context: %s", cik_last_error());
    v = check_in(c2, &src, NULL, "a Ptv. 12. §-a", 0, "2092-01-01", NULL);
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    v = check_in(c2, &src, NULL, "a Ptv. 5. §-a", 0, "2085-01-01", NULL);
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    cik_context_free(c2);
}

static void test_quotes(void) {
    cik_verdict v;
    const char *cite = NEW_ACT "12. § (1) bekezdése";
    /* the wording in force on the date, on both sides of the amendment */
    v = check(cite, "2094-06-30", "harminc napon belül");
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    v = check(cite, "2094-07-01", "hatvan napon belül");
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    /* the outdated wording: the first difference, in both texts */
    const char *old = "A kérelmet a döntés közlésétől számított harminc napon belül";
    v = check(cite, "2094-07-01", old);
    EXPECT_VERDICT(v, CIK_QUOTE_MISMATCH, CIK_CHECKED);
    size_t same = strlen("A kérelmet a döntés közlésétől számított ha");
    EXPECT(v.quote_offset == same && v.text_offset == same, "difference at %zu / %zu, expected %zu",
           v.quote_offset, v.text_offset, same);
    /* normalisation: quotes, whitespace, line breaks, dashes, õ, soft hyphen */
    v = check(NEW_ACT "13. §-a", "2092-01-01",
              "  A próbabizottság   elnökét - a tagok\tközül -\na miniszter nevezi ki. "
              "A megbí\xC2\xADzatás öt évre szól.");
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    v = check(NEW_ACT "16. § (1) bekezdés b) pontja", "2092-01-01", "a \"Próba\" elnevezésû");
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    v = check(NEW_ACT "16. § (1) bekezdés b) pontja", "2092-01-01", "a »Próba« elnevezésű");
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    /* one pair of quotation marks around the whole quote is ignored, with
     * the spaces inside it; marks elsewhere count */
    static const char *const wrapped[] = {"„harminc napon belül”", "\"harminc napon belül\"",
                                          "» harminc napon belül «", "„A kérelmet … belül”"};
    for (size_t i = 0; i < sizeof wrapped / sizeof *wrapped; i++) {
        v = check(cite, "2094-01-01", wrapped[i]);
        EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    }
    v = check(cite, "2094-01-01", "„harminc” napon belül");
    EXPECT_VERDICT(v, CIK_QUOTE_MISMATCH, CIK_CHECKED);
    v = check(cite, "2094-01-01", "„harminc napon belül");
    EXPECT_VERDICT(v, CIK_QUOTE_MISMATCH, CIK_CHECKED);
    v = check(NEW_ACT "16. § (1) bekezdés b) pontja", "2092-01-01", "„Próba”");
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    EXPECT(cik_check_address(ctx, &src, "TV/2090/1 § 1", "2092-01-01", "„”", strlen("„”"), &v) ==
               CIK_ERROR_INVALID_ARGUMENT,
           "a quote of only quotation marks has no text");
    /* an ellipsis stands for omitted text, in order */
    static const char *const elided[] = {
        "A kérelmet […] hatvan napon belül", "A kérelmet ... benyújtani",
        "(…) a döntés közlésétől (...) benyújtani.", "… hatvan napon …"};
    for (size_t i = 0; i < sizeof elided / sizeof *elided; i++) {
        v = check(cite, "2095-01-01", elided[i]);
        EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    }
    v = check(cite, "2095-01-01", "benyújtani … A kérelmet");
    EXPECT_VERDICT(v, CIK_QUOTE_MISMATCH, CIK_CHECKED);
    EXPECT(v.quote_offset == strlen("benyújtani … "), "out of order at %zu", v.quote_offset);
    /* anything else is a difference: case, a letter, an accent */
    static const char *const differ[] = {"a kérelmet", "hatvan nappon", "hatvan napon belul"};
    for (size_t i = 0; i < sizeof differ / sizeof *differ; i++) {
        v = check(cite, "2095-01-01", differ[i]);
        EXPECT_VERDICT(v, CIK_QUOTE_MISMATCH, CIK_CHECKED);
    }
    /* several targets: the difference is reported in the best-matching one */
    v = check(NEW_ACT "13. §-a és 12. § (1) bekezdése", "2095-01-01", old);
    EXPECT_VERDICT(v, CIK_QUOTE_MISMATCH, CIK_CHECKED);
    EXPECT(v.target == 1 && v.quote_offset == same, "best target %zu at %zu", v.target,
           v.quote_offset);
    /* one target without text: the quote may be from it, so not a mismatch */
    v = check(NEW_ACT "12. § (1) és (2) bekezdése", "2095-01-01", "nincs ilyen");
    EXPECT_VERDICT(v, CIK_UNCHECKED, CIK_REASON_NO_TEXT);
    /* a quote the source has no text for; a quote of a provision not in force */
    v = check(NEW_ACT "12. § (2) bekezdése", "2092-01-01", "bármi");
    EXPECT_VERDICT(v, CIK_UNCHECKED, CIK_REASON_NO_TEXT);
    v = check(NEW_ACT "14. §-a", "2095-01-01", "nyilvánosan");
    EXPECT_VERDICT(v, CIK_NOT_IN_FORCE, CIK_CHECKED);
}

static void test_check_address(void) {
    cik_verdict v = fresh();
    EXPECT(cik_check_address(ctx, &src, "TV/2090/1 § 16 (1) b)", "2092-01-01", "„Próba”",
                             strlen("„Próba”"), &v) == CIK_OK,
           "address: %s", cik_last_error());
    EXPECT_VERDICT(v, CIK_VALID, CIK_CHECKED);
    EXPECT(cik_check_address(ctx, &src, "TV/2090/1 § 16 (1) c)", "2092-01-01", NULL, 0, &v) ==
               CIK_OK,
           "address: %s", cik_last_error());
    EXPECT_VERDICT(v, CIK_NO_SUCH_PROVISION, CIK_CHECKED);
}

/* ---- misbehaving sources and bad arguments ------------------------------------------ */

static int mode;

static cik_status bad_lookup(void *user, const char *address, const char *date,
                             cik_provision *out) {
    (void)user, (void)address, (void)date;
    switch (mode) {
    case 0:
        return CIK_ERROR_INTERNAL;
    case 1:
        out->existence = 7;
        break;
    case 2:
        out->in_force_from = "2091-13-01";
        break;
    case 3:
        out->in_force_from = "2095-01-01";
        out->in_force_to = "2091-01-01";
        break;
    case 4:
        out->text = "\xC3(";
        out->text_length = 2;
        break;
    case 5:
        out->text_length = 3;
        break;
    }
    return CIK_OK;
}

static void test_failures(void) {
    cik_source bad = {sizeof bad, NULL, bad_lookup};
    cik_verdict v = fresh();
    const char *addr = "TV/2090/1 § 1";
    static const cik_status want[] = {CIK_ERROR_INTERNAL,         CIK_ERROR_INVALID_ARGUMENT,
                                      CIK_ERROR_INVALID_ARGUMENT, CIK_ERROR_INVALID_ARGUMENT,
                                      CIK_ERROR_INVALID_ARGUMENT, CIK_ERROR_INVALID_ARGUMENT};
    for (mode = 0; mode < 6; mode++) {
        cik_status st = cik_check_address(ctx, &bad, addr, "2092-01-01", "x", 1, &v);
        EXPECT(st == want[mode], "bad source mode %d: %s", mode, cik_status_string(st));
        EXPECT(*cik_last_error(), "bad source mode %d: no message", mode);
    }
    EXPECT(cik_check_address(ctx, &src, addr, "2092-1-01", NULL, 0, &v) ==
               CIK_ERROR_INVALID_ARGUMENT,
           "bad date");
    EXPECT(cik_check_address(ctx, &src, addr, "2093-02-29", NULL, 0, &v) ==
               CIK_ERROR_INVALID_ARGUMENT,
           "not a calendar date");
    EXPECT(cik_check_address(ctx, &src, addr, "2092-02-29", NULL, 0, &v) == CIK_OK &&
               cik_last_error()[0] == '\0',
           "a leap day, and no stale message after a success");
    EXPECT(cik_check_address(ctx, &src, addr, "2092-01-01", "\xFF", 1, &v) ==
               CIK_ERROR_INVALID_ARGUMENT,
           "invalid quote");
    EXPECT(cik_check_address(ctx, &src, addr, "2092-01-01", " … ", strlen(" … "), &v) ==
               CIK_ERROR_INVALID_ARGUMENT,
           "empty quote");
    EXPECT(cik_check_address(ctx, &src, addr, "2092-01-01", NULL, 3, &v) ==
               CIK_ERROR_INVALID_ARGUMENT,
           "NULL quote with a length");
    EXPECT(cik_check_address(ctx, &src, addr, "2092-01-01", "x", CIK_MAX_QUOTE_BYTES + 1, &v) ==
               CIK_ERROR_LIMIT,
           "quote too long");
    EXPECT(cik_check_address(ctx, &src, "", "2092-01-01", NULL, 0, &v) ==
               CIK_ERROR_INVALID_ARGUMENT,
           "empty address");
    EXPECT(cik_check_address(ctx, &src, "TV/1\n", "2092-01-01", NULL, 0, &v) ==
               CIK_ERROR_INVALID_ARGUMENT,
           "control character in address");
    cik_verdict small = fresh();
    small.struct_size--;
    EXPECT(cik_check_address(ctx, &src, addr, "2092-01-01", NULL, 0, &small) ==
               CIK_ERROR_INVALID_ARGUMENT,
           "small verdict");
    cik_source incomplete = {sizeof incomplete, NULL, NULL};
    EXPECT(cik_check_address(ctx, &incomplete, addr, "2092-01-01", NULL, 0, &v) ==
               CIK_ERROR_INVALID_ARGUMENT,
           "source without lookup");
    EXPECT(cik_check(ctx, &src, NULL, "2092-01-01", NULL, 0, &v) == CIK_ERROR_INVALID_ARGUMENT,
           "NULL citation");
    EXPECT(strcmp(cik_verdict_string(CIK_QUOTE_MISMATCH), "quote_mismatch") == 0 &&
               strcmp(cik_reason_string(CIK_REASON_RANGE), "range") == 0,
           "names");
}

/* ---- allocation failures ------------------------------------------------------------ */

static long budget;

static void *fail_alloc(void *c, size_t n) {
    (void)c;
    return budget-- > 0 ? malloc(n ? n : 1) : NULL;
}

static void *fail_realloc(void *c, void *p, size_t n) {
    (void)c;
    return budget-- > 0 ? realloc(p, n ? n : 1) : NULL;
}

static void fail_free(void *c, void *p) {
    (void)c;
    free(p);
}

static void test_allocation_failures(void) {
    cik_options o = CIK_OPTIONS_INIT;
    o.allocator = (cik_allocator){sizeof(cik_allocator), NULL, fail_alloc, fail_realloc, fail_free};
    budget = 1 << 20;
    cik_context *c2 = NULL;
    EXPECT(cik_context_create(&o, &c2) == CIK_OK, "context: %s", cik_last_error());
    cik_verdict v = fresh();
    int succeeded = 0;
    for (long b = 0; b < 16 && !succeeded; b++) {
        budget = b;
        cik_status st = cik_check_address(c2, &src, "TV/2090/1 § 12 (1)", "2095-01-01",
                                          "A kérelmet … hatvan", strlen("A kérelmet … hatvan"), &v);
        EXPECT(st == CIK_OK || st == CIK_ERROR_OUT_OF_MEMORY, "budget %ld: %s", b,
               cik_status_string(st));
        succeeded = st == CIK_OK;
    }
    EXPECT(succeeded && v.verdict == CIK_VALID, "no budget up to 16 allocations was enough");
    cik_context_free(c2);
}

int main(int argc, char **argv) {
    const char *path = argc > 1 ? argv[1] : "test/fixtures/check_source.tsv";
    file_source *fs = file_source_load(path);
    if (!fs)
        return 1;
    src = file_source_api(fs);
    cik_options o = CIK_OPTIONS_INIT;
    if (cik_context_create(&o, &ctx) != CIK_OK) {
        fprintf(stderr, "context: %s\n", cik_last_error());
        return 1;
    }
    test_existence_and_force();
    test_lists_and_ranges();
    test_resolution();
    test_quotes();
    test_check_address();
    test_failures();
    test_allocation_failures();
    cik_context_free(ctx);
    file_source_free(fs);
    if (failures) {
        fprintf(stderr, "test_check: %d failure(s)\n", failures);
        return 1;
    }
    printf("test_check: ok\n");
    return 0;
}
