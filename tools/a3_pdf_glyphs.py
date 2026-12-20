#!/usr/bin/env python3
"""Experimental A3, Phase 2.3: glyph positions from a gazette PDF's content streams (stdlib only).

Primary evidence for the payload-geometry reading (tools/a3_payload_geometry.py,
docs/a3/mt-p23-mth.md). The text extraction (pdftotext -raw) drops word spaces on tightly
justified pages; the repair (tools/mk_text.py --respace) puts back the boundaries pdftotext's
default mode finds. Neither says where the typesetter put the glyphs. This module reads the
PDF's own content streams: every shown glyph with its code, character, start and end x on the
page, baseline y and font size, in content-stream order (the order pdftotext -raw follows).

What is read: classic and cross-reference-stream files, object streams, FlateDecode, the page
tree (inherited Resources), content arrays, the text operators (BT ET Tf Tc Tw Tz TL Ts Td TD Tm
T* Tj TJ ' "), cm/q/Q. Fonts: simple fonts (Type1, Type1C, TrueType) with /Widths and a
WinAnsi, Standard or MacRoman base encoding plus /Differences (glyph names); a ToUnicode CMap
with bfchar/bfrange when present. Anything else (Type0/CID fonts, Type3, vertical writing,
rotated or skewed text matrices) is reported as unsupported for that page, never guessed:
callers abstain on such pages.

  tools/a3_pdf_glyphs.py PDF PAGE      # print the page's glyphs (1-based page), one per line
"""
import re
import sys
import zlib

# ---- glyph names (the subset gazette fonts use; anything else maps to None) -------------
NAMES = {
    "space": " ", "exclam": "!", "quotedbl": '"', "numbersign": "#", "dollar": "$", "percent": "%",
    "ampersand": "&", "quotesingle": "'", "quoteright": "’", "parenleft": "(", "parenright": ")",
    "asterisk": "*", "plus": "+", "comma": ",", "hyphen": "-", "period": ".", "slash": "/",
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
    "seven": "7", "eight": "8", "nine": "9", "colon": ":", "semicolon": ";", "less": "<",
    "equal": "=", "greater": ">", "question": "?", "at": "@", "bracketleft": "[",
    "backslash": "\\", "bracketright": "]", "asciicircum": "^", "underscore": "_",
    "quoteleft": "‘", "grave": "`", "braceleft": "{", "bar": "|", "braceright": "}",
    "asciitilde": "~", "endash": "–", "emdash": "—", "quotedblbase": "„", "quotedblleft": "“",
    "quotedblright": "”", "quotesinglbase": "‚", "section": "§", "degree": "°", "bullet": "•",
    "ellipsis": "…", "minus": "−", "multiply": "×", "paragraph": "¶", "periodcentered": "·",
    "guillemotleft": "«", "guillemotright": "»", "nbspace": " ", "uni00A0": " ",
    "copyright": "©", "registered": "®", "trademark": "™", "fi": "ﬁ", "fl": "ﬂ",
    "aacute": "á", "eacute": "é", "iacute": "í", "oacute": "ó", "uacute": "ú", "odieresis": "ö",
    "udieresis": "ü", "ohungarumlaut": "ő", "uhungarumlaut": "ű", "Aacute": "Á", "Eacute": "É",
    "Iacute": "Í", "Oacute": "Ó", "Uacute": "Ú", "Odieresis": "Ö", "Udieresis": "Ü",
    "Ohungarumlaut": "Ő", "Uhungarumlaut": "Ű", "otilde": "õ", "Otilde": "Õ", "ucircumflex": "û",
    "Ucircumflex": "Û", "adieresis": "ä", "Adieresis": "Ä", "ocircumflex": "ô", "Ocircumflex": "Ô",
    "agrave": "à", "egrave": "è", "ecircumflex": "ê", "edieresis": "ë", "ccedilla": "ç",
    "scaron": "š", "Scaron": "Š", "zcaron": "ž", "Zcaron": "Ž", "germandbls": "ß",
}
for _c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz":
    NAMES[_c] = _c


def name_char(n):
    if n in NAMES:
        return NAMES[n]
    m = re.match(r"^uni([0-9A-F]{4})$", n)
    if m:
        return chr(int(m.group(1), 16))
    return None


def base_encoding(name):
    enc = {}
    codec = {"WinAnsiEncoding": "cp1252", "MacRomanEncoding": "mac_roman"}.get(name, "cp1252")
    for c in range(32, 256):
        try:
            enc[c] = bytes([c]).decode(codec)
        except UnicodeDecodeError:
            pass
    if name == "StandardEncoding":  # the differences from cp1252 that matter for text
        enc[0x27], enc[0x60] = "’", "‘"
    return enc


# ---- the object syntax ---------------------------------------------------------------------

class Ref:
    __slots__ = ("n",)

    def __init__(self, n):
        self.n = n

    def __repr__(self):
        return f"R{self.n}"


class Name(str):
    pass


DELIM = b"()<>[]{}/%"
WS = b" \t\r\n\f\x00"


class Lexer:
    def __init__(self, data, pos=0):
        self.d, self.i = data, pos

    def skip(self):
        d = self.d
        while self.i < len(d):
            c = d[self.i]
            if c in WS:
                self.i += 1
            elif c == 0x25:  # %
                while self.i < len(d) and d[self.i] not in b"\r\n":
                    self.i += 1
            else:
                break

    def token(self):
        self.skip()
        d, i = self.d, self.i
        if i >= len(d):
            return None
        c = d[i]
        if c == 0x2F:  # /
            j = i + 1
            while j < len(d) and d[j] not in WS and d[j] not in DELIM:
                j += 1
            raw = d[i + 1:j]
            self.i = j
            return Name(re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), raw).decode("latin-1"))
        if c == 0x28:  # (
            depth, j, out = 1, i + 1, bytearray()
            while j < len(d):
                ch = d[j]
                if ch == 0x5C:
                    j += 1
                    e = d[j]
                    if e in b"nrtbf":
                        out.append({0x6E: 10, 0x72: 13, 0x74: 9, 0x62: 8, 0x66: 12}[e])
                    elif 0x30 <= e <= 0x37:
                        k = j
                        while k < j + 3 and k < len(d) and 0x30 <= d[k] <= 0x37:
                            k += 1
                        out.append(int(d[j:k], 8) & 0xFF)
                        j = k - 1
                    elif e in b"\r\n":
                        if e == 0x0D and j + 1 < len(d) and d[j + 1] == 0x0A:
                            j += 1
                    else:
                        out.append(e)
                elif ch == 0x28:
                    depth += 1
                    out.append(ch)
                elif ch == 0x29:
                    depth -= 1
                    if depth == 0:
                        break
                    out.append(ch)
                else:
                    out.append(ch)
                j += 1
            self.i = j + 1
            return bytes(out)
        if c == 0x3C:
            if d[i + 1:i + 2] == b"<":
                self.i = i + 2
                return "<<"
            j = d.index(b">", i)
            h = re.sub(rb"\s", b"", d[i + 1:j])
            if len(h) % 2:
                h += b"0"
            self.i = j + 1
            return bytes.fromhex(h.decode())
        if c == 0x3E and d[i + 1:i + 2] == b">":
            self.i = i + 2
            return ">>"
        if c in b"[]{}":
            self.i = i + 1
            return chr(c)
        j = i
        while j < len(d) and d[j] not in WS and d[j] not in DELIM:
            j += 1
        self.i = j
        w = d[i:j].decode("latin-1")
        if re.match(r"^[+-]?(\d+\.?\d*|\.\d+)$", w):
            return float(w) if "." in w else int(w)
        return ("op", w)

    def obj(self, tok=None):
        t = self.token() if tok is None else tok
        if t == "<<":
            dct = {}
            while True:
                k = self.token()
                if k == ">>" or k is None:
                    return dct
                dct[k] = self.obj()
        if t == "[":
            arr = []
            while True:
                k = self.token()
                if k == "]" or k is None:
                    return arr
                arr.append(self.obj(k))
        if isinstance(t, int):
            save = self.i
            t2 = self.token()
            if isinstance(t2, int):
                t3 = self.token()
                if t3 == ("op", "R"):
                    return Ref(t)
            self.i = save
            return t
        if t == ("op", "true"):
            return True
        if t == ("op", "false"):
            return False
        if t == ("op", "null"):
            return None
        return t


def png_unpredict(data, cols, bpc=8, colors=1):
    bpp = max(1, colors * bpc // 8)
    row = cols * colors * bpc // 8
    out, prev = bytearray(), bytearray(row)
    i = 0
    while i < len(data):
        ft, line = data[i], bytearray(data[i + 1:i + 1 + row])
        i += 1 + row
        for k in range(len(line)):
            a = line[k - bpp] if k >= bpp else 0
            b, c = prev[k], (prev[k - bpp] if k >= bpp else 0)
            if ft == 1:
                line[k] = (line[k] + a) & 0xFF
            elif ft == 2:
                line[k] = (line[k] + b) & 0xFF
            elif ft == 3:
                line[k] = (line[k] + (a + b) // 2) & 0xFF
            elif ft == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[k] = (line[k] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 0xFF
        out += line
        prev = line
    return bytes(out)


class Unsupported(Exception):
    pass


class PDF:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        self.objs = {}  # n -> (dict or value, stream bytes or None)
        self._scan()

    def _scan(self):
        d = self.data
        for m in re.finditer(rb"(?<![0-9])(\d+)\s+(\d+)\s+obj\b", d):
            n = int(m.group(1))
            lx = Lexer(d, m.end())
            try:
                v = lx.obj()
            except Exception:
                continue
            stream = None
            lx.skip()
            if d.startswith(b"stream", lx.i) and isinstance(v, dict):
                s = lx.i + 6
                if d[s:s + 2] == b"\r\n":
                    s += 2
                elif d[s:s + 1] in (b"\n", b"\r"):
                    s += 1
                ln = v.get("Length")
                if isinstance(ln, int) and d[s + ln:s + ln + 30].lstrip().startswith(b"endstream"):
                    stream = d[s:s + ln]
                else:
                    e = d.find(b"endstream", s)
                    stream = d[s:e].rstrip(b"\r\n")
            self.objs[n] = (v, stream)  # later definitions (incremental updates) win
        for n, (v, s) in list(self.objs.items()):
            if isinstance(v, dict) and v.get("Type") == "ObjStm" and s is not None:
                raw = self.decode(v, s)
                first, cnt = v["First"], v["N"]
                lx = Lexer(raw)
                pairs = [(lx.token(), lx.token()) for _ in range(cnt)]
                for on, off in pairs:
                    if on in self.objs and self.objs[on][1] is not None:
                        continue
                    self.objs.setdefault(on, (Lexer(raw, first + off).obj(), None))

    def r(self, v):
        while isinstance(v, Ref):
            v = self.objs.get(v.n, (None, None))[0]
        return v

    def decode(self, dct, s):
        flt = self.r(dct.get("Filter"))
        flt = [self.r(x) for x in flt] if isinstance(flt, list) else ([flt] if flt else [])
        parms = self.r(dct.get("DecodeParms"))
        for f in flt:
            if f == "FlateDecode":
                s = zlib.decompress(s)
                p = self.r(parms[0] if isinstance(parms, list) else parms) or {}
                if p.get("Predictor", 1) >= 10:
                    s = png_unpredict(s, p.get("Columns", 1), p.get("BitsPerComponent", 8), p.get("Colors", 1))
            else:
                raise Unsupported(f"filter {f}")
        return s

    def stream_of(self, ref):
        if not isinstance(ref, Ref):
            raise Unsupported("inline stream reference")
        v, s = self.objs.get(ref.n, (None, None))
        if s is None:
            raise Unsupported(f"object {ref.n} has no stream")
        return self.decode(v, s)

    def pages(self):
        root = None
        for v, _ in self.objs.values():
            if isinstance(v, dict) and v.get("Type") == "Catalog":
                root = v
        if root is None:
            raise Unsupported("no catalog")
        out = []

        def walk(node, inh):
            node = self.r(node)
            inh = dict(inh)
            for k in ("Resources", "MediaBox", "Rotate"):
                if k in node:
                    inh[k] = node[k]
            if node.get("Type") == "Pages" or "Kids" in node:
                for k in self.r(node["Kids"]):
                    walk(k, inh)
            else:
                out.append((node, inh))
        walk(root["Pages"], {})
        return out


# ---- fonts and text --------------------------------------------------------------------------

def tounicode(pdf, ref):
    raw = pdf.stream_of(ref).decode("latin-1")
    m = {}
    for blk in re.findall(r"beginbfchar(.*?)endbfchar", raw, re.S):
        for a, b in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
            m[int(a, 16)] = bytes.fromhex(b).decode("utf-16-be", "replace")
    for blk in re.findall(r"beginbfrange(.*?)endbfrange", raw, re.S):
        for a, b, c in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
            for k in range(int(a, 16), int(b, 16) + 1):
                m[k] = chr(int(c, 16) + k - int(a, 16))
    return m


class Font:
    def __init__(self, pdf, d):
        d = pdf.r(d)
        st = d.get("Subtype")
        if st not in ("Type1", "TrueType", "MMType1"):
            raise Unsupported(f"font subtype {st}")
        self.name = str(d.get("BaseFont"))
        fc = d.get("FirstChar", 0)
        ws = pdf.r(d.get("Widths")) or []
        self.widths = {fc + i: float(pdf.r(w)) for i, w in enumerate(ws)}
        desc = pdf.r(d.get("FontDescriptor")) or {}
        self.missing = float(desc.get("MissingWidth", 0))
        enc = pdf.r(d.get("Encoding"))
        if isinstance(enc, dict):
            self.enc = base_encoding(enc.get("BaseEncoding", "StandardEncoding"))
            code = 0
            for x in pdf.r(enc.get("Differences")) or []:
                x = pdf.r(x)
                if isinstance(x, int):
                    code = x
                else:
                    self.enc[code] = name_char(str(x))
                    code += 1
        else:
            self.enc = base_encoding(enc or "StandardEncoding")
        self.tu = tounicode(pdf, d["ToUnicode"]) if "ToUnicode" in d else {}

    def char(self, code):
        if code in self.tu:
            return self.tu[code]
        return self.enc.get(code)

    def width(self, code):
        return self.widths.get(code, self.missing)


def mul(a, b):
    return [a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
            a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5]]


def page_glyphs(pdf, page, inh):
    """[{code, ch, x0, x1, y, size, font, run}] in content order; `run` counts text-showing
    operators (a glyph pair inside one string of one operator has no positioning between it)."""
    res = pdf.r(inh.get("Resources")) or {}
    fonts = {k: v for k, v in (pdf.r(res.get("Font")) or {}).items()}
    cache = {}
    contents = pdf.r(page.get("Contents"))
    refs = contents if isinstance(contents, list) else [page.get("Contents")]
    data = b"\n".join(pdf.stream_of(x) for x in refs)
    if pdf.r(inh.get("Rotate")) not in (None, 0):
        raise Unsupported("rotated page")
    lx = Lexer(data)
    stack, args = [], []
    ctm = [1, 0, 0, 1, 0, 0]
    tm = tlm = [1, 0, 0, 1, 0, 0]
    tc = tw = ts = 0.0
    th, tl, fs = 1.0, 0.0, 0.0
    font = None
    out, run = [], 0

    def show(s):
        nonlocal tm
        for b in s:
            w0 = font.width(b) / 1000.0
            trm = mul([fs * th, 0, 0, fs, 0, ts], mul(tm, ctm))
            if abs(trm[1]) > 1e-6 or abs(trm[2]) > 1e-6:
                raise Unsupported("rotated or skewed text")
            adv = (w0 * fs + tc + (tw if b == 32 else 0)) * th
            x0 = trm[4]
            x1 = x0 + w0 * trm[0]
            out.append({"code": b, "ch": font.char(b), "x0": x0, "x1": x1, "y": trm[5],
                        "size": abs(trm[3]), "font": font.name, "run": run})
            tm = mul([1, 0, 0, 1, adv, 0], tm)

    while True:
        t = lx.token()
        if t is None:
            break
        if not (isinstance(t, tuple) and t[0] == "op"):
            args.append(lx.obj(t) if t in ("<<", "[") else t)
            continue
        op = t[1]
        a = args
        args = []
        if op == "BI":  # inline image: skip to EI
            k = data.find(b"EI", lx.i)
            lx.i = k + 2 if k >= 0 else len(data)
            continue
        if op == "q":
            stack.append(ctm)
        elif op == "Q":
            ctm = stack.pop() if stack else ctm
        elif op == "cm" and len(a) == 6:
            ctm = mul([float(x) for x in a], ctm)
        elif op == "BT":
            tm = tlm = [1, 0, 0, 1, 0, 0]
        elif op == "Tf" and len(a) == 2:
            fs = float(a[1])
            key = str(a[0])
            if key not in cache:
                cache[key] = Font(pdf, fonts[key]) if key in fonts else None
            font = cache[key]
            if font is None:
                raise Unsupported(f"font {key} not in resources")
        elif op == "Tc":
            tc = float(a[0])
        elif op == "Tw":
            tw = float(a[0])
        elif op == "Tz":
            th = float(a[0]) / 100.0
        elif op == "TL":
            tl = float(a[0])
        elif op == "Ts":
            ts = float(a[0])
        elif op in ("Td", "TD"):
            if op == "TD":
                tl = -float(a[1])
            tlm = mul([1, 0, 0, 1, float(a[0]), float(a[1])], tlm)
            tm = tlm
        elif op == "Tm" and len(a) == 6:
            tlm = tm = [float(x) for x in a]
        elif op == "T*":
            tlm = mul([1, 0, 0, 1, 0, -tl], tlm)
            tm = tlm
        elif op in ("Tj", "'", '"'):
            if op in ("'", '"'):
                if op == '"':
                    tw, tc = float(a[0]), float(a[1])
                tlm = mul([1, 0, 0, 1, 0, -tl], tlm)
                tm = tlm
            if a and isinstance(a[-1], bytes):
                run += 1
                show(a[-1])
        elif op == "TJ" and a and isinstance(a[0], list):
            run += 1
            for x in a[0]:
                if isinstance(x, bytes):
                    show(x)
                elif isinstance(x, (int, float)):
                    tm = mul([1, 0, 0, 1, -float(x) / 1000.0 * fs * th, 0], tm)
    return out


def glyphs(path):
    """{page number (1-based): glyph list or Unsupported message}"""
    pdf = PDF(path)
    res = {}
    for i, (pg, inh) in enumerate(pdf.pages(), 1):
        try:
            res[i] = page_glyphs(pdf, pg, inh)
        except (Unsupported, KeyError, IndexError, ValueError, zlib.error) as e:
            res[i] = f"unsupported: {e}"
    return res


def self_test():
    import os
    import tempfile
    widths = " ".join("600" if c == "A" else "500" if c == "b" else "400" for c in map(chr, range(32, 127)))
    content = zlib.compress(b"BT /F1 10 Tf 1 0 0 1 100 700 Tm [(Ab) -300 (c)] TJ 0 -12 Td (\\365) Tj ET")
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Type/Page/Parent 2 0 R/Contents 4 0 R>>",
            b"<</Length %d/Filter/FlateDecode>>stream\n" % len(content) + content + b"\nendstream",
            b"<</Type/Font/Subtype/Type1/BaseFont/T/FirstChar 32/LastChar 126/Widths[" + widths.encode() +
            b"]/Encoding<</BaseEncoding/WinAnsiEncoding/Differences[245/ohungarumlaut]>>>>"]
    data = b"%PDF-1.4\n" + b"".join(b"%d 0 obj\n" % (i + 1) + o + b"\nendobj\n" for i, o in enumerate(objs))
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "t.pdf")
        open(path, "wb").write(data)
        g = glyphs(path)[1]
    assert not isinstance(g, str), g
    assert [x["ch"] for x in g] == ["A", "b", "c", "ő"], g
    assert abs(g[0]["x0"] - 100) < 1e-9 and abs(g[1]["x0"] - 106) < 1e-9 and abs(g[1]["x1"] - 111) < 1e-9, g
    assert abs(g[2]["x0"] - 114) < 1e-9 and abs((g[2]["x0"] - g[1]["x1"]) / g[1]["size"] - 0.3) < 1e-9, g
    assert abs(g[3]["y"] - 688) < 1e-9 and g[0]["run"] == g[2]["run"] != g[3]["run"], g
    print("a3_pdf_glyphs self-test: ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        sys.exit(0)
    g = glyphs(sys.argv[1])[int(sys.argv[2])]
    if isinstance(g, str):
        sys.exit(g)
    for x in g:
        print(f'{x["ch"]!r:6} {x["x0"]:8.2f} {x["x1"]:8.2f} {x["y"]:8.2f} {x["size"]:5.2f} {x["run"]}')
