#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2map.py -- the MSX-DOS 2 mapper support routines from Disk BASIC 2: EXTBIO and the jump table's 16 entries, on the reference kernels.

    python3 probes/dos2/dos2map.py                   run and compare with evidence/dos2k_map_<case>.out
    python3 probes/dos2/dos2map.py --record          write them
    python3 probes/dos2/dos2map.py --turbor          our turbo R against 2.31
Cases: kernels 2.20, 2.30, 2.31; and 2.20 and 2.30 with a second, larger mapper in a cartridge slot (which one becomes the primary?).
Loading and timing as in dos2calls.py. CLEAN-ROOM: calls of published entries, their registers and the published variable table; the only segments
read or written are ones the routines gave us.
"""
import concurrent.futures
import difflib
import itertools
import os
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from dos2calls import KERNELS, fat12_add, omsx_preflight, omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401

CASES = dict(KERNELS)
CASES["220_two"] = KERNELS["220"] + ["-ext", "ram1mb"]
CASES["230_two"] = KERNELS["230"] + ["-ext", "ram1mb"]
ALL, FRE, RD, WR, CAL, CALLS, PUTPH, GETPH = 0, 3, 6, 9, 12, 15, 18, 21
PUT, GET = (24, 30, 36, 42), (27, 33, 39, 45)
AT = 0x8100
ZB = "220_zb"         # 2.20 on zerobas_MSX2_EU, which has no drive: the program is put into RAM; --rom FILE compares our kernel with it
CASES[ZB] = ["-machine", "zerobas_MSX2_EU", "-ext", "msxdos2"]


def rows(body):
    """(label, offset or None for EXTBIO, registers and options). use=(where, saved number): A, IYH, INLINE or B from a saved number;
    save= keep A as that number; saved number 0 is the primary mapper's slot address"""
    R = []

    def r(label, off, **k):
        R.append((label, off, k))
    r("EXTBIO 4/1", None, DE=0x0401); r("EXTBIO 4/2", None, DE=0x0402); r("EXTBIO 4/3, no such function", None, DE=0x0403)
    r("EXTBIO 4/1 with A=55", None, A=0x55, DE=0x0401); r("EXTBIO device 7E", None, DE=0x7E01)
    for p in range(4):
        r(f"GET_P{p}", GET[p], A=0xEE, save=4 + p)
    for h in (0x3F, 0x40, 0x80, 0xFF):
        r(f"GET_PH H={h:02X}", GETPH, A=0xEE, HL=h * 256 + 0x12)
    r("GET_P1, interrupts off", GET[1], di=True)
    r("ALL_SEG user, B=0", ALL, A=0, save=1); r("ALL_SEG system, B=0", ALL, A=1, save=2); r("ALL_SEG A=2", ALL, A=2, save=3); r("FRE_SEG that one", FRE, use=("A", 3))
    r("ALL_SEG user, interrupts off", ALL, A=0, di=True, save=3); r("FRE_SEG, interrupts off", FRE, use=("A", 3), di=True)
    r("FRE_SEG again", FRE, use=("A", 3)); r("FRE_SEG FF", FRE, A=0xFF); r("FRE_SEG 0", FRE, A=0); r("FRE_SEG of the TPA's page 1", FRE, use=("A", 5))
    for x, t in ((0x00, "this slot only"), (0x10, "other slots only"), (0x20, "this slot first"), (0x30, "other slots first")):
        r(f"ALL_SEG user, B=primary+{x:02X}, {t}", ALL, A=0, B=x, use=("B", 0), save=3)
    r("ALL_SEG user, B=01, no mapper there", ALL, A=0, B=0x01); r("FRE_SEG, B=01", FRE, A=4, B=0x01)
    for i, b in enumerate(body):
        r(f"WR_SEG byte {i} of the routine", WR, use=("A", 1), HL=AT + i, DE=0xDD00 + b)
    r("RD_SEG", RD, use=("A", 1), HL=AT); r("RD_SEG, the address in page 0", RD, use=("A", 1), HL=AT & 0x3FFF); r("RD_SEG, the address in page 3", RD, use=("A", 1), HL=AT | 0xC000)
    r("RD_SEG, interrupts off", RD, use=("A", 1), HL=AT, di=True); r("WR_SEG, interrupts off", WR, use=("A", 1), HL=0x8200, DE=0x5A, di=True); r("RD_SEG it", RD, use=("A", 1), HL=0x8200)
    r("GET_P2 after them", GET[2])
    r("CAL_SEG, page 2", CAL, A=0x10, B=0x20, DE=0x3040, HL=0x5060, IX=AT, IY=0, use=("IYH", 1)); r("GET_P2 after it", GET[2])
    r("CAL_SEG, interrupts off", CAL, A=0x10, B=0x20, DE=0x3040, HL=0x5060, IX=AT, IY=0, use=("IYH", 1), di=True)
    r("CALLS, page 2", CALLS, A=0x10, B=0x20, DE=0x3040, HL=0x5060, IX=AT, use=("INLINE", 1)); r("GET_P2 after it", GET[2])
    r("PUT_P1", PUT[1], use=("A", 1)); r("GET_P1", GET[1]); r("PUT_PH, page 1 back", PUTPH, HL=0x4000, use=("A", 5)); r("GET_P1", GET[1])
    r("PUT_P1, interrupts off", PUT[1], use=("A", 5), di=True); r("PUT_P2", PUT[2], use=("A", 1)); r("GET_P2", GET[2]); r("PUT_P2 back", PUT[2], use=("A", 6))
    r("PUT_P3, does nothing", PUT[3], use=("A", 1)); r("GET_P3", GET[3]); r("PUT_PH, page 3, does nothing", PUTPH, HL=0xC000, use=("A", 1)); r("GET_PH, page 3", GETPH, HL=0xC000)
    r("PUT_P0", PUT[0], use=("A", 1)); r("GET_P0", GET[0]); r("PUT_P0 back", PUT[0], use=("A", 4))
    r("PUT_P1 a segment that is not there", PUT[1], A=0xFE); r("GET_P1", GET[1]); r("PUT_P1 back", PUT[1], use=("A", 5))
    r("ALL_SEG user until none is left", ALL, A=0, all=True); r("ALL_SEG system, none left", ALL, A=1); r("ALL_SEG anywhere until none is left", ALL, A=0, B=0x20, use=("B", 0), all=True)
    r("FRE_SEG the user one", FRE, use=("A", 1)); r("FRE_SEG the system one", FRE, use=("A", 2)); r("ALL_SEG system", ALL, A=1); r("ALL_SEG user", ALL, A=0)
    return R


TCL = r"""
set throttle off
set ::o [open {%(out)s} w]
proc row {} { binary scan [debug read_block memory %(rec)d %(reclen)d] H* h; puts $::o "$h [format %%04X [expr {[debug read memory %(vartab)d] + 256 * [debug read memory [expr {%(vartab)d + 1}]]}]] [format %%04X [expr {[debug read memory %(jmptab)d] + 256 * [debug read memory [expr {%(jmptab)d + 1}]]}]]" }
proc bye {why} { puts $::o $why; close $::o; exit }
debug set_bp %(rowdone)d {} {row}
debug set_bp %(alldone)d {} {bye END}
%(load)s
after time 17 {__key "\r"}
after time 19 {__key "CLEAR 200,&HBFFF\r"}
after time 60 {bye "TIMEOUT: [string map {\n /} [string trim [get_screen]]]"}
"""


def build():
    td = tempfile.mkdtemp(prefix="dos2map_")
    out, sym = os.path.join(td, "b"), os.path.join(td, "s")
    p = subprocess.run([os.environ.get("PASMO", "pasmo"), os.path.join(HERE, "dos2map.asm"), out, sym], capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("pasmo: " + p.stdout + p.stderr)
    s = {x.split()[0]: int(x.split()[2].rstrip("H"), 16) for x in open(sym) if len(x.split()) > 2}
    code = open(out, "rb").read()
    table = rows(code[s["body"] - 0xC000:s["bodyend"] - 0xC000])
    data = b""
    for _, off, k in table:
        w, n = k.get("use", (None, 0))
        data += struct.pack("<BBBBHHHHBBB", (off is None) + 2 * bool(k.get("di")) + 4 * bool(k.get("all")), off or 0, k.get("A", 0), k.get("B", 0), k.get("DE", 0xD0E0),
                            k.get("HL", 0xA0B0), k.get("IX", 0x1111), k.get("IY", 0x5A5A), {None: 0, "A": 1, "IYH": 2, "INLINE": 3, "B": 4}[w], n, k.get("save", 0))
    body = code + data + b"\xFF"
    if 0xC000 + len(body) > 0xDC00:
        raise SystemExit(f"dos2map: the program ends at {0xC000 + len(body):04X}")
    return b"\xFE" + struct.pack("<HHH", 0xC000, 0xC000 + len(body) - 1, 0xC000) + body, s, table


DISK = 'after time 16 {diska {%(dsk)s}}\nafter time 21 {__key "BLOAD\\"A:DOS2MAP.BIN\\",R\\r"}'
RAM = 'after time 21 { set f [open {%(prog)s} rb]; debug write_block memory 0xC000 [read $f]; close $f; __key "DEFUSR=&HC000:A=USR(0)\\r" }'


def run(args):
    prog, s, table = build()
    td = tempfile.mkdtemp(prefix="dos2map_")
    img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
    fat12_add(img, "DOS2MAP", "BIN", prog)
    dsk, out, tcl = (os.path.join(td, x) for x in ("d.dsk", "o", "t.tcl"))
    open(dsk, "wb").write(img)
    open(dsk + ".prog", "wb").write(prog[7:])
    load = RAM % {"prog": dsk + ".prog"} if any(a.startswith("zerobas_MSX") and not a.endswith("_DISK") for a in args) else DISK % {"dsk": dsk}
    open(tcl, "w").write(omsx_repl.key_proc() + TCL % dict(s, out=out, load=load, reclen=s["recend"] - s["rec"]))
    p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), *args, "-command", "set renderer none", "-script", tcl]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=150)
    raw = open(out).read().splitlines() if os.path.exists(out) else []
    lines = []
    for (label, off, k), x in zip(table, raw):
        f = x.split(" ")
        if len(f) != 3 or x.startswith("TIMEOUT"):
            break
        b = bytes.fromhex(f[0])
        af, bc, de, hl, ix, iy, bc2, de2, hl2, iff, iaf, ibc, iiy, count = struct.unpack_from("<14H", b)
        if not lines:
            lines.append(f"variable table at {f[1]}, jump table at {f[2]}")
        given = {"BC": ibc, "DE": k.get("DE", 0xD0E0), "HL": k.get("HL", 0xA0B0), "IX": k.get("IX", 0x1111), "IY": iiy}
        now = {"BC": bc, "DE": de, "HL": hl, "IX": ix, "IY": iy}
        ch = [f"{n}={now[n]:04X}" for n in now if now[n] != given[n]]
        alt = "kept" if (bc2, de2, hl2) == (0xB1B1, 0xD1D1, 0x1A1A) else "lost"
        t = b[28:]
        ent = [t[i:i + 5] for i in (0, 8, 16)]
        ent = ent[:next((i for i, e in enumerate(ent) if not e[0]), 3)]
        tab = " ".join(f"[{e[0]:02X} {e[1]} {e[2]} {e[3]} {e[4]}]" for e in ent)
        lines.append(f"{label}: given A={iaf >> 8:02X} B={ibc >> 8:02X}, {'C' if af & 1 else 'NC'} A={af >> 8:02X}, changed {' '.join(ch) or 'nothing else'}"
                     + (f", {count} times before" if k.get("all") else "") + f"; interrupts {'off' if k.get('di') else 'on'} -> {'on' if iff & 4 else 'off'}, alternates {alt}, F={af & 255:02X}; table {tab}")
    if not raw or raw[-1] != "END":
        lines.append(f"NOT FINISHED after {len(lines)} of {len(table)} rows: {raw[-1][:500] if raw else ''} {p.stderr.decode(errors='replace')[-300:]}")
    return lines


def published(x, want):
    """What the specification promises of a row: no flags but carry, no registers it calls corrupted, no A with an error"""
    what, x = re.match(r"\w+", x)[0], re.sub(r", F=\w+", "", x)
    if what in ("ALL_SEG", "FRE_SEG"):          # BC is not kept: B is a result of ALL_SEG, without an error
        b = re.search(r"changed BC=(..)", x) or re.search(r" B=(\w\w)", x)
        x = re.sub(r"changed (nothing else|BC=\w+)", f"B={b[1]}" if ", NC " in x and what == "ALL_SEG" else "", x)
    if what in ("FRE_SEG", "WR_SEG") or ", C A=" in x:
        x = re.sub(r"(, N?C) A=\w+", r"\1", x)
    if what == "EXTBIO":
        x = re.sub(r" I[XY]=\w+", "", x).replace("changed;", "changed nothing else;")
    return re.sub(r", alternates \w+", "", x) if "alternates lost" in want else x


def main():
    if "--rom" in sys.argv or "--turbor" in sys.argv:
        tr = "--turbor" in sys.argv
        want = open(os.path.join(ROOT, "evidence", f"dos2k_map_{'231' if tr else ZB}.out")).read().splitlines()[1:]
        now = run(["-machine", "zerobas_MSXTR_JP_DISK"] if tr else ["-machine", "zerobas_MSX2_EU", "-cart", sys.argv[sys.argv.index("--rom") + 1], "-romtype", "MSXDOS2"])
        if tr:          # the table lies below what the disk driver takes, which is each machine's own
            at = [re.search(r"table at (\w+)", v[0]) for v in (want, now)]
            want, now = ([x.replace(m[1], "(table)") if m else x for x in v] for m, v in zip(at, (want, now)))
        pairs = [(published(w, w), published(n, w)) for w, n in itertools.zip_longest(want, now, fillvalue="")]
        bad = [f"-{w}\n+{n}" for w, n in pairs if w != n]
        print("\n".join(bad + [f"{len(pairs) - len(bad)} of {len(pairs)} lines as {'2.31' if tr else '2.20'}"]))
        return 1 if bad else 0
    record, bad = "--record" in sys.argv, 0
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for k, lines in zip(CASES, ex.map(run, CASES.values())):
            path = os.path.join(ROOT, "evidence", f"dos2k_map_{k}.out")
            if lines[-1].startswith("NOT FINISHED"):
                bad += 1
                print(f"{k}: {lines[-1]}")
            if record:
                open(path, "w").write(f"# command: python3 probes/dos2/dos2map.py --record; {' '.join(CASES[k])}; table = [slot, segments, free, system, user] per mapper\n" + "\n".join(lines) + "\n")
                print(f"{k}: {len(lines)} lines written")
                continue
            d = [x for x in difflib.unified_diff(open(path).read().splitlines()[1:], lines, "recorded", "now", lineterm="", n=0) if x[:2] != "@@"]
            bad += bool(d)
            print(f"{k}: " + ("the same as recorded" if not d else "\n".join(d)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
