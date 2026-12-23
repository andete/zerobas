#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long the MSX2 drawing and copying calls take, per machine.

    python3 probes/bios/msx2_speed.py [MACHINE ...] [--dir NAME=C-BIOS-CHECKOUT ...] [--only TEXT]

Without machines: the Philips NMS 8250, the Sony HB-F900 and our copy of C-BIOS. --dir adds a C-BIOS built elsewhere
(its derived/bin), as machine NAME. A cartridge of our own makes the calls from H.STKE, after the disk ROM has started;
openMSX notes the emulated time at the cartridge's own labels: before the call, after it, and when the VDP is ready.
Prints Z80 cycles (3,579,545 a second), the timer interrupts included, up to the return and up to the VDP being ready.

CLEAN-ROOM: own code. Only times at our own labels are read, never a byte of a machine's ROM.
"""
import argparse
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "tools")]
import probe_tmp                        # noqa: E402,F401 -- sets tempfile.tempdir
import omsx_preflight                   # noqa: E402

PASMO = os.environ.get("PASMO", "pasmo")
OURS = "zerobas_CBIOS_MSX2_EU_DISK"
CPU = 3579545
SX, SY, DX, DY, NX, NY, CDUMMY, ARG, LOP = 0xF562, 0xF564, 0xF566, 0xF568, 0xF56A, 0xF56C, 0xF56E, 0xF56F, 0xF570
DATA, NAME = 0xA000, 0x9E00
BLOCK = {SX: 0, SY: 0, DX: 0, DY: 0, NX: 256, NY: 40}
DOTS = 256 * 40


def cases():
    """(name, screen mode, cells to set, code, units, unit)"""
    def sub(entry):
        return f" ld hl,{SX}\n ld ix,{entry}\n call 015Fh\n"
    out = []
    for m in (5, 6, 7, 8):
        for name, call in (("GRPPRT sub", " ld ix,0089h\n call 015Fh\n"), ("GRPPRT main", " call 008Dh\n")):
            out.append((name, m, {0xFCB7: 0, 0xFCB9: 0}, " ld b,32\nL: push bc\n ld a,'A'\n" + call + " pop bc\n djnz L\n",
                        32, "char"))
    for m in range(9):
        out.append(("CLS main", m, {}, " xor a\n call 00C3h\n", 1, "call"))
    for m in range(5, 9):
        out.append(("CLS sub", m, {}, " ld ix,0115h\n call 015Fh\n", 1, "call"))
    for m in (5, 6, 7, 8):
        out.append(("BLTVV", m, {**BLOCK, DY: 100}, sub(0x191), DOTS, "dot"))
        out.append(("BLTMV", m, {**BLOCK, DX: DATA}, sub(0x199), DOTS, "dot"))
        out.append(("BLTVM", m, {**BLOCK, SX: DATA}, sub(0x195), DOTS, "dot"))
    for m in (5, 8):
        out.append(("BLTDV", m, {**BLOCK, DX: NAME}, sub(0x1A1), DOTS, "dot"))
        out.append(("BLTVD", m, {**BLOCK, SX: NAME}, sub(0x19D), DOTS, "dot"))
    out.append(("BLTDM", 5, {SX: DATA, SY: DATA + 10239, DX: NAME}, sub(0x1A9), 10240, "byte"))
    out.append(("BLTMD", 5, {SX: NAME, DX: DATA, DY: DATA + 10239}, sub(0x1A5), 10240, "byte"))
    return out


def cartridge(path, todo):
    src = [""" org 4000h
 db "AB"
 dw start,0,0,0,0,0,0
start: in a,(0A8h)
 rrca
 rrca
 and 3
 ld (0FEDBh),a
 ld a,0F7h
 ld (0FEDAh),a
 ld hl,go
 ld (0FEDCh),hl
 ld a,0C9h
 ld (0FEDEh),a
 ret
go: ld a,(0F37Dh)
 cp 0C3h
 ret nz
 di
 ld a,0C9h
 ld (0FEDAh),a
 ld sp,8FF0h
 ld a,(0FCC1h)
 ld c,a
 in a,(0A8h)
 xor c
 and 3
 ld a,c
 ld h,0
 call nz,0024h
 ld hl,name
 ld de,%d
 ld bc,8
 ldir
""" % NAME]
    for i, (name, mode, cells, code, _, _) in enumerate(todo):
        src.append(f" ld a,{mode}\n call 005Fh\n xor a\n ld ({ARG}),a\n ld ({LOP}),a\n ld (0FB02h),a\n")
        if name == "BLTVM":
            src.append(f" ld hl,256\n ld ({DATA}),hl\n ld hl,40\n ld ({DATA + 2}),hl\n")
        src += [f" ld hl,{v}\n ld ({a}),hl\n" for a, v in cells.items()]
        src.append(f" call ready\n ei\n halt\n call t0\n{code.replace('L', f'lp{i}')} call t1\n call ready\n call t2\n")
    src.append("""done: jr done
t0: ret
t1: ret
t2: ret
; until the VDP has finished its command
ready: di
 ld a,2
 out (99h),a
 ld a,8Fh
 out (99h),a
 in a,(99h)
 push af
 xor a
 out (99h),a
 ld a,8Fh
 out (99h),a
 pop af
 ei
 rra
 jr c,ready
 ret
name: db 34,"T.PIC",34,0
 ds 8000h-$,255
""")
    with open(path + ".asm", "w") as f:
        f.write("".join(src))
    r = subprocess.run([PASMO, path + ".asm", path + ".rom", path + ".sym"], capture_output=True, text=True)
    if r.returncode:
        sys.exit("INSTRUMENT FAULT: the cartridge does not assemble\n" + r.stdout[-400:] + r.stderr[-400:])
    return {m[1].lower(): int(m[2], 16) for m in re.finditer(r"^(\w+)\s+EQU\s+0?([0-9A-F]+)H", open(path + ".sym").read(), re.M | re.I)}


def run(tmp, rom, sym, machine, count):
    td = tempfile.mkdtemp(dir=tmp)
    disk, out, tcl = (os.path.join(td, n) for n in ("d.dsk", "out", "s.tcl"))
    shutil.copy(os.path.join(tmp, "boot.dsk"), disk)
    here = "[lindex [get_selected_slot 1] 0] == 1"
    with open(tcl, "w") as f:
        f.write("set renderer none; set sound_driver null; set throttle off; set power on\n"
                f"set o [open {{{out}}} w]\n"
                + "".join(f"debug set_bp {sym[t]} {{{here}}} {{puts $o \"{t} [machine_info time]\"; flush $o}}\n"
                          for t in ("t0", "t1", "t2"))
                + "debug set_bp 0xFD9F {} {puts $o \"int [machine_info time]\"}\n"
                + f"debug set_bp {sym['done']} {{{here}}} {{close $o; exit}}\nafter time 240 {{exit}}\n")
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-carta", rom, "-diska", disk, "-script", tcl]),
                   capture_output=True, timeout=300)
    got = [ln.split() for ln in open(out)] if os.path.exists(out) else []
    rows, now, last, gap = [], [], 0, 0
    for what, t in ((x[0], float(x[1])) for x in got):
        if what == "int":
            gap = max(gap, t - last) if len(now) == 1 else gap
            last = t
            continue
        now = [] if what == "t0" else now
        gap = 0 if what == "t0" else gap
        now.append(t)
        if what == "t2":
            rows.append((now, gap))
    return rows + [None] * (count - len(rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("machines", nargs="*")
    ap.add_argument("--dir", action="append", default=[])
    ap.add_argument("--only")
    ap.add_argument("--gaps", action="store_true", help="also the longest time between two timer interrupts in the call")
    a = ap.parse_args()
    todo = [c for c in cases() if not a.only or a.only in c[0]]
    tmp = tempfile.mkdtemp(prefix="msx2speed_")
    machines = a.machines or ["Philips_NMS_8250", "Sony_HB-F900", OURS]
    if a.dir:                                               # machines of our own making, in a user folder of their own
        share = os.path.join(tmp, "user", "machines")
        os.makedirs(share)
        base = open(omsx_preflight.machine_xml(OURS)).read()
        for spec in a.dir:
            name, where = spec.split("=", 1)
            text, n = re.subn(r"<filename>[^<]*?(cbios_(?:main_msx2_eu|logo_msx2|sub)\.rom)",
                              lambda m: f"<filename>{os.path.abspath(where)}/derived/bin/{m[1]}", base)
            if n != 3:
                sys.exit(f"INSTRUMENT FAULT: {OURS} names {n} C-BIOS ROMs, not 3")
            open(os.path.join(share, name + ".xml"), "w").write(text)
        home = os.path.expanduser("~/.openMSX/share")
        for m in {OURS, *machines}:
            p = omsx_preflight.machine_xml(m)
            if p and p.startswith(home):
                shutil.copy(p, share)
        if os.path.isdir(os.path.join(home, "systemroms")):
            os.symlink(os.path.join(home, "systemroms"), os.path.join(tmp, "user", "systemroms"))
        os.environ["OPENMSX_USER_DATA"] = os.path.join(tmp, "user")
        machines += [s.split("=", 1)[0] for s in a.dir]
    rom = os.path.join(tmp, "cart")
    # its boot sector calls H.STKE once the disk ROM is ready: on C-BIOS nothing else does
    subprocess.run([sys.executable, os.path.join(ROOT, "evidence", "xsubbltd.py"), "mkdsk", os.path.join(tmp, "boot.dsk")],
                   check=True, capture_output=True)
    sym = cartridge(rom, todo)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        res = dict(zip(machines, pool.map(lambda m: run(tmp, rom + ".rom", sym, m, len(todo)), machines)))
    print("cycles up to the return / up to the VDP being ready")
    print(f"{'call':12}{'screen':>7} {'per':5}" + "".join(f"{m[:26]:>28}" for m in machines))
    bad = 0
    for i, (name, mode, _, _, units, unit) in enumerate(todo):
        line = f"{name:12}{mode:>7} {unit:5}"
        for m in machines:
            r, gap = res[m][i] or (None, 0)
            bad += r is None
            line += f"{'no reading' if r is None else ' / '.join(f'{(t - r[0]) * CPU / units:,.0f}' for t in r[1:]):>28}"
            if a.gaps and r:
                line += f" {gap * 1000:5.1f} ms"
        print(line)
    shutil.rmtree(tmp, ignore_errors=True)
    return 2 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
