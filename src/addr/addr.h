/*
 * Canonical hierarchical addresses (A2c, docs/design/a2c-evidence.md § 2).
 *
 * An address is a typed path, not a string: an instrument key, the
 * enclosing structural units whose numbering the address needs (book,
 * part, chapter, subtitle: "containers"), then the units proper (section or
 * article or annex, paragraph, point, subpoint). The canonical string is the
 * gold grammar of docs/gold-format.md, unchanged; cik_addr_parse and
 * cik_addr_format are exact inverses on it (every canonical string parses,
 * and formats back to itself byte for byte).
 *
 * Containment and coverage are defined on the typed path, never on strings,
 * so "§ 9" never contains "§ 92" and "§ 92 c)" never contains "§ 92 a)".
 * The model is formal/commence/Commence.lean.
 *
 * Pure: no allocation, no state. Internal until the API is fixed in A6.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_ADDR_H
#define CIK_ADDR_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef enum {
    CA_NONE = 0,
    CA_BOOK,      /* "konyv:6" (container) */
    CA_PART,      /* "resz:1" (container) */
    CA_CHAPTER,   /* "fejezet:XIX", "fejezet:V/A" (container) */
    CA_SUBTITLE,  /* "alcim:2", "alcim:167/A" (container) */
    CA_SECTION,   /* "§ 68", "§ 12/A", "§ 6:519" */
    CA_ARTICLE,   /* "cikk:XV" */
    CA_ANNEX,     /* "melleklet:2", "melleklet:6/c" */
    CA_PARAGRAPH, /* "(2)", "(6a)" */
    CA_POINT,     /* "b)", "3.", "3.7.", "ba)": a point or a subpoint, by position */
    CA_KINDS
} ca_kind;

#define CA_LABEL_MAX 16u
#define CA_KEY_MAX 32u
#define CA_DEPTH_MAX 8u

typedef struct {
    uint8_t kind;             /* ca_kind */
    char label[CA_LABEL_MAX]; /* the label as written in the canonical form */
} ca_elem;

typedef struct {
    char instrument[CA_KEY_MAX]; /* "TV/2013/36", "R/2003/IM-BM-PM/11", "ALAPTV" */
    uint8_t n;                   /* elements in use */
    ca_elem e[CA_DEPTH_MAX];     /* containers first, then the units proper */
} cik_addr;

static inline bool ca_is_container(uint8_t k) {
    return k == CA_BOOK || k == CA_PART || k == CA_CHAPTER || k == CA_SUBTITLE;
}

/* Parses a canonical address s[0..n). Returns false, with *out zeroed, for
 * anything outside the grammar (a malformed "§ 97. § (14)", an English
 * "annex 3", a label too long, more than CA_DEPTH_MAX elements). */
bool cik_addr_parse(const char *s, size_t n, cik_addr *out);

/* Writes the canonical string of a (NUL-terminated) into buf[0..cap) and
 * returns its length, or 0 when it does not fit or a is not well formed. */
size_t cik_addr_format(const cik_addr *a, char *buf, size_t cap);

/* Is a well formed (the grammar's order and label shapes)? */
bool cik_addr_valid(const cik_addr *a);

/* The order of two labels of one kind: -1, 0, 1, or 2 when they are not
 * comparable (a lettered and a numbered point; an unreadable label).
 * Numbers compare by value ("9" < "10"), then by suffix ("12" < "12/A" <
 * "12/B" < "13"; "(6)" < "(6a)"); dotted points by their components ("3." <
 * "3.7." < "3.10." < "4."); letters by their bytes ("a" < "b" < "zs");
 * chapter and article labels by Roman value where they are Roman. */
int cik_label_cmp(uint8_t kind, const char *a, const char *b);

/* The units proper of a (its elements after the containers). */
size_t cik_addr_first_unit(const cik_addr *a);

typedef enum {
    CA_DISJOINT = 0, /* neither contains the other (siblings, cousins, other instruments) */
    CA_EQUAL,
    CA_INSIDE,  /* a lies strictly inside b */
    CA_CONTAINS /* a strictly contains b */
} ca_relation;

/* The structural relation of two addresses. Units proper compare as paths;
 * a container of one must be among the other's containers for containment
 * (containers are numbered across the act, so "alcim:36" contains every unit
 * whose path lists alcim:36). */
ca_relation cik_addr_relation(const cik_addr *a, const cik_addr *b);

/* Does outer contain inner, or equal it? */
bool cik_addr_within(const cik_addr *inner, const cik_addr *outer);

#endif /* CIK_ADDR_H */
