#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""trcall_probe.py -- the turbo R's own BASIC statements: CALL PAUSE, CALL PCMPLAY and CALL PCMREC.

    python3 probes/bios/trcall_probe.py                          the FS-A1GT's answers
    python3 probes/bios/trcall_probe.py --check MACHINE          MACHINE against evidence/trcall_probe.out

Each line runs in a BASIC program and prints nothing or its error; PAUSE also prints the ticks it took. Then what PCMREC wrote, and
what the STOP key does while a statement works. A trigger level above 0 waits for sound at the microphone, which an emulated machine
never hears, so of those only the refused ones are here.
CLEAN-ROOM: programs of our own typed into the machines as black boxes; their printer output and screen are read.
"""
import os, sys
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes/lib"), os.path.join(ROOT, "probes/programs")]
import probe_tmp  # noqa: E402,F401
import omsx_repl  # noqa: E402
import run_programs  # noqa: E402

REF = "Panasonic_FS-A1GT"
A = "@&HC000,&HC3FF"
PLAY = [f"({A},{r})" for r in ("3", "0", "1", "2", "4", "-1", "3.9", '"A"')] + [
    f"({A})", f"({A},3)X", "(@&HC3FF,&HC000,3)", "(@&HC000,&HC000,3)", "", "()", "(@0,1023,3,S)", "(@0,1023,3,X)", "(B,3)", "(B,,3)",
    "(B,512,3)", "(B,1202,3)", "(B,1203,3)", "(B,-1,3)", "(B(0),512,3)", "(B(),,3)", "(B%,,3)", "(Z,512,3)", "(A$,,3)",
    "(D$,,3)", "(@&HC000,,3)", '(@"A",&HC3FF,3)', "(&HC000,&HC3FF,3)", "(B,,3,S)", "(B,512,3,S)",
    "(@65536!,65540!,3,S)", "(@65536!,65540!,3)", "(@65530!,65540!,3,S)", "(@131071!,131071!,3,S)", "(@131072!,131073!,3,S)", "(@-8192,-8190,3)",
    "(@0,1023,3,S,S)", "(@0,1023,3,)"]
REC = [f"({A},{r})" for r in ("0", "3", "3,0", "3,128", "3,-1", "3,256", "3,,0", "3,,1", "3,,2", "3,0,1", "3,", "3,0,", "4", "256", "3,0,0,0")] + [
    "(@0,1023,3,,,S)", "(@0,1023,3,0,1,S)", "(@0,1023,3,0,,S)", f"({A},3,S,S)", f"({A},3,,,X)", "(@&HC3FF,&HC000,3)", "(B,,3)", "(B,1202,3)", "(B,1203,3)", "(B,512,3,0,1)", "(B,,3,,,S)", "(C!,,3)", "(E#,,3)", "(D$,,3)", "(A$,,3)", "",
    " ( @ &HC000 , &HC003 , 3 , , , S ) ", "(@-1,3,3,,,S)", "(@65536!,65540!,3,,,S)", "(@65536!,65540!,3)", "(@131072!,131073!,3,,,S)", "(@70000!,&HC003,3)", "(@49152!,49155!,3)"]
PAUSE = ["(1)", "(0)", "(100)", "(1000)", "(500) ", " ( 250 )", "(250)X", "(2500.6)", "(&HFF)", "(-1.4+2)", "", "()", "(1,2)", '("A")',
         "(65536!)", "(70000)", "(-32769!)", "(10000)"]


def program(word, forms, ticks):
    out = ["10 ON ERROR GOTO 9000", "20 DEFINT A-S:DIM B(600),C!(20),D$(20),E#(20):FOR I=0 TO 600:B(I)=-32640:NEXT"]
    for i, f in enumerate(forms, 1):
        out.append(f"{20 + i * 10} N={i}:T=TIME:CALL {word}{f}:PRINT#1,N;" + ("TIME-T" if ticks else '"ok"'))
    out[1] += ':OPEN"LPT:"FOR OUTPUT AS#1'
    return "\n".join(out + ['8990 LPRINT "END":END', '9000 PRINT#1,N;"error";ERR:RESUME NEXT']) + "\n"


WROTE = """10 DEFINT A-S:DIM B(20):FOR I=&HC000 TO &HC01F:POKE I,1:NEXT
20 CALL PCMREC(@&HC004,&HC00B,3):GOSUB 100
30 CALL PCMREC(@&HC008,&HC008,3):GOSUB 100
40 CALL PCMREC(@&HC000,&HC00F,3,0,1):GOSUB 100
50 FOR I=0 TO 20:B(I)=257:NEXT:CALL PCMREC(B,5,3):FOR I=0 TO 4:LPRINT B(I);:NEXT:LPRINT
60 CALL PCMREC(B,,3):LPRINT B(0);B(19);B(20)
70 VPOKE 4,1:VPOKE 0,1:CALL PCMREC(@0,3,3,,,S):LPRINT VPEEK(0);VPEEK(3);VPEEK(4)
75 S=0:POKE &HC000,1:CALL PCMREC(@&HC000,&HC003,3,S):LPRINT PEEK(&HC000);PEEK(&HC003)
80 LPRINT "END":END
100 FOR I=&HC000 TO &HC00F:LPRINT PEEK(I);:POKE I,1:NEXT:LPRINT:RETURN
"""
FILL = "FOR I=&HC000 TO &HCFFF:POKE I,I AND 127 OR 1:NEXT"
STOPS = [("STOP during PAUSE", ["T=TIME:CALL PAUSE(9000)", 'PRINT"[A";TIME-T<400;"]"'], (7, 0x10)),
         ("CTRL+STOP during PAUSE", ["T=TIME:CALL PAUSE(9000)", 'PRINT"[A";TIME-T<400;"]"'], ((6, 2), (7, 0x10))),
         ("STOP during PCMPLAY", ["DEFINT I:" + FILL, 'FOR J=1 TO 40:CALL PCMPLAY(@&HC000,&HCFFF,3):NEXT', 'PRINT"[A";J;"]"'], (7, 0x10)),
         ("CTRL+STOP during PCMPLAY", ["DEFINT I:" + FILL, 'FOR J=1 TO 40:CALL PCMPLAY(@&HC000,&HCFFF,3):NEXT', 'PRINT"[A";J;"]"'],
          ((6, 2), (7, 0x10)))]


def job(machine, what):
    word, forms = what
    if word == "STOP":
        name, lines, key = forms
        r = omsx_repl.run_cases(machine, [("stored", lines)], holds=[key], hold_lead=6.0, hold_secs=7.0, run_gap=30.0)[0] or ""
        rows = [r[i:i + 40].strip() for i in range(0, len(r), 40)] if "\n" not in r else [x.strip() for x in r.split("\n")]
        i = max([k for k, x in enumerate(rows) if x.lower() == "run"] or [0])
        return [f"{name}: " + " | ".join(x for x in rows[i + 1:] if x and not x.startswith("color") and x not in ("Ok", "ZB"))]
    text = WROTE if word == "wrote" else program(word, forms, word == "PAUSE")
    how, log, *_ = run_programs.run(machine, f"trcall{abs(hash(text))}", text, disk_load=True)
    lines = [x.strip() for x in log.replace("\r", "").split("\n") if x.strip()]
    if word == "wrote":
        return ["PCMREC wrote: " + x for x in lines[:-1]]
    d = {}
    for x in lines[:-1]:
        d.setdefault(int(x.split()[0]), " ".join(x.split()[1:]))
    return [f"CALL {word}{f}: {d.get(i, 'nothing: ' + how)}" for i, f in enumerate(forms, 1)]


def measure(machine):
    half = lambda l: (l[::2], l[1::2])  # noqa: E731
    jobs = [("PCMPLAY", x) for x in half(PLAY)] + [("PCMREC", x) for x in half(REC)] + [("PAUSE", PAUSE), ("wrote", None)]
    jobs += [("STOP", s) for s in STOPS]
    with ThreadPoolExecutor(5) as e:
        return [l for part in e.map(lambda j: job(machine, j), jobs) for l in part]


def same(a, b):
    """The same line, or PAUSE's ticks within two."""
    if a == b:
        return True
    x, y = a.rsplit(" ", 1), b.rsplit(" ", 1)
    return x[0] == y[0] and x[0].startswith("CALL PAUSE") and "error" not in a and all(v[1].isdigit() for v in (x, y)) \
        and abs(int(x[1]) - int(y[1])) <= 2


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"]:
        want = [l for l in open(os.path.join(ROOT, "evidence/trcall_probe.out")).read().split("\n") if l and l[0] != "#"]
        got = measure(sys.argv[2])
        bad = [(w, g) for w, g in zip(want, got) if not same(w, g)]
        for w, g in bad:
            print(f"  DIFF {REF}: {w}\n       {sys.argv[2]}: {g}")
        print(f"RESULT: {len(want)} lines, {len(bad)} different" + ("" if bad or len(want) != len(got) else " -- PASS"))
        sys.exit(1 if bad or len(want) != len(got) else 0)
    print("\n".join(measure(REF)))
