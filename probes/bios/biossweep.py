#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: published BIOS entries called from our own program in RAM, on machines emulated in openMSX; the registers after the return and
# the published work area ($F39A-$FD98) are read. No ROM byte is read and no code is followed.
"""Every BIOS call: the registers and the work area after it, ours against the original machines of the same generation.

    python3 probes/bios/biossweep.py [-g GENERATION] [GROUP...]      both, and what differs
    python3 probes/bios/biossweep.py --record                        the originals' answers to evidence/biossweep_ref.out
    python3 probes/bios/biossweep.py --check [-g GENERATION]         ours against that file

A register is compared as kept or not, and by its value where the call answers in it (OUT). Before each call the work area is put back as the group's last CHGMOD left it, and the registers are set; each call runs twice, with opposite values in
the registers it is not given."""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "tools", "probes/basic")]
import omsx_preflight as op  # noqa: E402
import omsx_repl  # noqa: E402
from biossweep_cases import EXCEPT, GROUPS, OUT  # noqa: E402
from statesweep import GEN, HI, LO, NAMES, SPANS  # noqa: E402

# Counters of the interrupt and the sprite status it reads (a second CHGMOD runs with the first one's cells put back, and a frame in the middle of it
# shows sprites or not by chance), text left in line buffers, a letter's shape, and the arithmetic's registers.
SKIP = {"LINWRK", "L_OP", "FSTPOS", "CLIKFL", "SCNCNT", "REPCNT", "JIFFY", "INTCNT", "STATFL", "PATWRK", "FNKSTR", "DAC", "ARG", "HOLD", "HOLD2", "HOLD8", "DECTMP", "DECTM2", "DECCNT", "FBUFFR"}

REF = os.path.join(R, "evidence/biossweep_ref.out")
ORDER = ["1", "2", "2p", "r"]
# LD SP,$C0A0 / POP AF, BC, DE, HL, IX, IY / LD SP,$C700 / DI or EI / CALL nn / LD ($C0F1),A / DI / JR back to LD ($C0F0),A
STUB = bytes.fromhex("F3 32F0C0 31A0C0 F1C1D1E1DDE1FDE1 3100C7 F3 CD0000 32F1C0 F3 18E5")
TCL = r"""
set save_settings_on_exit false
set renderer none
set throttle off
set ::o [open {@D@/o} w]
set ::cases {@CASES@}
set ::n -1
set ::dated 0
set ::base {}
@KEY@
proc area {} { debug read_block memory @LO@ @LEN@ }
proc prepare {} {
  incr ::n
  if {$::n >= [llength $::cases]} { puts $::o "END"; close $::o; exit }
  if {$::base eq ""} { set ::base [area]; binary scan $::base H* h; puts $::o "B $h" }
  debug write_block memory @LO@ $::base
  debug write_block memory 0xC300 [string repeat "\x5A" 256]
  lassign [lindex $::cases $::n] entry regs ei pokes keys keep
  debug write_block memory 0xC0A0 [binary format H* $regs]
  poke 0xC012 [expr {$ei ? 0xFB : 0xF3}]
  poke16 0xC014 $entry
  foreach {a h} $pokes { debug write_block memory $a [binary format H* $h] }
  if {$keys ne ""} { __key $keys }
  set ::watch [after time 25 [list stuck $::n]]
}
proc stuck {n} { if {$n == $::n} { puts $::o "X $n no return"; close $::o; exit } }
proc done {} {
  after cancel $::watch
  set now [area]
  binary scan $now H* h
  puts $::o [format "R %d %04X %04X %04X %04X %04X %04X %d %s" $::n [reg AF] [reg BC] [reg DE] [reg HL] [reg IX] [reg IY] [reg IFF] $h]
  if {[lindex $::cases $::n 5]} { set ::base $now }
}
proc look {} {
  if {[catch {get_screen} s]} { set s "" }
  if {[string first "Ok" $s] >= 0} {
    close [open {@D@/prn} w]; set ::printerlogfilename {@D@/prn}; plug printerport logger
    debug write_block memory 0xC000 [binary format H* @STUB@]
    debug set_watchpoint write_mem 0xC0F0 {} prepare
    debug set_watchpoint write_mem 0xC0F1 {} done
    __key "DEFUSR=&HC000:A=USR(0)\r"
    return
  }
  if {[machine_info time] > 90} { puts $::o "X $s"; exit }
  if {!$::dated && [regexp -nocase {date|日付} $s]} { set ::dated 1; __key "\r" }
  after time 1 look
}
after time 3 look
"""


def tcl_case(c, second=False):
    """The call for the script. second = with the opposite value in every register the call does not name."""
    _name, entry, *rest = c.split()
    r = {"A": 0x5A, "F": 0, "BC": 0x1357, "DE": 0x9BDF, "HL": 0x2468, "IX": 0x4321, "IY": 0x8765}
    if second:
        r = {n: v ^ (0xFF if n in "AF" else 0xFFFF) for n, v in r.items()}
    entry, pokes, keys = int(entry, 16), [], ""
    if "sub" in rest:
        r["IX"], entry = entry, 0x15F
    for t in rest:
        if ":=" in t:
            n, h = t.split(":=")
            pokes += [str(SPANS[n][0] if n in SPANS else ALIAS[n]), h]
        elif t.startswith("keys="):
            keys = t[5:]
        elif "=" in t:
            n, v = t.split("=")
            v = int(v, 16)
            if n in r:
                r[n] = v
            else:
                p = next(x for x in ("BC", "DE", "HL") if n in x)
                r[p] = (r[p] & 0xFF) | v << 8 if n == p[0] else (r[p] & 0xFF00) | v
    regs = bytes([r["F"], r["A"]]) + b"".join(r[n].to_bytes(2, "little") for n in ("BC", "DE", "HL", "IX", "IY"))
    return "{" + f'{entry} {regs.hex()} {int("ei" in rest)} {{{" ".join(pokes)}}} "{keys}" {int("base" in rest and second)}' + "}"


ALIAS = {m.group(1): int(m.group(2), 16) for m in re.finditer(r"^([A-Z][A-Z0-9_]*): +equ +\$([0-9A-Fa-f]{4})",
                                                              open(os.path.join(R, "cbios/src/systemvars.asm")).read(), re.M)}


def run(spec, group):
    calls = GROUPS[group][1]
    m, *ext = spec.split("+")
    with tempfile.TemporaryDirectory(prefix="bsw_") as d:
        t = TCL
        for a, b in (("@D@", d), ("@KEY@", omsx_repl.key_proc()), ("@CASES@", " ".join(tcl_case(c, k) for c in calls for k in (False, True))), ("@LO@", hex(LO)),
                     ("@LEN@", str(HI + 1 - LO)), ("@STUB@", STUB.hex())):
            t = t.replace(a, b)
        open(d + "/t", "w").write(t)
        cmd = [op.find_omsx(), "-machine", m] + [x for e in ext for x in ("-ext", e)] + ["-script", d + "/t"]
        try:
            err = subprocess.run(op.guarded(cmd), capture_output=True, timeout=110, text=True).stderr[-300:]
        except subprocess.TimeoutExpired:
            err = "timeout"
        out = open(d + "/o", errors="replace").read() if os.path.exists(d + "/o") else ""
    got, base = {}, None
    for l in out.splitlines():
        if l.startswith("B "):
            base = bytes.fromhex(l[2:])
        elif l.startswith("R "):
            f = l.split()
            (i, k), now = divmod(int(f[1]), 2), bytes.fromhex(f[9])
            o = outcome(calls[i], k, f[2:9], base, now)
            if not k:
                got[i] = o
                continue
            for n in REGS:
                got[i][n + "_"] = got[i][n + "_"] + "," + o[n + "_"]
                got[i][n] = "=" if got[i][n] == o[n] == "=" else got[i][n].replace("=", "same") + "," + o[n].replace("=", "same")
            if " base" in calls[i]:
                base = now
    if "END" not in out:
        print(f"   {spec} {group}: stopped after {calls[max(got)] if got else 'nothing'}: {err[-200:]}")
    return got


REGS = ("A", "F", "B", "C", "D", "E", "H", "L", "IXH", "IXL", "IYH", "IYL")


def outcome(call, second, regs, base, now):
    """What a call leaves: each register as = (kept) or its value, whether interrupts are on, and the cells it changed."""
    was = bytes.fromhex(tcl_case(call, second).split()[1])
    was = [was[1], was[0]] + [b for k in range(2, 12, 2) for b in (was[k + 1], was[k])]
    is_ = [b for r in regs[:6] for b in bytes.fromhex(r)]
    out = {n: "=" if a == b else f"{b:02X}" for n, a, b in zip(REGS, was, is_)}
    out.update({n + "_": f"{b:02X}" for n, b in zip(REGS, is_)})
    out["IFF"] = str(int(regs[6] != "0"))
    start = bytearray(base)
    for a, h in re.findall(r"(\d+) ([0-9A-F]+)", tcl_case(call).split("{")[2].split("}")[0]):
        start[int(a) - LO:int(a) - LO + len(h) // 2] = bytes.fromhex(h)
    for at, n in NAMES:
        a, b = at - LO, SPANS[n][1] - LO
        if n not in SKIP and start[a:b] != now[a:b]:
            out[n] = now[a:b].hex()
    return out


def answer(call, o):
    """{what is compared: its text} of an outcome."""
    out = {n: "kept" if o[n] == "=" else "changed" for n in REGS}
    for n in OUT.get(call.split()[0], "").split():
        r = "F" if n in ("CF", "ZF") else n
        v = o[r]
        if v == "=" or "same" in v:                                 # a value that may be the caller's own
            v = o[r + "_"]
        if n in ("CF", "ZF"):
            v = ",".join(str(int(x, 16) >> (0 if n == "CF" else 6) & 1) for x in v.split(","))
        if call.split()[0] == "RDVDP":                              # bit 7: a frame ended just before the read, or not
            v = ",".join(f"{int(x, 16) & 0x7F:02X}" for x in v.split(","))
        out[n] = v
    return {**out, **{n: v for n, v in o.items() if n not in REGS and not n.endswith("_")}}


def agreed(call, outs):
    """What all the originals leave; ? where they differ."""
    if None in outs:
        return None
    a = [answer(call, o) for o in outs]
    return {n: v.pop() if len(v) == 1 else "?" for n in dict.fromkeys(k for x in a for k in x) for v in [{x.get(n, "-") for x in a}]}


def sweep(jobs):
    with ThreadPoolExecutor(6) as pool:
        return dict(zip(jobs, pool.map(lambda j: run(j[1], j[2]), jobs)))


def groups_of(g):
    return [grp for grp, (first, _calls) in GROUPS.items() if ORDER.index(first) <= ORDER.index(g)]


def record():
    res = sweep([(g, m, grp) for g in ORDER for grp in groups_of(g) for m in GEN[g][0]])
    with open(REF, "w") as f:
        f.write("# command: python3 probes/bios/biossweep.py --record\n"
                "# What six original machines, emulated in openMSX, leave after each BIOS call: the registers they keep, the answers, IFF = interrupts on, the cells changed. ? = the originals differ.\n")
        for g in ORDER:
            for grp in groups_of(g):
                f.write(f"## {g} {grp}: {' '.join(GEN[g][0])}\n")
                for i, c in enumerate(GROUPS[grp][1]):
                    a = agreed(c, [res[g, m, grp].get(i) for m in GEN[g][0]])
                    if a is None:
                        sys.exit(f"{g} {grp} {c}: not measured")
                    d = ["kept:" + ",".join(n for n in REGS if a[n] == "kept"), "either:" + ",".join(n for n in REGS if a[n] == "?" and n not in OUT.get(c.split()[0], "").split())]
                    d += [f"{n}={v}" for n, v in a.items() if v not in ("kept", "changed") and not (n in REGS and v == "?")]
                    f.write(f"{c}\n   {' '.join(d)}\n")


def recorded():
    out, key = {}, None
    for l in open(REF).read().splitlines():
        if l.startswith("## "):
            g, grp = l[3:].split(":")[0].split()
            i = -1
        elif l.startswith("   "):
            kept, either, *rest = l.split()
            w = {n: "changed" for n in REGS}
            w.update({n: "kept" for n in kept[5:].split(",") if n})
            w.update({n: "?" for n in either[7:].split(",") if n})
            w.update(x.split("=", 1) for x in rest)
            out[key] = (c, w)
        elif not l.startswith("#"):
            i, c = i + 1, l
            key = (g, grp, i)
    return out


def excepted(g, call, n):
    return any(g in gens.split() and call.split()[0] in calls.split() and n in what.split() for gens, calls, what in EXCEPT)


def main():
    a = sys.argv[1:]
    if "--record" in a:
        return record()
    gens = [a[a.index("-g") + 1]] if "-g" in a else ORDER
    pick = [x for x in a if x in GROUPS] or list(GROUPS)
    ours = [(g, GEN[g][1], grp) for g in gens for grp in groups_of(g) if grp in pick]
    rec = recorded() if "--check" in a else None
    res = sweep(ours + ([] if rec else [(g, m, grp) for g, _m, grp in ours for m in GEN[g][0]]))
    bad = calls = 0
    for g, m, grp in ours:
        for i, c in enumerate(GROUPS[grp][1]):
            calls += 1
            z = res[g, m, grp].get(i)
            if rec:
                was, w = rec.get((g, grp, i), (None, None))
                w = w if was == c else None
            else:
                w = agreed(c, [res[g, x, grp].get(i) for x in GEN[g][0]])
            if z is None or w is None:
                print(f"{g} {grp} {c}: NOT MEASURED")
                bad += 1
                continue
            z = answer(c, z)
            for n in dict.fromkeys([*w, *z]):
                v, o = w.get(n, "-"), z.get(n, "-")
                if v != o and v != "?" and not (n in REGS and v == "changed") and not excepted(g, c, n):
                    print(f"{g} {grp} {c}: {n} {v[:24]} ours {o[:24]}")
                    bad += 1
    print(f"{calls} calls, {bad} differences")
    print("ALL PASS" if not bad else "FAIL")
    return bad and 1


if __name__ == "__main__":
    sys.exit(main())
