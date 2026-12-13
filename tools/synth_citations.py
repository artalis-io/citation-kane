#!/usr/bin/env python3
"""Generate the synthetic gold set (docs/gold-format.md) from the citation grammar.

Usage: synth_citations.py [--seed N] [--count N] [--out FILE]

Each record is one Hungarian sentence with one citation (or none, for the
negatives) and exact byte spans. Instruments, titles and numbers are real
where named below, so the sentences read naturally, but each record carries
its own context.abbreviations: the set tests the grammar, not the real
abbreviation table. Output is deterministic for a given seed.
Python standard library only.
"""

import argparse
import json
import random
import sys

# (abbreviation, key, title before "szóló", citation)
ACTS = [
    ("Ptk.", "TV/2013/5", "a Polgári Törvénykönyvről", (2013, 5)),
    ("Mt.", "TV/2012/1", "a munka törvénykönyvéről", (2012, 1)),
    ("Infotv.", "TV/2011/112", "az információs önrendelkezési jogról és az információszabadságról", (2011, 112)),
    ("Pp.", "TV/2016/130", "a polgári perrendtartásról", (2016, 130)),
    ("Btk.", "TV/2012/100", "a Büntető Törvénykönyvről", (2012, 100)),
    ("Ákr.", "TV/2016/150", "az általános közigazgatási rendtartásról", (2016, 150)),
]
# (key, title, number, year, month, day, issuer as written)
DECREES = [
    ("R/2011/KORM/338", "a Nemzeti Jogszabálytárról", 338, 2011, 12, 29, "Korm."),
    ("R/2019/IM/5", "a Magyar Közlöny kiadásáról", 5, 2019, 3, 13, "IM"),
    ("R/2009/IRM/61", "a jogszabályszerkesztésről", 61, 2009, 12, 14, "IRM"),
]
UNKNOWN_ABBRS = ["Xtv.", "Kftv.", "Vhr.", "Szabtv."]

ROMAN = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
         (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]

# Unit words by grammatical case; only the last unit takes a case (Jszr. § 19(1)).
SECTION_SFX = {"bare": "", "nom": "-a", "iness": "-ában", "dat": "-ának"}
PARA = {"bare": "bekezdés", "nom": "bekezdése", "iness": "bekezdésében", "dat": "bekezdésének"}
POINT = {"bare": "pont", "nom": "pontja", "iness": "pontjában", "dat": "pontjának"}
SUBPOINT = {"bare": "alpont", "nom": "alpontja", "iness": "alpontjában", "dat": "alpontjának"}
TEMPLATES = {
    "nom": ["{c} szerint a kérelmet el kell utasítani.", "{c} értelmében a határidő harminc nap."],
    "iness": ["{c} foglaltakat kell alkalmazni.", "{c} meghatározott feltételek teljesültek."],
    "dat": ["{c} alkalmazásában vállalkozásnak minősül a társaság.", "{c} megsértése miatt a szerződés semmis."],
    "bare": ["{c} szerinti kötelezettség teljesült.", "{c} szerinti bejelentést a felek megtették."],
}
NEGATIVES = [
    "A 2013. évi beszámolót a közgyűlés elfogadta.",
    "A tárgyalást 2016. március 5-én tartották.",
    "(2) A munkáltató a felmondást köteles megindokolni.",
    "A szerződés ára 5 000 000 Ft, amely 2024. évi áron értendő.",
    "A 12. évfolyam tanulói 3 órát töltöttek a könyvtárban.",
    "A § jelet a szöveg nem használja többes számban.",
    "Az a) változat olcsóbb, a b) változat gyorsabb.",
    "Az 1990-es években 15 új törvényt fogadtak el.",
]


def roman(n):
    out = []
    for v, s in ROMAN:
        while n >= v:
            out.append(s)
            n -= v
    return "".join(out)


def article(word):
    """Hungarian definite article before word (approximate; outside every span)."""
    first = word[0]
    if first.isdigit():
        # "az" before numbers read with a vowel: 1, 5, 50, 500, 1000-1999, 5000-...
        digits = word.split(".")[0].split("/")[0].split(":")[0].split("–")[0]
        if digits in ("1",) or digits.startswith("5") or (len(digits) == 4 and digits[0] == "1"):
            return "az"
        return "a"
    vowel_names = "AÁEÉIÍOÓÖŐUÚÜŰaáeéiíoóöőuúüűFLMNRSXfe"
    return "az" if first in vowel_names else "a"


def letters(i):
    return "abcdefghijklmnopq"[i]


class Builder:
    def __init__(self):
        self.parts = []
        self.n = 0

    def add(self, s):
        self.parts.append(s)
        self.n += len(s.encode("utf-8"))
        return self.n

    def text(self):
        return "".join(self.parts)


def pick_section(rng, inst):
    if inst == "TV/2013/5" and rng.random() < 0.7:
        book = rng.randint(1, 8)
        sec = rng.randint(1, 600)
        return f"{book}:{sec}", f"{book}:{sec}"
    n = rng.randint(1, 250)
    if rng.random() < 0.15:
        ins = rng.choice("ABC")
        return f"{n}/{ins}", f"{n}/{ins}"
    return str(n), str(n)


def unit_chain(rng, inst, case):
    """Return (written units, list of targets) for one citation."""
    sec_w, sec_a = pick_section(rng, inst)
    shape = rng.choice(["s", "sp", "spp", "sppp", "s-list", "s-list2", "s-range",
                        "p-list", "p-range", "pt-list", "pt-range"])
    pref = f"{inst} § {sec_a}"
    if shape == "s":
        return f"{sec_w}. §{SECTION_SFX[case]}", [{"addr": pref}]
    if shape == "s-list":
        other_w, other_a = pick_section(rng, inst)
        return (f"{sec_w}. §{SECTION_SFX[case]} és {other_w}. §{SECTION_SFX[case]}",
                [{"addr": pref}, {"addr": f"{inst} § {other_a}"}])
    if shape == "s-list2":
        n = rng.randint(1, 200)
        return (f"{n}. és {n + 2}. §{SECTION_SFX[case]}",
                [{"addr": f"{inst} § {n}"}, {"addr": f"{inst} § {n + 2}"}])
    if shape == "s-range":
        n = rng.randint(1, 200)
        return (f"{n}–{n + 3}. §{SECTION_SFX[case]}",
                [{"from": f"{inst} § {n}", "to": f"{inst} § {n + 3}"}])
    para = rng.randint(1, 9)
    if shape == "p-list":
        return (f"{sec_w}. § ({para}) és ({para + 2}) {PARA[case]}",
                [{"addr": f"{pref} ({para})"}, {"addr": f"{pref} ({para + 2})"}])
    if shape == "p-range":
        return (f"{sec_w}. § ({para})–({para + 2}) {PARA[case]}",
                [{"from": f"{pref} ({para})", "to": f"{pref} ({para + 2})"}])
    if shape == "sp":
        return f"{sec_w}. § ({para}) {PARA[case]}", [{"addr": f"{pref} ({para})"}]
    p = rng.randint(0, 8)
    pl = letters(p)
    head = f"{sec_w}. § ({para}) {PARA['bare']}"
    if shape == "pt-list":
        a, b, c = letters(p), letters(p + 1), letters(p + 3)
        return (f"{head} {a}), {b}) és {c}) {POINT[case]}",
                [{"addr": f"{pref} ({para}) {x})"} for x in (a, b, c)])
    if shape == "pt-range":
        return (f"{head} {pl})–{letters(p + 2)}) {POINT[case]}",
                [{"from": f"{pref} ({para}) {pl})", "to": f"{pref} ({para}) {letters(p + 2)})"}])
    if shape == "spp":
        if rng.random() < 0.3:
            num = p + 1
            return f"{head} {num}. {POINT[case]}", [{"addr": f"{pref} ({para}) {num}."}]
        return f"{head} {pl}) {POINT[case]}", [{"addr": f"{pref} ({para}) {pl})"}]
    sub = pl + letters(rng.randint(0, 5))
    return (f"{head} {pl}) {POINT['bare']} {sub}) {SUBPOINT[case]}",
            [{"addr": f"{pref} ({para}) {pl}) {sub})"}])


def with_instrument(targets, key):
    out = []
    for t in targets:
        out.append({k: key + v[v.index(" "):] for k, v in t.items()})
    return out


def make_record(rng, i):
    case = rng.choice(list(TEMPLATES))
    template = rng.choice(TEMPLATES[case])
    form = rng.choice(["abbr", "abbr", "act", "act-title", "decree", "decree-title",
                       "self", "self-noctx", "bare", "bare-noctx", "unknown-abbr", "act-only"])
    ctx = {"instrument": None, "date": rng.choice([None, "2020-06-30", "2024-05-10"])}
    status = "resolved"
    lead = ""
    if form in ("abbr", "unknown-abbr"):
        abbr, key, _, _ = rng.choice(ACTS)
        if form == "unknown-abbr":
            abbr, key, status = rng.choice(UNKNOWN_ABBRS), "?", "partial"
        ctx["abbreviations"] = {a: k for a, k, _, _ in ACTS}
        ident = abbr
    elif form in ("act", "act-title", "act-only"):
        _, key, title, (y, n) = rng.choice(ACTS)
        ident = f"{y}. évi {roman(n)}. törvény"
        if form == "act-title":
            lead = f"{title} szóló "
    elif form in ("decree", "decree-title"):
        key, title, n, y, mo, d, issuer = rng.choice(DECREES)
        ident = f"{n}/{y}. ({roman(mo)}. {d}.) {issuer} rendelet"
        if form == "decree-title":
            lead = f"{title} szóló "
    elif form in ("self", "self-noctx"):
        if rng.random() < 0.5:
            _, key, _, _ = rng.choice(ACTS)
            ident = "e törvény"
        else:
            key = rng.choice(DECREES)[0]
            ident = "e rendelet"
        if form == "self":
            ctx["instrument"] = key
        else:
            key, status = "?", "partial"
    else:
        ident = None
        if form == "bare":
            key = rng.choice(ACTS)[1]
            ctx["instrument"] = key
        else:
            key, status = "?", "partial"

    if form == "act-only":
        units, targets = "", [{"addr": key}]
        case, template = "bare", rng.choice(TEMPLATES["bare"])
    else:
        units, targets = unit_chain(rng, "TV/2013/5" if key == "TV/2013/5" else "X", case)
        targets = with_instrument(targets, key)
    cite = units if ident is None else (ident if not units else f"{ident} {units}")

    _, after = template.split("{c}")
    b = Builder()
    if ident is not None and ident.startswith("e "):
        cite = cite[0].upper() + cite[1:]   # "E törvény ...": no article
    elif lead:
        b.add(lead[0].upper() + lead[1:])   # the title carries its own article
    else:
        art = article(cite)
        b.add(art[0].upper() + art[1:] + " ")
    start = b.n
    end = b.add(cite)
    b.add(after)
    rec = {
        "id": f"syn-{i:05d}",
        "source": "synthetic",
        "text": b.text(),
        "context": ctx,
        "citations": [{"start": start, "end": end, "status": status, "targets": targets}],
        "short_titles": [],
        "note": form,
    }
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=20261212)
    ap.add_argument("--count", type=int, default=2000)
    ap.add_argument("--out")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    out = open(a.out, "w", encoding="utf-8") if a.out else sys.stdout
    for i in range(a.count):
        rec = make_record(rng, i)
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
    for j, text in enumerate(NEGATIVES):
        rec = {"id": f"syn-neg-{j:03d}", "source": "synthetic", "text": text,
               "context": {"instrument": None, "date": None},
               "citations": [], "short_titles": [], "note": "negative"}
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
    if a.out:
        out.close()


if __name__ == "__main__":
    main()
