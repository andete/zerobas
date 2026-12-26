#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long the published entries of the maths take, in Z80 clocks a call, next to our routines for the same job.

CLEAN-ROOM: our own loop in RAM calls entries the MSX2 Technical Handbook publishes (FRCINT, FRCDBL, FRCSNG, DECADD, DECMUL, DECDIV,
FIN) with operands of ours, and the emulated time is read when the loop writes to a cell. No ROM byte is read, nothing is stepped.

    python3 evidence/mathspeed_probe.py [MACHINE ...]      (default: Philips_VG_8020 zerobas_MSX1_EU)
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402

DAC, ARG, VALTYP, TEXT, MARK, N = 0xF7F6, 0xF847, 0xF663, 0xD800, 0xDFFF, 40
REF = {"int": 0x2F8A, "dbl": 0x303A, "sng": 0x2FB2, "add": 0x269A, "mul": 0x27E6, "div": 0x289F, "fin": 0x3299}
OUR = {"int": "fac_to_int_strict", "dbl": "fac_to_dbl", "sng": "fac_to_sng", "add": "fp_add", "mul": "fp_mul", "div": "fp_div", "fin": "val_read"}


def dbl(s):
    """The text of a number as the eight bytes of a double."""
    neg, s = s[0] == "-", s.lstrip("-")
    m, e = (s.split("E") + ["0"])[:2]
    w, f = (m.split(".") + [""])[:2]
    d, x = (w + f), len(w) + int(e)
    while d and d[0] == "0":
        d, x = d[1:], x - 1
    return bytes([(x + 64 | 128 * neg) if d else 0]) + bytes.fromhex(d.ljust(14, "0")[:14])


CASES = [("int", 8, v) for v in "0 3 -3 12 123.5 1234 12345 -32768 0.25".split()] + [("int", 4, v) for v in "7 32767".split()] + \
        [("dbl", 2, v) for v in (0, 5, 42, 100, 999, 1000, 10000, 32767, -7, -32768)] + [("sng", 2, v) for v in (5, 32767)] + \
        [("sng", 8, v) for v in "0.333333333333333 2 9.99999999".split()] + \
        [(o, 8, v) for o in ("add", "mul", "div") for v in ("1 3", "2.5 1.25", "3.14159265358979 2.71828182845904", "1 7", "100000 0.001", "9.99999999999999 9.99999999999999")] + \
        [("fin", 0, v) for v in "5 42 1234 32767 1.5 0.001 3.14159265358979 1E10 123456".split()]


EXPRS = ["SQR(X)", "SQR(2)", "X/Y", "X*Y", "X+Y", "X-Y", "1000-X", "X+1E-9", "X-3.141592", "1/3", "I/7", "I*3", "I+1", "X^2", "I^3", "I^4", "X^4", "X^15", "X^16", "X^-3", "X^.5", "I\\3", "I MOD 3", "SIN(X)", "LOG(X)", "EXP(Y)", "ATN(X)", "RND(1)", "INT(X)", 'VAL("5")', 'VAL("1.5")', "LEN(STR$(X))", "LEN(STR$(I))"]


def code(ours, sym):
    b, org = bytearray(), 0xE000

    def w(x):
        return bytes([x & 255, x >> 8 & 255])
    data = {}
    text = bytearray()
    b += b"\xF3"
    for i, (op, t, v) in enumerate(CASES):
        if op == "fin":
            data[i] = TEXT + len(text)
            text += str(v).encode() + b"\0"
        else:
            data[i] = TEXT + len(text)
            o = [bytes(2) + w(v & 0xFFFF) + bytes(4)] if t == 2 else [dbl(x) for x in v.split()]
            text += o[0] + bytes(8) + (o[1] if len(o) > 1 else bytes(8))
        b += b"\x01" + w(N * 256 + 0) + b"\x78\xB7" + b""
        b = b[:-2]
        b += b"\x3E" + bytes([i + 1]) + b"\x32" + w(MARK)
        top = org + len(b)
        b += b"\xC5"
        if op == "fin":
            b += b"\x21" + w(data[i]) + b"\x7E" + (b"" if ours else b"\xB7\x37")          # ld hl,text; ld a,(hl); a digit: CF
            if not ours:
                b = b[:-3] + b"\x2B\xCD" + w(0x4666)                                       # dec hl; CHRGTR
        else:
            for a, off, z in ((DAC, 0, 16), (ARG, 16, 8)):
                b += b"\x21" + w(data[i] + off) + b"\x11" + w(a) + b"\x01" + w(z) + b"\xED\xB0"
            b += b"\x3E" + bytes([t]) + b"\x32" + w(VALTYP)
            b += b"\xED\x5B" + w(DAC + 2) if ours and t == 2 else b""
        b += b"\xCD" + w(sym[OUR[op]] if ours else REF[op])
        b += b"\xC1\x10" + bytes([(top - (org + len(b) + 3)) & 255])
        b += b"\x3E\xFF\x32" + w(MARK)
    # an empty loop of the same shape is not taken off: the copying is the same on both sides and is about 700 clocks
    b += b"\x3E\x02\x32" + w(VALTYP) + b"\xFB\xC9"
    return bytes(b), bytes(text)


def one(m):
    ours, sym = m.startswith("zerobas"), {}
    if ours:
        for ln in open(os.path.join(HERE, "..", "build", "zerobas-main-eu.sym")):
            g = re.match(r"(\w+)\s+EQU\s+0([0-9A-F]{4})H", ln)
            if g:
                sym[g[1]] = int(g[2], 16)
    c, text = code(ours, sym)
    d = tempfile.mkdtemp()
    out = os.path.join(d, "o")

    def blk(a, b):
        return "".join("debug write memory %d %d;" % (a + i, x) for i, x in enumerate(b))
    s = ["set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false",
         "set f [open {%s} w]; fconfigure $f -buffering line" % out, omsx_repl.key_proc(),
         "after time 9 {%s%s debug set_watchpoint write_mem %d {} {puts $f \"$::wp_last_value [machine_info time]\"}}" % (blk(0xE000, c), blk(TEXT, text), MARK),
         'after time 10 {__key "CLEAR200,&HD7FF:DEFUSR=&HE000\\r"}', 'after time 11.5 {__key "A=USR(0)\\r"}', 'after time 18 {__key "P=%d:X=3.14159265358979\\r"}' % MARK, 'after time 19 {__key "Y=1.73205080756888\\r"}']
    for i, x in enumerate(EXPRS):
        s += ['after time %g {__key {POKEP,1:FORI=1TO10:}}' % (20.5 + 3 * i), 'after time %g {__key "A=%s:NEXT:POKEP,2\\r"}' % (21 + 3 * i, x.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$"))]
    s.append("after time %g {exit}" % (24 + 3 * len(EXPRS)))
    open(os.path.join(d, "t.tcl"), "w").write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", os.path.join(d, "t.tcl")]), capture_output=True, timeout=200)
    got, at, n = {}, None, 0
    for ln in open(out):
        v, t = ln.split()
        if at and at[0] == "end":
            if int(v) == 1:
                begin = float(t)
            else:
                got["x%d" % n] = round((float(t) - begin) * 3579545 / 10)
                n += 1
        elif int(v) == 255:
            got[at[0]] = round((float(t) - at[1]) * 3579545 / N)
            if at[0] == len(CASES) - 1:
                at = ("end",)
        else:
            at = int(v) - 1, float(t)
    return got


def main():
    ms = sys.argv[1:] or ["Philips_VG_8020", "zerobas_MSX1_EU"]
    print("# command: python3 evidence/mathspeed_probe.py " + " ".join(ms))
    print("# clocks a call, the loop and the copying of the operands (about 700; for `fin` about 60) included")
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(one, ms))
    print("%-5s %-34s " % ("", "") + " ".join("%18s" % m for m in ms))
    for i, (op, t, v) in enumerate(CASES):
        print("%-5s %-34s " % (op, {2: "integer ", 4: "single ", 8: "", 0: ""}[t] + str(v)) + " ".join("%18s" % g.get(i, "-") for g in got))
    print("# clocks for one pass of FOR I=1 TO 10:A=<expression>:NEXT; X=3.14159265358979, Y=1.73205080756888")
    for i, x in enumerate(EXPRS):
        print("%-40s " % x + " ".join("%18s" % g.get("x%d" % i, "-") for g in got))


if __name__ == "__main__":
    main()
