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
static csw_source src;

static csw_verdict fresh(void) {
    csw_verdict v;
    memset(&v, 0, sizeof v);
    v.struct_size = sizeof v;
    return v;
}

#define NEW_ACT "a 2090. évi I. törvény "

/* Scans text with an optional context instrument, checks citation `which` on
 * date with quote (NULL for none) and returns the verdict. */
static csw_verdict check_in(const csw_context *cx, const csw_source *s, const char *context,
                            const char *text, size_t which, const char *date, const char *quote) {
    csw_verdict v;
    memset(&v, 0xAB, sizeof v);
    v.struct_size = sizeof v;
    csw_scan_options o = CSW_SCAN_OPTIONS_INIT;
    o.instrument = context;
    o.date = date;
    csw_result *r = NULL;
    if (csw_scan(cx, text, strlen(text), &o, &r) != CSW_OK || csw_result_count(r) <= which) {
        EXPECT(0, "%s: scan gave no citation %zu", text, which);
        csw_result_free(r);
        v.verdict = 99;
        return v;
    }
    csw_status st = csw_check(cx, s, csw_result_get(r, which), date, quote,
                              quote ? strlen(quote) : 0, &v);
    EXPECT(st == CSW_OK, "%s: check failed: %s", text, csw_last_error());
    csw_result_free(r);
    return v;
}

static csw_verdict check(const char *text, const char *date, const char *quote) {
    return check_in(ctx, &src, NULL, text, 0, date, quote);
}

#define EXPECT_VERDICT(v, kind, why)                                                               \
    EXPECT((v).verdict == (kind) && (v).reason == (why), "verdict %s/%s, expected %s/%s",         \
           csw_verdict_string((v).verdict), csw_reason_string((v).reason),                        \
           csw_verdict_string(kind), csw_reason_string(why))

static void test_existence_and_force(void) {
    csw_verdict v;
    /* in force inside the interval and on both boundary days */
    v = check(NEW_ACT "12. § (1) bekezdése", "2092-05-01", NULL);
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    v = check(NEW_ACT "14. §-a", "2091-01-01", NULL);
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    v = check(NEW_ACT "14. §-a", "2093-12-31", NULL);
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    /* repealed: not in force from the next day, with its interval */
    v = check(NEW_ACT "14. §-a", "2094-01-01", NULL);
    EXPECT_VERDICT(v, CSW_NOT_IN_FORCE, CSW_CHECKED);
    EXPECT(strcmp(v.in_force_from, "2091-01-01") == 0 && strcmp(v.in_force_to, "2093-12-31") == 0,
           "interval %s..%s", v.in_force_from, v.in_force_to);
    /* before the act came into force */
    v = check(NEW_ACT "1. §-a", "2090-12-31", NULL);
    EXPECT_VERDICT(v, CSW_NOT_IN_FORCE, CSW_CHECKED);
    EXPECT(strcmp(v.in_force_from, "2091-01-01") == 0 && v.in_force_to[0] == '\0',
           "interval %s..%s", v.in_force_from, v.in_force_to);
    /* inserted later: not yet, then in force */
    v = check(NEW_ACT "15/A. §-a", "2094-12-31", NULL);
    EXPECT_VERDICT(v, CSW_NOT_IN_FORCE, CSW_CHECKED);
    v = check(NEW_ACT "15/A. §-a", "2095-01-01", NULL);
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    /* the whole instrument, cited without units */
    v = check("a 2090. évi I. törvénnyel", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    v = check("a 2080. évi VII. törvény", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CSW_NOT_IN_FORCE, CSW_CHECKED);
    EXPECT(strcmp(v.in_force_to, "2090-12-31") == 0, "old act ends %s", v.in_force_to);
    /* no such provision in a covered instrument; no data for another one */
    v = check(NEW_ACT "99. §-a", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CSW_NO_SUCH_PROVISION, CSW_CHECKED);
    v = check(NEW_ACT "12. § (7) bekezdése", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CSW_NO_SUCH_PROVISION, CSW_CHECKED);
    v = check("a 2090. évi II. törvény 1. §-a", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CSW_UNCHECKED, CSW_REASON_NO_DATA);
}

static void test_lists_and_ranges(void) {
    csw_verdict v;
    /* the second target of a list is repealed */
    v = check(NEW_ACT "12. § (1) bekezdése és 14. §-a", "2094-02-01", NULL);
    EXPECT_VERDICT(v, CSW_NOT_IN_FORCE, CSW_CHECKED);
    EXPECT(v.target == 1 && v.range_end == 0, "target %zu end %u", v.target, v.range_end);
    /* no such provision outranks not in force, whatever the order */
    v = check(NEW_ACT "14. §-a és 99. §-a", "2094-02-01", NULL);
    EXPECT_VERDICT(v, CSW_NO_SUCH_PROVISION, CSW_CHECKED);
    EXPECT(v.target == 1, "target %zu", v.target);
    /* not in force outranks no data (a citation built by hand: the scanner
     * splits a list across acts) */
    static const csw_target across[] = {{"TV/2090/2 § 1", NULL}, {"TV/2090/1 § 14", NULL}};
    csw_citation c = {sizeof c, 0, 0, CSW_RESOLVED, 2, across, 1, CSW_BASIS_WRITTEN};
    v = fresh();
    EXPECT(csw_check(ctx, &src, &c, "2094-02-01", NULL, 0, &v) == CSW_OK, "%s", csw_last_error());
    EXPECT_VERDICT(v, CSW_NOT_IN_FORCE, CSW_CHECKED);
    EXPECT(v.target == 1, "target %zu", v.target);
    v = fresh();
    EXPECT(csw_check(ctx, &src, &c, "2093-02-01", NULL, 0, &v) == CSW_OK, "%s", csw_last_error());
    EXPECT_VERDICT(v, CSW_UNCHECKED, CSW_REASON_NO_DATA);
    EXPECT(v.target == 0, "target %zu", v.target);
    /* a range checks both ends: here the `to` end is repealed */
    v = check(NEW_ACT "12–14. §-a", "2093-06-01", NULL);
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    v = check(NEW_ACT "12–14. §-a", "2094-02-01", NULL);
    EXPECT_VERDICT(v, CSW_NOT_IN_FORCE, CSW_CHECKED);
    EXPECT(v.target == 0 && v.range_end == 1, "target %zu end %u", v.target, v.range_end);
    /* a quote cannot be compared with a range */
    v = check(NEW_ACT "12–14. §-a", "2093-06-01", "nyilvánosan");
    EXPECT_VERDICT(v, CSW_UNCHECKED, CSW_REASON_RANGE);
    /* with a list, the quote may come from any single target */
    v = check(NEW_ACT "12. § (1) bekezdése és 14. §-a", "2093-06-01", "nyilvánosan kell");
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
}

static void test_resolution(void) {
    csw_verdict v;
    /* a bare unit is partial without context: not checked, source not asked */
    v = check("a 12. § (1) bekezdése", "2092-01-01", NULL);
    EXPECT_VERDICT(v, CSW_UNCHECKED, CSW_REASON_NOT_RESOLVED);
    v = check_in(ctx, &src, "TV/2090/1", "a 12. § (1) bekezdése", 0, "2092-01-01", NULL);
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    /* an abbreviation with two acts valid on the date is ambiguous */
    static const csw_abbreviation two[] = {{"Ptv.", "TV/2090/1", NULL, NULL},
                                           {"Ptv.", "TV/2080/7", NULL, NULL}};
    csw_options o = CSW_OPTIONS_INIT;
    o.abbreviations = two;
    o.abbreviation_count = 2;
    csw_context *c2 = NULL;
    EXPECT(csw_context_create(&o, &c2) == CSW_OK, "context: %s", csw_last_error());
    v = check_in(c2, &src, NULL, "a Ptv. 12. §-a", 0, "2092-01-01", NULL);
    EXPECT_VERDICT(v, CSW_UNCHECKED, CSW_REASON_AMBIGUOUS);
    csw_context_free(c2);
    /* one entry per period: the date picks the act, then the check runs */
    static const csw_abbreviation dated[] = {
        {"Ptv.", "TV/2080/7", NULL, "2090-12-31"}, {"Ptv.", "TV/2090/1", "2091-01-01", NULL}};
    o.abbreviations = dated;
    EXPECT(csw_context_create(&o, &c2) == CSW_OK, "context: %s", csw_last_error());
    v = check_in(c2, &src, NULL, "a Ptv. 12. §-a", 0, "2092-01-01", NULL);
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    v = check_in(c2, &src, NULL, "a Ptv. 5. §-a", 0, "2085-01-01", NULL);
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    csw_context_free(c2);
}

static void test_quotes(void) {
    csw_verdict v;
    const char *cite = NEW_ACT "12. § (1) bekezdése";
    /* the wording in force on the date, on both sides of the amendment */
    v = check(cite, "2094-06-30", "harminc napon belül");
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    v = check(cite, "2094-07-01", "hatvan napon belül");
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    /* the outdated wording: the first difference, in both texts */
    const char *old = "A kérelmet a döntés közlésétől számított harminc napon belül";
    v = check(cite, "2094-07-01", old);
    EXPECT_VERDICT(v, CSW_QUOTE_MISMATCH, CSW_CHECKED);
    size_t same = strlen("A kérelmet a döntés közlésétől számított ha");
    EXPECT(v.quote_offset == same && v.text_offset == same, "difference at %zu / %zu, expected %zu",
           v.quote_offset, v.text_offset, same);
    /* normalisation: quotes, whitespace, line breaks, dashes, õ, soft hyphen */
    v = check(NEW_ACT "13. §-a", "2092-01-01",
              "  A próbabizottság   elnökét - a tagok\tközül -\na miniszter nevezi ki. "
              "A megbí\xC2\xADzatás öt évre szól.");
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    v = check(NEW_ACT "16. § (1) bekezdés b) pontja", "2092-01-01", "a \"Próba\" elnevezésû");
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    v = check(NEW_ACT "16. § (1) bekezdés b) pontja", "2092-01-01", "a »Próba« elnevezésű");
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    /* an ellipsis stands for omitted text, in order */
    static const char *const elided[] = {"A kérelmet […] hatvan napon belül", "A kérelmet ... benyújtani",
                                         "(…) a döntés közlésétől (...) benyújtani.",
                                         "… hatvan napon …"};
    for (size_t i = 0; i < sizeof elided / sizeof *elided; i++) {
        v = check(cite, "2095-01-01", elided[i]);
        EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    }
    v = check(cite, "2095-01-01", "benyújtani … A kérelmet");
    EXPECT_VERDICT(v, CSW_QUOTE_MISMATCH, CSW_CHECKED);
    EXPECT(v.quote_offset == strlen("benyújtani … "), "out of order at %zu", v.quote_offset);
    /* anything else is a difference: case, a letter, an accent */
    static const char *const differ[] = {"a kérelmet", "hatvan nappon", "hatvan napon belul"};
    for (size_t i = 0; i < sizeof differ / sizeof *differ; i++) {
        v = check(cite, "2095-01-01", differ[i]);
        EXPECT_VERDICT(v, CSW_QUOTE_MISMATCH, CSW_CHECKED);
    }
    /* several targets: the difference is reported in the best-matching one */
    v = check(NEW_ACT "13. §-a és 12. § (1) bekezdése", "2095-01-01", old);
    EXPECT_VERDICT(v, CSW_QUOTE_MISMATCH, CSW_CHECKED);
    EXPECT(v.target == 1 && v.quote_offset == same, "best target %zu at %zu", v.target,
           v.quote_offset);
    /* one target without text: the quote may be from it, so not a mismatch */
    v = check(NEW_ACT "12. § (1) és (2) bekezdése", "2095-01-01", "nincs ilyen");
    EXPECT_VERDICT(v, CSW_UNCHECKED, CSW_REASON_NO_TEXT);
    /* a quote the source has no text for; a quote of a provision not in force */
    v = check(NEW_ACT "12. § (2) bekezdése", "2092-01-01", "bármi");
    EXPECT_VERDICT(v, CSW_UNCHECKED, CSW_REASON_NO_TEXT);
    v = check(NEW_ACT "14. §-a", "2095-01-01", "nyilvánosan");
    EXPECT_VERDICT(v, CSW_NOT_IN_FORCE, CSW_CHECKED);
}

static void test_check_address(void) {
    csw_verdict v = fresh();
    EXPECT(csw_check_address(ctx, &src, "TV/2090/1 § 16 (1) b)", "2092-01-01", "„Próba”", strlen("„Próba”"),
                             &v) == CSW_OK,
           "address: %s", csw_last_error());
    EXPECT_VERDICT(v, CSW_VALID, CSW_CHECKED);
    EXPECT(csw_check_address(ctx, &src, "TV/2090/1 § 16 (1) c)", "2092-01-01", NULL, 0, &v) ==
               CSW_OK,
           "address: %s", csw_last_error());
    EXPECT_VERDICT(v, CSW_NO_SUCH_PROVISION, CSW_CHECKED);
}

/* ---- misbehaving sources and bad arguments ------------------------------------------ */

static int mode;

static csw_status bad_lookup(void *user, const char *address, const char *date, csw_provision *out) {
    (void)user, (void)address, (void)date;
    switch (mode) {
    case 0:
        return CSW_ERROR_INTERNAL;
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
    return CSW_OK;
}

static void test_failures(void) {
    csw_source bad = {sizeof bad, NULL, bad_lookup};
    csw_verdict v = fresh();
    const char *addr = "TV/2090/1 § 1";
    static const csw_status want[] = {CSW_ERROR_INTERNAL,         CSW_ERROR_INVALID_ARGUMENT,
                                      CSW_ERROR_INVALID_ARGUMENT, CSW_ERROR_INVALID_ARGUMENT,
                                      CSW_ERROR_INVALID_ARGUMENT, CSW_ERROR_INVALID_ARGUMENT};
    for (mode = 0; mode < 6; mode++) {
        csw_status st = csw_check_address(ctx, &bad, addr, "2092-01-01", "x", 1, &v);
        EXPECT(st == want[mode], "bad source mode %d: %s", mode, csw_status_string(st));
        EXPECT(*csw_last_error(), "bad source mode %d: no message", mode);
    }
    EXPECT(csw_check_address(ctx, &src, addr, "2092-1-01", NULL, 0, &v) ==
               CSW_ERROR_INVALID_ARGUMENT,
           "bad date");
    EXPECT(csw_check_address(ctx, &src, addr, "2092-01-01", "\xFF", 1, &v) ==
               CSW_ERROR_INVALID_ARGUMENT,
           "invalid quote");
    EXPECT(csw_check_address(ctx, &src, addr, "2092-01-01", " … ", strlen(" … "), &v) ==
               CSW_ERROR_INVALID_ARGUMENT,
           "empty quote");
    EXPECT(csw_check_address(ctx, &src, addr, "2092-01-01", NULL, 3, &v) ==
               CSW_ERROR_INVALID_ARGUMENT,
           "NULL quote with a length");
    EXPECT(csw_check_address(ctx, &src, addr, "2092-01-01", "x", CSW_MAX_QUOTE_BYTES + 1, &v) ==
               CSW_ERROR_LIMIT,
           "quote too long");
    EXPECT(csw_check_address(ctx, &src, "", "2092-01-01", NULL, 0, &v) ==
               CSW_ERROR_INVALID_ARGUMENT,
           "empty address");
    EXPECT(csw_check_address(ctx, &src, "TV/1\n", "2092-01-01", NULL, 0, &v) ==
               CSW_ERROR_INVALID_ARGUMENT,
           "control character in address");
    csw_verdict small = fresh();
    small.struct_size--;
    EXPECT(csw_check_address(ctx, &src, addr, "2092-01-01", NULL, 0, &small) ==
               CSW_ERROR_INVALID_ARGUMENT,
           "small verdict");
    csw_source incomplete = {sizeof incomplete, NULL, NULL};
    EXPECT(csw_check_address(ctx, &incomplete, addr, "2092-01-01", NULL, 0, &v) ==
               CSW_ERROR_INVALID_ARGUMENT,
           "source without lookup");
    EXPECT(csw_check(ctx, &src, NULL, "2092-01-01", NULL, 0, &v) == CSW_ERROR_INVALID_ARGUMENT,
           "NULL citation");
    EXPECT(strcmp(csw_verdict_string(CSW_QUOTE_MISMATCH), "quote_mismatch") == 0 &&
               strcmp(csw_reason_string(CSW_REASON_RANGE), "range") == 0,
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
    csw_options o = CSW_OPTIONS_INIT;
    o.allocator = (csw_allocator){sizeof(csw_allocator), NULL, fail_alloc, fail_realloc, fail_free};
    budget = 1 << 20;
    csw_context *c2 = NULL;
    EXPECT(csw_context_create(&o, &c2) == CSW_OK, "context: %s", csw_last_error());
    csw_verdict v = fresh();
    int succeeded = 0;
    for (long b = 0; b < 16 && !succeeded; b++) {
        budget = b;
        csw_status st = csw_check_address(c2, &src, "TV/2090/1 § 12 (1)", "2095-01-01",
                                          "A kérelmet … hatvan", strlen("A kérelmet … hatvan"), &v);
        EXPECT(st == CSW_OK || st == CSW_ERROR_OUT_OF_MEMORY, "budget %ld: %s", b,
               csw_status_string(st));
        succeeded = st == CSW_OK;
    }
    EXPECT(succeeded && v.verdict == CSW_VALID, "no budget up to 16 allocations was enough");
    csw_context_free(c2);
}

int main(int argc, char **argv) {
    const char *path = argc > 1 ? argv[1] : "test/fixtures/check_source.tsv";
    file_source *fs = file_source_load(path);
    if (!fs)
        return 1;
    src = file_source_api(fs);
    csw_options o = CSW_OPTIONS_INIT;
    if (csw_context_create(&o, &ctx) != CSW_OK) {
        fprintf(stderr, "context: %s\n", csw_last_error());
        return 1;
    }
    test_existence_and_force();
    test_lists_and_ranges();
    test_resolution();
    test_quotes();
    test_check_address();
    test_failures();
    test_allocation_failures();
    csw_context_free(ctx);
    file_source_free(fs);
    if (failures) {
        fprintf(stderr, "test_check: %d failure(s)\n", failures);
        return 1;
    }
    printf("test_check: ok\n");
    return 0;
}
