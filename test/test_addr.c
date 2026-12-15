/*
 * Canonical addresses (src/addr, A2c): parsing, formatting, label order and
 * containment, with positive and negative controls.
 *
 *   test_addr              the unit tests
 *   test_addr --roundtrip  reads addresses, one per line, from stdin and prints
 *                          "ok", "reject" or "mismatch" and the line, for the
 *                          round trip of every label set (tools/addr_roundtrip.py)
 *
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/addr/addr.h"

static int failures;

#define CHECK(c)                                                                                   \
    do {                                                                                           \
        if (!(c)) {                                                                                \
            fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #c);                                \
            failures++;                                                                            \
        }                                                                                          \
    } while (0)

static cik_addr A(const char *s) {
    cik_addr a;
    if (!cik_addr_parse(s, strlen(s), &a)) {
        fprintf(stderr, "unparsed: %s\n", s);
        failures++;
    }
    return a;
}

static void roundtrip(const char *s) {
    cik_addr a;
    char buf[256];
    CHECK(cik_addr_parse(s, strlen(s), &a));
    CHECK(cik_addr_format(&a, buf, sizeof buf) == strlen(s));
    CHECK(strcmp(buf, s) == 0);
}

static void rejects(const char *s) {
    cik_addr a;
    CHECK(!cik_addr_parse(s, strlen(s), &a));
    CHECK(a.n == 0 && a.instrument[0] == '\0');
}

static void test_parse(void) {
    static const char *const good[] = {
        "TV/2013/36",
        "TV/2013/36 \xC2\xA7 173 (2)",
        "R/2016/KORM/383 \xC2\xA7 17 (1) d)",
        "TV/2012/1 \xC2\xA7 140 (1) b) ba)",
        "TV/2012/41 \xC2\xA7 24 (3a)",
        "TV/2011/199 \xC2\xA7 76/A",
        "TV/2013/5 \xC2\xA7 6:155 (2)",
        "R/2023/KORM/675 \xC2\xA7 14 22.",
        "TV/1993/114 \xC2\xA7 49 (1) a) 19.",
        "R/2015/EMMI/6 melleklet:3",
        "R/2019/AM/45 melleklet:21 3. 3.1.",
        "R/2000/KORM/257 melleklet:6/c",
        "R/2013/KIM/39 melleklet:1 7. c)",
        "TV/2000/100 fejezet:V/A",
        "TV/2006/5 fejezet:I alcim:9",
        "TV/2014/88 alcim:167/A",
        "R/2003/IM-BM-PM/11 \xC2\xA7 2",
        "H/2025/AB/1 1.",
        "ALAPTV cikk:XV (2)",
        "TV/2013/5 konyv:6 resz:1",
    };
    for (size_t i = 0; i < sizeof good / sizeof good[0]; i++)
        roundtrip(good[i]);
    /* negative controls: outside the grammar */
    rejects("");
    rejects("TV/2011/190 \xC2\xA7 97. \xC2\xA7 (14)"); /* the chl-0021 slip */
    rejects("R/2016/KORM/451 annex 3");
    rejects("R/2011/NFM/19 annex 3 II.2.5.");
    rejects("TV/2013/36 \xC2\xA7 173 (2) (3)");       /* two paragraphs */
    rejects("TV/2013/36 \xC2\xA7 173 a) b) c)");      /* three points */
    rejects("TV/2013/36 (2)");                        /* a paragraph without its section */
    rejects("TV/2013/36 \xC2\xA7 09");                /* a leading zero */
    rejects("TV/2013/36  \xC2\xA7 9");                /* two spaces */
    rejects("TV/2013/36 \xC2\xA7 9 ");                /* a trailing space */
    rejects("TV/2013/36 alcim:2 fejezet:I");          /* containers out of order */
    rejects("TV/2013/36 \xC2\xA7 9 alcim:2");         /* a container after a unit */
    rejects("TV/2013/36 \xC2\xA7 12345678901234567"); /* a label too long */
    rejects("XX/2013/36 \xC2\xA7 9");                 /* not an instrument key */
}

static void test_order(void) {
    CHECK(cik_label_cmp(CA_SECTION, "9", "10") == -1);
    CHECK(cik_label_cmp(CA_SECTION, "12", "12/A") == -1);
    CHECK(cik_label_cmp(CA_SECTION, "12/A", "12/B") == -1);
    CHECK(cik_label_cmp(CA_SECTION, "12/B", "13") == -1);
    CHECK(cik_label_cmp(CA_SECTION, "6:519", "6:52") == 1);
    CHECK(cik_label_cmp(CA_SECTION, "5:1", "6:1") == -1);
    CHECK(cik_label_cmp(CA_PARAGRAPH, "(6)", "(6a)") == -1);
    CHECK(cik_label_cmp(CA_PARAGRAPH, "(9)", "(10)") == -1);
    CHECK(cik_label_cmp(CA_POINT, "3.", "3.7.") == -1);
    CHECK(cik_label_cmp(CA_POINT, "3.7.", "3.10.") == -1);
    CHECK(cik_label_cmp(CA_POINT, "3.10.", "4.") == -1);
    CHECK(cik_label_cmp(CA_POINT, "a)", "b)") == -1);
    CHECK(cik_label_cmp(CA_POINT, "z)", "zs)") == -1);
    CHECK(cik_label_cmp(CA_POINT, "a)", "1.") == 2); /* lettered against numbered */
    CHECK(cik_label_cmp(CA_CHAPTER, "IV", "V/A") == -1);
    CHECK(cik_label_cmp(CA_CHAPTER, "IX", "XI") == -1);
    CHECK(cik_label_cmp(CA_SUBTITLE, "36", "46") == -1);
    CHECK(cik_label_cmp(CA_SECTION, "9", "9") == 0);
    CHECK(cik_label_cmp(CA_SECTION, "9.", "9") == 2); /* malformed */
}

static void test_relation(void) {
    cik_addr s92 = A("TV/2022/1 \xC2\xA7 92"), s92a = A("TV/2022/1 \xC2\xA7 92 a)"),
             s92c = A("TV/2022/1 \xC2\xA7 92 c)"), s9 = A("TV/2022/1 \xC2\xA7 9"),
             s92_1 = A("TV/2022/1 \xC2\xA7 92 (1)"), s92_1a = A("TV/2022/1 \xC2\xA7 92 (1) a)"),
             act = A("TV/2022/1"), other = A("TV/2022/2 \xC2\xA7 92"),
             sub = A("TV/2022/1 alcim:36"), loc = A("TV/2022/1 alcim:36 \xC2\xA7 92 a)"),
             loc2 = A("TV/2022/1 fejezet:V alcim:36 \xC2\xA7 92"), m3 = A("R/1/A/1 melleklet:3 3."),
             m37 = A("R/1/A/1 melleklet:3 3.7.");
    CHECK(cik_addr_relation(&s92, &s92a) == CA_CONTAINS);
    CHECK(cik_addr_relation(&s92a, &s92) == CA_INSIDE);
    CHECK(cik_addr_relation(&s92a, &s92c) == CA_DISJOINT); /* isolation: siblings */
    CHECK(cik_addr_relation(&s9, &s92) == CA_DISJOINT);    /* never by string prefix */
    CHECK(cik_addr_relation(&s92_1, &s92_1a) == CA_CONTAINS);
    CHECK(cik_addr_relation(&s92a, &s92_1a) ==
          CA_DISJOINT); /* a point of the section, not of (1) */
    CHECK(cik_addr_relation(&act, &s92a) == CA_CONTAINS);
    CHECK(cik_addr_relation(&other, &s92) == CA_DISJOINT);
    CHECK(cik_addr_relation(&sub, &loc) == CA_CONTAINS);
    CHECK(cik_addr_relation(&sub, &loc2) == CA_CONTAINS);
    CHECK(cik_addr_relation(&loc, &s92a) == CA_INSIDE);  /* a container narrows */
    CHECK(cik_addr_relation(&s92, &loc) == CA_CONTAINS); /* units as a path */
    CHECK(cik_addr_relation(&sub, &s92) == CA_DISJOINT); /* the container is not known on s92 */
    CHECK(cik_addr_relation(&m3, &m37) == CA_DISJOINT); /* "3.7." is a label, not a child of "3." */
    CHECK(cik_addr_relation(&s92, &s92) == CA_EQUAL);
    CHECK(cik_addr_within(&s92a, &s92) && !cik_addr_within(&s92, &s92a));
    cik_addr bad;
    memset(&bad, 0, sizeof bad);
    CHECK(cik_addr_relation(&bad, &bad) == CA_DISJOINT);
    char buf[8];
    CHECK(cik_addr_format(&s92_1a, buf, sizeof buf) == 0 && buf[0] == '\0'); /* too small */
}

static int roundtrip_stdin(void) {
    char line[1024];
    while (fgets(line, sizeof line, stdin)) {
        size_t n = strcspn(line, "\n");
        line[n] = '\0';
        cik_addr a;
        char buf[512];
        if (!cik_addr_parse(line, n, &a))
            printf("reject\t%s\n", line);
        else if (cik_addr_format(&a, buf, sizeof buf) != n || strcmp(buf, line) != 0)
            printf("mismatch\t%s\n", line);
        else
            printf("ok\t%s\n", line);
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "--roundtrip"))
        return roundtrip_stdin();
    test_parse();
    test_order();
    test_relation();
    if (failures) {
        fprintf(stderr, "test_addr: %d failures\n", failures);
        return 1;
    }
    puts("test_addr: ok");
    return 0;
}
