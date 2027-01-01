# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""busy -- a program at work while its ON INTERVAL routine does work of its own: gen(seed, n) -> a BASIC program's text.

The main program writes and reads files, copies, sorts strings, counts, saves memory, makes errors. The routine uses other variables and other files: it
writes lines, puts records, opens a file to add a line, joins strings, tidies the string space, raises an error. It comes again after about twice the time
it takes. What is printed does not depend on when it came: the main program's results, and whether the routine's file and counts fit N, the times it came."""
import random
import re

LINES = 9
LIMIT = 900
OURS_FIRST = True   # it reads whole files: the originals only get a program our own machines agree on


def cut(printer):
    """An error makes BASIC begin a new line on the printer, and when one comes depends on the moment: blanks and line ends are left out."""
    text = "\n".join(printer)
    return {m[1]: re.sub(r"\s", "", m[2]) for m in re.finditer(r"(?s)(\d{3}):(.*?)(?=\d{3}:|\Z)", text)}


def ticks(r, body):
    """how long until the routine comes again"""
    slow = sum(150 * ("APPEND" in x) + 40 * ("T#3" in x) + 15 * ("PRINT#2" in x) + 10 * ("SQR" in x) + 8 * ("FOR I9" in x) + 4 for x in body)
    return slow + r.randrange(1, slow)


def routine(r):
    """Statements of the interval routine. It owns N, T, T$, U$, V(), I9 and the files #2 to #4."""
    todo = ['PRINT#2,N;"line"', "LSET T$=MKI$(N):PUT#3,(N MOD 4)+1", 'U$=U$+CHR$(65+N MOD 26):IF LEN(U$)>40 THEN U$="u"', 'T=FRE("")', "V(N MOD 5)=V(N MOD 5)+SQR(N)",
            'OPEN"A.TMP"FOR APPEND AS#4:PRINT#4,N:CLOSE#4', "FOR I9=1 TO 9:T=T+I9:NEXT", "GOSUB 8900", "ERROR 99:T=T+1", "LOCATE 0,5:PRINT N;", 'T=INSTR("abcdef",MID$("fedcba",N MOD 6+1,1))',
            "GET#3,(N MOD 4)+1:IF LEN(T$)<>8 THEN M=M+1", 'W$=STRING$(N MOD 50,"w"):W$=""', "T=VAL(STR$(N)):IF T<>N THEN M=M+1", "ON N MOD 2+1 GOSUB 8900,8910"]
    return r.sample(todo, r.randrange(1, 5))


def work(r):
    """Lines of the main program; they own A, B, C, S, A$, B$, C$, D$(), X(), I, J and file #1."""
    n, k, s = r.randrange(3, 14), r.randrange(2, 9), r.randrange(1, 99)
    return r.choice((
        lambda: [f'OPEN"M.TXT"FOR OUTPUT AS#1:FOR I=1 TO {n}:PRINT#1,I*{k};CHR$(64+I):NEXT:CLOSE#1', 'OPEN"M.TXT"FOR INPUT AS#1:S=0',
                 "IF EOF(1)=0 THEN LINE INPUT#1,A$:S=S+VAL(A$)+ASC(RIGHT$(A$,1)):GOTO @", "LPRINT S;LOF(1);:CLOSE#1"],
        lambda: [f'OPEN"R.DAT"AS#1 LEN=16:FIELD#1,6 AS A$,10 AS B$:FOR I=1 TO {n}:LSET A$=STR$(I*{k}):RSET B$=MKI$(I+{s}):PUT#1,I:NEXT',
                 f"S=0:FOR I={n} TO 1 STEP -1:GET#1,I:S=S+VAL(A$)*I+CVI(RIGHT$(B$,2)):NEXT:LPRINT S;LOF(1);:CLOSE#1"],
        lambda: [f"FOR I=0 TO {n}:D$(I)=CHR$(65+(I*{k}+{s}) MOD 26)+STR$(I):NEXT", f"FOR I=0 TO {n - 1}:FOR J=I+1 TO {n}:IF D$(I)>D$(J) THEN SWAP D$(I),D$(J)",
                 f"NEXT J,I:FOR I=0 TO {n}:LPRINT D$(I);:NEXT"],
        lambda: [f'OPEN"C.TXT"FOR OUTPUT AS#1:FOR I=1 TO {n * 4}:PRINT#1,STRING$({k * 2},65);I:NEXT:CLOSE#1:COPY"C.TXT"TO"D.TXT"', 'OPEN"D.TXT"FOR INPUT AS#1:S=0',
                 "IF NOT EOF(1) THEN INPUT#1,A$:S=S+LEN(A$):GOTO @", "LPRINT S;LOF(1);:CLOSE#1"],
        lambda: [f"A=0:FOR I=1 TO {n * 5}:B=I*{k}/7:GOSUB 8920:A=A+C:NEXT:LPRINT A;"],
        lambda: [f"B$=\"\":RESTORE:S=0:FOR I=1 TO {n}:READ A$,A:S=S+A*I:B$=B$+A$:NEXT:LPRINT S;B$;:B$=\"\""],
        lambda: [f'OPEN"K{k}.TXT"FOR OUTPUT AS#1:PRINT#1,"{s}":CLOSE#1:NAME"K{k}.TXT"AS"L{k}.TXT":OPEN"K{k}.TXT"FOR INPUT AS#1', f'OPEN"L{k}.TXT"FOR INPUT AS#1:INPUT#1,A:LPRINT A;:CLOSE#1:KILL"L{k}.TXT":KILL"L{k}.TXT"'],
        lambda: [f'A$=STRING$({n + 9},"-"):FOR I=1 TO {n}:MID$(A$,I)=CHR$(64+I)+"*":C$=LEFT$(A$,I)+MID$(A$,I+1):IF C$<>A$ THEN LPRINT"?";', "NEXT:LPRINT A$;INSTR(A$,\"-\");"],
        lambda: [f"FOR I=0 TO 255:POKE &HD000+I,(I*{k}+{s})AND 255:NEXT:BSAVE\"M.BIN\",&HD000,&HD0FF:FOR I=0 TO 255:POKE &HD000+I,0:NEXT:BLOAD\"M.BIN\"",
                 "S=0:FOR I=0 TO 255:S=S+PEEK(&HD000+I)*(I AND 7):NEXT:LPRINT S;"],
        lambda: [f"FOR I=1 TO {n}:ERROR {r.choice((11, 5, 53, 200))}:A=1/0:S=ASC(\"\"):NEXT:LPRINT I;"],
        lambda: [f"S=0:FOR I=1 TO {n}:FOR J=1 TO {k}:S=S+FNA(I)*J:NEXT J,I:LPRINT S;FNB$(\"{chr(65 + k)}\");"],
        lambda: [f"A$=\"\":FOR I=1 TO {n * 4}:A$=A$+CHR$(48+I MOD 10):B$=RIGHT$(A$,{k}):NEXT:LPRINT A$;B$;LEN(A$);:B$=\"\""],
        lambda: [f"A!=0:B#=0:C%=0:FOR I=1 TO {n * 6}:A!=A!+I/{k}:B#=B#+I/{k}:C%=C%+I:NEXT:LPRINT A!;B#;C%;"],
        lambda: [f'OPEN"M{k}.TXT"FOR OUTPUT AS#1:CLOSE#1:FOR I=1 TO {n}:OPEN"M{k}.TXT"FOR APPEND AS#1:PRINT#1,I:CLOSE#1:NEXT', f'OPEN"M{k}.TXT"FOR INPUT AS#1:A$=INPUT$({n * 3},#1):LPRINT LOF(1);ASC(MID$(A$,{n * 2}));:CLOSE#1'],
    ))()


def gen(seed, n=LINES):
    r = random.Random(f"busy {seed}")
    out = ["1 MAXFILES=5:CLEAR 900,&HCFFF:ON ERROR GOTO 9000:SCREEN 0:WIDTH 37:DIM D$(20),V(5):DEF FNA(X)=X*2+1:DEF FNB$(X$)=X$+X$+\"!\"","2 OPEN\"A.TMP\"FOR OUTPUT AS#4:CLOSE"]
    subs = []
    for i in range(n):
        at, sub = 200 + 40 * i, 5000 + 20 * i
        body = ["N=N+1"] + routine(r) + ["RETURN"]
        L = [f'E$="":N=0:M=0:U$="":F=0:OPEN"T{i}.TXT"FOR OUTPUT AS#2:OPEN"T{i}.DAT"AS#3 LEN=8:FIELD#3,8 AS T$:LSET T$="t":FOR I=1 TO 4:PUT#3,I:NEXT',
             f"LPRINT:LPRINT\"{100 + i}:\";:ON INTERVAL={ticks(r, body)} GOSUB {sub}:INTERVAL ON"]
        for _ in range(r.randrange(2, 5)):
            a = at + len(L)
            L += [x.replace("@", str(a + j)) for j, x in enumerate(work(r))]
        L += [f"IF N<3 THEN {at + len(L)}", 'INTERVAL OFF:CLOSE:LPRINT"/";E$;M;',
              f'K=0:OPEN"T{i}.TXT"FOR INPUT AS#2', f"IF NOT EOF(2) THEN LINE INPUT#2,A$:K=K+1:GOTO {at + len(L) + 3}", "CLOSE:LPRINT K=N OR K=0;"]
        assert len(L) < 40
        out += [f"{at + j} {x}" for j, x in enumerate(L)]
        subs += [f"{sub + j} {x}" for j, x in enumerate(body)]
    out += ["4990 SCREEN 0:END"] + subs
    out += ["8900 T=T+1:RETURN", "8910 T$=T$:RETURN", "8920 C=INT(B*100)/100:RETURN",
            "9000 IF ERR<>99 THEN E$=E$+STR$(ERR):IF LEN(E$)>150 THEN E$=\"long\"", "9010 RESUME NEXT",
            "9100 DATA a,1,b,2,c,3,d,4,e,5,f,6,g,7,h,8,i,9,j,10,k,11,l,12,m,13,n,14"]
    assert all(len(x) < 250 for x in out), max(out, key=len)
    return "\r\n".join(out) + "\r\n"
