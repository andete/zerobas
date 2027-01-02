#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: runs our own cartridge; the kanji font is our own (font()), so no reference font is drawn or read.
"""KNJPRT in every screen mode, for every kind of code: probes/bios/spec/xknj2.asm's case table, machines and reading.

    python3 probes/bios/xknj2.py table      the probe's case table (the end of xknj2.asm)
    python3 probes/bios/xknj2.py measure    the three references, decoded (evidence/AE_xknj2_msx2.out)
    python3 probes/bios/xknj2.py ours       C-BIOS's three machines, decoded
    python3 probes/bios/xknj2.py check      C-BIOS's against the recorded references, in biosl_run's words

Every machine runs with the same kanji ROM: a copy of its openMSX description, in a temporary data folder, holds our
font in place of its own (or added, where it has none). Character n of the font has n's bits in its dots."""
import contextlib
import io
import os
import re
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import probe_tmp  # noqa: E402,F401 -- temporary files go to the shared folder
ASM = "probes/bios/spec/xknj2.asm"
RECORDED = os.path.join(ROOT, "evidence", "AE_xknj2_msx2.out")
REC = 224
SWEEP = 0xE300 - 0x8001     # its place in the capture
COLOURS = {5: (5, 4), 6: (1, 2), 7: (5, 4), 8: (0xA5, 0x4E)}


def cases():
    """mode (10-12: SCREEN 8 with R#25 := $18, $18, $08, as SCREEN 10-12 have it; 11 with MODE bit 5 set), flags (1: entered with EI), A, BC, LOGOPR, GRPACX, GRPACY, $F3F2, BAKCLR, ACPAGE"""
    out = []

    def add(mode, a=0, bc=0x3021, log=0, x=16, y=16, page=0, ei=0, col=None):
        f, b = col or COLOURS.get(mode, COLOURS[8])
        out.append((mode, ei, a, bc, log, x, y, f, b, page))
    for m, w in ((5, 256), (6, 512), (7, 512), (8, 256)):
        add(m)
        add(m, a=1)
        add(m, a=2)
        add(m, x=13, y=15)
        add(m, log=3)
        add(m, log=8)
        add(m, x=w - 8)
        add(m, y=250)
    for m in (10, 11, 12):
        for k in ({}, {"a": 1}, {"x": 13, "y": 15}, {"log": 3}):
            add(m, **k)
    for m in range(5):
        add(m)
    for bc in (0x2121, 0x217E, 0x2221, 0x287E, 0x2F21, 0x4F53, 0x4F7E, 0x5021, 0x5350, 0x7E7E, 0x7F21, 0x217F, 0x2180, 0x8021, 0xFFFF):
        add(5, bc=bc)
    for log in (1, 2, 4, 9, 12):
        add(5, log=log)
    add(5, page=1)
    add(8, page=1)
    add(5, ei=1)
    add(5, x=256 + 16)
    add(7, x=512 + 16)
    add(5, y=256 + 16)
    add(5, y=204)
    for kw in ({"x": 244}, {"x": 253}, {"x": 248, "y": 250}, {"x": 241}, {"x": 248, "a": 1}, {"x": 244, "a": 2}, {"x": 248, "y": 200},
               {"x": 255, "y": 196}, {"x": 247}):
        add(5, **kw)
    for kw in ({"x": 248, "y": 204}, {"x": 248, "y": 208}, {"x": 248, "y": 211}, {"x": 248, "y": 212}, {"y": 65528}, {"y": 65532},
               {"x": 248, "y": 65528}, {"x": 65528}, {"x": 65532}):
        add(5, **kw)
    add(7, x=500)
    add(8, x=252, a=1)
    for log in (1, 8, 2):
        add(10, log=log)
    add(10, x=248)
    add(10, page=1)
    add(12, log=8)
    return out


def table():
    out = ["; ---- CASES BEGIN (generated: python3 probes/bios/xknj2.py table) ----", "cases:"]
    for n, (m, ei, a, bc, log, x, y, f, b, pg) in enumerate(cases()):
        out.append(f"                db      {m}, {ei}, {a}\n                dw      ${bc:04X}\n                db      {log}\n"
                   f"                dw      {x}, {y}\n                db      ${f:02X}, ${b:02X}, {pg}   ; {n}")
    return "\n".join(out + ["                db      $EE", "; ---- CASES END ----"])


def font():
    """8192 characters of 32 bytes: bytes 0-3 n and its complement, the rest a mix of n and the byte's number."""
    b = bytearray()
    for n in range(8192):
        b += bytes([n & 255, n >> 8, ~n & 255, (~n >> 8) & 255] + [(n * 37 + (n >> 8) * 11 + i * 73) & 255 for i in range(4, 32)])
    return bytes(b)


def home(td, machines):
    """An openMSX home with the machines' descriptions changed to our font; the machines are named X_KFONT."""
    sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
    import openmsx_paths as P
    share, user = os.path.join(td, "share"), P.find_user_share()
    os.makedirs(os.path.join(share, "machines"))
    if os.path.isdir(os.path.join(user, "systemroms")):
        os.symlink(os.path.join(user, "systemroms"), os.path.join(share, "systemroms"))
    if os.path.exists(os.path.join(user, ".filecache")):
        shutil.copyfile(os.path.join(user, ".filecache"), os.path.join(share, ".filecache"))
    rom = os.path.join(td, "font.rom")
    with open(rom, "wb") as f:
        f.write(font())
    dev = (f'<Kanji id="Kanji ROM"><rom><filename>{rom}</filename></rom><io base="0xD8" num="4" type="O"/>'
           '<io base="0xD9" num="1" type="I"/><io base="0xDB" num="1" type="I"/></Kanji>')
    import probe_refcache
    for m in machines:
        s = open(probe_refcache._machine_xml(m), encoding="utf-8").read()
        s = re.sub(r"<Kanji .*?</Kanji>", "", s, flags=re.S)
        s, n = re.subn(r"<devices>", "<devices>" + dev, s, count=1)
        assert n == 1, m
        with open(os.path.join(share, "machines", m + "_KFONT.xml"), "w", encoding="utf-8") as f:
            f.write(s)


def run(side):
    """{row: (machine, the run's answers)}; side 0 the references, 1 C-BIOS"""
    os.environ["ZEROBAS_REFCACHE"] = "0"
    sys.path.insert(0, os.path.join(ROOT, "probes", "bios"))
    import biosl_run as br
    rows = ("msx2eu", "msx2jp", "msx2p")
    with tempfile.TemporaryDirectory(prefix="xknj2_") as td:
        home(td, [br.ROWS[r][side] for r in rows])
        os.environ["OPENMSX_HOME"] = td
        os.environ["OPENMSX_USER_DATA"] = os.path.join(td, "share")
        st = br.settings(open(os.path.join(ROOT, ASM)).read())
        rom = br.build(ASM, td)
        with ThreadPoolExecutor(3) as pool:
            got = list(pool.map(lambda r: br.run(br.ROWS[r][side] + "_KFONT", rom, st, td), rows))
    return {r: (br.ROWS[r][side], g) for r, g in zip(rows, got)}


def decode(cap):
    b = bytes.fromhex(cap) + bytes(REC + 0x600)
    out = []
    for k, c in enumerate(cases()[:b[1]]):
        r = b[2 + REC * k:2 + REC * (k + 1)]
        m, ei, a, bc, log, x, y, f, bg, pg = c
        head = (f"[{k}] SCREEN {m} A={a} BC={bc:04X} LOGOPR={log} at ({x},{y})" + (f" page {pg}" if pg else "")
                + (" EI" if ei else ""))
        if r[1]:
            out.append(head + ": not run (no such mode here)")
            continue
        w = [r[i] | r[i + 1] << 8 for i in range(2, 32, 2)]
        n = w[9]
        out.append(f"{head}: AF={w[0]:04X} BC={w[1]:04X} DE={w[2]:04X} HL={w[3]:04X} IFF={w[4] & 1} GRPACX={w[5]} GRPACY={w[6]} "
                   f"GXPOS={w[7]} GYPOS={w[8]}; {n} bytes changed"
                   + (f", first ${w[10]:04X} last ${w[11]:04X} (banks {w[12] & 255}-{w[12] >> 8}) sums {w[13]:04X} {w[14]:04X}: "
                      f"{r[32:32 + min(n, REC - 32)].hex()}" if n else ""))
    cells = (0x20, 0x21, 0x22, 0x40, 0x5F, 0x60, 0x7E, 0x7F)
    for i, row in enumerate(range(0x20, 0x80)):
        v = [b[SWEEP + 2 * (8 * i + k)] | b[SWEEP + 1 + 2 * (8 * i + k)] << 8 for k in range(8)]
        out.append(f"row ${row:02X}: " + " ".join(f"{c:02X}:" + ("----" if n == 0xFFFF else f"{n:04X}") for c, n in zip(cells, v)))
    return out


def report(side):
    out = {}
    for row, (m, g) in run(side).items():
        out[row] = (m, decode(g["CAP"]) if g and g.get("DONE") == "165" else None, g and g.get("DONE"))
    return out


def main():
    what = sys.argv[1]
    if what == "table":
        print(table())
    elif what in ("measure", "ours"):
        print(f"# command: python3 probes/bios/xknj2.py {what}")
        for row, (m, lines, done) in report(what == "ours").items():
            print(f"# {row} {m}")
            print("\n".join(lines) if lines else f"NO READING (DONE {done})")
    elif what == "check":
        ref = {m[1]: m[2].splitlines() for m in re.finditer(r"^# (msx2\w+) \S+\n(.*?)(?=^# |\Z)", open(RECORDED).read(), re.M | re.S)}
        for row, (m, lines, done) in report(1).items():
            print(f"===== {ASM} {row}: recorded vs {m} =====")
            if lines is None:
                print(f"  NO READING: DONE never set on ours (ref 165, ours {done})")
                continue
            bad = [(p, q) for p, q in zip(ref[row], lines) if p != q]
            n = len(bad) + abs(len(ref[row]) - len(lines))
            print(f"  DIFF ({n} unexcused case(s)):" if n else f"  SAME ({len(lines)} cases)")
            for p, q in bad:
                print(f"    ref  {p[:300]}\n    ours {q[:300]}")


if __name__ == "__main__":
    main()
