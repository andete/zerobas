#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""tokraw_probe.py -- characters below 32 and from 128 on in a typed program line: what is stored.

    python3 evidence/tokraw_probe.py MACHINE...           # the answers of the first machine, and of the others where they differ
    python3 evidence/tokraw_probe.py --check MACHINE...   # against the recorded answers, evidence/tokraw_probe.out

The line is printed on the screen, the cursor goes up to it, and Enter takes it. The answer is the first bytes of the stored line, by PEEK.
CLEAN-ROOM: typed lines go in, our own program text is read back.
"""
import concurrent.futures, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(ROOT, "evidence", "tokraw_probe.out")
C = "CHR$(200)"
CASES = {
    **{f"{a} to {b}": f'"10 A";:FORI={a}TO{b}:PRINTCHR$(I);:NEXT:PRINT"B"' for a, b in ((128, 157), (158, 187), (188, 217), (218, 246), (247, 255))},
    "1 to 31": '"10 A";:FORI=65TO95:PRINTCHR$(1);CHR$(I);:NEXT:PRINT"B"', "127 is DEL": '"10 AC"CHR$(127)"B"', "marks": '"10 B{}~C"',
    "in a keyword": f'"10 PRI"{C}"NT B"', "in a line number": f'"10 GOTO 1"{C}"2"', "in the line\'s own number": f'"1"{C}"0 AB"', "in a hexadecimal number": f'"10 &H1"{C}"2"', "in a decimal number": f'"10 A=1"{C}"2"',
    "in a name, before a digit": f'"10 A"{C}"1"', "behind GOTO": f'"10 GOTO"{C}"12"', "behind a remark\'s mark": f'"10 \'A"{C}"B"', "behind REM": f'"10 REM A"{C}"B"', "in a string": f'"10 "CHR$(34)"A"{C}CHR$(34){C}"B"',
    "in CALL\'s name": f'"10 CALL A"{C}"B"', "behind CALL\'s name": f'"10 CALL A("{C}"B)"', "in DATA and behind it": f'"10 DATA A"{C}":B"{C}"C"', "behind _": f'"10 _A"{C}"B"', "before ELSE": f'"10 "{C}"ELSE"{C}"5"',
}
TCL = r"""
set save_settings_on_exit false
set throttle off
set ::f [open {%s} w]; set ::i 0
proc go {k} { set c [lindex $::c $::i]
  if {$k >= [llength $c]} { after time 0.5 done; return }
  set s {}; foreach b [lindex $c $k] { append s [format %%c $b] }; __key $s; after time 1 "go [expr {$k + 1}]" }
proc done {} { set a [expr {[debug read memory 0xF676] + 256 * [debug read memory 0xF677]}]; binary scan [debug read_block memory $a 20] H* h; puts $::f "R$h"; flush $::f
  incr ::i; if {$::i >= [llength $::c]} { puts $::f "@@END"; close $::f; exit }; reload %s {after time 0.2 {go 0}} }
after time %d {__key "\r"}
after time %d {__key "SCREEN0:WIDTH39\r"}
after time %d {savestate %s; go 0}
"""


def answers(machine):
    td = tempfile.mkdtemp(prefix="tokraw_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    t = 15 if machine.startswith(("Pana", "Phil", "Sony", "Canon")) else 6
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\n")
        for x in CASES.values():
            keys = [b[i:i + 36] for b in ((y + "\r").encode() for y in ("NEW", "CLS:PRINT" + x, "\x1e\x1e\x1e")) for i in range(0, len(b), 36)]
            f.write("lappend ::c {" + " ".join("{" + " ".join(map(str, k)) + "}" for k in keys) + "}\n")
        f.write(TCL % (out, st, t, t + 3, t + 5, st))
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none; set sound_driver null", "-script", script], out, 100)
    r = {}
    for name, row in zip(CASES, [bytes.fromhex(x[1:]) for x in text.split("\n") if x.startswith("R")]):
        n = row[0] + 256 * row[1] - 0x8001              # the line's length
        r[name] = f"line {row[2] + 256 * row[3]}: {row[4:n - 1].hex(' ')}" if 5 <= n <= 20 else "a long line" if n > 20 else "no line"
    return r


def main():
    check = sys.argv[1:2] == ["--check"]
    machines = [a for a in sys.argv[1:] if a != "--check"]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        got = dict(zip(machines, ex.map(answers, machines)))
    if check:
        want = dict(x.rstrip("\n").split(" => ") for x in open(OUT) if " => " in x and x[0] not in "#-")
        bad = 0
        for m in machines:
            d = [n for n in CASES if got[m].get(n) != want.get(n)]
            for n in d:
                print(f"DIFFERS {m}: {n}: recorded {want.get(n)}, now {got[m].get(n)}")
            print(f"{'FAIL' if d else 'PASS'} {m}: {len(CASES) - len(d)} of {len(CASES)} as recorded")
            bad += len(d)
        return 1 if bad else 0
    print("# command: python3 evidence/tokraw_probe.py " + " ".join(machines))
    print("# " + machines[0] + "'s answers; those of the others where they differ")
    bad = 0
    for n in CASES:
        print(f"{n} => {got[machines[0]].get(n)}")
        for m in machines[1:]:
            if got[m].get(n) != got[machines[0]].get(n):
                bad += 1
                print(f"-- {m}: {n} => {got[m].get(n)}")
    print(f"== {len(CASES)} cases, {bad} answers of another machine differ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
