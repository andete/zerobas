#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What every key does in the kanji input line (CTRL+SPACE after CALL KANJI): 85 keys, each with eight settings of the modifiers, in eight situations.

    python3 probes/kanji/kanjikeys_probe.py MACHINE [SITUATION...]           about 35 seconds; the answers of evidence/kanjikeys_probe.out
    python3 probes/kanji/kanjikeys_probe.py --check MACHINE [SITUATION...]   compare with that file

Keys with the same answer are on one line: the place of the cursor (column, line), then the text on the screen, line by line, `/` between the lines. In it `[...]` is the phrase
that is being chosen, `{...}` the rest of the input line, `_` a block without a letter (the cursor, or the end of the input line), `▁` the low cursor of inserting, and 〓 any kanji.

CLEAN-ROOM: keys go in, the picture comes out. The machine first draws the kana, letters and signs itself, and with those its screen is read as text; the shapes are
forgotten when the run ends. The words typed are always the same three, and which kanji the machine makes of them is not kept."""
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(HERE, "..", "..", "evidence", "kanjikeys_probe.out")
OURS = os.path.join(HERE, "..", "..", "evidence", "kanjikeys_ours.out")
ROWS = {0: "0 1 2 3 4 5 6 7", 1: "8 9 - ^ yen @ [ ;", 2: ": ] , . / _ a b", 3: "c d e f g h i j", 4: "k l m n o p q r", 5: "s t u v w x y z", 7: "F4 F5 ESC TAB STOP BS SELECT RET",
        8: "SPACE HOME INS DEL LEFT UP DOWN RIGHT", 9: "n* n+ n/ n0 n1 n2 n3 n4", 10: "n5 n6 n7 n8 n9 n- n, n."}
KEYS = {n: (r, 1 << b) for r, row in ROWS.items() for b, n in enumerate(row.split())} | {"F1": (6, 32), "F2": (6, 64), "F3": (6, 128), "YES": (11, 2), "NO": (11, 8)}
HOLD = {"SHIFT": (6, 1), "CTRL": (6, 2), "GRAPH": (6, 4)}
LOCK = {"KANA": (6, 16), "CAPS": (6, 8)}
MODS = ["", "SHIFT", "CTRL", "GRAPH", "SHIFT+CTRL", "SHIFT+GRAPH", "KANA", "CAPS"]
ON, S = ("CTRL", "SPACE"), ("", "SPACE")
STATES = {"off": [], "empty": [ON], "kana": [ON, "kanji"], "middle": [ON, "kanji", ("", "LEFT")], "converted": [ON, "kanji", S], "second": [ON, "kanji", S, S],
          "sentence": [ON, "watashihagakuseidesu", S], "katakana": [ON, "terebi", ("", "F2")]}
# SHIFT+CTRL+F1 and SHIFT+GRAPH+F1 are left out: what comes of the text of the key depends on how fast the machine takes it while CTRL or GRAPH is down
TESTS = [("", "none")] + [(m, k) for m in MODS for k in KEYS if k != "F1" or m not in ("SHIFT+CTRL", "SHIFT+GRAPH")]
SETS = [(0, 33, 126), (0, 161, 223), (129, 64, 158), (130, 79, 241), (131, 64, 150)]          # lead byte, first and last code: drawn to learn their shapes
LEARN = ["CALLKANJI0:KEYOFF", "10 ?CHR$(12);:READA,B,C:FORI=BTOC", "20 IFI=127THEN40", "30 IFATHEN?CHR$(A)+CHR$(I);ELSE?CHR$(I);", "40 NEXT", "50 IFINKEY$=\"\"THEN50ELSE10",
         "60 DATA" + ",".join(str(x) for s in SETS for x in s), "RUN"]
TCL = r"""
set save_settings_on_exit false
set throttle off
set ::f [open {%(out)s} w]
proc kk_hex {d a n} { binary scan [debug read_block $d $a $n] H* h; return $h }
# while another slot is in page 3 the work area cannot be read: a moment later
proc kk_snap {k then {n 0}} {
  if {$n < 40 && [debug read memory 0xF3DC] > 24} { after time 0.0013 [list kk_snap $k $then [expr {$n + 1}]]; return }
  set v [open "%(v)s$k" wb]; fconfigure $v -translation binary; puts -nonewline $v [debug read_block {physical VRAM} 0 32768]; close $v
  puts $::f "R$k [kk_hex {VDP regs} 0 [debug size {VDP regs}]] [kk_hex memory 0xF3DC 2] [kk_hex {VDP palette} 0 32]"; flush $::f
  uplevel #0 $then }
proc kk_next {k} { if {$k >= [llength $::kk_t]} { puts $::f "@@END"; close $::f; exit; return }
  reload {%(state)s} "kk_test $k" }
proc kk_test {k} { uplevel #0 [lindex $::kk_t $k]; after time 1.1 "kk_snap $k {kk_next [expr {$k + 1}]}" }
proc kk_go {k} { if {$k >= [llength $::kk_c]} { savestate {%(state)s}; kk_next 0; return }
  lassign [lindex $::kk_c $k] wait what; uplevel #0 $what; after time $wait "kk_go [expr {$k + 1}]" }
after time 14 {__key "\r"}
after time 17 {__key "SCREEN0:WIDTH40\r"}
after time 19 {kk_go 0}
"""


def press(m, k):
    if k == "none": return "set ::kk_x 0"
    s = []; t = 0
    for x in filter(None, m.split("+")):
        r, b = (HOLD | LOCK)[x]; up = t + (.1 if x in LOCK else .3)
        s += [f"after time {t:.2f} {{keymatrixdown {r} {b}}}", f"after time {up:.2f} {{keymatrixup {r} {b}}}"]; t += .2 if x in LOCK else .06
    r, b = KEYS[k]
    return "; ".join(s + [f"after time {t:.2f} {{keymatrixdown {r} {b}}}", f"after time {t + .12:.2f} {{keymatrixup {r} {b}}}"])


def typed(s): return '__key "' + "".join("\\" + c if c in '"$[]\\' else c for c in s).replace("\r", "\\r") + '"'


def script(st):
    c = []
    for l in LEARN: c += [(.8, typed((l + "\r")[i:i + 30])) for i in range(0, len(l) + 1, 30)]
    for i in range(len(SETS)): c += [(5, "set ::kk_x 0"), (.5, f"kk_snap g{i} {{}}"), (.5, typed("x"))]
    c += [(1.5, typed(x + "\r")) for x in ("CALLANK:KEYON", "NEW", "SCREEN0:WIDTH40", "CALLKANJI0")]
    c += [(1.5, typed(x) if isinstance(x, str) else press(*x)) for x in STATES[st]]
    return "\nset ::kk_c {" + "\n".join("{%s {%s}}" % x for x in c) + "}\nset ::kk_t {" + "\n".join("{" + press(*t) + "}" for t in TESTS) + "}\n"


def cells(regs, v):
    """The picture as cells: 13 lines of 32 columns, each 16 rows of 8 colours."""
    base = (regs[2] >> 5 & 3) * 32768; assert base == 0 and regs[0] & 0x0E == 6, "not SCREEN 5, page 0"
    px = [[q for b in v[((y + regs[23]) & 255) * 128:((y + regs[23]) & 255) * 128 + 128] for q in (b >> 4, b & 15)] for y in range(208)]
    return [[tuple(tuple(px[r * 16 + y][c * 8:c * 8 + 8]) for y in range(16)) for c in range(32)] for r in range(13)]


def ink(*cs):
    """The shape without its colours, each half by itself: a shape and its reverse are the same, also when the cursor stands on one half."""
    return tuple(tuple(q == c[0][0] for row in c for q in row) for c in cs)


def colours(c): return {q for row in c for q in row}


def read(regs, v, pal, shapes):
    rgb = lambda q: (pal[2 * q] >> 4 & 7, pal[2 * q + 1] & 7, pal[2 * q] & 7)
    white = lambda q: min(rgb(q)) >= 6
    grid = cells(regs, v); seen = [q for line in grid for c in line for row in c for q in row]; ground = max(set(seen), key=seen.count); out = []
    for line in grid:
        t = ""; mode = ""; i = 0
        while i < 32:
            c = line[i]; w = colours(c); n = 1
            if len(w) == 1: q = next(iter(w)); ch, m = (" ", "") if q == ground else ("_", mode or "{") if white(q) else ("_", "[")
            elif all(len(set(row)) == 1 for row in c) and len({row[0] for row in c[:8]}) == 1: ch, m = "▁", mode
            else:
                n = 2 if i < 31 and ink(c, line[i + 1]) in shapes else 1
                ch = shapes.get(ink(*line[i:i + n]))
                if ch is None: ch, n = "〓", 2
                m = "" if ground in w else "{" if any(sum(rgb(q)) == 0 for q in w) else "["
            if m != mode: t += {"": "", "{": "}", "[": "]"}[mode] + m; mode = m
            t += ch; i += n
        t = (t + {"": "", "{": "}", "[": "]"}[mode]).rstrip(); out.append(t)
    return "/".join(out).rstrip("/")


def walk(job):
    m, st = job; td = tempfile.mkdtemp(prefix="kk_"); out, sc = os.path.join(td, "o"), os.path.join(td, "s.tcl")
    open(sc, "w").write(omsx_repl.key_proc() + script(st) + TCL % dict(out=out, v=os.path.join(td, "v"), state=os.path.join(td, "state")))
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", m, "-command", "set renderer none", "-script", sc], out, 270)
    shapes = {}; r = {}
    for l in text.split("\n"):
        if not l.startswith("R"): continue
        k, *a = l[1:].split(); regs, csr, pal = (bytes.fromhex(x) for x in a); v = open(os.path.join(td, "v" + k), "rb").read()
        if k[0] == "g":
            lead, a, b = SETS[int(k[1:])]; grid = [c for line in cells(regs, v) for c in line]; n = 2 if lead else 1
            for i, code in enumerate(x for x in range(a, b + 1) if x != 127):
                ch = bytes([lead, code] if lead else [code]).decode("shift_jis", "replace"); s = ink(*grid[i * n:i * n + n])
                if "\ufffd" not in ch and any(len(set(h)) > 1 for h in s): shapes.setdefault(s, ch)
        else: r["+".join(q for q in TESTS[int(k)] if q)] = f"{csr[1]},{csr[0]} {read(regs, v, pal, shapes)}"
    return st, len(shapes), r


def recorded(file=OUT):
    want = {}; st = ""
    for l in open(file, encoding="utf-8"):
        if l.startswith("== "): st = l.split()[1].rstrip(":"); want[st] = {}
        elif "\t" in l:
            a, ks = l.rstrip("\n").split("\t")
            for k in ks.split(): want[st][k] = a
    return want


def grouped(answers):
    g = {}
    for k, x in answers.items(): g.setdefault(x, []).append(k)
    return "".join(x + "\t" + " ".join(ks) + "\n" for x, ks in g.items())


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]; check = "--check" in sys.argv; ours = "--ours" in sys.argv; m = a[0]; bad = 0
    with ProcessPoolExecutor(8) as ex: R = list(ex.map(walk, [(m, s) for s in a[1:] or STATES]))
    known = recorded(OURS) if check and os.path.exists(OURS) else {}; file = "# command: python3 probes/kanji/kanjikeys_probe.py --ours " + m + "\n# the keys that do something else than on the originals\n"
    if not check and not ours: print("# command: python3 probes/kanji/kanjikeys_probe.py " + " ".join(a))
    for st, n, r in R:
        assert len(r) == len(TESTS), f"{st}: {len(r)} of {len(TESTS)} tests answered"
        if check or ours:
            want = recorded()[st]; d = {k: r[k] for k in r if r[k] != want[k]}
            if ours: file += f"== {st}: {len(d)} tests\n" + grouped(d); continue
            new = [k for k in d if known.get(st, {}).get(k) != d[k]]; bad += len(new)
            print(f"{m} {st}: {len(r)} tests, {len(d)} different, {len(new)} of them new ({n} shapes)")
            for k in new[:4]: print(f"    {k}: {r[k]}\n        recorded: {want[k]}")
            continue
        print(f"== {st}: {len(r)} tests\n" + grouped(r), end="")
    if ours: open(OURS, "w", encoding="utf-8").write(file)
    sys.exit(1 if bad else 0)
