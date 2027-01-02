#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How an error's text is found and printed: the registers at H.ERRP ($FEFD) for every code, and the order of the hooks around it.

CLEAN-ROOM: registers and work-area cells at published hooks, and the printed answers. No ROM byte is read.

    python3 probes/basic/errtext_probe.py [MACHINE ...]      (default: Philips_VG_8020 Philips_NMS_8250)
    python3 probes/basic/errtext_probe.py --check MACHINE    MACHINE's texts against the first column of this file's .out
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import msxrun  # noqa: E402

CODES = list(range(1, 27)) + [27, 49] + list(range(50, 61)) + [71, 72, 200, 255]
# H.ERRO H.TOTE H.STKE H.ERRP H.ERRF, and CHPUT's hook for the text itself
HOOKS = {"ERRO": 0xFFB1, "TOTE": 0xFDBD, "STKE": 0xFEDA, "ERRP": 0xFEFD, "ERRF": 0xFF02}
TCL = """set on 0
proc w {a} {expr {[peek $a] + 256 * [peek [expr {$a + 1}]]}}
proc hk {n} {global on; if {$on} {mr_note [format "\\nH %s A %02X BC %04X DE %04X HL %04X ERRFLG %d SP-SAVSTK %d\\n" $n [reg A] [reg BC] [reg DE] [reg HL] [peek 0xF414] [expr {[reg SP] - [w 0xF6B1]}]]}}
proc ch {} {global on; if {$on} {mr_note [format %02X [reg A]]}}
debug set_bp 0xFDA4 {} {ch}
"""


def run(m):
    before = TCL + "".join("debug set_bp 0x%04X {} {hk %s}\n" % (a, n) for n, a in HOOKS.items())
    lines = ["NEW"]
    for ln in ["ERROR%d" % c for c in CODES] + ["STOP"]:
        lines += ["CLS", "10 " + ln, '!mr_note "\\n= %s\\n"; set on 1' % ln, "RUN", "!set on 0"]
    got = msxrun.session(m, lines, before=before, limit=900)
    res = {}
    seq = {}
    for part in got.notes.split("\n= ")[1:]:
        ln, rest = part.split("\n", 1)
        hs = re.findall(r"H (\w+) (.*)", rest)
        text = "".join(re.sub(r"\nH .*", "", "\n" + x) for x in rest.split("\n") if not x.startswith("H "))
        seq[ln] = re.sub(r"(H \w+)[^\n]*", r"[\1]", rest).replace("\n", "")
        b = bytes.fromhex(re.sub(r"[^0-9A-F]", "", text))
        b = re.sub(rb"\x1b[YKx-y].{0,2}", b"", b).replace(b"\x07", b"")
        w = re.sub(r"\s+", " ", b.decode("latin-1")).strip().removeprefix("RUN").strip()
        g = re.match(r"(.+?) in 10", w)
        res[ln] = (g[1] if g else w[:60], hs)
    res["_seq"] = seq
    return res


# What a handler may change: registers set at the hook, a list of two texts of ours at $D000 (0 `HI!` 0 `HO!` 0, then zeros)
CHANGES = [("ERRP", "nothing", ""), ("ERRP", "E 1, HL our list", "reg E 1; reg HL 0xD000"),
           ("ERRP", "E 2, HL our list", "reg E 2; reg HL 0xD000"), ("ERRP", "E 70, HL our list", "reg E 70; reg HL 0xD000"),
           ("ERRP", "E 2", "reg E 2"), ("ERRP", "A BC D", "reg A 5; reg BC 0x0202; reg D 7"),
           ("ERRF", "HL our text", "reg HL 0xD001"), ("ERRF", "A BC DE", "reg A 5; reg BC 0x0202; reg DE 0x0707")]


def changes(m):
    """`10 ERROR 5` with registers changed at a hook: the text that is printed; all of them in one start"""
    before = TCL + """set act(ERRP) {}; set act(ERRF) {}
proc go {} {for {set j 0} {$j < 90} {incr j} {poke [expr {0xD000 + $j}] 0}; set i 0
 foreach b {0 72 73 33 0 72 79 33 0} {poke [expr {0xD000 + $i}] $b; incr i}; set ::on 1}
""" + "".join("debug set_bp 0x%04X {} {if {$on} $act(%s)}\n" % (HOOKS[h], h) for h in ("ERRP", "ERRF"))
    lines = ["NEW", "10 ERROR 5"]
    for hook, _, tcl in CHANGES:
        lines += ["CLS", "!set act(%s) {%s}; go" % (hook, tcl), "RUN", "!set on 0; set act(%s) {}; mr_note |" % hook]
    notes = msxrun.session(m, lines, before=before).notes.split("|")[:-1]
    out = {}
    for (h, n, _), b in zip(CHANGES, notes):
        w = bytes.fromhex(b).replace(b"\x07", b"").decode("latin-1")
        w = re.sub(r"\s+", " ", re.sub(r"\x1b[YKx-y].{0,2}", "", w, flags=re.S))
        g = re.search(r"RUN ?(.*?) ?in 10", w)
        out[f"at H.{h}, changed: {n}"] = repr(g[1]) if g else "?"
    return out


def main():
    a = sys.argv[1:]
    if a[:1] == ["--check"]:
        want = dict(ln.rstrip("\n").split("\t")[:2] for ln in open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "errtext_probe.out")) if "\t" in ln)
        got = run(a[1])
        got.pop("_seq")
        got.pop("STOP", None)
        got.update((c, (x, [])) for c, x in changes(a[1]).items())
        bad = [c for c in got if got[c][0] != want.get(c) or got[c][0] == "?"]
        for c in bad:
            print(f"  DIFF {c}: reference {want.get(c)!r}, {a[1]} {got[c][0]!r}")
        print(f"RESULT: {len(CODES)} codes and {len(CHANGES)} changes at a hook, {len(got)} answered, {len(bad)} different"
              + ("" if bad or len(got) != len(CODES) + len(CHANGES) else " -- PASS"))
        return 1 if bad or len(got) != len(CODES) + len(CHANGES) else 0
    ms = a or ["Philips_VG_8020", "Philips_NMS_8250"]
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(run, ms))
    seqs = [g.pop("_seq") for g in got]
    print("# command: python3 probes/basic/errtext_probe.py " + " ".join(ms))
    print("# the text of each code, a column per machine: " + " ".join(ms))
    for c in got[0]:
        print("\t".join([c] + [g[c][0] if c in g else "?" for g in got]))
    ch = [changes(m) for m in ms]
    for c in ch[0]:
        print("\t".join([c] + [x[c] for x in ch]))
    for m, g in zip(ms, got):
        print(f"\n# {m}: the hooks in their order, per code")
        for c in g:
            print(c, " | ".join(n + " " + r for n, r in g[c][1]))
    for m, q in zip(ms, seqs):
        for c in ("ERROR1", "STOP"):
            print(f"\n# {m}: {c}, the bytes to the screen and the hooks between them")
            print(q[c])
    return 0


if __name__ == "__main__":
    sys.exit(main())
