#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: BASIC statements on machines emulated in openMSX; the video memory, the video registers and the palette are read between
# two statements. The areas with a machine's letter shapes are neither compared nor recorded; of the rest only checksums are recorded.
"""Video memory, video registers and palette after every graphics statement: ours against the original machines of the same generation.

    python3 probes/basic/screensweep.py [-g GENERATION] [GROUP...]    both, and what differs
    python3 probes/basic/screensweep.py --record                      the originals' answers to evidence/screensweep_ref.out
    python3 probes/basic/screensweep.py --check [-g GENERATION]       ours against that file

Each statement is a line of a program on disk, with a short wait behind it for the video chip. The video memory is cleared first."""
import os
import subprocess
import sys
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "tools", "probes/dos2")]
import probe_tmp  # noqa: E402,F401 -- temporary files go to the shared folder
from dos2calls import fat12_add, omsx_preflight as op, omsx_repl  # noqa: E402
from screensweep_cases import GROUPS  # noqa: E402
from statesweep import GEN  # noqa: E402

REF = os.path.join(R, "evidence/screensweep_ref.out")
ORDER = ["1", "2", "2p", "r"]
REGS = [*range(14), *range(18, 24), 25, 26, 27]                              # 14-17: the chip's own pointers
TCL = r"""
set save_settings_on_exit false
set renderer none
set throttle off
set ::o [open {@D@/o} w]
set ::m [open {@D@/m} w]
fconfigure $::m -translation binary
set ::prev -1
set ::dated 0
set ::size [debug size {physical VRAM}]
@KEY@
proc on_line {} {
  set l [expr {[peek 0xF41C] + 256 * $::wp_last_value}]
  if {$l == 2} { debug write_block VRAM 0 [string repeat "\0" $::size] }
  if {$::prev >= 100 && $::prev % 2} {
    set z [zlib compress [debug read_block VRAM 0 $::size][debug read_block "VDP regs" 0 [debug size "VDP regs"]] 1]
    puts -nonewline $::m $z
    set p ""
    catch { binary scan [debug read_block "VDP palette" 0 32] H* p }
    puts $::o "L $::prev [string length $z] [peek 0xF414] $p"
    poke 0xF414 0
  }
  set ::prev $l
  if {$l == 9999} { puts $::o "END"; close $::o; close $::m; exit }
}
proc look {} {
  if {[catch {get_screen} s]} { set s "" }
  if {[string first "Ok" $s] >= 0} {
    debug set_watchpoint write_mem 0xF41D {$::wp_last_value < 255} on_line
    __key "RUN\"T.BAS\"\r"
    after time 900 { puts $::o "X at $::prev"; close $::o; close $::m; exit }
    return
  }
  if {[machine_info time] > 90} { puts $::o "X $s"; exit }
  if {!$::dated && [regexp -nocase {date|日付} $s]} { set ::dated 1; __key "\r" }
  after time 1 look
}
after time 3 look
"""


def run(spec, group, log=False):
    """{statement: (error, video memory, registers, palette)} after each statement; with log the script's lines that begin with C"""
    _gen, first, steps = GROUPS[group]
    m, *ext = spec.split("+")
    prog = ["1 REM", f"2 CLEAR500:ONERRORGOTO9000:COLOR15,4,7:{first}"]
    for i, x in enumerate(steps):
        prog += [f"{100 + 2 * i} {x}", f"{101 + 2 * i} FORW=0TO40:NEXT"]
    prog += ["6999 GOTO9999", "9000 RESUMENEXT", "9999 END"]
    with tempfile.TemporaryDirectory(prefix="scs_") as d:
        img = bytearray(open(os.path.join(R, "disk/empty720.dsk"), "rb").read())
        fat12_add(img, "T", "BAS", ("\r\n".join(prog) + "\r\n\x1a").encode())
        open(d + "/a.dsk", "wb").write(img)
        open(d + "/t", "w").write(TCL.replace("@D@", d).replace("@KEY@", omsx_repl.key_proc()))
        cmd = [op.find_omsx(), "-machine", m] + [x for e in ext for x in ("-ext", e)] + ["-diska", d + "/a.dsk", "-script", d + "/t"]
        try:
            err = subprocess.run(op.guarded(cmd), capture_output=True, timeout=200, text=True).stderr[-300:]
        except subprocess.TimeoutExpired:
            err = "timeout"
        out = open(d + "/o", errors="replace").read()
        got, memory, at = {}, open(d + "/m", "rb").read(), 0        # "L line length error palette": the memory and the registers, compressed
        for f in [x.split() for x in out.splitlines() if x.startswith("L ")]:
            b, at = zlib.decompress(memory[at:at + int(f[2])]), at + int(f[2])
            n = len(b) & ~0x3FFF
            got[(int(f[1]) - 101) // 2] = (int(f[3]), b[:n], b[n:], f[4] if len(f) > 4 else "")
    if log:
        return [x[2:] for x in out.splitlines() if x.startswith("C ")]
    if "END" not in out:
        print(f"   {spec} {group}: stopped after {max(got, default=-1)} of {len(steps)}: {err} {out[-200:] if 'X ' in out else ''}")
    return got


def skip(g, regs):
    """The bytes left out: the pattern table of the text modes, a machine's letter shapes; and on MSX1 the colour table of SCREEN 1 in
    SCREEN 0 and 3, where nothing uses it and the CF-3300 and the VG-8020 differ."""
    m = regs[1] >> 4 & 1 | regs[1] >> 1 & 4 | (regs[0] & 0x0E) << 2      # M1, M2, M3-M5
    unused = range(0x2000, 0x2020) if g == "1" and m in (1, 4) else range(0)
    if m == 0:                                                           # SCREEN 1
        return range(0, 0x800), unused
    if m & ~0x10 == 1:                                                   # SCREEN 0: that of 40 columns stays behind the one of 80
        return range(0x800, 0x1800), unused
    return range(0), unused


def answer(g, got):
    """The error, the video memory without what is left out, the registers and the palette"""
    error, mem, regs, pal = got
    mem = bytearray(mem)
    for r in skip(g, regs):
        mem[r.start:r.stop] = bytes(len(r))
    top = 8 if g == "1" else 24 if g == "2" else 28
    return error, bytes(mem), {q: regs[q] for q in REGS if q < top}, pal


def sweep(jobs):
    with ThreadPoolExecutor(int(os.environ.get("SWEEP_JOBS", "6"))) as pool:
        return dict(zip(jobs, pool.map(lambda j: run(j[1], j[2]), jobs)))


def groups_of(g, once=False):
    """once: a mixed series only on the first generation that has the mode"""
    return [n for n, (first, _p, _s) in GROUPS.items() if ORDER.index(first) <= ORDER.index(g) and not (once and n[:3] == "mix" and first != g)]


def short(a):
    """An answer as it is recorded: the error, a checksum of the memory, the registers and the palette"""
    return f"{a[0]} {zlib.crc32(a[1]):08x} {bytes(a[2].values()).hex()} {a[3] or '-'}"


def record():
    jobs = [(g, m, grp) for g in ORDER for grp in groups_of(g, True) for m in GEN[g][0]]
    res = sweep(jobs)
    out = ["# command: python3 probes/basic/screensweep.py --record",
           "# After each statement: the error, a checksum of the video memory, the registers and the palette; \" when as before."]
    for g in ORDER:
        for grp in groups_of(g, True):
            steps = GROUPS[grp][2]
            got = [[answer(g, res[g, m, grp][i]) for i in range(len(steps))] for m in GEN[g][0]]
            for x in got[1:]:
                if x != got[0]:
                    sys.exit(f"{g} {grp}: the originals differ")
            out.append(f"== {g} {grp} {zlib.crc32(repr(GROUPS[grp]).encode()):08x}")
            last = ["", "", "", ""]
            for a in got[0]:
                now = short(a).split()
                out.append(" ".join('"' if x == y else x for x, y in zip(now, last)))
                last = now
    open(REF, "w").write("\n".join(out) + "\n")
    print(f"{len(out)} lines")


def check(gens):
    want, key = {}, None
    for x in open(REF).read().splitlines()[2:]:
        if x.startswith("== "):
            _e, g, grp, cases = x.split()
            if cases != f"{zlib.crc32(repr(GROUPS[grp]).encode()):08x}":
                sys.exit(f"{grp}: the statements are not the recorded ones: record again")
            key, last = (g, grp), [""] * 4
            want[key] = []
            continue
        last = [y if x == '"' else x for x, y in zip(x.split(), last)]
        want[key].append(" ".join(last))
    jobs = [(g, GEN[g][1], grp) for g in gens for grp in groups_of(g, True)]
    res = sweep(jobs)
    bad = n = 0
    for g, m, grp in jobs:
        old = ()
        for i, (st, w) in enumerate(zip(GROUPS[grp][2], want[g, grp], strict=True)):
            n += 1
            got = res[g, m, grp].get(i)
            now = short(answer(g, got)) if got else "not measured"
            wrong = [t for t, x, y in zip(("error", "memory", "registers", "palette"), now.split(), w.split()) if x != y]
            if [t for t in wrong if t not in old]:
                bad += 1
                print(f"{g} {grp} {i} {st}: {', '.join(wrong)}\n   recorded {w}\n   ours     {now}")
            old = wrong
    print(f"{n} statements, {bad} differences")
    print("ALL PASS" if not bad else "FAIL: python3 probes/basic/screensweep.py -g GENERATION GROUP shows the bytes")
    return bad and 1


def compare(gens, pick):
    ours = [(g, GEN[g][1], grp) for g in gens for grp in groups_of(g) if grp in pick]
    res = sweep(ours + [(g, m, grp) for g, _m, grp in ours for m in GEN[g][0]])
    bad = n = 0
    for g, m, grp in ours:
        old = {}
        for i, st in enumerate(GROUPS[grp][2]):
            n += 1
            all_ = [res[g, x, grp].get(i) for x in (m, *GEN[g][0])]
            if None in all_:
                print(f"{g} {grp} {i} {st}: not measured")
                bad += 1
                continue
            z, r, *rest = [answer(g, x) for x in all_]
            now = {} if z[1] == r[1] else {f"${k:05X}": (r[1][k], z[1][k]) for k in range(len(r[1])) if r[1][k] != z[1][k]}
            now.update({f"R{q}": (r[2][q], z[2][q]) for q in r[2] if r[2][q] != z[2][q]})
            now.update({k: (x, y) for k, x, y in (("error", r[0], z[0]), ("palette", r[3], z[3])) if x != y})
            new = {k: v for k, v in now.items() if k not in old or k == "error"}
            old = now
            if any(x != r for x in rest):
                print(f"{g} {grp} {i} {st}: the originals differ")
            if new:
                bad += 1
                mem = [k for k in new if k[0] == "$"]
                print(f"{g} {grp} {i} {st}: " + (f"{len(mem)} bytes, {mem[0]} {new[mem[0]][0]:02X}/{new[mem[0]][1]:02X} .. {mem[-1]} " if mem else "")
                      + " ".join(f"{k} {v[0]}/{v[1]}" for k, v in new.items() if k[0] != "$"))
    print(f"{n} statements, {bad} differences")
    print("ALL PASS" if not bad else "FAIL")
    return bad and 1


def main():
    a = sys.argv[1:]
    gens = [a[a.index("-g") + 1]] if "-g" in a else ORDER
    if "--record" in a:
        return record()
    if "--check" in a:
        return check(gens)
    return compare(gens, [x for x in a if x in GROUPS] or list(GROUPS))


if __name__ == "__main__":
    sys.exit(main())
