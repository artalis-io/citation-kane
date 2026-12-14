/*
 * quote-dump: the shared quotation analysis (src/quote/quote.h) of a batch of
 * texts, for tools/find_amendments.py and the corpus comparisons.
 *
 * Input on stdin, repeated: "LEN KEY\n" and LEN bytes of text (KEY "-" for
 * none). Output: one JSON line per text,
 *   {"quotes": [[open, close, block, "why"], …], "gaps": [[open, close, line, "why"], …]}
 * with byte offsets into that text.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "../src/quote/quote.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    char head[256];
    while (fgets(head, sizeof head, stdin)) {
        char key[200] = "-";
        unsigned long long len = 0;
        if (sscanf(head, "%llu %199s", &len, key) < 1) {
            fprintf(stderr, "quote-dump: bad header\n");
            return 2;
        }
        unsigned char *t = malloc(len ? (size_t)len : 1);
        if (!t || fread(t, 1, (size_t)len, stdin) != (size_t)len) {
            fprintf(stderr, "quote-dump: short text\n");
            free(t);
            return 2;
        }
        qt_quotes q;
        if (cik_quote_build(&a, t, (size_t)len, strcmp(key, "-") ? key : NULL, &q)) {
            fprintf(stderr, "quote-dump: %s\n", cik_last_error());
            free(t);
            return 1;
        }
        printf("{\"quotes\":[");
        for (size_t i = 0; i < q.n; i++)
            printf("%s[%zu,%zu,%u,\"%s\"]", i ? "," : "", q.q[i].open, q.q[i].close,
                   (unsigned)q.q[i].block, cik_quote_reason((qt_reason)q.q[i].why));
        printf("],\"gaps\":[");
        for (size_t i = 0; i < q.ng; i++)
            printf("%s[%zu,%zu,%zu,\"%s\"]", i ? "," : "", q.g[i].open, q.g[i].close, q.g[i].line,
                   cik_quote_reason((qt_reason)q.g[i].why));
        printf("]}\n");
        cik_quote_free(&a, &q);
        free(t);
    }
    return 0;
}
