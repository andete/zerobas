#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: runs our own cartridge and calls our own code; no reference byte is read or disassembled.
"""CALSLT and CALLF into page 0 of slots 0-1, 0-2 and 0-3 (probes/bios/xcals0.asm; what each record holds is in its header).

    python3 probes/bios/xcals0.py measure   the FS-A1WSX, the FS-A1GT and the FS-A1ST (evidence/AE_xcals0.out)
    python3 probes/bios/xcals0.py ours      C-BIOS's turbo R machine
    python3 probes/bios/xcals0.py check     the same against the recorded FS-A1GT

Each machine is a copy of its openMSX description, in a temporary data folder, with probes/bios/xcals0t.asm as a ROM in page 0
of the three subslots."""
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "probes", "bios"), os.path.join(ROOT, "tools")]
os.environ["ZEROBAS_REFCACHE"] = "0"
import probe_tmp                                      # noqa: E402,F401
import tempfile                                       # noqa: E402
import openmsx_paths as P                             # noqa: E402
import probe_refcache                                 # noqa: E402
import biosl_run as br                                # noqa: E402

RECORDED = os.path.join(ROOT, "evidence", "AE_xcals0.out")
REFS, OURS = ("Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "Panasonic_FS-A1ST"), ("zerobas_MSXTR_JP_DISK",)
CASES = [("CALSLT", 0x84, 0), ("CALSLT", 0x88, 0), ("CALSLT", 0x8C, 0), ("CALSLT IYL=C3 F=A5", 0x84, 0), ("CALSLT", 0x84, 1),
         ("CALSLT", 0x8C, 1), ("CALSLT", 0xF4, 0), ("CALLF", 0x84, 0), ("CALLF F=A5", 0x8C, 0), ("CALLF", 0x88, 1), ("CALSLT again", 0x84, 0),
         ("CALSLT", 0x80, 0), ("CALLF", 0x80, 0), ("CALSLT", 0x00, 0), ("CALSLT", 0x80, 1)]


def home(td, machines):
    share, user = os.path.join(td, "share"), P.find_user_share()
    os.makedirs(os.path.join(share, "machines"))
    if os.path.isdir(os.path.join(user, "systemroms")):
        os.symlink(os.path.join(user, "systemroms"), os.path.join(share, "systemroms"))
    if os.path.exists(os.path.join(user, ".filecache")):
        shutil.copyfile(os.path.join(user, ".filecache"), os.path.join(share, ".filecache"))
    raw = os.path.join(td, "t.rom")
    subprocess.run(["pasmo", "--bin", os.path.join(ROOT, "probes", "bios", "xcals0t.asm"), raw], check=True, stdout=subprocess.DEVNULL)
    body = open(raw, "rb").read()
    assert len(body) == 0x4000
    for n in (1, 2, 3):
        with open(os.path.join(td, f"t{n}.rom"), "wb") as f:
            f.write(body[:-1] + bytes([n]))
    for m in machines:
        tree = ET.parse(probe_refcache._machine_xml(m))
        slot0 = next(p for p in tree.iter("primary") if p.get("slot") == "0")
        for n in (1, 2, 3):
            sec = next((s for s in slot0.findall("secondary") if s.get("slot") == str(n)), None)
            if sec is None:
                sec = ET.SubElement(slot0, "secondary", slot=str(n))
            rom = ET.SubElement(sec, "ROM", id=f"target {n}")
            ET.SubElement(rom, "mem", base="0x0000", size="0x4000")
            ET.SubElement(ET.SubElement(rom, "rom"), "filename").text = os.path.join(td, f"t{n}.rom")
        with open(os.path.join(share, "machines", m + "_S0.xml"), "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" ?>\n<!DOCTYPE msxconfig SYSTEM \'msxconfig2.dtd\'>\n' + ET.tostring(tree.getroot(), encoding="unicode"))


def run(machines):
    asm = "probes/bios/xcals0.asm"
    with tempfile.TemporaryDirectory(prefix="xcals0_") as td:
        home(td, machines)
        os.environ["OPENMSX_HOME"], os.environ["OPENMSX_USER_DATA"] = td, os.path.join(td, "share")
        st = br.settings(open(os.path.join(ROOT, asm)).read())
        rom = br.build(asm, td)
        with ThreadPoolExecutor(3) as pool:
            got = list(pool.map(lambda m: br.run(m + "_S0", rom, st, td), machines))
    return {m: decode(g) for m, g in zip(machines, got)}


def decode(g):
    if not g or not g.get("CAP"):
        return ["NO READING"]
    b = bytes.fromhex(g["CAP"])
    out = [f"DONE {g.get('DONE')}; at the start $A8 {b[0]:02X}, $FCC1 {b[1]:02X}"]
    for k, (what, sid, ei) in enumerate(CASES):
        r = b[2 + 48 * k:50 + 48 * k]
        w = lambda i: r[i] | r[i + 1] << 8            # noqa: E731
        regs = lambda i: " ".join(f"{n}={w(i + 2 * j):04X}" for j, n in enumerate(("AF", "BC", "DE", "HL", "IX", "IY")))    # noqa: E731
        head = f"[{k}] {what} {sid:02X}{' EI' if ei else ''}: "
        out.append(head + ("in: " + f"0-{r[21]} A8={r[0]:02X} SEC={r[2]:02X} FCC5={r[20]:02X} IFF={r[1]} INT={min(r[22], 1)} SP-{w(3)} RET={w(18):04X} "
                           + regs(5) if r[17] == 1 else "the main ROM's RSLREG answered" if r[24] == r[35] else "neither ran"))
        out.append(f"      after: {regs(23)} A8={r[35]:02X} SEC={r[37]:02X} FCC5={r[38]:02X} IFF={r[36]} SP{w(39):+d}")
    return out


def main():
    what = sys.argv[1]
    got = run(REFS if what == "measure" else OURS)
    if what != "check":
        print(f"# command: python3 probes/bios/xcals0.py {what}")
        for m, lines in got.items():
            print(f"# {m}\n" + "\n".join(lines))
        return 0
    ref = re.search(r"^# Panasonic_FS-A1GT\n(.*?)(?=^# |\Z)", open(RECORDED).read(), re.M | re.S)[1].splitlines()
    mine = got[OURS[0]]
    bad = [(p, q) for p, q in zip(ref, mine) if p != q]
    n = len(bad) + abs(len(ref) - len(mine))
    print(f"  DIFF ({n} line(s)):" if n else f"  SAME ({len(CASES)} cases)")
    for p, q in bad:
        print(f"    ref  {p}\n    ours {q}")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
