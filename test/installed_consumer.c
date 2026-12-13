/* Citation Kane: installed-consumer check (make install-check).
 *
 * Built as C11 and as C++ against the installed header only, and linked
 * against the installed static and shared libraries and through pkg-config.
 * Adapted from Xlm Rose test/installed_consumer.c (see PROVENANCE.md). */
#include <cik.h>

#include <stdio.h>
#include <string.h>

#ifndef CIK_EXPECT_VERSION
#error "define CIK_EXPECT_VERSION"
#endif

static int failures;

static void expect(int ok, const char *what) {
    if (!ok) {
        fprintf(stderr, "installed consumer: %s\n", what);
        failures++;
    }
}

static cik_status lookup(void *user, const char *address, const char *date, cik_provision *out) {
    (void)user;
    (void)date;
    out->existence =
        strcmp(address, "TV/2013/5 § 6:519") == 0 ? CIK_SOURCE_FOUND : CIK_SOURCE_NOT_FOUND;
    out->in_force_from = "2014-03-15";
    out->text = "Aki másnak jogellenesen kárt okoz, köteles azt megtéríteni.";
    out->text_length = strlen(out->text);
    return CIK_OK;
}

int main(void) {
    expect(cik_api_version() == CIK_API_VERSION, "api version");
    expect(strcmp(cik_version(), CIK_EXPECT_VERSION) == 0, "library version");

    cik_options o = CIK_OPTIONS_INIT;
    cik_context *ctx = NULL;
    expect(cik_context_create(&o, &ctx) == CIK_OK && ctx, "context");
    if (!ctx)
        return 1;
    const char *text = "A Ptk. 6:519. §-a szerint felel.";
    cik_scan_options so = CIK_SCAN_OPTIONS_INIT;
    so.date = "2020-01-01";
    cik_result *r = NULL;
    expect(cik_scan(ctx, text, strlen(text), &so, &r) == CIK_OK && cik_result_count(r) == 1,
           "scan");
    const cik_citation *c = r ? cik_result_get(r, 0) : NULL;
    expect(c && c->status == CIK_RESOLVED && c->basis == CIK_BASIS_TABLE &&
               strcmp(c->targets[0].from, "TV/2013/5 § 6:519") == 0,
           "the citation resolves through the built-in table");

    cik_source src = {sizeof src, NULL, lookup};
    cik_verdict v;
    memset(&v, 0, sizeof v);
    v.struct_size = sizeof v;
    const char *quote = "„kárt okoz, köteles”";
    expect(c && cik_check(ctx, &src, c, "2020-01-01", quote, strlen(quote), &v) == CIK_OK &&
               v.verdict == CIK_VALID,
           "check with a quote");
    expect(cik_check_address(ctx, &src, "TV/2013/5 § 9:999", "2020-01-01", NULL, 0, &v) == CIK_OK &&
               v.verdict == CIK_NO_SUCH_PROVISION,
           "check of a missing provision");

    cik_result *none = r;
    expect(cik_scan(ctx, "\xff", 1, &so, &none) == CIK_ERROR_INVALID_ARGUMENT && !none,
           "invalid UTF-8 is rejected and the result cleared");
    expect(cik_last_error()[0] != '\0', "last error is set");
    expect(strcmp(cik_verdict_string(CIK_VALID), "valid") == 0 &&
               strcmp(cik_status_string(CIK_OK), "ok") == 0,
           "names");
    cik_result_free(r);
    cik_context_free(ctx);
    cik_result_free(NULL);
    cik_context_free(NULL);
    if (failures)
        return 1;
    printf("installed consumer: %s (API %u) OK\n", cik_version(), (unsigned)cik_api_version());
    return 0;
}
