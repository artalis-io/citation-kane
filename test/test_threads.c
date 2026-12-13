/*
 * One context shared by several threads, each scanning and checking at once
 * (design § 8: a context is immutable after creation and may be shared).
 * Every thread must get the single-threaded answers. Run under
 * ThreadSanitizer by make thread-sanitize.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <string.h>

#include "../cli/file_source.h"
#include "cik.h"

#ifdef _WIN32
#include <windows.h>
#else
#include <pthread.h>
#endif

#define THREADS 8
#define ROUNDS 200

static const cik_context *ctx;
static cik_source src;

static const char *const texts[] = {
    ("A 2090. évi I. törvény 12. § (1) bekezdése és 14. §-a, a Ptk. 6:519. §-a, továbbá "
     "az Szt. 5. §-a szerint, valamint a 2090. évi I. törvény 12–14. §-a."),
    "Az Mttv. (a továbbiakban: Mttv.) 3. §-a és a 338/2011. (XII. 29.) Korm. rendelet 2. §-a.",
    "Az e törvény 12. § (3) bekezdésében foglaltak szerint az Alaptörvény XV. cikk (1) bekezdése."};
#define NTEXTS (sizeof texts / sizeof *texts)

/* A digest of one text's citations and verdicts: spans, statuses, targets. */
static uint64_t digest(const char *text) {
    cik_scan_options o = CIK_SCAN_OPTIONS_INIT;
    o.date = "2094-02-01";
    o.instrument = "TV/2090/1";
    cik_result *r = NULL;
    if (cik_scan(ctx, text, strlen(text), &o, &r) != CIK_OK)
        return 0;
    uint64_t h = 5381;
    for (size_t i = 0; i < cik_result_count(r); i++) {
        const cik_citation *c = cik_result_get(r, i);
        h = h * 33 + c->start * 7 + c->end * 13 + c->status;
        for (size_t t = 0; t < c->target_count; t++)
            for (const char *p = c->targets[t].from; *p; p++)
                h = h * 33 + (unsigned char)*p;
        cik_verdict v;
        memset(&v, 0, sizeof v);
        v.struct_size = sizeof v;
        if (cik_check(ctx, &src, c, "2094-02-01", "hatvan napon", 13, &v) != CIK_OK)
            h = 0;
        h = h * 33 + v.verdict * 5 + v.reason;
    }
    cik_result_free(r);
    return h;
}

static uint64_t expected[NTEXTS];
static int mismatches[THREADS];

static void work(int id) {
    for (int k = 0; k < ROUNDS; k++) {
        size_t i = (size_t)(id + k) % NTEXTS;
        if (digest(texts[i]) != expected[i])
            mismatches[id]++;
    }
}

#ifdef _WIN32
static DWORD WINAPI run(LPVOID arg) {
    work((int)(intptr_t)arg);
    return 0;
}
#else
static void *run(void *arg) {
    work((int)(intptr_t)arg);
    return NULL;
}
#endif

int main(int argc, char **argv) {
    file_source *fs = file_source_load(argc > 1 ? argv[1] : "test/fixtures/check_source.tsv");
    if (!fs)
        return 1;
    src = file_source_api(fs);
    cik_options opt = CIK_OPTIONS_INIT;
    cik_context *c = NULL;
    if (cik_context_create(&opt, &c) != CIK_OK) {
        fprintf(stderr, "context: %s\n", cik_last_error());
        return 1;
    }
    ctx = c;
    for (size_t i = 0; i < NTEXTS; i++)
        expected[i] = digest(texts[i]);
    int ok = expected[0] && expected[1] && expected[2];
#ifdef _WIN32
    HANDLE th[THREADS];
    for (int i = 0; i < THREADS; i++)
        th[i] = CreateThread(NULL, 0, run, (LPVOID)(intptr_t)i, 0, NULL);
    WaitForMultipleObjects(THREADS, th, TRUE, INFINITE);
    for (int i = 0; i < THREADS; i++)
        CloseHandle(th[i]);
#else
    pthread_t th[THREADS];
    for (int i = 0; i < THREADS; i++)
        ok &= pthread_create(&th[i], NULL, run, (void *)(intptr_t)i) == 0;
    for (int i = 0; i < THREADS; i++)
        pthread_join(th[i], NULL);
#endif
    int bad = 0;
    for (int i = 0; i < THREADS; i++)
        bad += mismatches[i];
    /* the thread-local error text stays per thread */
    cik_verdict v;
    memset(&v, 0, sizeof v);
    v.struct_size = sizeof v;
    cik_check_address(ctx, &src, "TV/2090/1 § 1", "bad date", NULL, 0, &v);
    ok &= cik_last_error()[0] != '\0';
    cik_context_free(c);
    file_source_free(fs);
    if (!ok || bad) {
        fprintf(stderr, "test_threads: %d mismatched results across %d threads\n", bad, THREADS);
        return 1;
    }
    printf("test_threads: ok (%d threads x %d rounds, one shared context)\n", THREADS, ROUNDS);
    return 0;
}
