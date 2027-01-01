# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs and a cartridge of our own. Of BASIC's published routines only the answer is kept: GETBYT's byte, FRMQNT's word, the type in VALTYP.
"""callcart -- random CALL statements of a cartridge: gen(seed, n) -> a BASIC program's text.

The cartridge's statement is CALL ZB and a letter for each argument: B a byte (GETBYT), Q an address (FRMQNT), E any value (FRMEVL, and FRESTR for a
string), V a variable (PTRGET), which gets a value of the cartridge's. It reads them as cartridges do, by way of CALBAS, writes the answers down at $D000
and raises a Syntax error when a comma or bracket is not there. The arguments are random expressions, right and wrong ones, with DEF FN, arrays and strings;
the statement stands in IF, FOR, a subroutine, behind another one. A test prints the variables, the errors and what the cartridge wrote down."""
import random

import testcart

LINES = 24
LIMIT = 400
ASM = """
CALBAS: equ $0159
PROCNM: equ $FD89
VALTYP: equ $F663
LOG:    equ $D000
STR:    equ $D180
        org $4000
        db "AB"
        dw 0,stmt,0,0,0,0,0,0
stmt:   push hl
        ld hl,PROCNM
        ld a,(hl)
        cp 'Z'
        jp nz,no
        inc hl
        ld a,(hl)
        cp 'B'
        jp nz,no
        inc hl
        ex (sp),hl          ; HL = the text; the letters wait on the stack
        pop de
        push de
        ld a,(de)
        or a
        jp z,last           ; CALL ZB alone
        ld a,(hl)
        cp '('
        jp nz,wrong
next:   call chrgtr
        pop de
        ld a,(de)
        inc de
        push de
        cp 'B'
        jp z,byte
        cp 'Q'
        jp z,addr
        cp 'E'
        jp z,expr
        cp 'V'
        jp z,var
wrong:  ld e,2              ; Syntax error
        ld ix,$406F
        jp CALBAS
more:   dec hl
        call chrgtr
        pop de
        push de
        ld a,(de)
        or a
        ld a,(hl)
        jp z,close
        cp ','
        jp z,next
        jp wrong
close:  cp ')'
        jp nz,wrong
        call chrgtr
last:   pop de
        or a
        ret
no:     pop hl
        scf
        ret
chrgtr: ld ix,$4666       ; RST $10 goes on in BASIC's page 1, where the cartridge is now
        jp CALBAS
byte:   ld ix,$521C
        call CALBAS
        ld a,e
        call log
        jp more
addr:   ld ix,$542F
        call CALBAS
        ld a,d
        call log
        ld a,e
        call log
        jp more
expr:   ld ix,$4C64
        call CALBAS
        ld a,(VALTYP)
        call log
        cp 3
        jp nz,more
        push hl
        ld ix,$67D0
        call CALBAS
        pop hl
        jp more
var:    ld ix,$5EA4
        call CALBAS
        ld a,(VALTYP)
        call log
        push hl
        ld b,0
        ld c,a              ; 2, 3, 4 or 8 bytes at DE
        ld hl,int
        cp 2
        jp z,put
        ld hl,real
        cp 3
        jp nz,put
        push de
        push bc
        ld hl,text
        ld de,STR
        ld bc,5
        ldir
        pop bc
        pop de
        ld hl,desc
put:    ldir
        pop hl
        jp more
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
        ret
int:    dw 1234
real:   db $41,$15,0,0,0,0,0,0
text:   db "XYZZY"
desc:   db 5
        dw STR
        ds $8000-$,255
"""


def __getattr__(name):
    if name == "BEFORE":
        return testcart.insert("callcart", ASM)
    raise AttributeError(name)


HEAD = ["10 CLEAR 900,&HCFFF:ON ERROR GOTO 9000:DEFINT I-L:DEFDBL D", "20 DEF FNA(X)=X*2+1:DEF FNB$(X$)=X$+\"!\":DIM T(5),T$(5),J(3,2)", "30 POKE &HD000,0"]
TAIL = ['800 LPRINT"/";:IF PEEK(&HD000)=0 THEN RETURN', '810 FOR Q=1 TO PEEK(&HD000):LPRINT HEX$(PEEK(&HD000+Q));" ";:NEXT:POKE &HD000,0:RETURN',
        '850 CALL ZBQ(Z):RETURN', "9000 LPRINT\"E\";ERR;:RESUME NEXT"]
NUMBER = ("A", "B", "I", "D", "T(1)", "T(I)", "J(1,2)", "0", "1", "7", "255", "256", "-1", "65535", "65536", "-32768", "-32769", "&HFF", "&O17", "1.5", "2.5#", "1E3", "T(6)")
STRING = ("A$", "B$", "T$(2)", '"x"', '""', '"a,b)"', "CHR$(65)", "STR$(I)", "LEFT$(A$,2)", "FNB$(\"q\")", "STRING$(3,66)", "HEX$(B)", 'B$+"z"', "MID$(A$,2)")
VARIABLE = ("A", "B", "I", "D", "A$", "B$", "T(2)", "T$(3)", "J(0,1)", "N1", "N2$", "N3%", "N4#", "T(I)", "T(9)", "U(3)", "U$(11)", "A%", "A!", " C", "AB C", "T (1)", "5", "\"x\"", "I+1")


def numeric(r, depth=0):
    if depth > 2 or r.random() < .45:
        return r.choice(NUMBER)
    a, b = numeric(r, depth + 1), numeric(r, depth + 1)
    return r.choice((f"{a}+{b}", f"{a}-{b}", f"{a}*{b}", f"{a}/{b}", f"({a})", f"INT({a})", f"FNA({a})", f"ABS({a})", f"{a} MOD 9", f"{a}AND{b}", f"{a}={b}", f"LEN({text(r)})",
                     f"VAL({text(r)})", f"-{a}", f"NOT {a}", f"{a}>{b}", f" {a} ", f"PEEK(&HD000)", f"SGN({a})"))


def text(r):
    return r.choice(STRING)


def call(r):
    """One CALL statement."""
    letters = "".join(r.choice("BBQQEEVVV") for _ in range(r.choice((0, 1, 1, 2, 2, 3, 4))))
    args = []
    for x in letters:
        odd = r.random() < .08
        args.append(r.choice(VARIABLE) if x == "V" else (text(r) if (x == "E") != odd and r.random() < .5 or odd else str(r.randrange(256)) if x == "B" and r.random() < .5 else numeric(r)))
    name = "ZB" + letters
    k = r.random()
    if k < .08:
        name = name.lower()
    elif k < .12:
        name = name[0] + " " + name[1:]
    elif k < .15:
        name = r.choice(("ZA", "ZBX", "Z", "QQ", ""))
    tail = f"({','.join(args)})" if args else ""
    k = r.random()
    if k < .04:
        tail = tail[:-1]
    elif k < .08:
        tail += r.choice((")", " ", ",1", "X", "()"))
    elif k < .12:
        tail = tail.replace(",", " , ").replace("(", " ( ", 1)
    return r.choice(("CALL ", "CALL ", "CALL", "_", "_ ")) + name + tail


def gen(seed, n=LINES):
    r = random.Random(seed * 6271 + 3)
    out = []
    for i in range(n):
        k = 1000 + 20 * i
        body = [f'A={r.choice((0, 3, 200, -7, 1.5, 40000))}:B={r.randrange(300)}:I={r.randrange(6)}:D=1/3:A$="{r.choice(("HELLO", "", "12"))}":B$="b"']
        for _ in range(r.randrange(2, 7)):
            c = call(r)
            body.append(r.choice((c, c, c, c, f"{c}:{call(r)}", f"IF I>2 THEN {c} ELSE {call(r)}", f"IF I>2 THEN {c}:LPRINT\"y\"; ELSE LPRINT\"n\";", f"FOR L=1 TO 3:{c}:NEXT",
                                  f"Z={numeric(r)}:GOSUB 850", f"{c}'remark", f"LPRINT\"p\";:{c}:LPRINT\"q\";")))
        v = r.sample(("A", "B", "I", "D", "A$", "B$", "T(2)", "T$(3)", "J(0,1)", "N1", "N2$", "N3%", "N4#", "A%", "C", "ABC"), 7)
        body.append("LPRINT " + ";".join(v) + ";")
        out.append(f'{k - 1} LPRINT:LPRINT"{100 + i}:";')
        out += [f"{k + j} {x}" for j, x in enumerate(body)] + [f"{k + 18} GOSUB 800"]
    return "\r\n".join(HEAD + ["40 GOTO 999"] + TAIL[:3] + out + ["8999 LPRINT:END"] + TAIL[3:]) + "\r\n"
