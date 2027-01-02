#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: our own cartridges in; the text screen, the published hooks' calls and the S1990's register 6 out. No ROM byte is read.
"""A cartridge that starts itself, with and without a disk: what the machine starts, which hooks are called and on which processor.

    python3 probes/start/stkeboot_probe.py --record      the originals' answers to evidence/stkeboot_probe.out
    python3 probes/start/stkeboot_probe.py --check       ours against them

A cartridge takes H.STKE in its INIT, or it has a BASIC program. The drive holds nothing, a disk with an AUTOEXEC.BAS, or one that starts
MSX-DOS; an original without a drive is one with SHIFT held at power-on, which keeps its disk ROM out. The hooks are those from the first H.RUNC to the first prompt, H.RUNC once where it comes twice in a row or more: a machine with
a disk ROM calls it for each start-up stage. On the turbo R `Z80` or `R800` at H.STKE goes with them."""
import os
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "probes/lib"))
import probe_tmp  # noqa: E402,F401 -- temporary files go to the shared folder
import msxrun  # noqa: E402

OUT = os.path.join(R, "evidence/stkeboot_probe.out")
# kind -> the originals, ours
KINDS = {"MSX1": (["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1"], "zerobas_MSX1_EU_DISK"),
         "MSX2": (["Philips_NMS_8250", "Sony_HB-F700P"], "zerobas_MSX2_EU_DISK"),
         "MSX2+": (["Panasonic_FS-A1WSX"], "zerobas_MSX2P_JP_DISK"),
         "turbo R": (["Panasonic_FS-A1GT", "Panasonic_FS-A1ST"], "zerobas_MSXTR_JP_DISK"),
         "MSX1, no drive": (["Philips_VG_8020"], "zerobas_MSX1_EU"),
         "MSX2, no drive": (["Philips_NMS_8250", "Sony_HB-F700P"], "zerobas_MSX2_EU"),
         "MSX2+, no drive": (["Panasonic_FS-A1WSX"], "zerobas_MSX2P_JP"),
         "turbo R, no drive": (["Panasonic_FS-A1GT", "Panasonic_FS-A1ST"], "zerobas_MSXTR_JP")}
SHIFT = "after time 0.5 { keymatrixdown 6 1 }\nafter time 12 { keymatrixup 6 1 }\n"     # keeps an original's own disk ROM out
HOOKS = {0xFECB: "RUNC", 0xFED0: "CLEA", 0xFED5: "LOPD", 0xFEDA: "STKE", 0xFF07: "READ", 0xFDDB: "PINL"}
TCL = """set ::hooks {}
set ::cpu {}
proc hook {n} {
  if {![llength $::hooks] && $n ne {RUNC}} { return }
  if {$n eq {PINL}} { set ::hooks_at_ok $::hooks }
  if {[machine_info time] > 2 && !($n eq {RUNC} && [lindex $::hooks end] eq {RUNC})} { lappend ::hooks $n }
  if {$n eq {STKE} && [lsearch [debug list] {S1990 regs}] >= 0} { set ::cpu [expr {[debug read {S1990 regs} 6] == 0x60 ? {Z80} : {R800}}] }
}
""" + "".join(f"debug set_bp {a} {{}} {{hook {n}}}\n" for a, n in HOOKS.items())


def cartridge(kind):
    b = bytearray(32768)
    b[:2] = b"AB"
    if kind == "H.STKE":
        b[2:4] = b"\x10\x40"
        b[16:22] = bytes([0x3E, 0x00, 0x32, 0xDA, 0xFE, 0xC9])      # INIT: LD A,0 / LD ($FEDA),A / RET: NOP and then the hook's own RET
    else:
        b[8:10] = b"\x10\x80"
        b[0x4010:0x401D] = b"\0\x1b\x80\x0a\0\x91\"HI\"\0\0\0"        # 10 PRINT"HI"
    return bytes(b)


def disk(kind):
    if kind == "MSX-DOS":
        return open(os.path.join(R, "build/zerobas-dos-720k.dsk"), "rb").read()
    return msxrun.disk({"AUTOEXEC.BAS": '10 PRINT "AUTOEXEC"\r\n'})


CASES = [(c, d) for c in ("H.STKE", "BASIC program") for d in ("nothing", "AUTOEXEC.BAS", "MSX-DOS")]


def look(job):
    machine, cart, dsk, drive = job
    with tempfile.TemporaryDirectory() as t:
        open(t + "/c.rom", "wb").write(cartridge(cart))
        more = {} if dsk == "nothing" else {"disks": {"a": disk(dsk)}}
        s = msxrun.session(machine, ["", "!mr_note \"[join $::hooks_at_ok { }] $::cpu\""], silent=6, limit=60, before=TCL if drive or machine.startswith("zerobas") else SHIFT + TCL, args=["-cart", t + "/c.rom"], **more)
    text = " ".join(s.screens[-1]) if s.screens else ""
    if not text:
        return "no prompt: " + s.messages.strip()[-200:]
    seen = [w for w, p in (("MSX-DOS", r"MSX-DOS"), ("the Disk BASIC line", r"Disk BASIC"), ("AUTOEXEC", r"AUTOEXEC"), ("the program", r"\bHI\b"), ("the title", r"BASIC version")) if re.search(p, text)]
    return f"{', '.join(seen) or 'nothing'} | {s.notes.strip()}"


def main():
    record = "--record" in sys.argv
    jobs = [(m, c, d, "no drive" not in k) for k, (refs, ours) in KINDS.items() for c, d in CASES if d == "nothing" or "no drive" not in k for m in (refs if record else [ours])]
    with ThreadPoolExecutor(7) as pool:
        got = dict(zip(jobs, pool.map(look, jobs)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/start/stkeboot_probe.py --record\n# kind, cartridge, in the drive, machine, what is on the screen at the first prompt | the hooks up to it\n")
            f.writelines(f"{k}\t{c}\t{d}\t{m}\t{got[m, c, d, 'no drive' not in k]}\n" for k, (refs, _) in KINDS.items() for c, d in CASES for m in refs if (m, c, d, "no drive" not in k) in got)
        return print(open(OUT).read())
    want = {}
    for line in open(OUT):
        if not line.startswith("#"):
            k, c, d, _, what = line.rstrip("\n").split("\t")
            want.setdefault((k, c, d), set()).add(what)
    bad = 0
    for (k, c, d), w in want.items():
        z = got[KINDS[k][1], c, d, "no drive" not in k]
        if {z} != w:
            bad += 1
            print(f"FAIL {k}, {c}, {d}: {z}; the originals: {sorted(w)}")
    print(f"{len(want) - bad} of {len(want)} starts as the originals")
    return bad and 1


if __name__ == "__main__":
    sys.exit(main())
