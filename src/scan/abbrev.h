/*
 * Abbreviations: the dated table (built in, plus the caller's entries) and
 * the short titles a document defines for itself (design § 6, Jszr. § 5).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CSW_ABBREV_H
#define CSW_ABBREV_H

#include "../core/internal.h"

#define CSW_KEY_MAX 48u  /* an instrument key with its NUL */
#define CSW_ABBR_MAX 64u /* an abbreviation with its NUL */
#define CSW_DATE_OPEN_END 99991231u

typedef struct {
    const char *abbr; /* as the scanner's view writes it */
    const char *inst;
    uint32_t from, to; /* YYYYMMDD, inclusive; 0 and CSW_DATE_OPEN_END are open */
} csw_abbrev_entry;

typedef struct {
    csw_abbrev_entry *e; /* sorted by abbreviation bytes, then by date */
    size_t n;
    char *strings; /* the caller's strings, copied */
} csw_abbrev_table;

/* An instrument key: printable ASCII without spaces, 1..CSW_KEY_MAX-1 bytes. */
int csw_key_ok(const char *k);
/* "YYYY-MM-DD" as YYYYMMDD; 0 when malformed. */
uint32_t csw_date_parse(const char *s);

/* The built-in table, then the caller's entries replacing it per
 * abbreviation; without the built-in one under CSW_ABBREVIATIONS_NO_BUILTIN. */
csw_status csw_abbrev_build(const csw_alloc *a, const csw_abbreviation *add, size_t n,
                            uint32_t flags, csw_abbrev_table *out);
void csw_abbrev_free(const csw_alloc *a, csw_abbrev_table *t);
/* The entries for the abbreviation s[0..len): their count, the first at *first. */
size_t csw_abbrev_find(const csw_abbrev_table *t, const unsigned char *s, size_t len,
                       size_t *first);

/* Short titles defined in one text, "(a továbbiakban: Mttv.)": a hash map from
 * the abbreviation to an instrument key ("?" for something that is not one).
 * A later definition replaces an earlier one. */
typedef struct {
    size_t off, len; /* the abbreviation in buf */
    char inst[CSW_KEY_MAX];
} csw_def;

typedef struct {
    const csw_alloc *a;
    size_t *slot; /* 0: empty, else 1 + index into def */
    size_t nslot; /* a power of two, or 0 */
    csw_def *def;
    size_t n, cap;
    char *buf;
    size_t used, cap_buf;
} csw_defs;

/* 0 on out of memory. */
int csw_defs_put(csw_defs *d, const unsigned char *s, size_t len, const char *inst);
/* The key defined for s[0..len), or NULL. */
const char *csw_defs_get(const csw_defs *d, const unsigned char *s, size_t len);
void csw_defs_free(csw_defs *d);

#endif /* CSW_ABBREV_H */
