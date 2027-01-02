#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""fmsound_probe.py -- what the FM chip is told when BASIC plays: every write to it for a short tune, with its moment.

    python3 probes/basic/fmsound_probe.py MACHINE[+EXTENSION]...              the writes, as in fmsound_probe.out
    python3 probes/basic/fmsound_probe.py --check MACHINE[+EXTENSION]...      what is heard beside the recorded FS-A1WSX (60 Hz) or NMS 8250 (50 Hz)

Times are in 1/60 s since the tune's first write (1/50 s on a 50 Hz machine); a time stands before the writes that belong to it. The writes of CALL MUSIC itself are
the case REM; the others start where the second line is typed (the recorded file took CALL MUSIC's writes off by their number, which misses the
first note of a few cases, so --check lets a channel have one note more in front). CLEAN-ROOM: watched are the chip's two published ports, $7C and $7D. The registers 0-7, a voice's data, are written down as the word `voice` only.
"""
import concurrent.futures, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
CASES = [
    ('CALL MUSIC', 'PLAY#2,"O4L4CDEFGAB"'),
    ('CALL MUSIC', 'PLAY#2,"L8O1CO2CO3CO4CO5CO6CO7CO8C"'),
    ('CALL MUSIC', 'PLAY#2,"L8C+D+F+G+A+"'),
    ('CALL MUSIC', 'PLAY#2,"L16V0CV1CV4CV8CV12CV15C"'),
    ('CALL MUSIC', 'PLAY#2,"L16@V0C@V32C@V64C@V100C@V127C"'),
    ('CALL MUSIC', 'PLAY#2,"L4Q1CQ2CQ4CQ7CQ8C"'),
    ('CALL MUSIC', 'PLAY#2,"T32L16CT60CT120CT255C"'),
    ('CALL MUSIC', 'PLAY#2,"L4C.C..C"'),
    ('CALL MUSIC', 'PLAY#2,"L4C&CC&D"'),
    ('CALL MUSIC', 'PLAY#2,"L4CR4CR8C"'),
    ('CALL MUSIC', 'PLAY#2,"L16@0C@1C@2C@3C@4C@5C@6C@7C@8C@9C@10C@11C"'),
    ('CALL MUSIC', 'PLAY#2,"L16@12C@14C@16C@23C@24C@33C@48C@62C@63C"'),
    ('CALL MUSIC', 'PLAY#2,"L4{CDE}4C"'),
    ('CALL MUSIC', 'PLAY#2,"L8N1N36N37N96N0C"'),
    ('CALL MUSIC', 'PLAY#2,"Y14,32CY48,5C"'),
    ('CALL MUSIC', 'PLAY#2,"@W4C@W1C"'),
    ('CALL MUSIC', 'PLAY#2,"C"'),
    ('CALL MUSIC', 'PLAY#2,"L1CL2CL64CC"'),
    ('CALL MUSIC', 'PLAY#2,"S1L8CCS0CC"'),
    ('CALL MUSIC', 'PLAY#2,"O4L8C>C<<C"'),
    ('CALL MUSIC', 'PLAY#2,"L4CDE","L8CDEFGA"'),
    ('CALL MUSIC(1,0)', 'PLAY#2,"B4S4M4C4H4BS4B!4V8B4@A8S4"'),
    ('CALL MUSIC(0,0,2)', 'PLAY#2,"L4CDE"'),
    ('CALL MUSIC:CALL PITCH(459)', 'PLAY#2,"L4CA"'),
    ('CALL MUSIC:CALL TRANSPOSE(100)', 'PLAY#2,"L4CA"'),
    ('CALL MUSIC:CALL TEMPER(0)', 'PLAY#2,"L8CDEFGAB"'),
    ('CALL MUSIC:CALL TEMPER(3)', 'PLAY#2,"L8CDEFGAB"'),
    ('CALL MUSIC:CALL VOICE(@14)', 'PLAY#2,"L4C"'),
    ('CALL MUSIC', 'PLAY#2,"L1CC":FORI=1TO400:NEXT:CALL STOPM'),
    ('CALL MUSIC', 'PLAY#2,"L4C":PLAY#2,"L4D":PLAY#2,"L4E"'),
    ('CALL MUSIC', 'PLAY#2,"L4C","","","","L4C"'),
    ('CALL MUSIC', 'REM'),
    ('CALL MUSIC', 'CALL AUDREG(48,18)'),
    ('CALL MUSIC', 'PLAY"L4CD"'),
    ('CALL MUSIC', 'PLAY#2,"L1CC":BEEP'),
]
PARTS = 4
TCL = r"""
set throttle off
set ::f [open {%s} w]; set ::i 0; set ::reg 0; set ::t0 -1
proc empty {} { expr {[debug read memory 0xF3F8] == [debug read memory 0xF3FA] && [debug read memory 0xF3F9] == [debug read memory 0xF3FB]} }
proc port {} { set v $::wp_last_value
  if {($::wp_last_address & 255) == 0x7C} { set ::reg $v; return }
  if {$::t0 < 0} { set ::t0 [machine_info time] }
  puts $::f "[expr {[machine_info time] - $::t0}] [expr {$::reg < 8 ? "voice" : [format %%02X=%%02X $::reg $v]}]" }
proc watch {} { debug set_watchpoint write_io {0x7C 0x7D} {} port }
proc go {k} { set c [lindex $::c $::i]
  if {$k >= [llength $c]} { after time 9 cap; return }
  if {![empty]} { after time 0.1 "go $k"; return }
  set s {}; foreach b [lindex $c $k] { append s [format %%c $b] }; if {$k == [lindex $::m $::i]} { puts $::f "MARK"; set ::t0 -1 }; __key $s; after time 0.35 "go [expr {$k + 1}]" }
proc cap {} { puts $::f "@@"; incr ::i; if {$::i >= [llength $::c]} { puts $::f "@@END"; close $::f; exit }; set ::t0 -1; reload %s {after time 0.1 watch; after time 0.2 {go 0}} }
after time 13 {__key "\r"}
after time 17 {__key "SCREEN 0:CLS\r"}
after time 19 {savestate %s; watch; go 0}
"""


def part(job):
    machine, cases = job
    td = tempfile.mkdtemp(prefix="fmsound_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\nset ::m {" + " ".join(str(len(c[0]) // 30 + 1) for c in cases) + "}\n")
        for case in cases:
            keys = [b[i:i + 30] for b in ((x + "\r").encode() for x in case) for i in range(0, len(b), 30)]
            f.write("lappend ::c {" + " ".join("{" + " ".join(map(str, k)) + "}" for k in keys) + "}\n")
        f.write(TCL % (out, st, st))
    name, _, ext = machine.partition("+")
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", name, *(["-ext", ext] if ext else []), "-command", "set renderer none",
                                 "-script", script], out, 200)
    return [b.split("\n") for b in text.split("@@\n")[:-1]]


def shown(writes, hz):
    """The writes as text: a time before each group, a run of `voice` once"""
    out, t0, last = [], None, None
    for w in writes:
        t, r = w.split()
        t0 = float(t) if t0 is None else t0
        tick = round((float(t) - t0) * hz)
        if r == "voice" and out and out[-1].endswith("voice"): continue
        out.append((f"[{tick}] " if tick != last else "") + r)
        last = tick
    return " ".join(out) or "-"


def events(text):
    """What is heard: for each channel the notes with octave, pitch, voice and volume, their ends, the drums and their volumes"""
    regs, out, tick = {}, {}, 0
    for w in text.split():
        if w.startswith("["): tick = int(w[1:-1])
        if "=" not in w: continue
        r, v = (int(x, 16) for x in w.split("="))
        old, regs[r] = regs.get(r, 0), v
        if 0x20 <= r <= 0x28 and (v ^ old) & 16:
            c = r - 0x20
            out.setdefault(f"channel {c}", []).append((tick, f"{v >> 1 & 7}:{regs.get(0x10 + c, 0) | (v & 1) << 8:03X} {regs.get(0x30 + c, 0):02X}" if v & 16 else "off"))
        elif r == 0x0E:
            for b in range(5):
                if (v & ~old) >> b & 1: out.setdefault(f"drum {b}", []).append((tick, " ".join(f"{regs.get(x, 0):02X}" for x in (0x36, 0x37, 0x38)) if any(x in regs for x in (0x36, 0x37, 0x38)) else "?"))
    return out


# Not compared: CALL MUSIC's own writes, and a tune that a FOR loop stops, which ours runs faster.
OPEN = ("REM", "FORI")


def differences(want, got):
    a, b, bad = events(want), events(got), []
    for c in sorted({*a, *b}):
        p, q = a.get(c, []), b.get(c, [])
        extra = len(q) - len(p)
        if not 0 <= extra <= 2 or any(x != y and x != "?" for (_, x), (_, y) in zip(p, q[extra:], strict=True)): bad.append(f"{c}: want {p} got {q}")
        elif p and max(abs((t - p[-1][0]) - (u - q[-1][0])) for (t, _), (u, _) in zip(p, q[extra:], strict=True)) > 3: bad.append(f"{c}: want {p} got {q}")
    return bad


if __name__ == "__main__":
    check, machines = "--check" in sys.argv, [a for a in sys.argv[1:] if not a.startswith("-")]
    with concurrent.futures.ThreadPoolExecutor(PARTS) as ex:
        res = {}
        for m in machines:
            res[m] = [None] * len(CASES)
            for i, r in enumerate(ex.map(part, [(m, CASES[i::PARTS]) for i in range(PARTS)])): res[m][i::PARTS] = [[x for x in c if x] for c in r]
    first = CASES.index(("CALL MUSIC", "REM"))
    if check:
        heads = {h.split("\n")[0]: re.findall(r"^     => (.*)$", h, re.M) for h in open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "fmsound_probe.out")).read().split("== ")[1:]}
        bad = 0
        for m in machines:
            hz = 50 if "_EU" in m else 60
            want = heads["Philips_NMS_8250+fmpac" if hz == 50 else "Panasonic_FS-A1WSX"]
            for (a, b), w, g in zip(CASES, want, res[m], strict=True):
                if any(x in b for x in OPEN) or "MSXTR" in m and "BEEP" in b: continue      # the R800 reaches BEEP before the first note's frame
                d = differences(w, shown(g[g.index("MARK") + 1:], hz))
                bad += bool(d)
                if d: print(f"{m}: {a} | {b}\n   " + "\n   ".join(d))
            print(f"{m}: {len(CASES)} tunes beside the {'NMS 8250' if hz == 50 else 'FS-A1WSX'}")
        sys.exit(1 if bad else 0)
    print("# command: python3 probes/basic/fmsound_probe.py " + " ".join(machines))
    for m in machines:
        hz = 50 if "Philips" in m or "_EU" in m else 60
        print(f"== {m}")
        for i, ((a, b), w) in enumerate(zip(CASES, res[m], strict=True)):
            print(f"{a} | {b}\n     => {shown([x for x in w if x != 'MARK'] if i == first else w[w.index('MARK') + 1:], hz)}")
