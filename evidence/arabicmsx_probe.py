#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""arabicmsx_probe -- what an Arabic MSX adds to BASIC: the CALL statements, the codes of the keys, text from right to left, the printer.

    python3 evidence/arabicmsx_probe.py [MACHINE[+EXTENSION] ...]      (writes to the screen; the record is arabicmsx_probe.out)

The statements are those of the Sakhr AX-170 User Manual (1987), pages 40-42. A machine needs a drive (+Sony_HBD-F1).

CLEAN-ROOM: BASIC programs of our own go in; the text comes out, as codes from the screen's name table and as what BASIC prints. The shapes of
the letters are never read, and never shown: the printer gets them as pictures, so its data is reported only by its kind. HCOPY, CHCOPY and SPAINT
are left out for the same reason. No PEEK of the machine's memory outside the published work area.
The entries $4010 to $401F of the Arabic ROM are published nowhere. Joost allowed calling them: one value in, in A, and only the registers looked at after the
return. The other registers point at a buffer of our own, which is not looked at. An answer that is no code we know is counted, not shown.
Joost also allowed looking at what $401C and $401F send to the printer. Only the size is shown, and whether our own text and a picture command are in it.
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import basrun  # noqa: E402
import msxrun  # noqa: E402
import provenance  # noqa: E402

MACHINES = ["Al_Alamiah_AX170+Sony_HBD-F1", "Bawareth_Perfect_MSX1+Sony_HBD-F1", "Al_Alamiah_AX370"]
WORD = "CHR$(229)+CHR$(234)+CHR$(210)+CHR$(199)+CHR$(230)"       # meem yeh zain alef noon, the word of the BASIC book's example
MODES = ["200 CALL LATIN:RETURN", "210 CALL ENGL:RETURN", "220 CALL ARB0:RETURN", "230 CALL ARB1:RETURN", "240 CALL ARB2:RETURN"]
CELLS = ['10 LPRINT "CGPNT ";HEX$(PEEK(&HF91F));" ";HEX$(PEEK(&HF920));" ";HEX$(PEEK(&HF921));" EXPTBL";PEEK(&HFCC1);PEEK(&HFCC2);PEEK(&HFCC3);PEEK(&HFCC4);"FREE";FRE(0)',
         "20 CALL MENU"]
# the name table in each mode, as column=code
LAYOUT = ["10 DEFINT A-Z:SCREEN 0:WIDTH 40:KEY OFF:A$=" + WORD,
          "30 FOR M=0 TO 4:ON M+1 GOSUB 200,210,220,230,240",
          '50 CLS:PRINT A$:PRINT "ab";A$;"12":PRINT 34;-5',
          '60 LPRINT "MODE ";MID$("LATINENGL ARB0 ARB1 ARB2 ",M*5+1,5);" LEN";LEN(A$)',
          "70 FOR Y=0 TO 7:Z=0:FOR X=0 TO 39:V=VPEEK(Y*40+X):IF V<>32 AND V<>0 THEN LPRINT MID$(STR$(X),2);\"=\";MID$(STR$(V),2);\" \";:Z=1",
          "80 NEXT:IF Z THEN LPRINT \"(line\";Y;\")\"", "85 NEXT:NEXT", "90 CALL LATIN:CALL MENU", *MODES]
JOIN = ["10 DEFINT A-Z:DIM U(255):SCREEN 0:WIDTH 40:CALL LATIN", "12 E=0:FOR N=33 TO 126:CLS:PRINT CHR$(N);:IF VPEEK(0)<>N THEN E=E+1",
        '14 NEXT:LPRINT "ASCII codes that change on the screen";E:CALL ARB1', '20 LPRINT "keep their shape before beh: ";',
        "30 FOR N=193 TO 234:IF N>218 AND N<225 THEN 60", '40 A$=CHR$(N):GOSUB 310:Z=V:A$=CHR$(N)+CHR$(200):GOSUB 310:IF V=Z THEN LPRINT HEX$(N);" ";',
        "50 U(V)=1:U(Z)=1:A$=CHR$(200)+CHR$(N):GOSUB 320:A$=A$+CHR$(200):GOSUB 320",
        '60 NEXT:S=0:FOR I=0 TO 255:S=S+U(I):NEXT:LPRINT:LPRINT "shapes for the letters";S', "95 CALL LATIN:CALL MENU",
        "310 CLS:PRINT:PRINT A$;:V=VPEEK(79):RETURN", "320 CLS:PRINT:PRINT A$;:U(VPEEK(78))=1:RETURN"]
CALLS = ["ARB0", "ARB1", "ARB2", "ENGL", "LATIN", "NOCON", "RECON", "INDVAL", "ARBVAL", "ARBNUM", "INDNUM", "DCOLOR", "FNKEY", 'ASTR("123",X$)', 'ESTR("123",X$)',
         "PRESORT(L$,X$)", "PRESEND(L$,X$)", "COMPRESS(L$,X$)", 'GPRINT("x")', "ARB3"]


def statements():
    p = ["10 CLEAR 2000:DEFINT A-Z:L$=CHR$(229)+CHR$(228)+CHR$(199)+CHR$(230)"]
    for i, w in enumerate(CALLS):
        n, q = 100 + 10 * i, w.split("(")[0]
        screen = "SCREEN 2:" if q == "GPRINT" else ""
        p += [f'{n} ON ERROR GOTO {n + 3}:X$="":{screen}CALL {w}', f'{n + 1} LPRINT "{q} ok";:IF X$<>"" THEN FOR I=1 TO LEN(X$):LPRINT ASC(MID$(X$,I));:NEXT',
              f"{n + 2} LPRINT:GOTO {n + 10}", f'{n + 3} E=ERR:LPRINT "{q} error";E:RESUME {n + 10}']
    return p + [f"{100 + 10 * len(CALLS)} CALL LATIN:CALL MENU"]


def keys(shift):
    """The 48 keys of rows 0 to 5 after one press of CODE. The program looks at the keyboard once a second, the script presses a key once a second."""
    press = "after time 0.3 {keymatrixdown 6 16}; after time 0.45 {keymatrixup 6 16};" + ("after time 1.2 {keymatrixdown 6 1};" if shift else "")
    before = ('proc go {} { if {[catch {get_screen} s]} {set s ""}; if {[string first "@@GO" $s] < 0} { after time 0.05 go; return }; ' + press +
              ' for {set i 0} {$i<48} {incr i} { after time [expr {2.0+$i}] "keymatrixdown [expr {$i/8}] [expr {1<<($i%8)}]"; '
              'after time [expr {2.12+$i}] "keymatrixup [expr {$i/8}] [expr {1<<($i%8)}]" } }\nafter time 1 go\n')
    program = ["10 DEFINT A-Z:DIM C(60):CALL LATIN", '20 PRINT "@@GO":IF INKEY$<>"" THEN 20', "30 T!=TIME+75:FOR I=0 TO 48", "40 IF TIME<T! THEN 40",
               '45 A$=INKEY$:IF A$<>"" THEN C(I)=ASC(A$)', "47 T!=T!+50", '48 IF INKEY$<>"" THEN 48',
               "50 NEXT:FOR I=1 TO 48:LPRINT C(I);:IF I MOD 16=0 THEN LPRINT", "60 NEXT:CALL MENU"]
    return program, before


def typed(shift):
    program, before = keys(shift)
    return lambda m: text(m, program, 90, before)


def text(machine, program, limit=60, before=""):
    """what the program printed; the Bawareth adds ESC 5 and zeros, and loses the start of the first text, so a row of dots goes first"""
    a = basrun.run(['5 LPRINT STRING$(70,"."):LPRINT STRING$(70,".")', *program], [machine], limit=limit, before=before)[machine]
    return [x for x in (x.replace("\x1b5", "").replace("\0", "").strip() for x in a.printer) if x.strip(".")]


# our own code at $D000: IYh = the slot at $D0F3, IX = the entry at $D0F0, A = the value at $D0F2, HL and DE = $D100, BC = 0; CALSLT; HL, DE, BC and AF go to $D0E0
CALLER = bytes.fromhex("FD2AF2D0 DD2AF0D0 2100D1 1100D1 010000 3AF2D0 CD1C00 22E0D0 ED53E2D0 ED43E4D0 F5 E1 22E6D0 FB C9")
# only codes with a published meaning: ASCII, the digits (the Sakhr manual), the letters and vowel signs (ECMA-114)
LETTERS = [0x20, 0x41, *range(0xB0, 0xBA), *range(0xC1, 0xDB), *range(0xE0, 0xF3)]


def call(machine, entry, values):
    """A after the return, for each value in A"""
    data = [f"{x:02X}" for x in [*CALLER, *values]]
    program = ["10 CLEAR 300,&HCFFF:DEFINT B-Z:DIM R(100)", f'20 FOR I=0 TO {len(CALLER) - 1}:READ B$:POKE &HD000+I,VAL("&H"+B$):NEXT',
               f"30 POKE &HD0F0,&H{entry & 255:02X}:POKE &HD0F1,&H{entry >> 8:02X}:POKE &HD0F3,PEEK(&HF91F):DEFUSR=&HD000",
               f'40 FOR N=0 TO {len(values) - 1}:READ B$:POKE &HD0F2,VAL("&H"+B$):X=USR(0):R(N)=PEEK(&HD0E7):NEXT',
               f'50 FOR N=0 TO {len(values) - 1}:LPRINT "A=";RIGHT$("0"+HEX$(R(N)),2):NEXT:CALL MENU',
               *(f"{900 + i} DATA {','.join(data[i:i + 40])}" for i in range(0, len(data), 40))]
    got = [int(x[2:], 16) for x in text(machine, program) if re.fullmatch("A=[0-9A-F]{2}", x)]
    return got if len(got) == len(values) else None


def entries(machine):
    joins, unknown, shapes = (call(machine, e, LETTERS) for e in (0x4010, 0x4013, 0x4016))
    if not (joins and unknown and shapes):
        return ["no answer"]
    out = [f"$4010 gives {k} for " + " ".join(f"{v:02X}" for v, a in zip(LETTERS, joins) if a == k) for k in sorted(set(joins))]
    out.append("$4013 gives " + ("the value plus 1" if all(a == v + 1 for v, a in zip(LETTERS, unknown)) else f"{len(set(unknown))} different answers to {len(LETTERS)} values"))
    out.append("$4016 gives " + " ".join(f"{v:02X}:{a:02X}" for v, a in zip(LETTERS, shapes)))
    back = call(machine, 0x4019, shapes) or []
    wrong = [f"{v:02X}" for v, a in zip(LETTERS, back) if a != v]
    out.append(f"$4019 gives the letter back for {len(back) - len(wrong)} of {len(back)} answers of $4016" + (", not for " + " ".join(wrong) if wrong else ""))
    few = [0x41, 0xC8, 0xE5]
    return out + [f"${e:04X} gives " + ("no answer" if not a else f"{a[0]:02X} for every value" if len(set(a)) == 1 else f"{len(set(a))} different answers") for e in (0x401C, 0x401F) for a in [call(machine, e, few)]]


def sends(machine):
    """What $401C and $401F send to the printer, with our own text on the screen: sizes, our text, a picture command or not"""
    out = []
    for entry in (0x401C, 0x401F):
        for mode in (0, 1, 2):
            show = "LINE(0,0)-(255,0)" if mode == 2 else 'LOCATE 3,4:PRINT "HELLO 123"'
            data = [f"{x:02X}" for x in CALLER]
            program = ["10 CLEAR 300,&HCFFF:DEFINT B-Z", f'20 FOR I=0 TO {len(CALLER) - 1}:READ B$:POKE &HD000+I,VAL("&H"+B$):NEXT',
                       f"30 POKE &HD0F0,&H{entry & 255:02X}:POKE &HD0F1,&H{entry >> 8:02X}:POKE &HD0F2,65:POKE &HD0F3,PEEK(&HF91F):DEFUSR=&HD000",
                       f'40 SCREEN {mode}:{show}:LPRINT "<<";:X=USR(0):LPRINT ">>":CALL MENU', f"900 DATA {','.join(data)}"]
            r = msxrun.start(machine, "after time 34 {close $::out; exit}\n", disks={"a": msxrun.disk({"AUTOEXEC.BAS": basrun.START, "PROGRAM.BAS": "\n".join(program)})})
            start, end = r.printer.find(b"<<"), r.printer.rfind(b">>")
            sent = r.printer[start + 2:end] if 0 <= start < end else None
            if sent is None:
                what = "no answer"
            elif not sent:
                what = "nothing"
            else:
                what = f"{len(sent)} bytes in {sent.count(bytes([10]))} lines, our text {'in it' if b'HELLO 123' in sent else 'not in it'}, {'a' if bytes([27]) + b'S' in sent else 'no'} picture command"
            out.append(f"${entry:04X} in SCREEN {mode} sends {what}")
    return out


def printer(machine):
    """How a letter goes to the printer: only the kind."""
    program = 'LPRINT "abc";CHR$(229);"abc"'
    r = msxrun.start(machine, "after time 34 {close $::out; exit}\n", disks={"a": msxrun.disk({"AUTOEXEC.BAS": basrun.START, "PROGRAM.BAS": "10 " + program})})
    between = r.printer.split(b"abc")[1] if r.printer.count(b"abc") == 2 else b"?"
    if re.fullmatch(rb"\x1bS0008.{8}", between, re.S):
        return ["a picture: ESC S 0008 and 8 bytes"]
    code = re.fullmatch(rb"\x1b4(.)\x1b5", between, re.S)
    return [f"a code: ESC 4, {code[1][0]}, ESC 5" if code else f"{len(between)} bytes of another kind"]


def main():
    machines = sys.argv[1:] or MACHINES
    provenance.stamp(machines)
    parts = [("cells, and the free memory with one drive", lambda m: text(m, CELLS)), ("statements", lambda m: text(m, statements())), ("the word on the screen: column=code", lambda m: text(m, LAYOUT)),
             ("letters", lambda m: text(m, JOIN, 170)), ("keys, Arabic mode", typed(False)),
             ("keys, Arabic mode, SHIFT", typed(True)), ("LPRINT of a letter", printer),
             ("entries of the Arabic ROM: A in, A out", entries),
             ("entries of the Arabic ROM: what goes to the printer", sends)]
    print("Drives: the machine's own, or a Sony HBD-F1. The AX370 ran with another version of its disk ROM than openMSX's machine file names.")
    with ThreadPoolExecutor(3) as pool:
        for title, part in parts:
            answers = {}
            these = machines + (["Philips_VG_8020+Sony_HBD-F1"] if title.startswith("cells") else [])
            for m, lines in zip(these, pool.map(part, these)):
                answers.setdefault("\n".join("  " + x for x in lines if x), []).append(m)
            for answer, who in answers.items():
                print(f"== {title}: {' '.join(who)}\n{answer or '  no answer'}")


if __name__ == "__main__":
    main()
