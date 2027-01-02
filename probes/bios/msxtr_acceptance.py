#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: runs our own probe cartridges on the FS-A1GT and on C-BIOS built from this tree; compares the capture
# bytes the probes write to RAM. No reference ROM byte is read.
"""msxtr-acceptance: C-BIOS's turbo R calls (zerobas_MSXTR_JP_DISK) against the Panasonic FS-A1GT.

The CPU probes record timings, the slot RAM sits in and cells the timer interrupt writes, so their captures never agree
byte for byte. This gate compares the fields the pages in docs/turbor specify and names each that differs:
  xchgcpu, xchgcpu2  CHGCPU: every register, F, I and the interrupt state after the call; the S1990's registers; ports $A7,
                     $E4 and $E5 as written, in order; which work-area cells change; GETCPU afterwards
  xgetcpu, xgetcpu2  GETCPU: the same register file, register 6 and $FCB1 after the call
  xf4port, xrdres    port $F4, RDRES, WRRES
  xinp1              GTPDL's four cases (60-63)
  xpcmply, xpcmply2, xpcmcmp   PCMPLY: HL, DE, BC, AF, the interrupt state, the CPU, every sample sent to port $A4, the
                     writes to $A5, $E4, $E5 and $A7, the work-area cells that change, and how long it plays
  xpcmstop, xpcmmid, xpcmmid2  PCMPLY ended by STOP, held from before the call or pressed while it plays
  xpcmrec, xpcmrec2  PCMREC with nothing plugged in: the same fields and the bytes stored in RAM and VRAM
  xpcmwav*           PCMREC with a known input: the values stored, the threshold, the code for silence
  xtap1-5, b7tape    the cassette calls, stubs on a turbo R; F's undocumented bits 5 and 3 are left out
then starts our machine without a cartridge: it must end on the R800 in DRAM mode with $FCB1 = $80, as the FS-A1GT does
(evidence/AE_xtrboot_tr.out); and starts zerobas-dos from a disk to its prompt, on the Z80, as the FS-A1GT does.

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

MACHINE = "zerobas_MSXTR_JP_DISK"
DISK = os.path.join(REPO, "build", "zerobas-dos-720k.dsk")
# the PCM inputs, built on each run; under the probes' temp root, where a recording's key holds a file's content, not its path
WAVS = os.path.join(tempfile.gettempdir(), f"pcmwav_{os.getpid()}")
TIMER_CELLS = {0xF3F6, 0xF3F7, 0xFC9E, 0xFC9F, 0xFCA2, 0xFCA3}      # SCNCNT, REPCNT, JIFFY, INTCNT


def iff(b, o):
    """interrupts on: LD A,I run twice, its flags at o and o + 2. It says off when an interrupt comes in at that very moment, so one
    `on` is enough"""
    return (b[o] | b[o + 2]) & 4


def chgcpu(cap, i):
    a = cap[16 + 0xC0 * i:16 + 0xC0 * (i + 1)]
    n = min(a[98], 20)
    f = {f"+{o}": a[o] & (0xFB if o in (10, 12) else 0xFF) for o in (*range(0, 8), *range(9, 34), *range(49, 68), *range(74, 98))}
    f["ei"] = iff(a, 10)
    f["cells"] = sorted({a[99 + 4 * k] | a[100 + 4 * k] << 8 for k in range(n)} - TIMER_CELLS)
    return f


def getcpu(cap, i):
    a = cap[16 + 64 * i:16 + 64 * (i + 1)]
    # after a direct write to the S1990 (value of flags bit 2) the CPU that resumes keeps its own I: not compared
    skip = range(10, 14) if a[4] & 4 or i > 17 else ()
    f = {f"+{o}": a[o] & (0xFB if o in (10, 12) else 0xFF) for o in (*range(0, 8), *range(9, 36)) if o not in skip}
    if not skip:
        f["ei"] = iff(a, 10)
    return f


def plain(first, last, skip=lambda a: False, mask=0xFF):
    return lambda cap, i: {f"${a:04X}": cap[a - first[0]] & mask for a in range(first[1], last + 1) if not skip(a)}


def tape(*port_c):
    # port_c: the offsets that hold port C, whose low four bits are the key row the last scan left
    return lambda cap, i: {f"+{o}": b & (0xF0 if o in port_c else 0xD7) for o, b in enumerate(cap)}


def le(b, o, n=2):
    return int.from_bytes(b[o:o + n], "little")


def regs(b, o, fmask=0xFF):
    """HL, DE, BC, AF and the interrupt state of a register dump at o; the calls leave the others undefined"""
    return {"hl": le(b, o + 18), "de": le(b, o + 20), "bc": le(b, o + 22), "a": b[o + 25], "f": b[o + 24] & fmask,
            "ei": iff(b, o + 2)}


def logs(b, *spec):
    """port logs: (name, count, its offset, the log's offset, the bytes kept)"""
    return {k: (n, bytes(b[o:o + min(n, keep)]).hex()) for k, n, o, keep in spec}


def pcmply(cap, i):
    b = cap[16 + 0x200 * i:16 + 0x200 * (i + 1)]
    f = {"case": b[0], "cpu": (b[34], b[39]), "r6": (b[5], b[44]), "getcpu": b[45], "a5": b[47], "fcb1": b[48], "a7": b[49]}
    f.update(regs(b, 8))
    f.update(logs(b, ("$A4", le(b, 56), 190, 322), ("$A5", le(b, 58), 110, 32), ("$E4", b[105], 142, 16),
                  ("$E5", b[106], 158, 16), ("$A7", b[107], 174, 16)))
    f["cells"] = sorted(le(b, 61 + 4 * k) for k in range(min(b[60], 11)))
    f["us"] = le(b, 40, 4) - le(b, 35, 4)
    if i == 33:                                 # E = $FE: no such VRAM address
        del f["$A4"]
    return f


def pcmcase(cap, i):
    b = cap[16 + 0x100 * i:16 + 0x100 * (i + 1)]
    f = {"case": b[0], "cpu": (b[12], b[17]), "r6": (b[10], b[52]), "a5": b[54], "buffer": bytes(b[98:146]).hex()}
    f.update(regs(b, 22))
    f.update(logs(b, ("$A4", le(b, 48), 146, 64), ("$A5", le(b, 50), 58, 16), ("$E4", b[55], 74, 8),
                  ("$E5", b[56], 82, 8), ("$A7", b[57], 90, 8)))
    return f


def pcmcmp(cap, i):
    b = cap[16 + 0x400 * i:16 + 0x400 * (i + 1)]
    f = {"hl": le(b, 32), "bc": le(b, 34), "a": b[37], "f": b[36] & 0xD7, "us": le(b, 24, 4) - le(b, 19, 4)}
    f.update(logs(b, ("$A4", le(b, 28), 80, 944), ("$A5", le(b, 30), 64, 16)))
    return f


def pcmmid(total):
    """STOP pressed while it plays: how far it got depends on when the key came, but the bytes add up"""
    return lambda cap, i: {"af": le(cap, 10), "cpu": (cap[0], cap[5]), "r6": cap[18], "stopped": 0 < (le(cap, 16) & 0x3FFF) < total,
                           "bytes": (le(cap, 16) & 0x3FFF) + le(cap, 12) + (cap[14 + 1] << 16)}


def recording(*cases):
    """PCMREC with a known input. How many samples a level lasts depends on the rate, where our recording differs, and
    where in the input a call starts on when it is made; the sequence of levels does not.
    cases: (address, length, what to compare)"""
    def fields(cap, i):
        at, n, what = cases[i]
        b = cap[at - 0x8001:at - 0x8001 + n]
        levels = [x for j, x in enumerate(b) if j == 0 or x != b[j - 1]]
        if what == "first":                     # the sample that crossed the threshold
            return {"first": b[0]}
        if what == "steps":                     # a staircase of 8 a step from $00, which is stored as $01
            return {"not a step": sorted(set(b) - {1, *range(8, 256, 8)}), "$00 as $01": 1 in b}
        if what == "code":                      # a run of silence is $00 and its length, 2-255 or 0; one sample is $80
            j, raw, lengths = 0, 0, []
            while j < n - 1:
                if b[j] == 0:
                    lengths.append(b[j + 1])
                    j += 1
                else:
                    raw += b[j] == b[j + 1] == 0x80
                j += 1
            return {"raw silence": raw, "length 1": 1 in lengths, "runs": len(lengths) > 9, "256": 0 in lengths}
        return {"levels": bytes(levels[:what]).hex(" ")}
    return fields


def same(key, r, z):
    # a play's length: within 1 % and the fixed cost of a call (up to 0.5 ms)
    return abs(r - z) <= 500 + r // 100 if key == "us" else r == z


# probe -> (cases, fields of one case)
PROBES = {
    "spec/xchgcpu": (40, chgcpu), "spec/xchgcpu2": (15, chgcpu),
    "spec/xgetcpu": (19, getcpu), "spec/xgetcpu2": (9, getcpu),
    "spec/xf4port": (1, plain((0xC001, 0xC001), 0xC015)),
    "spec/xrdres": (1, plain((0xC001, 0xC001), 0xC1F0, lambda a: a % 0x20 == 0x15)),   # ($FFFF): the RAM's subslot
    "spec/xinp1": (4, lambda cap, i: {f"+{o}": cap[1 + 0x30 * (60 + i) + o] for o in range(16)}),
    "spec/xtap1": (1, tape(0x59, 0xB0, 0xC1, 0xCB)), "spec/xtap2": (1, tape(0x59)), "spec/xtap3": (1, tape()),
    "spec/xtap4": (1, tape()), "spec/xtap5": (1, tape()), "biosl/b7tape": (1, tape()),
    "spec/xpcmply": (37, pcmply), "spec/xpcmply2": (16, pcmply), "spec/xpcmcmp": (18, pcmcmp),
    "spec/xpcmstop": (14, pcmcase), "spec/xpcmrec": (25, pcmcase), "spec/xpcmrec2": (13, pcmcase),
    "spec/xpcmwavst": (1, recording((0x8100, 0xE00, "steps"))),
    "spec/xpcmwavru": (3, recording((0x8100, 64, "first"), (0x8200, 64, "first"), (0x8240, 64, "first"))),
    "spec/xpcmwavrd": (3, recording((0x8100, 64, "first"), (0x8200, 64, "first"), (0x8240, 64, "first"))),
    "spec/xpcmwavgp": (1, recording((0x8900, 0x200, "code"))),
    "spec/xpcmwavll": (2, recording((0x8100, 0x200, 22), (0x8300, 0x100, 11))),
    "spec/xpcmmid": (1, pcmmid(65600)), "spec/xpcmmid2": (1, pcmmid(64)),
}

BOOT = r'''set throttle off
set o [open {@OUT@} w]
proc scr {} { set b [expr {[debug read memory 0xF922]+256*[debug read memory 0xF923]}]; set s ""
 for {set i 0} {$i<960} {incr i} {set c [debug read VRAM [expr {$b+$i}]]; append s [expr {$c>31&&$c<127?[format %c $c]:" "}]}
 return [regsub -all { +} $s " "] }
set pcm "no write"
debug set_watchpoint write_io 0xA5 {} { set ::pcm $::wp_last_value }
after time 14 { type_via_keybuf "\r" }
after time 22 { puts $::o "[get_active_cpu] [debug read {S1990 regs} 6] [debug read memory 0xFCB1] [scr] A5=$::pcm"; close $::o; exit }
'''


def boot(disk, ext=None):
    td = tempfile.mkdtemp(prefix="msxtr_")
    try:
        out, tcl = os.path.join(td, "out"), os.path.join(td, "s.tcl")
        with open(tcl, "w") as f:
            f.write(BOOT.replace("@OUT@", out))
        os.makedirs(os.path.join(td, "home"))
        cmd = [omsx_preflight.find_omsx(), "-machine", MACHINE]
        if disk:
            cmd += ["-diska", shutil.copy(DISK, td)]
        if ext:
            cmd += ["-ext", ext]
        cmd += ["-command", "set renderer none", "-script", tcl]
        env = dict(os.environ, OPENMSX_HOME=os.path.join(td, "home"), OPENMSX_USER_DATA=str(openmsx_paths.find_user_share()))
        subprocess.run(omsx_preflight.guarded(cmd), env=env, capture_output=True, text=True, timeout=300)
        return open(out).read().strip() if os.path.exists(out) else ""
    finally:
        shutil.rmtree(td, ignore_errors=True)


def captures(probe):
    env = dict(os.environ, **({"ZEROBAS_TMP": WAVS} if "wav" in probe else {}))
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
    return tuple(bytes.fromhex(m.group(1)).ljust(0x5400, b"\0") for m in caps), text


def compare(probe, caps):
    cases, fields = PROBES[probe]
    bad = []
    if caps == (b"", b""):
        return bad
    for i in range(cases):
        r, z = (fields(c, i) for c in caps)
        bad += [f"case {i} {k}: FS-A1GT {r[k]}, ours {z[k]}" for k in r if not same(k, r[k], z[k])]
    return bad


def selftest():
    """a changed byte in a compared field is reported, one in a field left out is not"""
    base = bytes(0x5400)
    ok = True
    for probe, off, want in (("spec/xchgcpu", 16 + 0xC0 * 3 + 33, True), ("spec/xchgcpu", 16 + 0xC0 * 3 + 70, False),
                             ("spec/xgetcpu", 16 + 64 * 2 + 32, True), ("spec/xgetcpu", 16 + 64 * 2 + 37, False),
                             ("spec/xinp1", 1 + 0x30 * 61 + 3, True), ("spec/xf4port", 2, True)):
        changed = bytearray(base)
        changed[off] ^= 0x41
        got = bool(compare(probe, (base, bytes(changed))))
        ok &= got == want
    # the interrupt state: on in both readings against on in one (the same), and against off in both
    on, once = bytearray(base), bytearray(base)
    on[16 + 10] = on[16 + 12] = once[16 + 12] = 4
    for probe in ("spec/xchgcpu", "spec/xgetcpu"):
        ok &= not compare(probe, (bytes(on), bytes(once))) and bool(compare(probe, (bytes(on), base)))
    print(f"msxtr selftest: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()
    try:
        # the inter-slot calls into page 0 of slot 0's other subslots, on a machine with our own ROM there; the FS-A1GT's
        # answers are in evidence/AE_xcals0.out
        print("CALSLT / CALLF into page 0 of slot 0:", flush=True)
        slot0 = subprocess.run([sys.executable, "probes/bios/xcals0.py", "check"], cwd=REPO, stderr=subprocess.DEVNULL).returncode
        print("the interrupt handler and the built-in MSX-MIDI:", flush=True)
        midi = subprocess.run([sys.executable, "probes/bios/xmidi.py", "check"], cwd=REPO, stderr=subprocess.DEVNULL).returncode
        print("the FM BIOS, here and on the MSX2+:", flush=True)
        fm = subprocess.run([sys.executable, "probes/bios/xfm.py", "check"], cwd=REPO, stderr=subprocess.DEVNULL).returncode
        return max(check(), slot0, midi, fm)
    finally:
        shutil.rmtree(WAVS, ignore_errors=True)


def check():
    worst = 0
    subprocess.run([sys.executable, "probes/bios/xpcmwav_mk.py"], cwd=REPO, env=dict(os.environ, ZEROBAS_TMP=WAVS), check=True,
                   capture_output=True)
    # recording writes one file: one run at a time
    workers = 1 if os.environ.get("ZEROBAS_RECORDED") == "record" else 4
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        boots = [pool.submit(boot, *a) for a in ((False,), (True,), (False, "ram64k"), (False, "ram512k"))]
        for probe, (caps, text) in zip(PROBES, pool.map(captures, PROBES)):
            if caps is None:
                print(f"NO READING {probe}\n" + "\n".join("    | " + ln[:200] for ln in text.splitlines()[-6:]))
                worst = 2
                continue
            bad = compare(probe, caps)
            for n in re.findall(r"VRAM(\d+) ref ", text):
                ref, ours = (re.search(rf"VRAM{n} {w}: *(\w+)", text).group(1) for w in ("ref ", "ours"))
                bad += [f"VRAM span {n}: FS-A1GT {ref[:64]}, ours {ours[:64]}"] if ref != ours else []
            print(f"{'FAIL' if bad else 'ok  '} {probe}: {PROBES[probe][0]} case(s)" + "".join("\n     " + b for b in bad[:12]))
            worst = max(worst, 1 if bad else 0)
        for name, job, cpu, state, want in (
                ("start-up without a disk", boots[0], "r800 0 128 ", "R800 in DRAM mode, $FCB1 $80", " Ok "),
                ("start-up with 64 KB of RAM in a cartridge", boots[2], "r800 0 128 ", "R800 in DRAM mode, $FCB1 $80", " Ok "),
                ("start-up with a 512 KB memory mapper in a cartridge", boots[3], "r800 0 128 ", "the same", " Ok "),
                ("zerobas-dos from a disk", boots[1], "z80 96 2 ", "Z80, $FCB1 $02", "A>")):
            got = job.result()
            # port $A5 is left at 3, sound on, as the FS-A1GT and FS-A1ST do (evidence/pcmboot_probe.out@a5bdd1314)
            ok = got.startswith(cpu) and want in got and got.endswith(" A5=3")
            print(f"{'ok  ' if ok else 'FAIL'} {name}: {state}, {want!r}, port $A5 at 3" + ("" if ok else f"\n     got {got[:300]!r}"))
            worst = max(worst, 0 if ok else 1)
    print(f"msxtr: {('PASS', 'FAIL', 'NO READING')[worst]}")
    return worst


if __name__ == "__main__":
    sys.exit(main())
