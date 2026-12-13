/* CBMC: the dated abbreviation table. Run by tools/formal.py with --function
 * per check (formal/table/checks.json).
 *
 * check_date_parse: cik_date_parse reads only within its NUL-terminated input, accepts nothing
 * but the YYYY-MM-DD shape with a year from 1000, and never a day past the
 * month's end (29 for February). Every calendar date other than 29 February
 * is accepted. The leap-year rule and the returned value are left to the
 * unit tests: relating the solver's copy of the year arithmetic to the
 * library's is expensive and adds nothing to the bounds.
 *
 * check_abbrev_find: cik_abbrev_find over a sorted table of up to three entries returns exactly
 * the run of entries equal to the key, reading only inside the table. */
#include "../common.h"
#include "../../src/core/foundation.c"
#include "../../src/scan/abbrev.c"

void check_date_parse(void) {
    char s[12];
    for (int i = 0; i < 11; i++)
        s[i] = (char)nondet_uchar();
    s[11] = '\0';
    uint32_t d = cik_date_parse(s);
    int shape = s[4] == '-' && s[7] == '-' && s[10] == '\0';
    for (int i = 0; i < 10; i++)
        if (i != 4 && i != 7)
            shape &= s[i] >= '0' && s[i] <= '9';
    if (!shape) {
        __CPROVER_assert(d == 0, "only the YYYY-MM-DD shape parses");
        return 0;
    }
    unsigned m = (unsigned)(s[5] - '0') * 10 + (unsigned)(s[6] - '0');
    unsigned day = (unsigned)(s[8] - '0') * 10 + (unsigned)(s[9] - '0');
    unsigned max = m == 2 ? 29 : (m == 4 || m == 6 || m == 9 || m == 11) ? 30 : 31;
    int fields = s[0] != '0' && m >= 1 && m <= 12 && day >= 1 && day <= max;
    if (d)
        __CPROVER_assert(fields, "a year from 1000, a month, a day within it");
    if (fields && !(m == 2 && day == 29))
        __CPROVER_assert(d != 0, "every other calendar date parses");
}

#define N 3
#define L 2

void check_abbrev_find(void) {
    static char strs[N][L + 1];
    cik_abbrev_entry e[N];
    size_t n = nondet_size_t();
    __CPROVER_assume(n <= N);
    for (size_t i = 0; i < N; i++) {
        size_t len = nondet_size_t();
        __CPROVER_assume(len <= L);
        for (size_t k = 0; k < L; k++) {
            strs[i][k] = (char)(k < len ? nondet_uchar() : 0);
            __CPROVER_assume(k >= len || strs[i][k] != 0);
        }
        strs[i][L] = 0;
        e[i] = (cik_abbrev_entry){strs[i], "K", 0, 0};
    }
    /* sorted: NUL-padded fixed-width strings order as strcmp orders them */
    for (size_t i = 1; i < n; i++)
        __CPROVER_assume(memcmp(strs[i - 1], strs[i], L + 1) <= 0);
    unsigned char key[L];
    size_t klen = nondet_size_t();
    __CPROVER_assume(klen <= L);
    for (size_t k = 0; k < L; k++)
        key[k] = nondet_uchar();
    cik_abbrev_table t = {e, n, NULL};
    size_t first, count = cik_abbrev_find(&t, key, klen, &first);
    __CPROVER_assert(first <= n && count <= n - first, "the run lies in the table");
    for (size_t i = 0; i < n; i++) {
        int eq = strlen(e[i].abbr) == klen && memcmp(e[i].abbr, key, klen) == 0;
        __CPROVER_assert(eq == (i >= first && i < first + count), "exactly the equal entries");
    }
}
