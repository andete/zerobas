#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: runs our own probe cartridges on the FS-A1GT and on C-BIOS built from this tree; compares the capture
# bytes the probes write to RAM. No reference ROM byte is read.
"""msxtr-acceptance: C-BIOS's turbo R calls (zerobas_CBIOS_MSXTR_JP_DISK) against the Panasonic FS-A1GT.

The CPU probes record timings, the slot RAM sits in and cells the timer interrupt writes, so their captures never agree
byte for byte. This gate compares the fields the pages in docs/turbor specify and names each that differs:
  xchgcpu, xchgcpu2  CHGCPU: every register, F, I and the interrupt state after the call; the S1990's registers; ports $A7,
                     $E4 and $E5 as written, in order; which work-area cells change; GETCPU afterwards
  xgetcpu, xgetcpu2  GETCPU: the same register file, register 6 and $FCB1 after the call
  xf4port, xrdres    port $F4, RDRES, WRRES
  xinp1              GTPDL's four cases (60-63)
  xtap1-5, b7tape    the cassette calls, stubs on a turbo R; F's undocumented bits 5 and 3 are left out
then starts our machine without a cartridge: it must end on the R800 in DRAM mode with $FCB1 = $80, as the FS-A1GT does
(evidence/AE_xtrboot_tr.out), and start zerobas-dos from a disk to its prompt.

    python3 probes/bios/msxtr_acceptance.py [--selftest]

Exit: 0 all as specified; 1 a field differs; 2 no reading.
"""
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for d in ("probes/lib", "tools"):
    sys.path.insert(0, os.path.join(REPO, d))
import omsx_preflight  # noqa: E402
import openmsx_paths  # noqa: E402
import probe_tmp  # noqa: E402,F401

MACHINE = "zerobas_CBIOS_MSXTR_JP_DISK"
DISK = os.path.join(REPO, "build", "zerobas-dos-720k.dsk")
TIMER_CELLS = {0xF3F6, 0xF3F7, 0xFC9E, 0xFC9F, 0xFCA2, 0xFCA3}      # SCNCNT, REPCNT, JIFFY, INTCNT


def chgcpu(cap, i):
    a = cap[16 + 0xC0 * i:16 + 0xC0 * (i + 1)]
    n = min(a[98], 20)
    f = {f"+{o}": a[o] for o in (*range(0, 8), *range(9, 34), *range(49, 68), *range(74, 98))}
    f["cells"] = sorted({a[99 + 4 * k] | a[100 + 4 * k] << 8 for k in range(n)} - TIMER_CELLS)
    return f


def getcpu(cap, i):
    a = cap[16 + 64 * i:16 + 64 * (i + 1)]
    # after a direct write to the S1990 (value of flags bit 2) the CPU that resumes keeps its own I: not compared
    skip = range(10, 14) if a[4] & 4 or i > 17 else ()
    return {f"+{o}": a[o] for o in (*range(0, 8), *range(9, 36)) if o not in skip}


def plain(first, last, skip=lambda a: False, mask=0xFF):
    return lambda cap, i: {f"${a:04X}": cap[a - first[0]] & mask for a in range(first[1], last + 1) if not skip(a)}


def tape(*port_c):
    # port_c: the offsets that hold port C, whose low four bits are the key row the last scan left
    return lambda cap, i: {f"+{o}": b & (0xF0 if o in port_c else 0xD7) for o, b in enumerate(cap)}


# probe -> (cases, fields of one case)
PROBES = {
    "spec/xchgcpu": (40, chgcpu), "spec/xchgcpu2": (15, chgcpu),
    "spec/xgetcpu": (19, getcpu), "spec/xgetcpu2": (9, getcpu),
    "spec/xf4port": (1, plain((0xC001, 0xC001), 0xC015)),
    "spec/xrdres": (1, plain((0xC001, 0xC001), 0xC1F0, lambda a: a % 0x20 == 0x15)),   # ($FFFF): the RAM's subslot
    "spec/xinp1": (4, lambda cap, i: {f"+{o}": cap[1 + 0x30 * (60 + i) + o] for o in range(16)}),
    "spec/xtap1": (1, tape(0x59, 0xB0, 0xC1, 0xCB)), "spec/xtap2": (1, tape(0x59)), "spec/xtap3": (1, tape()),
    "spec/xtap4": (1, tape()), "spec/xtap5": (1, tape()), "biosl/b7tape": (1, tape()),
}

BOOT = r'''set throttle off
set o [open {@OUT@} w]
proc scr {} { set b [expr {[debug read memory 0xF922]+256*[debug read memory 0xF923]}]; set s ""
 for {set i 0} {$i<960} {incr i} {set c [debug read VRAM [expr {$b+$i}]]; append s [expr {$c>31&&$c<127?[format %c $c]:" "}]}
 return [regsub -all { +} $s " "] }
after time 14 { type_via_keybuf "\r" }
after time 22 { puts $::o "[get_active_cpu] [debug read {S1990 regs} 6] [debug read memory 0xFCB1] [scr]"; close $::o; exit }
'''


def boot(disk):
    td = tempfile.mkdtemp(prefix="msxtr_")
    try:
        out, tcl = os.path.join(td, "out"), os.path.join(td, "s.tcl")
        with open(tcl, "w") as f:
            f.write(BOOT.replace("@OUT@", out))
        os.makedirs(os.path.join(td, "home"))
        cmd = [omsx_preflight.find_omsx(), "-machine", MACHINE]
        if disk:
            cmd += ["-diska", shutil.copy(DISK, td)]
        cmd += ["-command", "set renderer none; set sound_driver null", "-script", tcl]
        env = dict(os.environ, OPENMSX_HOME=os.path.join(td, "home"), OPENMSX_USER_DATA=str(openmsx_paths.find_user_share()))
        subprocess.run(omsx_preflight.guarded(cmd), env=env, capture_output=True, text=True, timeout=300)
        return open(out).read().strip() if os.path.exists(out) else ""
    finally:
        shutil.rmtree(td, ignore_errors=True)


def captures(probe):
    env = dict(os.environ)
    env.setdefault("ZEROBAS_RECORDED", "replay")
    env.setdefault("ZEROBAS_REFCACHE", "refs")
    p = subprocess.run([sys.executable, "-u", "probes/bios/biosl_run.py", f"probes/bios/{probe}.asm", "--row", "msxtr"],
                       cwd=REPO, env=env, capture_output=True, text=True, timeout=900)
    text = p.stdout + p.stderr
    caps = [re.search(rf"CAP {w}: (\w+)", text) for w in ("ref ", "ours")]
    if "NO READING" in text or (None in caps and not re.search(r"^  SAME \(", text, re.M)):
        return None, text
    if None in caps:
        return (b"", b""), text                 # byte-identical: the runner prints no capture
    return tuple(bytes.fromhex(m.group(1)).ljust(0x2000, b"\0") for m in caps), text


def compare(probe, caps):
    cases, fields = PROBES[probe]
    bad = []
    if caps == (b"", b""):
        return bad
    for i in range(cases):
        r, z = (fields(c, i) for c in caps)
        bad += [f"case {i} {k}: FS-A1GT {r[k]}, ours {z[k]}" for k in r if r[k] != z[k]]
    return bad


def selftest():
    """a changed byte in a compared field is reported, one in a field left out is not"""
    base = bytes(0x2000)
    ok = True
    for probe, off, want in (("spec/xchgcpu", 16 + 0xC0 * 3 + 33, True), ("spec/xchgcpu", 16 + 0xC0 * 3 + 70, False),
                             ("spec/xgetcpu", 16 + 64 * 2 + 32, True), ("spec/xgetcpu", 16 + 64 * 2 + 37, False),
                             ("spec/xinp1", 1 + 0x30 * 61 + 3, True), ("spec/xf4port", 2, True)):
        changed = bytearray(base)
        changed[off] ^= 0x41
        got = bool(compare(probe, (base, bytes(changed))))
        ok &= got == want
    print(f"msxtr selftest: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()
    worst = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        boots = [pool.submit(boot, d) for d in (False, True)]
        for probe, (caps, text) in zip(PROBES, pool.map(captures, PROBES)):
            if caps is None:
                print(f"NO READING {probe}\n" + "\n".join("    | " + ln[:200] for ln in text.splitlines()[-6:]))
                worst = 2
                continue
            bad = compare(probe, caps)
            print(f"{'FAIL' if bad else 'ok  '} {probe}: {PROBES[probe][0]} case(s)" + "".join("\n     " + b for b in bad[:12]))
            worst = max(worst, 1 if bad else 0)
        for name, job, want in (("start-up without a disk", boots[0], "No cartridge found"),
                                ("zerobas-dos from a disk", boots[1], "A>")):
            got = job.result()
            ok = got.startswith("r800 0 128 ") and want in got
            print(f"{'ok  ' if ok else 'FAIL'} {name}: R800 in DRAM mode, $FCB1 $80, {want!r}" + ("" if ok else f"\n     got {got[:300]!r}"))
            worst = max(worst, 0 if ok else 1)
    print(f"msxtr: {('PASS', 'FAIL', 'NO READING')[worst]}")
    return worst


if __name__ == "__main__":
    sys.exit(main())
