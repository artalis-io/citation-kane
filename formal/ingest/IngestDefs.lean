/-
Reference semantics for issue segmentation (A2c.5 stage 4).

  * The partition (src/ingest/ingest.c): `partWf`, the invariants every partition must
    meet: its regions tile the text in order, each has one class with that class's
    evidence, and every boundary is a line start.
  * The instrument view (src/ingest/view.c, cik-view/2): `view`, an executable model of the
    cleaning and of the map, and `wf`, the map's invariants: every view byte is copied or
    normalised from the region (a fold, a line terminator as LF, the final LF, a garbled
    page's marker), every byte of the region is copied, normalised or removed with a reason,
    exactly once, and each kind carries its own evidence.
  * The source map (cik_ing_view_source): `srcBegin`, `srcEnd`.

An issue is a list of Unicode scalar values; the C reads its UTF-8 encoding (`bytesOf`), and
every offset here is a byte offset, as in the C. Everything is executable: IngestData.lean's
tables are checked against it by `decide`, and IngestRun.lean runs it against the C on
random cases. Ingest.lean proves the properties.
-/
namespace CikIngest

/-! ## Text -/

/-- The UTF-8 length of a scalar value. -/
def u8len (c : Nat) : Nat :=
  if c < 0x80 then 1 else if c < 0x800 then 2 else if c < 0x10000 then 3 else 4

/-- Its UTF-8 encoding. -/
def enc (c : Nat) : List Nat :=
  if c < 0x80 then [c]
  else if c < 0x800 then [0xC0 + c / 64, 0x80 + c % 64]
  else if c < 0x10000 then [0xE0 + c / 4096, 0x80 + c / 64 % 64, 0x80 + c % 64]
  else [0xF0 + c / 262144, 0x80 + c / 4096 % 64, 0x80 + c / 64 % 64, 0x80 + c % 64]

def bytesOf (t : List Nat) : List Nat := t.flatMap enc

/-- Decodes well-formed UTF-8 (`fuel`: the byte count). -/
def decodeAux : Nat → List Nat → List Nat
  | 0, _ => []
  | _, [] => []
  | f + 1, b :: rest =>
    if b < 0x80 then b :: decodeAux f rest
    else if b < 0xE0 then
      match rest with
      | b1 :: r => ((b % 32) * 64 + b1 % 64) :: decodeAux f r
      | [] => []
    else if b < 0xF0 then
      match rest with
      | b1 :: b2 :: r => ((b % 16) * 4096 + (b1 % 64) * 64 + b2 % 64) :: decodeAux f r
      | _ => []
    else
      match rest with
      | b1 :: b2 :: b3 :: r =>
        ((b % 8) * 262144 + (b1 % 64) * 4096 + (b2 % 64) * 64 + b3 % 64) :: decodeAux f r
      | _ => []

def decode (bs : List Nat) : List Nat := decodeAux bs.length bs

/-- `l[a, a + n)`. -/
def slice (l : List Nat) (a n : Nat) : List Nat := (l.drop a).take n

/-! ## Lines and pages

A line's content runs to LF, CR, CRLF or a form feed; a form feed also ends the page. -/

structure Line where
  s : Nat
  e : Nat
  next : Nat
  page : Nat
  cps : List Nat
deriving DecidableEq, Repr

def splitAux : List Nat → Nat → Nat → List Nat → Nat → List Line
  | [], pos, ls, cur, pg => [⟨ls, pos, pos, pg, cur.reverse⟩]
  | 13 :: 10 :: rest, pos, ls, cur, pg =>
    ⟨ls, pos, pos + 2, pg, cur.reverse⟩ :: splitAux rest (pos + 2) (pos + 2) [] pg
  | c :: rest, pos, ls, cur, pg =>
    if c == 10 || c == 13 then
      ⟨ls, pos, pos + 1, pg, cur.reverse⟩ :: splitAux rest (pos + 1) (pos + 1) [] pg
    else if c == 12 then
      ⟨ls, pos, pos + 1, pg, cur.reverse⟩ :: splitAux rest (pos + 1) (pos + 1) [] (pg + 1)
    else splitAux rest (pos + u8len c) ls (c :: cur) pg

def lines (t : List Nat) : List Line := splitAux t 0 0 [] 0

def groupAux : List Line → List Line → List (List Line)
  | [], [] => []
  | [], c :: cs => [(c :: cs).reverse]
  | l :: rest, [] => groupAux rest [l]
  | l :: rest, c :: cs =>
    if l.page == c.page then groupAux rest (l :: c :: cs)
    else (c :: cs).reverse :: groupAux rest [l]

/-- The lines, page by page. -/
def pages (ls : List Line) : List (List Line) := groupAux ls []

/-! ## Cleaning -/

/-- Python's `str.isspace`, which the splitter's `strip()` and `\s` follow. -/
def pySpace (c : Nat) : Bool :=
  (9 ≤ c && c ≤ 13) || (28 ≤ c && c ≤ 32) || c == 0x85 || c == 0xA0 || c == 0x1680 ||
  (0x2000 ≤ c && c ≤ 0x200A) || c == 0x2028 || c == 0x2029 || c == 0x202F || c == 0x205F ||
  c == 0x3000

/-- The font substitutes and the no-break space, folded (`y`: an issue of 2011). -/
def fold (y : Bool) (c : Nat) : Nat :=
  if c == 0xF5 then 0x151 else if c == 0xD5 then 0x150
  else if c == 0xFB then 0x171 else if c == 0xDB then 0x170
  else if c == 0xA0 then 0x20
  else if y && (c == 0x118 || c == 0x14B) then 0x151
  else if y && (c == 0x126 || c == 0x165) then 0x171
  else c

def matchRest : List Nat → List Nat → Bool
  | _, [] => true
  | l, p :: ps =>
    match l.dropWhile pySpace with
    | c :: rest => c == p && matchRest rest ps
    | [] => false

/-- `K\s*Ö\s*Z\s*L\s*Ö\s*N\s*Y\s*•` anywhere: the running header. -/
def headerLine : List Nat → Bool
  | [] => false
  | c :: rest => (c == 75 && matchRest rest [0xD6, 90, 76, 0xD6, 78, 89, 0x2022]) || headerLine rest

def strip (l : List Nat) : List Nat := ((l.dropWhile pySpace).reverse.dropWhile pySpace).reverse

/-- `^\d{1,6}$` on the stripped line: a bare page number. -/
def pageNumberLine (l : List Nat) : Bool :=
  let s := strip l
  !s.isEmpty && s.length ≤ 6 && s.all (fun c => 48 ≤ c && c ≤ 57)

/-- The stripped line starts with "*": a footnote. -/
def footnoteLine (l : List Nat) : Bool :=
  match l.dropWhile pySpace with
  | c :: _ => c == 42
  | [] => false

def lineEmpty (y : Bool) (l : Line) : Bool := (l.cps.map (fold y)).all pySpace

def sumNat (l : List Nat) : Nat := l.foldl (· + ·) 0

/-- More than 5% control characters (tab excluded), counting the LFs that join its lines. -/
def garbledPage (pg : List Line) : Bool :=
  let chars := sumNat (pg.map (fun l => l.cps.length)) + (pg.length - 1)
  let ctrl := sumNat (pg.map (fun l => (l.cps.filter (fun c => c < 32 && c != 9)).length))
  ctrl * 20 > (if chars == 0 then 1 else chars)

/-- A line with what the cleaning decided for it. `why`: 0 kept, else the removal's reason
(1 running header, 2 page number, 3 footnote). -/
structure ALine where
  ln : Line
  why : Nat
  garbled : Bool
  pfirst : Bool
  pfirstS : Nat
  plastE : Nat
  plastNext : Nat
deriving DecidableEq, Repr

def noLine : Line := ⟨0, 0, 0, 0, []⟩

/-- One page's lines: furniture among its first and last three non-empty lines, then a
footnote block among its last five remaining non-empty lines. -/
def classifyPage (y : Bool) (pg : List Line) : List ALine :=
  let n := pg.length
  let idx := List.range n
  let empt := pg.map (lineEmpty y)
  let cp := fun i => (pg.getD i noLine).cps.map (fold y)
  let ne := idx.filter (fun i => !(empt.getD i true))
  let edge := ne.take 3 ++ ne.reverse.take 3
  let w1 := idx.map (fun i =>
    if edge.contains i then
      (if headerLine (cp i) then 1 else if pageNumberLine (cp i) then 2 else 0)
    else 0)
  let cand := ((idx.filter (fun i => !(empt.getD i true) && w1.getD i 0 == 0)).reverse).take 5
  let foot := cand.find? (fun i => footnoteLine (cp i))
  let w2 := idx.map (fun i =>
    match foot with
    | some f => if f ≤ i && !(empt.getD i true) && w1.getD i 0 == 0 then 3 else w1.getD i 0
    | none => w1.getD i 0)
  let g := garbledPage pg
  let first := pg.headD noLine
  let last := pg.getLastD noLine
  idx.map (fun i =>
    ⟨pg.getD i noLine, w2.getD i 0, g, i == 0, first.s, last.e, last.next⟩)

def annotate (t : List Nat) (y : Bool) : List ALine := (pages (lines t)).flatMap (classifyPage y)

/-! ## The view and its map -/

/-- Segment kinds: 1 copy, 2 fold, 3 line end, 4 final LF, 5 garbled-page marker. -/
structure Seg where
  vstart : Nat
  vlen : Nat
  istart : Nat
  ilen : Nat
  kind : Nat
deriving DecidableEq, Repr

/-- Removal reasons: 1 running header, 2 page number, 3 footnote, 4 empty line before the
first line or after the last, 5 a line of a garbled page whose marker lies before the region,
6 the terminator of a whole view's last line. -/
structure Rm where
  istart : Nat
  ilen : Nat
  reason : Nat
deriving DecidableEq, Repr

structure View where
  text : List Nat
  segs : List Seg
  rms : List Rm
  garbled : Nat
deriving DecidableEq, Repr

/-- "[[garbled page]]" -/
def marker : List Nat := [91, 91, 103, 97, 114, 98, 108, 101, 100, 32, 112, 97, 103, 101, 93, 93]

structure St where
  out : List Nat
  segs : List Seg -- reversed
  rms : List Rm
  any : Bool
  ts : Nat
  te : Nat
  defs : List Line

/-- Appends view bytes from issue bytes [is, is + il); a copy extends the previous copy when
the issue bytes are contiguous. -/
def pushSeg (st : St) (bs : List Nat) (is il kind : Nat) : St :=
  let n := st.out.length
  match st.segs with
  | last :: rest =>
    if kind == 1 && last.kind == 1 && last.istart + last.ilen == is then
      { st with out := st.out ++ bs,
                segs := { last with vlen := last.vlen + bs.length, ilen := last.ilen + il } :: rest }
    else { st with out := st.out ++ bs, segs := ⟨n, bs.length, is, il, kind⟩ :: last :: rest }
  | [] => { st with out := st.out ++ bs, segs := [⟨n, bs.length, is, il, kind⟩] }

def pushRm (st : St) (is il reason : Nat) : St :=
  if il == 0 then st else { st with rms := st.rms ++ [⟨is, il, reason⟩] }

def emitCps (y : Bool) : List Nat → Nat → St → St
  | [], _, st => st
  | c :: cs, p, st =>
    let f := fold y c
    let st' := if f == c then pushSeg st (enc c) p (u8len c) 1 else pushSeg st (enc f) p (u8len c) 2
    emitCps y cs (p + u8len c) st'

/-- Before a line after the first: the LF for the previous line's terminator, and one for
each empty line since. -/
def joinLF (st : St) : St :=
  if st.any then
    let st1 := pushSeg st [10] st.ts (st.te - st.ts) 3
    let st2 := st.defs.foldl (fun acc d => pushSeg acc [10] d.s (d.next - d.s) 3) st1
    { st2 with defs := [] }
  else st

/-- A line of the view (`whole`: the whole cleaned text, as the splitter returns it). -/
def inRegion (whole : Bool) (len start stop : Nat) (l : Line) : Bool :=
  !(l.s < start || (stop ≤ l.s && !(whole && l.s == stop && stop == len)))

def step (y whole : Bool) (len start stop : Nat) (st : St) (a : ALine) : St :=
  let l := a.ln
  if !inRegion whole len start stop l then st
  else if a.garbled then
    if !a.pfirst then (if a.pfirstS < start then pushRm st l.s (l.next - l.s) 5 else st)
    else
      let clip := stop ≤ a.plastE
      let e := if clip then stop else a.plastE
      let nx := if clip then stop else a.plastNext
      let st2 := pushSeg (joinLF st) marker l.s (e - l.s) 5
      { st2 with any := true, ts := e, te := nx }
  else if a.why != 0 then pushRm st l.s (l.next - l.s) a.why
  else if !whole && l.s == l.e then
    if !st.any then pushRm st l.s (l.next - l.s) 4 else { st with defs := st.defs ++ [l] }
  else
    let st2 := emitCps y l.cps l.s (joinLF st)
    { st2 with any := true, ts := l.e, te := l.next }

def finish (whole : Bool) (st : St) : St :=
  let st1 := st.defs.foldl (fun acc d => pushRm acc d.s (d.next - d.s) 4) { st with defs := [] }
  if !whole then
    if st1.ts < st1.te then pushSeg st1 [10] st1.ts (st1.te - st1.ts) 3
    else pushSeg st1 [10] st1.ts 0 4
  else if st1.any then pushRm st1 st1.ts (st1.te - st1.ts) 6
  else st1

def insertRm (r : Rm) : List Rm → List Rm
  | [] => [r]
  | x :: xs => if r.istart < x.istart then r :: x :: xs else x :: insertRm r xs

def sortRm : List Rm → List Rm
  | [] => []
  | r :: rs => insertRm r (sortRm rs)

def garbledCount (al : List ALine) (start stop : Nat) : Nat :=
  (al.filter (fun a => a.garbled && a.pfirst && a.ln.s < stop &&
                       start < (if a.plastE < stop then a.plastE else stop))).length

def st0 (start : Nat) : St := ⟨[], [], [], false, start, start, []⟩

/-- The view's text and map from the annotated lines. -/
def assemble (y whole : Bool) (len start stop : Nat) (al : List ALine) : St :=
  finish whole (al.foldl (step y whole len start stop) (st0 start))

/-- The view of issue bytes [start, stop) (cik_ing_view_make): `none` where the C fails,
when the bounds are not line starts (or the text's end). -/
def view (t : List Nat) (start stop : Nat) (y whole : Bool) : Option View :=
  let len := (bytesOf t).length
  let ls := lines t
  let okB := fun b => b == len || ls.any (fun l => l.s == b)
  if stop < start || len < stop || !okB start || !okB stop then none
  else
    let al := (pages ls).flatMap (classifyPage y)
    let st := assemble y whole len start stop al
    some ⟨st.out, st.segs.reverse, sortRm st.rms, garbledCount al start stop⟩

/-! ## The source map (cik_ing_view_source) -/

def segAt : List Seg → Nat → Option Seg
  | [], _ => none
  | s :: ss, v => if s.vstart ≤ v && v < s.vstart + s.vlen then some s else segAt ss v

def clampTo (n o : Nat) : Nat := if n < o then n else o

/-- A start offset: the start of the bytes it derives from. -/
def srcBegin (v : View) (start off : Nat) : Nat :=
  if v.segs.isEmpty || v.text.length == 0 then start
  else if clampTo v.text.length off == v.text.length then
    match v.segs.getLast? with
    | some s => s.istart + s.ilen
    | none => start
  else
    match segAt v.segs (clampTo v.text.length off) with
    | some s => if s.kind == 1 then s.istart + (clampTo v.text.length off - s.vstart) else s.istart
    | none => start

/-- An end offset: the end of the bytes the byte before it derives from. -/
def srcEnd (v : View) (start off : Nat) : Nat :=
  if v.segs.isEmpty || v.text.length == 0 then start
  else if clampTo v.text.length off == 0 then
    match v.segs.head? with
    | some s => s.istart
    | none => start
  else
    match segAt v.segs (clampTo v.text.length off - 1) with
    | some s =>
      if s.kind == 1 then s.istart + (clampTo v.text.length off - 1 - s.vstart) + 1
      else s.istart + s.ilen
    | none => start

/-! ## The map's invariants -/

def isTerm (bs : List Nat) : Bool := bs == [10] || bs == [13] || bs == [13, 10] || bs == [12]

def isTermByte (b : Nat) : Bool := b == 10 || b == 12 || b == 13

/-- One line with its terminator (none only at the text's end). -/
def wholeLine (bs : List Nat) (atEnd : Bool) : Bool :=
  let t := bs.dropWhile (fun b => !isTermByte b)
  isTerm t || (t.isEmpty && atEnd)

def lineContent (bs : List Nat) : List Nat := bs.takeWhile (fun b => !isTermByte b)

/-- A segment's evidence (`tb` the issue's bytes, `vb` the view's). -/
def segOk (tb vb : List Nat) (y : Bool) (s : Seg) : Bool :=
  let ib := slice tb s.istart s.ilen
  let vs := slice vb s.vstart s.vlen
  0 < s.vlen && ib.length == s.ilen && vs.length == s.vlen &&
  (if s.kind == 1 then
     s.vlen == s.ilen &&
     (List.range s.vlen).all (fun k => vb.getD (s.vstart + k) 0 == tb.getD (s.istart + k) 0)
   else if s.kind == 2 then
     (match decode ib, decode vs with
      | [c], [f] => f != c && fold y c == f && enc c == ib && enc f == vs
      | _, _ => false)
   else if s.kind == 3 then vs == [10] && isTerm ib
   else if s.kind == 4 then vs == [10] && s.ilen == 0 && s.vstart + 1 == vb.length
   else if s.kind == 5 then vs == marker && 0 < s.ilen
   else false)

/-- A removed interval's evidence: one line with its terminator (6: a terminator alone), and
its content what the reason says. -/
def rmOk (tb : List Nat) (y : Bool) (r : Rm) : Bool :=
  let ib := slice tb r.istart r.ilen
  let atEnd := r.istart + r.ilen == tb.length
  let cps := (decode (lineContent ib)).map (fold y)
  0 < r.ilen && ib.length == r.ilen &&
  (if r.reason == 1 then wholeLine ib atEnd && headerLine cps
   else if r.reason == 2 then wholeLine ib atEnd && pageNumberLine cps
   else if r.reason == 3 then wholeLine ib atEnd && !(cps.all pySpace)
   else if r.reason == 4 then wholeLine ib atEnd && cps.isEmpty
   else if r.reason == 5 then wholeLine ib atEnd
   else if r.reason == 6 then isTerm ib
   else false)

/-- The segments and the removed intervals, in issue order. -/
inductive Item where
  | seg (s : Seg)
  | rm (r : Rm)
deriving DecidableEq, Repr

def Item.rng : Item → Nat × Nat
  | .seg s => (s.istart, s.ilen)
  | .rm r => (r.istart, r.ilen)

def Item.seg? : Item → Option Seg
  | .seg s => some s
  | .rm _ => none

def Item.rm? : Item → Option Rm
  | .rm r => some r
  | .seg _ => none

def mergeAux : Nat → List Seg → List Rm → List Item
  | 0, _, _ => []
  | _ + 1, [], rs => rs.map .rm
  | _ + 1, ss, [] => ss.map .seg
  | f + 1, s :: ss, r :: rs =>
    if r.istart < s.istart then .rm r :: mergeAux f (s :: ss) rs
    else .seg s :: mergeAux f ss (r :: rs)

def merged (v : View) : List Item := mergeAux (v.segs.length + v.rms.length) v.segs v.rms

/-- `xs` tiles [a, b): each element starts where the previous ends. -/
def tiles {α : Type} (r : α → Nat × Nat) : Nat → Nat → List α → Bool
  | a, b, [] => a == b
  | a, b, x :: xs => (r x).1 == a && tiles r (a + (r x).2) b xs

def segRng (s : Seg) : Nat × Nat := (s.vstart, s.vlen)

/-- `x`'s range holds byte `p`. -/
def covers {α : Type} (r : α → Nat × Nat) (p : Nat) (x : α) : Bool :=
  (r x).1 ≤ p && p < (r x).1 + (r x).2

def segIRng (s : Seg) : Nat × Nat := (s.istart, s.ilen)

def rmRng (r : Rm) : Nat × Nat := (r.istart, r.ilen)

/-- The map's invariants for the view `v` of issue bytes `tb`, region [start, stop). -/
def wf (tb : List Nat) (start stop : Nat) (y : Bool) (v : View) : Bool :=
  let m := merged v
  decide (m.filterMap Item.seg? = v.segs) && decide (m.filterMap Item.rm? = v.rms) &&
  tiles Item.rng start stop m && tiles segRng 0 v.text.length v.segs &&
  v.segs.all (segOk tb v.text y) && v.rms.all (rmOk tb y)

/-! ## The partition's invariants -/

/-- A region: classes 1 instrument, 2 contents, 3 part, 4 furniture, 5 editorial, 6 other,
7 unresolved; evidence and why as in ingest.h. -/
structure Region where
  start : Nat
  stop : Nat
  cls : Nat
  ev : Nat
  why : Nat
  key : Bool
deriving DecidableEq, Repr

def regRng (r : Region) : Nat × Nat := (r.start, r.stop - r.start)

def bit (v k : Nat) : Bool := v / 2 ^ k % 2 == 1

/-- Each class with its evidence: an instrument has a key, a contents entry and a heading,
and structural evidence (its page, a signature before it or numbering after it); an
unresolved region says why; an established region has no `why`. -/
def classOk (r : Region) : Bool :=
  1 ≤ r.cls && r.cls ≤ 7 &&
  (if r.cls == 1 then r.key && bit r.ev 0 && bit r.ev 1 && (bit r.ev 2 || bit r.ev 3 || bit r.ev 4) &&
                      r.why == 0
   else if r.cls == 7 then r.why != 0
   else r.ev == 0 && r.why == 0)

/-- The partition of an `n`-byte text whose lines start at `starts`. -/
def partWf (n : Nat) (starts : List Nat) (rs : List Region) : Bool :=
  tiles regRng 0 n rs &&
  rs.all (fun r => r.start ≤ r.stop && classOk r &&
                   (r.start == n || starts.contains r.start) && (r.stop == n || starts.contains r.stop))

/-- The view of region `i` of a partition (cik_ing_view_create): of its interval alone. -/
def regionView (t : List Nat) (rs : List Region) (i : Nat) (y : Bool) : Option View :=
  match rs[i]? with
  | some r => view t r.start r.stop y false
  | none => none

/-! ## Rows: the C's results, as exported by driver.c -/

def readSegs : Nat → List Nat → Option (List Seg × List Nat)
  | 0, l => some ([], l)
  | k + 1, a :: b :: c :: d :: e :: l =>
    match readSegs k l with
    | some (ss, r) => some (⟨a, b, c, d, e⟩ :: ss, r)
    | none => none
  | _ + 1, _ => none

def readRms : Nat → List Nat → Option (List Rm × List Nat)
  | 0, l => some ([], l)
  | k + 1, a :: b :: c :: l =>
    match readRms k l with
    | some (rs, r) => some (⟨a, b, c⟩ :: rs, r)
    | none => none
  | _ + 1, _ => none

def readRegions : Nat → List Nat → Option (List Region × List Nat)
  | 0, l => some ([], l)
  | k + 1, a :: b :: c :: d :: e :: f :: l =>
    match readRegions k l with
    | some (rs, r) => some (⟨a, b, c, d, e, f == 1⟩ :: rs, r)
    | none => none
  | _ + 1, _ => none

/-- A view case: the text, region, year, whole; and the C's view with its source map (empty
lists where the row leaves it out), or `none` where the C failed. -/
structure VCase where
  y : Bool
  whole : Bool
  start : Nat
  stop : Nat
  t : List Nat
  out : Option (View × List Nat × List Nat)

def readView : List Nat → Option (VCase × List Nat)
  | y :: w :: s :: e :: nt :: l =>
    let t := l.take nt
    match l.drop nt with
    | 1 :: r => some (⟨y == 1, w == 1, s, e, t, none⟩, r)
    | 0 :: nv :: r =>
      let vb := r.take nv
      match r.drop nv with
      | ns :: r2 =>
        match readSegs ns r2 with
        | some (ss, nr :: r3) =>
          match readRms nr r3 with
          | some (rs, g :: hs :: r4) =>
            let k := if hs == 1 then nv + 1 else 0
            some (⟨y == 1, w == 1, s, e, t, some (⟨vb, ss, rs, g⟩, r4.take k, (r4.drop k).take k)⟩,
                  (r4.drop k).drop k)
          | _ => none
        | _ => none
      | [] => none
    | _ => none
  | _ => none

/-- The C agrees with `view`; its map meets `wf`; where the row has it, cik_ing_view_source
is `srcBegin` and `srcEnd` at every offset. -/
def checkView (c : VCase) : Bool :=
  match view c.t c.start c.stop c.y c.whole, c.out with
  | none, none => true
  | some v, some (cv, sb, se) =>
    decide (v = cv) && wf (bytesOf c.t) c.start c.stop c.y cv &&
    (sb.isEmpty || sb == (List.range (cv.text.length + 1)).map (srcBegin cv c.start)) &&
    (se.isEmpty || se == (List.range (cv.text.length + 1)).map (srcEnd cv c.start))
  | _, _ => false

def shiftView (d : Nat) (v : View) : View :=
  { v with segs := v.segs.map (fun s => { s with istart := s.istart + d }),
           rms := v.rms.map (fun r => { r with istart := r.istart + d }) }

/-- Isolation: the view of a region of P ++ C ++ S is that of C, shifted by |P|. -/
def checkPair (d : Nat) (a b : VCase) : Bool :=
  checkView a && checkView b &&
  match a.out, b.out with
  | some (va, _, _), some (vb, _, _) => decide (va = shiftView d vb)
  | _, _ => false

/-! Coverage of the rows -/

def rowView : List Nat → Option View
  | 0 :: r =>
    match readView r with
    | some (c, _) => c.out.map (·.1)
    | none => none
  | _ => none

def rowRefused : List Nat → Bool
  | 0 :: r =>
    match readView r with
    | some (c, _) => c.out.isNone
    | none => false
  | _ => false

def rowHasKind (k : Nat) (r : List Nat) : Bool :=
  ((rowView r).map (fun v => v.segs.any (·.kind == k))).getD false

def rowHasReason (k : Nat) (r : List Nat) : Bool :=
  ((rowView r).map (fun v => v.rms.any (·.reason == k))).getD false

def rowClasses : List Nat → List Nat
  | 3 :: _ :: ns :: r =>
    match r.drop ns with
    | 0 :: nr :: r2 => ((readRegions nr r2).map (fun p => p.1.map (·.cls))).getD []
    | _ => []
  | _ => []

/-- Rows: 0 a view; 1 an isolation pair; 2 a partition of a text; 3 a partition given the
text's length and line starts. -/
def checkRow : List Nat → Bool
  | 0 :: r =>
    match readView r with
    | some (c, []) => checkView c
    | _ => false
  | 1 :: d :: r =>
    match readView r with
    | some (a, r2) =>
      match readView r2 with
      | some (b, []) => checkPair d a b
      | _ => false
    | none => false
  | 2 :: nt :: r =>
    let t := r.take nt
    match r.drop nt with
    | 0 :: nr :: r2 =>
      match readRegions nr r2 with
      | some (rs, []) => partWf (bytesOf t).length ((lines t).map (·.s)) rs
      | _ => false
    | _ => false
  | 3 :: n :: ns :: r =>
    let starts := r.take ns
    match r.drop ns with
    | 0 :: nr :: r2 =>
      match readRegions nr r2 with
      | some (rs, []) => partWf n starts rs
      | _ => false
    | _ => false
  | _ => false

end CikIngest
