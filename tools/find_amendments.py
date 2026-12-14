#!/usr/bin/env python3
"""Find the instruments that amend a given instrument (version 2, A0).

Usage: find_amendments.py KEY [--data DIR] [--scanner build/cik-scan] [--out FILE]

Scans every instrument in DIR/mk/instruments (mk_instruments.py) with
cik-scan, on its promulgation date, and keeps the sentences where a
citation resolving to KEY (or one of its units) stands next to an amendment
formula of the Jszr. (§§ 105-125): "helyébe … lép", "… egészül ki",
"Hatályát veszti", "Nem lép hatályba", "szövegrész". Short titles the
amending act defines ("(a továbbiakban: Mt.)") resolve through the scanner,
so sentences citing the act by them count too.

Writes one JSON line per amending instrument: its key, issue, date, title
and the matching sentences (offset and text), ordered by date. This is the
candidate list for the amending-provision gold set, reviewed by hand, not a
parser. A sentence counts only when the citation is the formula's subject:
no other instrument cited just before it in the sentence, unless it follows
"Hatályát veszti" or "Nem lép hatályba"; not inside quotation marks (new
wording cites acts too); and only from instruments that can amend it under
the hierarchy of norms (an act only by an act or the Constitutional Court). Python standard library only.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# The Jszr. formulas, and the non-canonical ones the gazette also uses
# ("… 204. §-a az alábbiak szerint módosul:", 2013. évi CXCVI. törvény 27. §).
FORMULA = re.compile(r"helyébe|egészül ki|kiegészül|[Hh]atályát veszti|[Nn]em lép hatályba|szövegrész|"
                     r"hatályon kívül|eltérő szöveggel|szerint módosul|megsemmisít")
# The end of the citation's own sentence: a period before a capital, or a
# colon before quoted wording or a new line ("(a továbbiakban: Mth.)" is not one).
OWN_END = re.compile(r"\.\s+(?=[A-ZÁÉÍÓÖŐÚÜŰ„(])|:\s*(?=„|\n)")
LABEL_BEFORE = re.compile(r"(?:\d+|[IVXLCDM]+(?:/[A-Z])?|\d+/[A-Z]|\d+(?:\.\d+)+)$")


def own_end(text):
    """The first clause end in text (OWN_END), skipping a period that closes a
    label: "III/A. Fejezettel", "1. Fejezet", "6.1. D:2 mezőjében" end no
    clause (2013. évi CXLV. törvény 17. §)."""
    for m in OWN_END.finditer(text):
        if text[m.start()] == "." and LABEL_BEFORE.search(text[max(0, m.start() - 12):m.start()]):
            continue
        return m
    return None


SENTENCE_STOP = re.compile(rb"(?:[a-z)]|\xc3[\xa0-\xbf]|\xc5[\x91\xb1]|\xe2\x80\x9d)\.[ \t]*\n")


def abbreviation_before(b, k):
    """Is the word ending at the period k of bytes b an abbreviation
    ("Ksktv.", "KöViM.", "Számlaképtv.", "R2.", "Szja tv.")? As in
    src/quote/quote.c: a capitalised word of at most six bytes, or with a
    digit, an inner capital or the ending "tv"; a lowercase word of at most
    three letters."""
    w = k
    while w > 0 and (chr(b[w - 1]).isalnum() or b[w - 1] >= 0x80 or b[w - 1] in b"_-"):
        w -= 1
    word = b[w:k]
    if not word:
        return False
    if any(65 <= c <= 90 or 48 <= c <= 57 for c in word[1:]):
        return True
    text = word.decode("utf-8", "replace")
    if text[:1].isupper():
        return len(word) <= 6 or word.endswith(b"tv")
    return len(text) <= 3


def sentence_stop(masked_b, start):
    """The first sentence end at or after start: a period after a lowercase
    letter, ")" or a closing mark, before a line end, not after an
    abbreviation (quoted contents already masked)."""
    for m in SENTENCE_STOP.finditer(masked_b, start):
        k = masked_b.index(b".", m.start())
        if not abbreviation_before(masked_b, k):
            return m
    return None
SENTENCE_END = re.compile(r"(?<=[.:;])\s+(?=[A-ZÁÉÍÓÖŐÚÜŰ(„]|\d+\.\s*§)")


def can_amend(amender, target):
    """The hierarchy of norms: an act is amended only by an act (or annulled by
    the Constitutional Court); a decree by a decree of the same issuer or a
    higher norm. Resolutions amend resolutions. Nothing in the archive
    amends the Fundamental Law (its amendments are not indexed instruments,
    and no act or decree can) or an EU act (no Hungarian instrument can)."""
    t = target.split("/")[0]
    if t in ("ALAPTV", "EU"):
        return False
    if t == "TV":
        return amender.startswith("TV/") or "/AB/" in amender
    if t == "R":
        return amender.startswith(("TV/", "R/")) or "/AB/" in amender
    return True


QUOTE_DUMP = str(Path(__file__).resolve().parents[1] / "build" / "quote-dump")


def quote_analysis(items, dump=None):
    """The shared quotation analysis (src/quote/quote.h) of texts, through
    build/quote-dump: for each (text, instrument key or None), its quotations
    [open, close, block, why] and gaps [open, close, line, why], byte offsets."""
    frames = []
    for text, key in items:
        b = text.encode("utf-8")
        frames.append(f"{len(b)} {key or '-'}\n".encode() + b)
    out = subprocess.run([dump or QUOTE_DUMP], input=b"".join(frames), capture_output=True, check=True)
    return [json.loads(l) for l in out.stdout.decode("utf-8").splitlines()]


AB_ANNULS = re.compile(r"megsemmisíti\b")
TITLE_OF = re.compile(r"szóló\s+(?:\d{4}\. évi [IVXLCDM]+\. törvény|\d+/\d{4}\.)")


def operative(rec, text):
    """A Constitutional Court decision amends only through its operative
    part, before the reasoning ("Indokolás"), and only by annulling."""
    if "/AB/" not in rec["key"]:
        return text
    for mark in ("I n d o k o l á s", "Indokolás"):
        i = text.find(mark)
        if i > 0:
            text = text[:i]
            break
    # only an annulment changes the text: "… alaptörvény-ellenes, ezért azt
    # megsemmisíti". Rejections ("megsemmisítésére irányuló indítványt
    # elutasítja"), omissions and constitutional requirements do not.
    for sentence in re.split(r"(?<=[.!])\s+(?=\d+\.\s|[A-ZÁÉÍÓÖŐÚÜŰ])", text):
        if AB_ANNULS.search(sentence) and "elutasít" not in sentence:
            return text
    return ""


def scan(scanner, items):
    frames = []
    for text, date in items:
        b = text.encode("utf-8")
        frames.append(f"{len(b)} {date or '-'} -\n".encode() + b)
    out = subprocess.run([scanner, "--frames"], input=b"".join(frames), capture_output=True, check=True)
    return [json.loads(l)["citations"] for l in out.stdout.decode("utf-8").splitlines()]


def targets_of(c):
    if c["status"] == "resolved":
        return [t.get("addr") or t.get("from") for t in c["targets"]]
    if c["status"] == "ambiguous":
        return [t.get("addr") or t.get("from") for alt in c["alternatives"] for t in alt]
    return []


def amending_sentences(key, t, cs, quoted_subjects=False, qa=None):
    """The sentences of text t that amend instrument key, given t's citations
    cs (cik-scan --frames) and its quotation analysis qa (quote_analysis; done
    here, without the instrument's key, if not given). A citation of key
    inside a quotation that may hide an instruction (a gap) is returned as
    {"at", "gap": True, "text"}: never silently skipped, never counted as an
    amending sentence. quoted_subjects=True restores the rule before
    2026-12-14, which counted citations inside quotation marks as a
    preceding subject (kept to measure that fault's exposure)."""
    b = t.encode("utf-8")
    if qa is None:
        qa = quote_analysis([(t, None)])[0]
    gap_quotes = [(g[0], g[1], g[2]) for g in qa["gaps"]]
    masked_b = bytearray(b)
    for q0 in qa["quotes"]:
        masked_b[q0[0]:q0[1]] = b" " * (q0[1] - q0[0])
    masked_b = bytes(masked_b)
    # quoted wording, and opening or closing words in square brackets
    # ("[A rendszeres illetménypótlékot az Mt. 147. §-ában …;]"), are context:
    # never a target, never a subject
    # opening words are brackets that open a line (Jszr. § 107); a bracketed
    # declaration "[a továbbiakban: 38/2011. (X. 5.) NGM rendelet]" is not one
    quotes = [(q[0], q[1]) for q in qa["quotes"]] + [(m.start(1), m.end(1)) for m in re.finditer(
        rb"(?m)^[ \t]*(\[(?!a tov\xc3\xa1bbiakban)[^\[\]]{0,2000}\])", b)]
    inq = lambda x: any(qs <= x["start"] < qe for qs, qe in quotes)
    sentences = []

    def instr(c):
        xs = [x for x in targets_of(c) if x]
        return xs[0].split(" ")[0] if xs else None
    for k, c in enumerate(cs):
        if not any(x and (x == key or x.startswith(key + " ")) for x in targets_of(c)):
            continue
        if inq(c):  # content, not the target
            g = next((g for g in gap_quotes if g[0] <= c["start"] < g[1] and c["start"] >= g[2]), None)
            if g:  # an instruction may be hidden here: reported, not skipped
                e = b.find(b"\n", c["start"])
                sentences.append({"at": c["start"], "gap": True,
                                  "text": b[g[2]:min(len(b), e if e > 0 else len(b), g[2] + 400)]
                                  .decode("utf-8", "replace").strip()})
            continue
        # "a munka törvénykönyvéről szóló 2012. évi I. törvény hatálybalépésével
        # összefüggő … szóló 2012. évi LXXXVI. törvény": part of another
        # act's title, which is the target
        # (only where the formula follows the citation in the same
        # sentence: in "Hatályát veszti a) …, b) … szóló …" it comes first)
        after = b[c["end"]:c["end"] + 1200].decode("utf-8", "replace")
        # the clause ends outside quotation marks: "az „… szóló 273/2012. (IX.
        # 28.) Korm. rendelet” szövegrész" does not end at "273/2012. ("
        # (2020. évi KORM rendelet 381); the marks are kept, so ': „' still ends it
        masked = re.sub(r"„[^„”]*”", lambda m: "„" + " " * (len(m.group()) - 2) + "”", after)
        end = own_end(masked)
        if end and after[end.start()] == ":":  # the formula's colon ends the clause after it
            after = after[:end.end()]
        elif end:
            after = after[:end.start()]
        f = FORMULA.search(after)
        # "Hatályát veszti a) …, b) <citation>": the formula opens the
        # citation's own sentence, however long the items before it (a period
        # before a capital or at a line end ends a sentence; "13. §", "2010.
        # évi" do not)
        lead_all = b[max(0, c["start"] - 3000):c["start"]].decode("utf-8", "replace")
        # also a quotation closing a sentence at a line end (".”") and a
        # section heading opening a line ("318. §")
        ends = list(re.finditer(r"\.(?=[ \t]*\n(?![ \t]*(?:[a-z]{1,2}\)|\d+\.\s)))|\.\s+(?=[A-ZÁÉÍÓÖŐÚÜŰ])"
                                r"|\.”(?=[ \t]*\n)|\n(?=\d+(?:/[A-Z])?\.[ \t]*§)"
                                # an annex heading line ends what precedes it
                                # ("5. melléklet a …/2024. (…) EM rendelethez")
                                r"|(?:rendelethez|törvényhez|határozathoz)[ \t]*\n", lead_all))
        lead_own = lead_all[ends[-1].end():] if ends else lead_all
        formula_first = re.search(r"Hatályát veszti|Nem lép hatályba", lead_own)
        # the citation counts when its own sentence applies a formula to
        # it: the formula after it with no other act's title between, or
        # "Hatályát veszti" / "Nem lép hatályba" before it
        # "A Jat.-nak az … szóló 2012. évi LXXVI. törvény 73. § (2) bekezdésével
        # megállapított 31. §-a …": the provision is the cited act's, as the
        # other act established it; that act's title does not block
        cited = b[c["start"]:c["end"]].decode("utf-8", "replace")
        genitive = re.search(r"n[ae]k$", cited) and re.match(r"\s+az?\b", after) or \
            re.match(r"\s*-?\w*n[ae]k\s+az?\b", after)
        established = genitive and f and re.search(
            r"(?:által|-?\w*(?:val|vel))\s+(?:megállapított|módosított|beiktatott)", after[:f.start()])
        # another act's title, read outside quotation marks: a title inside
        # quoted old text ("az „… szóló 2013. évi CCXXXV. törvény” szövegrész")
        # is wording, not a subject (2014. évi XXV. törvény 17. §)
        before_f = after[:f.start()] if f else ""
        bare = re.sub(r"„[^„”]*”", lambda m: " " * len(m.group()), before_f)
        # "… a közjegyzőkről szóló 1991. évi XLI. törvény 175. §-át módosító
        # rendelkezése …": the title names what an amended instruction acts
        # on; the instruction's act is the subject (2024. évi XXVII. törvény 39. §)
        of_instruction = re.search(r"(?:m\u00f3dos\u00edt\u00f3|meg\u00e1llap\u00edt\u00f3) rendelkez\u00e9s", bare)
        if not formula_first and (not f or (TITLE_OF.search(bare) and not established and not of_instruction)):
            continue
        # the amended act is the formula's subject: the first instrument the
        # sentence cites, or what follows "Hatályát veszti". Citations inside
        # quotation marks are new wording, not a subject: § 34's quoted text
        # citing the Alaptörvény must not hide § 35's "Az Abtv. 45. § (1)
        # bekezdésében …" (2022. évi I. törvény; regression fixture)
        lead = b[max(0, c["start"] - 220):c["start"]].decode("utf-8", "replace")
        own_start = c["start"] - len(lead_own.encode("utf-8"))
        prev = [instr(x) for x in cs[:k] if x["end"] > max(c["start"] - 400, own_start) and instr(x)
                and (quoted_subjects or not inq(x))]
        own = lead_own  # the citation's own sentence, as above
        if prev and prev[-1] != key and "Hatályát veszti" not in own and "Nem lép hatályba" not in own:
            continue
        # the sentence around the citation, in bytes: from where its own
        # sentence starts (as for formula_first above)
        start = c["start"] - len(lead_own.encode("utf-8"))
        # where it ends: a period after a lowercase letter, ")" or a closing
        # mark, before a line end, outside quotation marks ("szóló 2004.\névi",
        # "az Szt.\nszerinti", "1.\nmelléklet" end nothing; 2014. évi XCIX.
        # törvény, 80/2014. Korm. rendelet)
        m_end = sentence_stop(masked_b, c["end"])
        end = len(b) if not m_end else m_end.end()
        s = b[max(0, start):min(end, c["end"] + 1200)].decode("utf-8", "replace")
        if FORMULA.search(s):
            sentences.append({"at": c["start"], "text": s.strip()[:1500]})
    return sentences


# Regression fixtures: (name, the act key, text, promulgation date, the
# citations that must be accepted as amended, those that must not), each
# citation given by its opening words in the text.
FIXTURES = [
    ("a sentence after quoted wording that cites another act (2022. évi I. törvény §§ 34-35)",
     "TV/2011/151",
     "34. § Az Alkotmánybíróságról szóló 2011. évi CLI. törvény (a továbbiakban: Abtv.) 44. § (1) "
     "bekezdése helyébe a következő rendelkezés lép:\n„(1) Az Alkotmánybíróságnak az Alaptörvény, az "
     "Alaptörvény módosítása és a jogszabály megsemmisítéséről szóló határozatát a Magyar Közlönyben "
     "közzé kell tenni.”\n35. § Az Abtv. 45. § (1) bekezdésében az „a hivatalos lapban” szövegrész "
     "helyébe az „a Magyar Közlönyben” szöveg lép.\n",
     "2022-03-18", ["2011. évi CLI. törvény", "Abtv. 45. § (1)"], []),
    ("a provision of the act as another act established it (2012. évi CXIV. törvény 6. §)",
     "TV/2010/130",
     "6. § A jogalkotásról szóló 2010. évi CXXX. törvénynek az egyes törvényeknek és törvényi "
     "rendelkezéseknek a jogrendszer túlszabályozottságának megszüntetése érdekében szükséges technikai "
     "deregulációjáról szóló 2012. évi LXXVI. törvény 73. § (2) bekezdésével megállapított 35. §-a a „július” "
     "szövegrész helyett az „augusztus” szöveggel lép hatályba.\n",
     "2012-07-20", ["2010. évi CXXX. törvény"], []),
    ("the same, with a mid-sentence 'nem lép hatályba'",
     "TV/2010/130",
     "7. § A jogalkotásról szóló 2010. évi CXXX. törvénynek az egyes törvényeknek és törvényi "
     "rendelkezéseknek a jogrendszer túlszabályozottságának megszüntetése érdekében szükséges technikai "
     "deregulációjáról szóló 2012. évi LXXVI. törvény 73. § (2) bekezdésével megállapított 31. §-a nem lép "
     "hatályba.\n",
     "2012-07-20", ["2010. évi CXXX. törvény"], []),
    ("a repeal listed after a long first item (2012. évi XXXVI. törvény)",
     "TV/2010/130",
     "160. § (2) Hatályát veszti\na) a médiaszolgáltatásokról és a tömegkommunikációról szóló 2010. évi "
     "CLXXXV. törvény 13. §-a és az azt megelőző alcím, továbbá az e törvény hatálybalépésekor folyamatban "
     "lévő ügyekben alkalmazandó, a korábbi szabályozás szerinti eljárási rendelkezések, valamint\nb) a "
     "jogalkotásról szóló 2010. évi CXXX. törvény 15/A. alcíme.\n",
     "2012-04-17", ["2010. évi CXXX. törvény"], []),
    ("a citation inside the opening words in square brackets is context (2016. évi LXIV. törvény 56-57. §)",
     "TV/2012/1",
     "56. § A Péptv. 3. § (1) bekezdés c) pontja helyébe a következő rendelkezés lép:\n[A rendszeres "
     "illetménypótlékot az Mt. 147. §-ában és a 151. § (2)–(4) bekezdésében foglaltak megfelelő alkalmazásával "
     "kell megállapítani;]\n„c) a munkáltató megszűnik,”\n57. § (1) A Péptv. 4. § (1) bekezdés b) pontja helyébe "
     "a következő rendelkezés lép:\n„b) a munkáltató megszűnése esetén,”\n",
     "2016-06-15", [], ["Mt. 147. §"]),
    ("a dropped closing mark does not leave later quotes unquoted (2021. évi CXLI. törvény 54., 75. §)",
     "TV/2012/1",
     "54. §\tA Haj.tv. 1. melléklet 3. pontjában a „4. melléklet” szövegrész helyébe a „10. melléklet 1., 2., "
     "5., 6.\nés 10. pontja szöveg\nlép.\n75. §\tA Haj.tv. 97. §-a a következő (9e) bekezdéssel egészül ki:\n"
     "„(9e) Ha a munkaidőkeret megállapodás szerinti leghosszabb tartama, és az e megállapodás alapján 2022. január 1-jén folyamatban lévő, eredetileg 12 hónapnál hosszabb időtartamra közölt munkaidőkeret tartama 12 hónapra változik, és a honvédelmi szervezet 15 napon belül tájékoztatja a honvédelmi alkalmazottat a munkaidőkeret tartamának megváltozott befejező időpontjáról, és a munkaidőkeret tartamát megállapította, akkor erre a munkaidőkeretre az Mt. 99. § (1) bekezdés "
     "b) pontjában foglaltakat kell figyelembe venni.”\n76. §\tA Haj.tv. 17. alcíme a következő 99/D. §-sal "
     "egészül ki:\n„99/D. § E rendelkezés.”\n",
     "2021-12-21", [], ["Mt. 99. §"]),
    ("a citation inside a multi-paragraph block quote is content (2021. évi CXLI. törvény 75. §)",
     "TV/2012/1",
     "75. § A Haj.tv. 99/C. §-a helyébe a következő rendelkezés lép:\n„99/C. § (1) Ha a honvédelmi szervezet "
     "a munkaidőkeretet megállapította,\n„(2) a munkaidőkeret megállapodás szerinti leghosszabb tartama, és az e megállapodás alapján 2022. január 1-jén folyamatban lévő, eredetileg 12 hónapnál hosszabb időtartamra közölt munkaidőkeret tartama 12 hónapra változik, és a honvédelmi szervezet 15 napon belül tájékoztatja a honvédelmi alkalmazottat a munkaidőkeret tartamának megváltozott befejező időpontjáról, akkor erre a munkaidőkeretre az Mt. 99. § (1) bekezdés b) pontjában "
     "foglaltakat a munkaidőkeret tartamának átlagában kell figyelembe venni.”\n76. § A Haj.tv. 17. alcíme a "
     "következő 99/D. §-sal egészül ki: „99/D. § E rendelkezés.”\n",
     "2021-12-21", [], ["Mt. 99. §"]),
    ("a repeal list after an abbreviation ending the line (Kormányrendelet, 'Hatályát veszti a Cvhr.')",
     "R/2006/IM/21",
     "1. § A cégeljárásról szóló 21/2006. (V. 18.) IM rendelet (a továbbiakban: Cvhr.) 2. §-a helyébe a "
     "következő rendelkezés lép:\n„2. § E rendelet.”\n9. § Hatályát veszti a Cvhr.\na) 2. § (6) bekezdése,\n"
     "b) 9. § (2) bekezdése.\n10. § Ez a rendelet 2012. március 1-jén lép hatályba.\n",
     "2012-02-20", ["2. § (6) bekezdése", "9. § (2) bekezdése"], []),
    ("a quotation closed with a straight mark, then a real instruction (2012. évi HM rendelet)",
     "R/2009/HM/1",
     "5. § (1) A honvédelmi szervezetekről szóló 1/2009. (I. 30.) HM rendelet (a továbbiakban: R6.) 37. § (3) "
     "bekezdésében a „Honvédelmi Minisztérium Központi Hivatal\" megjelölés helyébe a „Honvédelmi Minisztérium "
     "Hatósági Hivatal” megjelölés lép.\n(2) Az R6. 4. melléklet 2. pontjában a „2” szövegrész helyébe a „3” szöveg "
     "lép.\n6. §\tEz a rendelet a kihirdetését követő napon lép hatályba.\n",
     "2012-01-10", ["R6. 4. melléklet"], []),
    ("a short-name declaration in square brackets is not context (2026. évi GEM rendelet 1. §)",
     "R/2011/NGM/38",
     "1. §\tA gyermekjátékok biztonságáról szóló 38/2011. (X. 5.) NGM rendelet [a továbbiakban: 38/2011. (X. 5.) "
     "NGM rendelet]\n25. §-a a következő (20) bekezdéssel egészül ki:\n„(20) Ez a rendelet.”\n",
     "2026-11-20", ["38/2011. (X. 5.) NGM rendelet"], []),
    ("a table closed by a mark alone on its line: the next instruction is outside it",
     "R/2002/HM/20",
     "1. §\tA honvédek rendfokozatáról szóló 20/2002. (III. 22.) HM rendelet (a továbbiakban: R.) 1. számú "
     "melléklete a következő táblázattal egészül ki:\n„\nE e kiem. főti., főti., ti., alti.\n„\n2. § Az R. 2. "
     "számú melléklet 10. sora helyébe a következő rendelkezés lép:\n„X x vezénylő altiszt”\n",
     "2013-01-20", ["20/2002. (III. 22.) HM rendelet", "R. 2."], []),
    ("another act's title inside quoted old text does not block the subject (2014. évi XXV. törvény 17. §)",
     "TV/2013/139",
     "17. §\t\t\nA Magyar Nemzeti Bankról szóló 2013. évi CXXXIX. törvény\na) 159. § (1) bekezdés c) pontjában az "
     "„az egyes fizetési szolgáltatókról szóló 2013. évi CCXXXV. törvény\n(a továbbiakban: Fszt.)” szövegrész "
     "helyébe az „a Hpt.”,\nb) 171. § (2) bekezdésében az „x” szövegrész helyébe az „y”\nszöveg lép.\n",
     "2014-06-20", ["2013. évi CXXXIX. törvény"], []),
    ("the previous section's act is not the subject after a bracketed heading (2018. évi CXXV. törvény 318. §)",
     "TV/2010/75",
     "317. §\t\t\nA kormányzati igazgatásról szóló 2010. évi I. törvény 3. §-a a következő w) ponttal egészül ki:\n"
     "(E törvény alkalmazásában)\n„w) hivatali munkaidő: munkaidő.”\n318. §\t\t\n[Az egyszerűsített "
     "foglalkoztatásról szóló 2010. évi LXXV. törvény módosítása]\nAz egyszerűsített foglalkoztatásról szóló "
     "2010. évi LXXV. törvény 3. § (4) bekezdésében az „a” szövegrész helyébe az „b” szöveg lép.\n",
     "2018-12-20", ["2010. évi LXXV. törvény 3. § (4)"], []),
    ("a quotation the gazette left unclosed ends at the next section heading (215/2021. Korm. rendelet)",
     "R/2021/KORM/104",
     "2. §\t\t\nAz R. 22. §-a a következő (2a) bekezdéssel egészül ki:\n„(2a) Ha a rendőrség tudomást szerez,\n"
     "a) bírságot szabhat ki.\n3. §\t\t\nA védelmi intézkedések ideiglenes szigorításáról szóló 104/2021. (III. 5.) "
     "Korm. rendelet 1. alcíme a következő 1/B. §-sal egészül ki:\n„1/B. § Új szakasz.”\n",
     "2021-04-28", ["104/2021. (III. 5.) Korm. rendelet"], []),
    ("a clause does not end inside quoted old text (381/2020. Korm. rendelet 3. §)",
     "R/2017/KORM/238",
     "3. §\t\t\nA tartós külszolgálathoz kapcsolódó felkészítésről szóló 238/2017. (VIII. 18.) Korm. rendelet\na) 7. "
     "§-ában az „a közszolgálati tisztviselők továbbképzéséről szóló 273/2012. (IX. 28.) Korm. rendelet” "
     "szövegrész\nhelyébe az „a kormánytisztviselők továbbképzéséről szóló rendelet” szöveg lép.\n",
     "2020-07-30", ["238/2017. (VIII. 18.) Korm. rendelet"], []),
    ("a period closing a label ends no clause (2013. évi CXLV. törvény 17. §)",
     "TV/2008/40",
     "17. §\t\t\nA földgázellátásról szóló 2008. évi XL. törvény (a továbbiakban: GET.) a következő III/A. "
     "Fejezettel egészül ki:\n„III/A. Fejezet\nÚJ FEJEZET”\n",
     "2013-10-10", ["2008. évi XL. törvény"], []),
    ("an instruction amended, another act's title naming what it acts on (2024. évi XXVII. törvény 39. §)",
     "TV/2021/146",
     "38. §\t\t\nAz egyes törvényeknek a közjegyzőkkel összefüggő módosításáról szóló 2021. évi CXLVI. törvény "
     "(a továbbiakban: Átmeneti tv.) 104. § (1) bekezdése nem lép hatályba.\n39. §\t\t\nAz Átmeneti tv. 8. § (2) "
     "bekezdésében a közjegyzőkről szóló 1991. évi XLI. törvény 175. §-át módosító rendelkezése a „x” szövegrész "
     "helyett az „y” szöveggel lép hatályba.\n",
     "2024-05-10", ["2021. évi CXLVI. törvény", "Átmeneti tv. 8. § (2)"], []),
    ("a period inside quoted old text ends no sentence (80/2014. Korm. rendelet 20. § (2))",
     "R/2009/KORM/132",
     "(2) A 132/2009. (VI. 19.) Korm. rendelet 4. § (5) bekezdésében az „[A közigazgatási hatósági eljárásról "
     "szóló 2004.\névi CXL. törvény 172. § g) pontja]” szövegrész helyébe az „[x]” szöveg lép.\n",
     "2014-03-20", ["132/2009. (VI. 19.) Korm. rendelet 4. § (5)"], []),
    ("an instruction after the amending decree's own annex heading (44/2024. EM rendelet 5. melléklet)",
     "R/2016/NFM/67",
     "1. § A felajánlásról szóló 67/2016. (XII. 29.) NFM rendelet (a továbbiakban: Felajánlási rendelet) 8. "
     "melléklete az 5. melléklet szerint módosul.\n4. melléklet a 44/2024. (XII. 31.) EM rendelethez\n„6. melléklet "
     "a 67/2016. (XII. 29.) NFM rendelethez”\n5. melléklet a …/2024. (... …) EM rendelethez\nA Felajánlási "
     "rendelet 8. melléklet 1. pontja helyébe a következő rendelkezés lép:\n„1. Új pont.”\n",
     "2024-12-31", ["Felajánlási rendelet 8. melléklet 1."], []),
    ("'kiegészül' is an amendment formula (62/2014. Korm. rendelet 42. § (2))",
     "R/2012/KORM/393",
     "(2) A 393/2012. (XII. 20.) Korm. rendelet kiegészül\na) a 6. melléklet szerinti 8. melléklettel.\n",
     "2014-03-10", ["393/2012. (XII. 20.) Korm. rendelet"], []),
    ("a period after an abbreviation at a line end ends no sentence",
     "TV/2012/90",
     "(8) A közszolgáltatásról szóló 2012. évi XC. törvény 8. §-a a Ptk.\nszerinti „x” szövegrész helyett a „y” "
     "szöveggel lép hatályba.\n",
     "2012-11-30", ["2012. évi XC. törvény 8. §-a"], []),
    ("a citation inside quoted new wording is content, not a target",
     "TV/2012/1",
     "1. § A közszolgálati tisztviselőkről szóló 2011. évi CXCIX. törvény 5. §-a helyébe a következő "
     "rendelkezés lép:\n„5. § A munkaviszonyra a munka törvénykönyvéről szóló 2012. évi I. törvény "
     "rendelkezéseit kell alkalmazni.”\n",
     "2013-01-01", [], ["2012. évi I. törvény"]),
]


def self_test(scanner):
    fails = 0
    for name, key, text, date, want, unwanted in FIXTURES:
        cs = scan(scanner, [(text, date)])[0]
        b = text.encode("utf-8")
        got = [b[x["at"]:x["at"] + 80].decode("utf-8", "replace") for x in amending_sentences(key, text, cs)
               if not x.get("gap")]
        hit = lambda w: any(g.startswith(w) for g in got)
        bad = [w for w in want if not hit(w)] + [u for u in unwanted if hit(u)]
        print(("ok   " if not bad else "FAIL ") + name + ("" if not bad else f": {bad}"))
        fails += bool(bad)
    # the hierarchy of norms (can_amend): (amender, target, may amend)
    norms = [("TV/2020/1", "TV/2012/1", True), ("R/2020/KORM/1", "TV/2012/1", False),
             ("H/2023/AB/8", "TV/2012/1", True), ("TV/2020/1", "R/2010/KORM/5", True),
             ("H/2020/KORM/1", "R/2010/KORM/5", False), ("H/2020/KORM/1", "H/2019/KORM/2", True),
             ("TV/2023/25", "EU/32013L0036", False), ("R/2023/KORM/529", "EU/32020R1197", False),
             ("TV/2018/110", "ALAPTV", False)]
    wrong = [(m, t) for m, t, ok in norms if can_amend(m, t) != ok]
    print(("ok   " if not wrong else "FAIL ") + "the hierarchy of norms" + (f": {wrong}" if wrong else ""))
    fails += bool(wrong)
    total = len(FIXTURES) + 1
    # an instruction hidden in a quotation the gazette closed in the wrong place
    # is reported as a gap, never silently skipped (src/quote/quote.h)
    text = ("1. § Az R. 1. melléklete helyébe a következő rendelkezés lép:\n„1. melléklet\nA B\n7. A 20/2002. "
            "(III. 22.) HM rendelet 2. mellékletében foglalt táblázat 5. sora helyébe a következő sor lép:\nC D”\n")
    cs = scan(scanner, [(text, "2013-01-20")])[0]
    found = amending_sentences("R/2002/HM/20", text, cs)
    ok = any(x.get("gap") for x in found) and not any(not x.get("gap") for x in found)
    print(("ok   " if ok else "FAIL ") + "an instruction inside a quotation is a gap, not silence" +
          ("" if ok else f": {found}"))
    fails += not ok
    total += 1
    print(f"find_amendments self-test: {total - fails}/{total} passed")
    return fails


def main():
    if "--self-test" in sys.argv:
        sc = next((sys.argv[i + 1] for i, x in enumerate(sys.argv) if x == "--scanner"),
                  str(Path(__file__).resolve().parents[1] / "build" / "cik-scan"))
        global QUOTE_DUMP
        QUOTE_DUMP = next((sys.argv[i + 1] for i, x in enumerate(sys.argv) if x == "--quote-dump"), QUOTE_DUMP)
        sys.exit(1 if self_test(sc) else 0)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("key")
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--scanner", default=str(Path(__file__).resolve().parents[1] / "build" / "cik-scan"))
    ap.add_argument("--quote-dump", default=QUOTE_DUMP)
    ap.add_argument("--out")
    a = ap.parse_args()
    d = Path(a.data) / "mk" / "instruments"
    recs = [json.loads(l) for l in open(d / "index.jsonl", encoding="utf-8")]
    recs = [r for r in recs if r["key"] and r["key"] != a.key and can_amend(r["key"], a.key)]
    hits = []
    batch = 200
    for i in range(0, len(recs), batch):
        chunk = recs[i:i + batch]
        texts = [operative(r, (d / r["file"]).read_text(encoding="utf-8")) for r in chunk]
        # only instruments that mention the act at all are scanned
        keep = [(r, t) for r, t in zip(chunk, texts) if FORMULA.search(t)]
        if not keep:
            continue
        cits = scan(a.scanner, [(t, r["date"]) for r, t in keep])
        qas = quote_analysis([(t, r["key"]) for r, t in keep], a.quote_dump)
        for (r, t), cs, qa in zip(keep, cits, qas):
            found = amending_sentences(a.key, t, cs, qa=qa)
            sentences = [x for x in found if not x.get("gap")]
            gaps = [x for x in found if x.get("gap")]
            if sentences or gaps:
                hits.append({"key": r["key"], "issue": r["issue"], "date": r["date"], "title": r["title"],
                             "file": r["file"], "sentences": sentences, "gaps": gaps})
    hits.sort(key=lambda h: (h["date"] or "", h["issue"]))
    out = open(a.out, "w", encoding="utf-8") if a.out else None
    for h in hits:
        line = json.dumps(h, ensure_ascii=False)
        if out:
            out.write(line + "\n")
    if out:
        out.close()
    print(f"find_amendments: {sum(1 for h in hits if h['sentences'])} instruments amend {a.key}; "
          f"{sum(len(h['sentences']) for h in hits)} sentences; "
          f"{sum(1 for h in hits if h['gaps'])} with gaps (a quotation that may hide an instruction)")
    for h in hits[:200]:
        print(f"  {h['date']} {h['key']:<22} {len(h['sentences']):3d}  {h['title'][:70]}")


if __name__ == "__main__":
    main()
