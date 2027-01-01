# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; of the machine only published work-area cells are read.
"""chain -- a program that runs another program, and what that one finds: gen(seed, n) -> a BASIC program's text, disk_files(program) -> the other programs.

A test sets up a random state: variables, arrays, DEF FN, DEFINT, files that are open, DATA that was read, ON ERROR, KEY, INTERVAL, STRIG and STOP traps, a
FOR or a GOSUB that is not finished, an error that is being handled, MAXFILES, CLEAR. Then it goes to another program with RUN "X", RUN "X",R or LOAD "X",R,
sometimes after a try with a file that is not there. That program prints what it finds: whether the variables, the functions, the types and the files are
still there, where READ begins, what NEXT and RETURN say, and which traps are on. It goes back with RUN or LOAD, and the next test follows.
Which test it is stands in two cells at $D000. Some of the other programs save themselves in tokens, and later tests run that file."""
import random
import zlib

LINES = 12
LIMIT = 500
OURS_FIRST = True   # a program that shows what the memory held would differ between ours: the originals don't get it
FILES = {}
MAIN = "PROGRAM.BAS"
CELLS = {"ON ERROR": "PEEK(&HF6B9)+PEEK(&HF6BA)<>0", "in handler": "PEEK(&HF6BB)<>0", "MAXFIL": "PEEK(&HF85F)", "FN": "PEEK(&HF6E6)", "SCREEN": "PEEK(&HFCAF)",
         "trap KEY 1": "PEEK(&HFC4C)AND3", "trap KEY 2": "PEEK(&HFC4F)AND3", "trap STOP": "PEEK(&HFC6A)AND3", "trap STRIG": "PEEK(&HFC70)AND3", "trap INTERVAL": "PEEK(&HFC7F)AND3"}


def setup(r):
    """One statement line that leaves something behind."""
    v = r.choice("ABCXYZ")
    return r.choice((
        lambda: f"{v}%={r.randrange(-900, 900)}:{v}$=\"{v * r.randrange(1, 9)}\":{v}={r.randrange(99)}.5",
        lambda: f"{v}$=STRING$({r.randrange(1, 60)},65)+\"Q\"",
        lambda: f"DIM {v}({r.randrange(1, 30)}):{v}(1)=7:{v}$(2)=\"E\"",
        lambda: f"DEF FN{v}(Q)=Q*{r.randrange(2, 9)}",
        lambda: f"DEF FN{v}$(Q$)=Q$+\"!\"",
        lambda: f"{r.choice(('DEFINT', 'DEFSTR', 'DEFDBL', 'DEFSNG'))} {r.choice(('A-C', 'X-Z', 'A-Z', 'Q'))}",
        lambda: 'OPEN"F.TXT"FOR OUTPUT AS#1:PRINT#1,"ONE":PRINT#1,"TWO"',
        lambda: 'OPEN"D.TXT"FOR INPUT AS#1:LINE INPUT#1,L$',
        lambda: 'OPEN"D.TXT"AS#1 LEN=8:FIELD#1,8 AS R$:GET#1,1',
        lambda: f"ON KEY GOSUB 8000,8000:KEY({r.randrange(1, 3)}){r.choice(('ON', 'ON', 'STOP', 'OFF'))}",
        lambda: f"ON INTERVAL=30000 GOSUB 8000:INTERVAL {r.choice(('ON', 'ON', 'STOP', 'OFF'))}",
        lambda: f"ON STOP GOSUB 8000:STOP {r.choice(('ON', 'ON', 'STOP', 'OFF'))}",
        lambda: f"ON STRIG GOSUB 8000:STRIG(0){r.choice(('ON', 'ON', 'STOP', 'OFF'))}",
        lambda: "READ D1,D2",
        lambda: "RESTORE 7010:READ D1",
        lambda: f"ERROR {r.choice((5, 11, 99, 200))}",
        lambda: f"FOR {v}=1 TO 9",
        lambda: f"{v}=RND(-{r.randrange(1, 99)})",
        lambda: f"SCREEN {r.choice((0, 1))}",
        lambda: f"WIDTH {r.randrange(20, 33)}:PRINT\"HELLO\"",
        lambda: f"LPRINT FRE(\"\");:{v}$=SPACE$({r.randrange(200)})",
        lambda: f"CLEAR {r.choice((200, 300, 400, 999))}:ON ERROR GOTO 9000",
        lambda: f"MAXFILES={r.randrange(1, 5)}:ON ERROR GOTO 9000",
        lambda: "SWAP X,Y" if r.random() < .5 else "TRON:TROFF",
    ))()


def look(r):
    """One line of the other program that prints what it finds."""
    v = r.choice("ABCXYZ")
    return r.choice((
        lambda: f"LPRINT {v}%;{v}$;{v};",
        lambda: f"LPRINT {v}(1);{v}$(2);",
        lambda: f"DIM {v}(3):LPRINT \"dim\";",
        lambda: f"LPRINT FN{v}(3);",
        lambda: f"LPRINT FN{v}$(\"Z\");",
        lambda: f"{v}=7/2:LPRINT {v};",
        lambda: f"{v}=\"S\":LPRINT {v};",
        lambda: "LPRINT LOF(1);EOF(1);",
        lambda: "LINE INPUT#1,L$:LPRINT L$;",
        lambda: 'PRINT#1,"THREE":LPRINT LOC(1);',
        lambda: "GET#1,2:LPRINT R$;",
        lambda: "CLOSE#1:OPEN\"D.TXT\"FOR INPUT AS#1:LPRINT INPUT$(3,#1);",
        lambda: 'CLOSE:OPEN"F.TXT"FOR INPUT AS#1:LPRINT LOF(1);:CLOSE',
        lambda: "READ Q$:LPRINT Q$;",
        lambda: "RESTORE:READ Q$,W$:LPRINT Q$;W$;",
        lambda: f"NEXT {v}:LPRINT \"next\";",
        lambda: "NEXT:LPRINT \"next\";",
        lambda: "RETURN",
        lambda: "LPRINT ERR;ERL;",
        lambda: "LPRINT FRE(\"\");",
        lambda: "LPRINT CSRLIN;POS(0);",
        lambda: "LPRINT RND(1);",
        lambda: "ERROR 77",
    ))()


def go(r, name):
    return r.choice((f'RUN"{name}"', f'RUN"{name}",R', f'LOAD"{name}",R', f'RUN"A:{name}",R'))


def other(r, i, saved):
    """The other program of test i."""
    out = [f"{r.choice((1, 5, 10))} REM {'X' * r.randrange(40)}"]
    cells = r.sample(sorted(CELLS), 5)
    out.append("20 LPRINT \"/\";" + "".join(f"{CELLS[c]};" for c in cells))
    if r.random() < .8:
        out.append("30 LPRINT ERR;ERL;:ON ERROR GOTO 900")
    else:
        out.append("30 ON ERROR GOTO 900:RESTORE 800")
    out += [f"{100 + 10 * k} {look(r)}" for k in range(r.randrange(4, 10))]
    out += [f"600 {go(r, MAIN)}", "700 DATA first,second", "800 DATA third,fourth", '900 LPRINT"E";ERR;:RESUME NEXT',
            "8000 RETURN"]
    if saved:
        out.insert(-5, f'500 SAVE"U{i}.BAS"')
    out.insert(-5, "590 POKE &HD000,PEEK(&HD000)+1")
    return "\r\n".join(out) + "\r\n\x1a"


def gen(seed, n=LINES):
    r = random.Random(seed * 104729 + 17)
    files, out, tokens = {"D.TXT": "alpha\r\nbeta\r\ngamma\r\ndelta\r\n\x1a"}, [], []
    for i in range(n):
        body = [setup(r) for _ in range(r.randrange(2, 8))]
        saved = r.random() < .35
        files[f"T{i}.BAS"] = other(r, i, saved)
        target = f"T{i}.BAS"
        if tokens and r.random() < .25:
            target = r.choice(tokens)
        if saved:
            tokens.append(f"U{i}.BAS")
        if r.random() < .2:
            body.append(go(r, "NONE.BAS"))
        how = r.random()
        if how < .15:           # from inside the error handler
            body += [f"ON ERROR GOTO {10000 + 100 * i + 90}:ERROR {r.choice((5, 60, 123))}", "GOTO 9999"]
        elif how < .3:          # from inside a subroutine
            body += [f"GOSUB {10000 + 100 * i + 90}", "GOTO 9999"]
        elif how < .45:
            body.append("ON ERROR GOTO 0")
        for k, x in enumerate(body):
            out.append(f"{10000 + 100 * i + 2 * k} {x}")
        out.append(f"{10000 + 100 * i + 90} {go(r, target)}")
    head = ["1 IF PEEK(&HD001)=165 AND PEEK(&HD002)=90 THEN 3", "2 CLEAR 300,&HCFFF:POKE &HD000,0:POKE &HD001,165:POKE &HD002,90",
            "3 CLOSE:ON ERROR GOTO 9000:INTERVAL OFF:STOP OFF:STRIG(0)OFF:KEY(1)OFF:KEY(2)OFF:DEFSNG A-Z:SCREEN 0:WIDTH 37:RESTORE:N=PEEK(&HD000)",
            f"4 IF N={n} THEN LPRINT:END", '5 LPRINT:LPRINT MID$(STR$(N+100),2);":";:ON N+1 GOTO ' + ",".join(str(100 + i) for i in range(n))]
    head += [f"{100 + i} GOTO {10000 + 100 * i}" for i in range(n)]
    tail = ["7000 DATA 1,2,3", "7010 DATA 4,5,6", "8000 RETURN", '9000 LPRINT"E";ERR;:RESUME NEXT', '9999 LPRINT"lost";:END']
    names = zlib.crc32("".join(k + v for k, v in files.items()).encode())
    program = "\r\n".join(head + tail + out + [f"60000 REM {names}"]) + "\r\n"
    FILES[program] = files
    return program


def disk_files(program):
    return FILES[program]
