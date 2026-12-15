/*
 * The verifier's own civil calendar (A2c, assurance item D). Pure, with no
 * other dependency, so that formal/civil can include it alone. The reference
 * semantics is formal/civil/CivilDefs.lean.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "verify.h"

static bool leap(int y) {
    return (y % 4 == 0 && y % 100 != 0) || y % 400 == 0;
}

unsigned cik_vf_month_days(int y, unsigned m) {
    static const unsigned d[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    return m == 2 && leap(y) ? 29 : d[m - 1];
}

/* Days since 1970-01-01, by counting years and months (a different method
 * from the parser's era arithmetic, on purpose); defined for years 1600-2400. */
long cik_vf_days(int y, unsigned m, unsigned d) {
    long n = 0;
    if (y >= 1970)
        for (int k = 1970; k < y; k++)
            n += leap(k) ? 366 : 365;
    else
        for (int k = y; k < 1970; k++)
            n -= leap(k) ? 366 : 365;
    for (unsigned k = 1; k < m; k++)
        n += cik_vf_month_days(y, k);
    return n + (long)d - 1;
}

void cik_vf_civil(long days, int *y, unsigned *m, unsigned *d) {
    int yy = 1970;
    while (days < 0) {
        yy--;
        days += leap(yy) ? 366 : 365;
    }
    while (days >= (leap(yy) ? 366 : 365)) {
        days -= leap(yy) ? 366 : 365;
        yy++;
    }
    unsigned mm = 1;
    while (days >= (long)cik_vf_month_days(yy, mm)) {
        days -= cik_vf_month_days(yy, mm);
        mm++;
    }
    *y = yy;
    *m = mm;
    *d = (unsigned)days + 1;
}
