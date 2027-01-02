#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""arabictext_probe -- text on an Arabic MSX: PRINT from right to left, how letters join, INPUT and the line editor.

    python3 probes/bios/arabictext_probe.py > evidence/arabictext_probe.out    record the original machines
    python3 probes/bios/arabictext_probe.py --check [MACHINE ...]              compare ours with the record (exit 1 on a difference)

A state is what is on the screen, as codes, and where the cursor is. The editor gets keys chosen at random from a fixed seed.

CLEAN-ROOM: BASIC programs of our own and key presses go in; the codes of the text screen and published work-area cells come out. The shapes of
the letters are never read.
"""
import os
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import basrun  # noqa: E402
import msxrun  # noqa: E402
import provenance  # noqa: E402

RECORD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "evidence", "arabictext_probe.out")
ORIGINALS = ["Al_Alamiah_AX170+Sony_HBD-F1", "Yamaha_AX500"]
LTR_TOO = "Bawareth_Perfect_MSX1+Sony_HBD-F1"      # for PRINT from left to right only: from right to left it has rules of its own
NOT_FOLLOWED = "LOCATE, not followed"              # recorded, and left out of the comparison
OURS = ["zerobas_MSX1_AR_DISK", "zerobas_MSX2_AR_DISK"]
# A program asks for a snapshot, or for the keys, by a name at $D101 and a 1 at $D100. In a state: X and Y are CSRX and CSRY, T is TTYPOS, D ARBFLG,
# K KANAST, C CSTYLE, I INSFLG; then the rows with their first column, _ for a blank and # for character 127, which is also the cursor.
TCL = r"""
proc b {a} { debug read memory $a }
proc shot {name} {
  set m [b 0xFCAF]; set w [expr {$m==0?40:32}]; set base [expr {$m==0?0:0x1800}]
  set o "@$name|X[b 0xF3DD] Y[b 0xF3DC] T[b 0xF661] D[b 0xFCAD] K[b 0xFCAC] C[b 0xFCAA] I[b 0xFCA8]"
  for {set r 0} {$r<24} {incr r} { set s ""
    for {set c 0} {$c<$w} {incr c} { set v [debug read VRAM [expr {$base+$r*$w+$c}]]
      if {$v==32||$v==0} { append s " _" } elseif {$v==127} { append s " #" } elseif {$v>32&&$v<127} { append s [format " %c" $v] } else { append s [format " %02X" $v] } }
    if {[string trim $s " _"] ne ""} { set n 0; while {[string range $s 0 1] eq " _"} { set s [string range $s 2 end]; incr n }
      append o " |r$r+$n:[string trimright $s { _}]" } }
  puts $::out $o
}
proc poll {} {
  if {[b 0xD100]==1} { set n ""; for {set i 0} {$i<[b 0xD101]} {incr i} { append n [format %c [b [expr {0xD102+$i}]]] }
    if {$n eq "END"} { close $::out; exit; return }
    if {$n eq "KEYS"} { keys } else { shot $n }
    debug write memory 0xD100 0 }
  if {[machine_info time] > 70} { puts $::out "@late|"; close $::out; exit; return }
  after time 0.02 poll
}
proc k {row mask} { after time $::t "keymatrixdown $row $mask"; set ::t [expr {$::t+0.08}]; after time $::t "keymatrixup $row $mask"; set ::t [expr {$::t+0.12}] }
proc s {name} { set ::t [expr {$::t+0.15}]; after time $::t [list shot $name]; set ::t [expr {$::t+0.05}] }
proc keys {} { set ::t 0.6; KEYS }
after time 2 poll
"""
SNAPSHOT = ['9980 T$="END"', "9990 POKE &HD101,LEN(T$):FOR I9=1 TO LEN(T$):POKE &HD101+I9,ASC(MID$(T$,I9)):NEXT:POKE &HD100,1", "9991 IF PEEK(&HD100) THEN 9991", "9992 RETURN"]
KEYS = {c: (n, 1 << b) for n, s in enumerate(["01234567", "89", "......ab", "cdefghij", "klmnopqr", "stuvwxyz"]) for b, c in enumerate(s)}
KEYS |= {"BS": (7, 32), "RET": (7, 128), "SP": (8, 1), "HOME": (8, 2), "INS": (8, 4), "DEL": (8, 8), "LEFT": (8, 16), "UP": (8, 32), "DOWN": (8, 64), "RIGHT": (8, 128), "CODE": (6, 16),
         "SELECT": (7, 64), "TAB": (7, 8), "beh": (3, 8), "lam": (3, 16), "alef": (3, 32), "teh": (3, 128), "noon": (4, 1), "meem": (4, 2), "yeh": (3, 2), "seen": (5, 1)}

LETTERS = "CHR$(229);CHR$(234);CHR$(210);CHR$(199);CHR$(230)"       # meem yeh zain alef noon
PRINTS = ['"ab"', LETTERS, f'"ab";{LETTERS};"12"', '"ab";CHR$(9);"X"', '"ab";CHR$(11);"X"', '"ab";CHR$(13);"X"', '"ab";CHR$(10);"X"', '"ab";CHR$(30);"X"', '"ab";CHR$(31);"X"',
          '"abcd";CHR$(28);CHR$(28);CHR$(27);"K";"X"', '"abcd";CHR$(27);"Y#(X"', '"ab";CHR$(27);"CX"', '"ab";CHR$(27);"DX"', "1,2", 'TAB(5);"X"', 'CHR$(1);"AB"', "34;-5",
          'STRING$(45,"q")', "STRING$(45,200)", f'{LETTERS}:LOCATE 34,3:PRINT " "', f"{LETTERS}:LOCATE 35,3:PRINT CHR$(200)", f"{LETTERS}:CALL NOCON:PRINT:PRINT {LETTERS}"]
# mode, screen, seed: random keys for LINE INPUT. Seed 15 is left out: it types a letter in insert mode 2 on a blank left of a letter in the last column.
# The originals push that letter out of the line, onto the next row; ours makes room for it in a new row.
EDITS = [(mode, screen, seed) for seed, (mode, screen) in zip([*range(15), 16],
    [("LATIN", "SCREEN 0:WIDTH 40")] * 6 + [("ARB1", "SCREEN 0:WIDTH 40")] * 2 + [("ARB2", "SCREEN 0:WIDTH 40")] * 2 + [("LATIN", "SCREEN 0:WIDTH 12")] * 4 + [("LATIN", "SCREEN 1:WIDTH 14")] * 2)]


def prints(mode):
    program = [f"10 DEFINT A-Z:SCREEN 0:WIDTH 40:KEY OFF:CALL {mode}"]
    for i, item in enumerate(PRINTS):
        program += [f"{100 + 10 * i} CLS:LOCATE 5,3:PRINT {item};", f'{101 + 10 * i} T$="{i}":GOSUB 9990:CALL RECON']
    return [*program, "9000 CALL LATIN:GOTO 9980"]


def flags():
    """what each statement leaves in KANAST, INSFLG and CSTYLE, set to 255, 3 and 2 before it, and in ARBFLG, 1 before it"""
    names = "ARB0 ARB1 ARB2 LATIN ENGL NOCON RECON INDVAL ARBVAL INDNUM ARBNUM DCOLOR FNKEY".split()
    program = ["10 SCREEN 0:WIDTH 40:DEFINT A-Z"]
    for i, name in enumerate(names):
        program += [f"{100 + 10 * i} CALL ARB1:POKE &HFCAC,255:POKE &HFCA8,3:POKE &HFCAA,2:CALL {name}",
                    f'{101 + 10 * i} K=PEEK(&HFCAC):I=PEEK(&HFCA8):C=PEEK(&HFCAA):D=PEEK(&HFCAD):CALL LATIN:CLS:PRINT "{name}";K;I;C;D;:T$="{name}":GOSUB 9990']
    return [*program, "9000 CALL RECON:GOTO 9980"]


def oddities():
    """two things ours does as an ordinary MSX: the column that LOCATE leaves in TTYPOS, and the cursor it turns on"""
    return ['10 SCREEN 0:WIDTH 40:PRINT "abc";:LOCATE 9,7:T$="column":GOSUB 9990:LOCATE 3,8,1:PRINT "xyz";:T$="cursor":GOSUB 9990:LOCATE ,,0:GOTO 9980']


def random_keys(seed, mode):
    r, arabic, out = random.Random(seed), mode != "LATIN", []
    while len(out) < 26:
        x = r.random()
        if x < .08:
            out.append("CODE")
            arabic = not arabic
        elif x < .60:
            out.append(r.choice("beh lam alef teh noon meem yeh seen SP".split() if arabic else [*"abcxyz", "SP"]))
        else:
            out.append(r.choice("LEFT LEFT RIGHT RIGHT BS DEL".split() if x < .80 else ["INS", "SELECT"] if x < .90 else "LEFT RIGHT HOME UP DOWN TAB".split() if seed % 2 else ["LEFT", "RIGHT"]))
    return [*out, "RET"]


def edit(mode, screen, seed):
    """a snapshot after each third key; then the program shows the codes of the string it got, 0 for a blank"""
    script = " ".join("k %d %d;" % KEYS[key] + (f" s {i + 1};" if i % 3 == 2 and key != "RET" else "") for i, key in enumerate(random_keys(seed, mode)))
    program = [f"10 CLEAR 2000:DEFINT I-N:{screen}:KEY OFF:CALL {mode}:CLS:PRINT", '20 T$="KEYS":GOSUB 9990:LINE INPUT "?";A$',
               '30 B$="=":IF A$<>"" THEN FOR I=1 TO LEN(A$):X=ASC(MID$(A$,I)):B$=B$+RIGHT$(HEX$(X),2+(X=32)):NEXT', "40 T$=B$:GOSUB 9990:CALL LATIN:GOTO 9980"]
    return program, script


def run(job):
    machine, program, keys = job
    program = ["1 CLEAR 500,&HCFFF:POKE &HD100,0", *program, *SNAPSHOT]
    assert not any(basrun.peeks_rom(line) for line in program)
    disk = msxrun.disk({"AUTOEXEC.BAS": basrun.START, "PROGRAM.BAS": "\n".join(program)})
    answer = msxrun.start(machine, TCL.replace("KEYS }", keys + " }"), disks={"a": disk}, timeout=100)
    states = {}
    for line in answer.out.splitlines():
        if line.startswith("@"):
            name, _, state = line[1:].partition("|")
            if name.startswith("="):
                name, state = "string", name[1:]
            states[name] = re.sub(r" T\d+", "", state) if keys and name != "string" else state     # TTYPOS means nothing until Enter
    return states or {"no answer": answer.messages[-200:].replace("\n", " ")}


def cases():
    for mode in ("LATIN", "ARB1", "ARB2"):
        yield f"PRINT, {mode}", (prints(mode), "")
    yield NOT_FOLLOWED, (oddities(), "")
    yield "flags after each statement", (flags(), "")
    for mode, screen, seed in EDITS:
        yield f"keys {seed}, {mode}, {screen}: {' '.join(random_keys(seed, mode))}", edit(mode, screen, seed)


def answers(machines):
    jobs = [(title, m, program, keys) for title, (program, keys) in cases() for m in machines if m != LTR_TOO or title == "PRINT, LATIN"]
    with ThreadPoolExecutor(3) as pool:
        for (title, m, *_), states in zip(jobs, pool.map(lambda j: run(j[1:]), jobs)):
            yield title, m, states


def record():
    provenance.stamp([*ORIGINALS, LTR_TOO])
    print("One line for each state; the machines follow only where they differ.")
    together = {}
    for title, machine, states in answers([*ORIGINALS, LTR_TOO]):
        for name, state in states.items():
            together.setdefault(title, {}).setdefault(name, {}).setdefault(state, []).append(machine)
    for title, names in together.items():
        print("==", title)
        for name, states in names.items():
            for state, machines in states.items():
                print(f"  {name} | {state}" + ("" if len(states) == 1 else "  [" + " ".join(machines) + "]"))


def recorded():
    known, title = {}, None
    with open(RECORD, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("== "):
                title = line[3:]
            elif m := re.fullmatch(r"  (\w+) \| (.*?)(?:  \[.*\])?", line):
                known.setdefault((title, m[1]), []).append(m[2])
    return known


def check(machines):
    known, wrong, seen = recorded(), 0, set()
    for title, machine, states in answers(machines):
        if title == NOT_FOLLOWED:
            continue
        for name, state in states.items():
            seen.add((title, name, machine))
            if state not in known.get((title, name), []):
                wrong += 1
                print(f"{machine}: {title}\n  {name} | {state}\n  recorded:", *known.get((title, name), ["nothing"]), sep="\n    ")
    missing = [(t, n, m) for t, n in known for m in machines if t != NOT_FOLLOWED and (t, n, m) not in seen]
    for t, n, m in missing:
        print(f"{m}: no state {n} for {t}")
    print(f"arabictext_probe: {len(seen)} states, {wrong} differ, {len(missing)} missing")
    return 1 if wrong or missing or not seen else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"]:
        sys.exit(check(sys.argv[2:] or OURS))
    record()
