# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs and a cartridge of our own; of the machine nothing is read but what the cartridge is called with.
"""device -- random statements on the files of a cartridge: gen(seed, n) -> a BASIC program's text.

The cartridge has the devices DV0: to DV3:, each a small file in RAM at $D200, and writes down at $D000 what BASIC asks it: the function, the mode of an
OPEN, the kind of a GET or PUT. A test opens a few of them, and sometimes a file on the disk beside them, uses PRINT#, PRINT# USING, INPUT#, LINE INPUT#,
INPUT$, EOF, LOC, LOF, FPOS, GET, PUT and CLOSE on them, also in the wrong mode, and prints the answers, the errors and then the list of questions.
PRINT# has no `,` between its items and no TAB(: the column these count from in a file differs between the originals."""
import os
import random
import subprocess
import threading

import probe_tmp

LINES = 24
LIMIT = 500
ASM = """
DEVICE: equ $FD99
PROCNM: equ $FD89
PTRFIL: equ $F864
VALTYP: equ $F663
DAC:    equ $F7F6
LOG:    equ $D000
        org $4000
        db "AB"
        dw 0,0,dev,0,0,0,0,0
dev:    push af
        call log
        pop af
        cp $FF
        jp z,ask
        push de
        push bc
        ld d,a
        ld a,(DEVICE)
        and 3
        rrca
        ld c,a
        and $80
        ld ixl,a
        ld a,c
        and 1
        add a,$D2
        ld ixh,a            ; IX = the file: its length, the place, the bytes
        ld a,d
        pop bc
        pop de
        or a
        jp z,open
        cp 2
        jp z,close
        cp 4
        jp z,getput
        cp 6
        jp z,write
        cp 8
        jp z,read
        cp 18
        jp z,back
        ld b,0
        ld c,(ix+1)
        cp 10
        jp z,value
        ld c,(ix+0)
        cp 12
        jp z,value
        ld c,(ix+1)
        cp 14
        jp z,eof
        ld a,c              ; FPOS
        add a,100
        ld c,a
value:  ld (DAC+2),bc
        ld a,2
        ld (VALTYP),a
        or a
        ret
eof:    ld a,c
        cp (ix+0)
        ld bc,0
        jp c,value
        dec bc
        jp value
open:   ld (PTRFIL),hl
        ld (hl),e
        ld (ix+1),0
        ld a,e
        cp 2
        jp nz,op_log
        ld (ix+0),0
op_log: add a,32
log:    push hl
        push de
        ld hl,LOG
        ld e,(hl)
        ld d,0
        bit 7,e
        jp nz,full
        inc (hl)
        inc hl
        add hl,de
        ld (hl),a
full:   pop de
        pop hl
        or a
        ret
close:  push hl
        ld hl,(PTRFIL)
        ld (hl),0
        pop hl
        or a
        ret
getput: ld a,b
        or 1
        call log
        ex de,hl
skip:   ld a,(hl)
        or a
        ret z
        cp ':'
        ret z
        inc hl
        jp skip
write:  ld a,(ix+0)
        cp 120
        ret nc
        inc (ix+0)
        call place
        ld (hl),c
        pop hl
        or a
        ret
read:   ld a,(ix+1)
        cp (ix+0)
        ld a,26
        ccf
        ret c
        ld a,(ix+1)
        inc (ix+1)
        call place
        ld a,(hl)
        pop hl
        or a
        ret
back:   ld a,(ix+1)
        or a
        ret z
        dec (ix+1)
        ret
place:  ex (sp),hl          ; HL = byte A of the file; the caller's HL waits on the stack
        push hl
        add a,ixl
        add a,2
        ld l,a
        ld a,ixh
        ld h,a
        ret
ask:    push hl
        ld hl,PROCNM
        ld a,(hl)
        cp 'D'
        jp nz,no
        inc hl
        ld a,(hl)
        cp 'V'
        jp nz,no
        inc hl
        ld a,(hl)
        sub '0'
        cp 4
        jp nc,no
        inc hl
        ld l,(hl)
        inc l
        dec l
        jp nz,no
        pop hl
        or a
        ret
no:     pop hl
        scf
        ret
        ds $8000-$,255
"""


LOCK, MADE = threading.Lock(), []


def cartridge():
    """The cartridge's file."""
    with LOCK:
        if not MADE:
            source, path = probe_tmp.tmp("device.asm"), probe_tmp.tmp("device.rom")
            with open(source, "w") as f:
                f.write(ASM)
            subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", source, path], check=True)
            MADE.append(path)
    return MADE[0]


def __getattr__(name):
    if name == "BEFORE":
        return f"cartb {{{cartridge()}}}\n"
    raise AttributeError(name)


HEAD = ["10 CLEAR 900,&HCFFF:MAXFILES=4:ON ERROR GOTO 9000", '20 A$="HELLO":B$="-12.5":C$="abc,DEF":E$="":A%=7:C!=3.25',
        "30 FOR I=0 TO 3:POKE &HD200+I*128,0:POKE &HD201+I*128,0:NEXT:OPEN\"K.TXT\"FOR OUTPUT AS#1:PRINT#1,\"one\":PRINT#1,\"two,2\":PRINT#1,\"three\":CLOSE"]
TAIL = ["800 CLOSE:LPRINT\"/\";:IF PEEK(&HD000)=0 THEN RETURN", '810 FOR Q=1 TO PEEK(&HD000):LPRINT HEX$(PEEK(&HD000+Q));" ";:NEXT:POKE &HD000,0:RETURN',
        "9000 LPRINT\"E\";ERR;:RESUME NEXT"]


def name(r):
    d = f"DV{r.randrange(4)}:"
    return r.choice([d] * 12 + [d + "FILE", d + "A.B", d.lower(), "DV4:", "DV:", "DV0", "K.TXT", "K.TXT", "N.TXT", "DV00:", " " + d, "CRT:", "D V1:"])


def value(r):
    return r.choice(("A$", "B$", "C$", "E$", "A%", "C!", "1/3", "-5", '"x"', "A%*1000", 'CHR$(34)+"q"+CHR$(34)', "STRING$(9,65)", "1E20"))


def statement(r):
    k = r.choice((1, 1, 1, 2, 2, 3))
    return r.choice((
        lambda: f'OPEN"{name(r)}"FOR {r.choice(("INPUT", "INPUT", "OUTPUT", "OUTPUT", "APPEND"))} AS#{k}',
        lambda: f'OPEN"{name(r)}"AS#{k}' + r.choice(("", "", " LEN=9")),
        lambda: f"PRINT#{k},{value(r)}" + r.choice(("", "", ";", f";{value(r)}")),
        lambda: f"PRINT#{k},{value(r)}",
        lambda: f"PRINT#{k},{value(r)};\",\";{value(r)}",
        lambda: f'PRINT#{k},USING"{r.choice(("##.#", "&-", "+###", "!"))}";{value(r)}',
        lambda: f"INPUT#{k},X$:LPRINT X$;\"|\";",
        lambda: f"INPUT#{k},X,Y$:LPRINT X;Y$;\"|\";",
        lambda: f"INPUT#{k},X%:LPRINT X%;",
        lambda: f"LINE INPUT#{k},X$:LPRINT X$;\"|\";",
        lambda: f"X$=INPUT$({r.randrange(1, 9)},#{k}):LPRINT LEN(X$);ASC(X$);",
        lambda: f"X$=INPUT$({r.randrange(1, 4)},{k}):LPRINT LEN(X$);",
        lambda: f"LPRINT {r.choice(('EOF', 'EOF', 'LOC', 'LOF', 'FPOS'))}({k});",
        lambda: f"IF NOT EOF({k}) THEN LINE INPUT#{k},X$:LPRINT X$;\"|\";",
        lambda: f"{r.choice(('GET', 'PUT'))}#{k}{r.choice(('', ',1', ',2', ' ', ',A%'))}:LPRINT\"g\";",
        lambda: f"CLOSE#{k}",
        lambda: f"CLOSE#{k}:" + f'OPEN"DV{r.randrange(4)}:"FOR INPUT AS#{k}',
        lambda: r.choice(("CLOSE", "CLOSE#1,#2", "CLOSE 3", f'KILL"{name(r)}"', f'BSAVE"{name(r)}",&HD400,&HD410', f'NAME"DV0:A"AS"{name(r)}"',
                          f'FIELD#{k},4 AS F$', "MAXFILES=4:ON ERROR GOTO 9000", "CLEAR 900:ON ERROR GOTO 9000", f'PRINT#{k},SPC(3);"z"', f"LSET F$=\"ab\"")),
    ))()


def gen(seed, n=LINES):
    r = random.Random(seed * 7919 + 5)
    out, lines = [], []
    for i in range(n):
        body = [f'OPEN"DV{r.randrange(4)}:"FOR {r.choice(("OUTPUT", "OUTPUT", "INPUT"))} AS#{r.choice((1, 1, 2))}'] + [statement(r) for _ in range(r.randrange(3, 12))]
        lines.append(f'{100 + i} LPRINT:LPRINT"{100 + i}:";')
        k = 1000 + 20 * i
        out += [f"{k + j} {x}" for j, x in enumerate(body)] + [f"{k + 18} GOSUB 800"]
    # the test's lines follow each other: CLEAR and MAXFILES= would lose a GOSUB
    body = []
    for i, x in enumerate(lines):
        k = 1000 + 20 * i
        body += [x.replace(str(100 + i), str(k - 1), 1)] + [y for y in out if k <= int(y.split(" ")[0]) < k + 20]
    return "\r\n".join(HEAD + ["40 GOTO 999"] + TAIL[:2] + body + ["8999 LPRINT:END"] + TAIL[2:]) + "\r\n"
