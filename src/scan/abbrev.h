/*
 * Abbreviations: the dated table (built in, plus the caller's entries) and
 * the short titles a document defines for itself (design § 6, Jszr. § 5).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_ABBREV_H
#define CIK_ABBREV_H

#include "../core/internal.h"

#define CIK_KEY_MAX 48u  /* an instrument key with its NUL */
#define CIK_ABBR_MAX 64u /* an abbreviation with its NUL */
#define CIK_DATE_OPEN_END 99991231u

typedef struct {
    const char *abbr; /* as the scanner's view writes it */
    const char *inst;
    uint32_t from, to; /* YYYYMMDD, inclusive; 0 and CIK_DATE_OPEN_END are open */
} cik_abbrev_entry;

typedef struct {
    cik_abbrev_entry *e; /* sorted by abbreviation bytes, then by date */
    size_t n;
    char *strings; /* the caller's strings, copied */
} cik_abbrev_table;

/* The scanner's folding of one valid UTF-8 character s[0..k): its
 * replacement (whitespace, dashes, quotation marks, õ/û), or NULL to keep it.
 * Never longer than the character. */
const char *cik_fold_char(const unsigned char *s, size_t k);
/* Whether t[0..n) starts with a capital letter (ASCII or Hungarian). */
int cik_upper_initial(const unsigned char *t, size_t n);

/* An instrument key: printable ASCII without spaces, 1..CIK_KEY_MAX-1 bytes. */
int cik_key_ok(const char *k);
/* "YYYY-MM-DD" as YYYYMMDD; 0 when malformed or not a calendar date. */
uint32_t cik_date_parse(const char *s);

/* The built-in table, then the caller's entries replacing it per
 * abbreviation; without the built-in one under CIK_ABBREVIATIONS_NO_BUILTIN. */
cik_status cik_abbrev_build(const cik_alloc *a, const cik_abbreviation *add, size_t n,
                            uint32_t flags, cik_abbrev_table *out);
void cik_abbrev_free(const cik_alloc *a, cik_abbrev_table *t);
/* The entries for the abbreviation s[0..len): their count, the first at *first. */
size_t cik_abbrev_find(const cik_abbrev_table *t, const unsigned char *s, size_t len,
                       size_t *first);

/* Short titles defined in one text, "(a továbbiakban: Mttv.)": a hash map from
 * the abbreviation to an instrument key ("?" for something that is not one).
 * A later definition replaces an earlier one. */
typedef struct {
    size_t off, len; /* the abbreviation in buf */
    char inst[CIK_KEY_MAX];
} cik_def;

typedef struct {
    const cik_alloc *a;
    size_t *slot; /* 0: empty, else 1 + index into def */
    size_t nslot; /* a power of two, or 0 */
    cik_def *def;
    size_t n, cap;
    char *buf;
    size_t used, cap_buf;
} cik_defs;

/* 0 on out of memory. */
int cik_defs_put(cik_defs *d, const unsigned char *s, size_t len, const char *inst);
/* The key defined for s[0..len), or NULL. */
const char *cik_defs_get(const cik_defs *d, const unsigned char *s, size_t len);
void cik_defs_free(cik_defs *d);

#endif /* CIK_ABBREV_H */
