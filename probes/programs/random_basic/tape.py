# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers, write files of their own to a tape and read them back; recorded are the values that they print.
"""tape -- files on cassette: gen(seed, n) -> a BASIC program's text.

A test puts one to three files on a new tape, text or bytes, at 1200 or 2400 baud, rewinds it and reads what is on it: whole files, a part of one, or not all of them.
`OUT &H2E,1` asks the emulator for a new tape, 2 rewinds it, anything else says that the program goes on. A machine that waits for the tape for too long gets CTRL+STOP,
which is an error in the answer. The turbo R has no cassette port. No TAB and no comma in a PRINT# to the
tape: the originals take the column from a byte in the file's block that they never set, so it depends on the machine's memory."""
import random

LINES, LIMIT = 9, 2400
GENERATIONS = ["1", "2", "2+"]
BEFORE = r"""
set ::tp_n 0
proc tp_late {n} {if {$n == $::tp_n} {
  keymatrixdown 6 2; keymatrixdown 7 16
  after time 0.5 {keymatrixup 7 16; keymatrixup 6 2}
  after time 60 "tp_late $n"}}
proc tp_do {v} {
  incr ::tp_n
  if {$v == 1} {cassetteplayer new}
  if {$v == 2} {cassetteplayer rewind; cassetteplayer play}
  after time 60 "tp_late $::tp_n"
}
debug set_watchpoint write_io 0x2E {} {tp_do $::wp_last_value}
"""
WORDS = ["HELLO", "a b", "", "12", "-3.5E9", "X,Y", ' "Q" ', "MSX", "  lead", "trail  ", "&H1F", "it's"]


def name(r):
    return "".join(r.choice("ABCDXYZ129") for _ in range(r.randrange(1, 7)))


def text_file(r, ch):
    """the statements that write a text file's contents"""
    out = []
    for _ in range(r.randrange(1, 7)):
        out.append(r.choice([
            lambda: f'PRINT#{ch},"{r.choice(WORDS).replace(chr(34), chr(39))}"', lambda: f"PRINT#{ch},{r.choice(['1', '-2.5', '1/3', '1D10/7', '40000', '&HFF'])}",
            lambda: f'PRINT#{ch},"{r.choice(["AB", "1"])}";{r.randrange(-99, 99)};"C"', lambda: f"PRINT#{ch},STRING$({r.randrange(1, 255)},{r.randrange(58, 127)}){r.choice(['', ';'])}",
            lambda: f"PRINT#{ch},USING\"{r.choice(['##.#', '+###', '**##', '#.##^^^^'])}\";{r.randrange(-50, 50)}/3", lambda: f'PRINT#{ch},"A";",";"B";",";{r.randrange(9)}',
            lambda: f"FOR I=1 TO {r.randrange(2, 30)}:PRINT#{ch},I;I*I:NEXT", lambda: f"PRINT#{ch},CHR$(34)\"x,y\"CHR$(34)\",z\"", lambda: f"PRINT#{ch},\"T\"SPC({r.randrange(5)})\"S\"",
            lambda: f"PRINT#{ch},CHR$({r.choice([1, 7, 9, 10, 13, 27, 127, 200, 255])})\"c\"", lambda: f"PRINT#{ch},", lambda: f"LPRINT LOC({ch});LOF({ch});EOF({ch});",
            lambda: f"INPUT#{ch},A$", lambda: f'LPRINT INPUT$(1,#{ch});'])())
    return out


def reads(r, ch):
    out = []
    for _ in range(r.randrange(1, 9)):
        out.append(r.choice([
            f"INPUT#{ch},A$:GOSUB 900", f"LINE INPUT#{ch},A$:GOSUB 900", f"LINE INPUT#{ch},A$:GOSUB 900", f"INPUT#{ch},A:LPRINT A;", f"INPUT#{ch},A%:LPRINT A%;", f"INPUT#{ch},A$,A:GOSUB 900:LPRINT A;",
            f"A$=INPUT$({r.choice([1, 2, 5, 20, 100, 255])},#{ch}):GOSUB 900", f"LPRINT EOF({ch});", f"LPRINT LOC({ch});", f"LPRINT LOF({ch});", f'PRINT#{ch},"W"',
            f"N=0:FOR I=1 TO 40:IF EOF({ch}) THEN I=40:NEXT:LPRINT N; ELSE LINE INPUT#{ch},A$:N=N+LEN(A$)+1:NEXT:LPRINT N;"]))
    return out


def gen(seed, n=LINES):
    r = random.Random(seed * 7129)
    out = ["10 CLEAR 2500,&HBFFF:DEFINT I-L:MAXFILES=2:ON ERROR GOTO 950", "20 ON STOP GOSUB 940:STOP ON"]
    subs = []
    for i in range(n):
        body = [f"SCREEN ,,,{r.choice([1, 2, 2])}"]
        files, used = [], set()
        for _ in range(r.choice([1, 1, 2, 2, 3])):
            f = name(r)
            while f in used:
                f = name(r)
            used.add(f)
            kind = r.choice("tttb")
            files.append((f, kind))
            shown = r.choice([f, f, f, f.lower(), f + "LONGER"[:max(0, 7 - len(f))] if len(f) == 6 else f])
            files[-1] = (shown, kind)
            if kind == "b":
                size = r.choice([1, 2, 16, 255, 256, 257, r.randrange(1, 900)])
                body.append(f"FOR I=0 TO {size - 1}:POKE &HC000+I,((I MOD 251)*{r.randrange(1, 99)}+{r.randrange(256)}) AND 255:NEXT")
                body.append(f'BSAVE"CAS:{shown}",&HC000,&HC{size - 1:03X}{r.choice(["", ",&HC000"])}')
            else:
                ch = r.choice([1, 1, 2])
                body += [f'OPEN"CAS:{shown}"FOR OUTPUT AS#{ch}', *text_file(r, ch), f"CLOSE{r.choice(['', '#' + str(ch)])}"]
        body.append("OUT &H2E,2")
        for shown, kind in files:
            if r.random() < .2 and shown != files[-1][0]:
                continue                                    # this one is passed over by the next
            asked = r.choice([shown, shown, shown, ""])
            if kind == "b":
                offset = r.choice([0, 0, 0, 0x100, 0x7FF])
                body.append(f"FOR I=0 TO 9:POKE &H{0xC000 + offset:X}+I,0:NEXT")
                body.append(f'BLOAD"CAS:{asked}"' + (f",&H{offset:X}" if offset else ""))
                body.append(f"A=0:FOR I=0 TO 9:A=A*3+PEEK(&H{0xC000 + offset:X}+I):NEXT:LPRINT A;")
            else:
                ch = r.choice([1, 1, 2])
                how = r.choice(["FOR INPUT "] * 12 + ["", "FOR APPEND "])
                body.append(f'OPEN"CAS:{asked}"{how}AS#{ch}')
                body += [*reads(r, ch), "CLOSE"]
        out.append(f'{100 + i} OUT &H2E,1:LPRINT"{100 + i}:";:GOSUB {10000 + 100 * i}:LPRINT')
        subs += [f"{10000 + 100 * i + k} OUT &H2E,0:{s}" for k, s in enumerate(body)] + [f"{10000 + 100 * i + 99} CLOSE:RETURN"]
    out += [f"{100 + n} OUT &H2E,0:END", '900 IF LEN(A$)>40 THEN LPRINT"<"LEFT$(A$,9)LEN(A$)RIGHT$(A$,9)">";:RETURN',
            '905 IF A$="" THEN LPRINT"<>";:RETURN',
            '910 LPRINT"<";:FOR J=1 TO LEN(A$):K=ASC(MID$(A$,J,1)):IF K<32 OR K>126 THEN LPRINT"{"HEX$(K)"}"; ELSE LPRINT CHR$(K);',
            '920 NEXT:LPRINT">";:RETURN', "940 RETURN", '950 LPRINT"E";ERR;:A$="":RESUME NEXT']
    return "\r\n".join(out + subs) + "\r\n"
