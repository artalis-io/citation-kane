/* Exports the structural splitter's label-sequence and line-evidence rules (src/apply/split.c,
 * src/apply/apply.c) for formal/structure/Structure.lean (A3 Phase 2.3, docs/a3/mt-p23-struct.md).
 *
 *   driver   StructureData.lean: the real C on every case, as Lean rows; StructureDefs.lean's
 *            checks run the specification on each and must agree (`decide`)
 *
 * succRows   cik_ap_successor(a, b, keep, gap) on every pair of a label vocabulary (letters
 *            a-z, the Hungarian digraphs, numbers with and without suffixes; keep 0, and keep
 *            1 on a point's subpoint labels), with and without line evidence (gap):
 *            "la a... lb b... keep gap result" (labels as byte values)
 * combRows   cik_ap_lines_combine on all 16 inputs: "have flat lines same choice"
 * splitRows  cik_ap_split_lines on the section "1. § (1) Egy. (2) Kettő. (3) Három. (4) Négy."
 *            with every mask of line starts on (2), (3), (4) (bit k: (k+2) starts a line), and with
 * no mask: "mask status children" (mask 8: none) pbRows     cik_ap_payload_bounds_lines on the
 * payload "(1) Egy. (2) Kettő. (3) Három. (4) Négy.", targets (1)-(4), with the same masks: "mask
 * status units" */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../../src/apply/apply.h"

static const char *const vocab[] = {
    "a", "b",  "c",  "cs", "d",  "dz", "dzs", "e",  "f",  "g",  "gy", "h",  "i",
    "j", "k",  "l",  "ly", "m",  "n",  "ny",  "o",  "p",  "q",  "r",  "s",  "sz",
    "t", "ty", "u",  "v",  "w",  "x",  "y",   "z",  "zs", "1",  "2",  "2a", "2b",
    "3", "10", "11", "pa", "pb", "pp", "pq",  "pr", "ps", "vv", "vw", "vx"};
#define NV (sizeof vocab / sizeof vocab[0])
#define NSUB 9 /* the last NSUB labels: subpoints of p) and v) (keep 1) */

static int first;

static void lab(const char *s) {
    printf("%zu", strlen(s));
    for (const char *p = s; *p; p++)
        printf(" %u", (unsigned)(unsigned char)*p);
}

static void sep(void) {
    printf("%s\n  \"", first ? "" : ",");
    first = 0;
}

/* The succ rows in NCHUNK lists (one `decide` each keeps Lean's memory bounded). */
#define NCHUNK 8

static void succ_rows(void) {
    unsigned row = 0, chunk = 0, total = 0;
    for (size_t i = 0; i < NV; i++)
        for (size_t j = 0; j < NV; j++)
            total += (i >= NV - NSUB && j >= NV - NSUB) ? 4u : 2u;
    unsigned per = (total + NCHUNK - 1) / NCHUNK;
    for (size_t i = 0; i < NV; i++)
        for (size_t j = 0; j < NV; j++)
            for (unsigned keep = 0; keep < 2; keep++) {
                if (keep && (i < NV - NSUB || j < NV - NSUB))
                    continue;
                for (unsigned gap = 0; gap < 2; gap++) {
                    if (row % per == 0) {
                        if (row)
                            printf("]\n");
                        printf("\ndef succRows%u : List String := [", chunk++);
                        first = 1;
                    }
                    row++;
                    sep();
                    lab(vocab[i]);
                    putchar(' ');
                    lab(vocab[j]);
                    printf(" %u %u %u\"", keep, gap,
                           cik_ap_successor(vocab[i], vocab[j], keep, gap != 0) ? 1u : 0u);
                }
            }
    printf("]\n");
}

static void comb_rows(void) {
    printf("\ndef combRows : List String := [");
    first = 1;
    for (unsigned x = 0; x < 16; x++) {
        bool h = x & 1, f = x & 2, l = x & 4, s = x & 8;
        sep();
        printf("%u %u %u %u %u\"", h, f, l, s, (unsigned)cik_ap_lines_combine(h, f, l, s));
    }
    printf("]\n");
}

/* The mask over a text: line starts at the labels "(2)", "(3)", "(4)" whose bit is set. */
static void mask_of(const char *t, unsigned m, uint8_t *ls) {
    size_t n = strlen(t);
    memset(ls, 0, n);
    ls[0] = 1;
    static const char *const lb[] = {"(2)", "(3)", "(4)"};
    for (unsigned k = 0; k < 3; k++)
        if (m & (1u << k))
            ls[strstr(t, lb[k]) - t] = 1;
}

static void split_rows(void) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    static const char t[] =
        "1. \xC2\xA7 (1) Egy. (2) Kett\xC5\x91. (3) H\xC3\xA1rom. (4) N\xC3\xA9gy.";
    uint8_t ls[64];
    printf("\ndef splitRows : List String := [");
    first = 1;
    for (unsigned m = 0; m <= 8; m++) {
        if (m < 8)
            mask_of(t, m, ls);
        ap_split sp;
        if (cik_ap_split_lines(&a, AP_K_SECTION, t, strlen(t), m < 8 ? ls : NULL, &sp) != CIK_OK)
            exit(1);
        unsigned kids = 0;
        for (size_t i = 0; i < sp.n; i++)
            kids += sp.p[i].parent == 0;
        sep();
        printf("%u %u %u\"", m, (unsigned)sp.status, sp.status == AP_SPLIT_OK ? kids : 0u);
        cik_ap_split_free(&a, &sp);
    }
    printf("]\n");
}

static void pb_rows(void) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    static const char t[] = "(1) Egy. (2) Kett\xC5\x91. (3) H\xC3\xA1rom. (4) N\xC3\xA9gy.";
    static const char *const ex[] = {"1", "2", "3", "4"};
    uint8_t ls[64];
    ap_bounds *bd = calloc(1, sizeof *bd);
    if (!bd)
        exit(1);
    printf("\ndef pbRows : List String := [");
    first = 1;
    for (unsigned m = 0; m <= 8; m++) {
        if (m < 8)
            mask_of(t, m, ls);
        if (cik_ap_payload_bounds_lines(&a, AP_K_PARAGRAPH, t, strlen(t), m < 8 ? ls : NULL,
                                        AP_PB_LIST, ex, 4, "4", 0, bd) != CIK_OK)
            exit(1);
        sep();
        printf("%u %u %zu\"", m, (unsigned)bd->status, bd->status == AP_PB_OK ? bd->n : (size_t)0);
    }
    free(bd);
    printf("]\n");
}

int main(void) {
    printf(
        "-- Generated by formal/structure/driver.c from src/apply/split.c and src/apply/apply.c. "
        "Do not edit.\nimport StructureDefs\nset_option maxHeartbeats 0\nnamespace CikStructure\n");
    succ_rows();
    comb_rows();
    split_rows();
    pb_rows();
    printf("\nend CikStructure\n");
    return 0;
}
