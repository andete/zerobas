#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The small BASIC (tools/loader_rom.py) against the full one: the same programs, the same screens.
`make loader-acceptance`.

The small BASIC runs on the C-BIOS MSX1 image without a BASIC, in its four variants (EU, general, Brazil, Japan). Two sets:

  cart   a program in a BASIC cartridge, no disk ROM: variables, strings, arrays, flow, errors, screen, VDP(),
         STRIG(), INPUT$, machine code. A statement that is left out must give error 2.
  disk   files on a disk, with our disk ROM: AUTOEXEC.BAS, RUN "name", LOAD ,R, BLOAD in its forms, FILES, COPY, CALL.

`start`: the start screen with a disk ROM, which is SCREEN 1 on a Japanese machine.
And `hook`: no interrupt can come while the disk ROM's INIT has the timer hook half written, on either BASIC.

With --prompt it is the small BASIC that has a prompt (`make loaderprompt-acceptance`), and a third set comes with it:

  typed  lines typed at the prompt: direct statements, stored and changed lines, LIST, RUN, CONT, NEW, CTRL+STOP, and
         the text of every error; `td_`: with a disk ROM, which has texts of its own.

Two differences are meant and allowed for: an error is a number instead of a text, and the small BASIC has no
prompt after a program ends. With --prompt neither is: it has the texts and the prompt. The full BASIC is held against the reference machines by the other suites.

Every run has its own openMSX folder, so no machine is installed for it. Clean room: our own ROMs and programs,
the screen.
"""
from __future__ import annotations

import concurrent.futures
import os
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "probes", "disk"), HERE]
import probe_tmp                                                   # noqa: E402,F401
import tempfile                                                    # noqa: E402
import omsx_preflight                                              # noqa: E402
import bas_tokenise                                                # noqa: E402
from basic_probe_basicrom import build as cartridge                # noqa: E402

E = "SCREEN 0:WIDTH 37:KEY OFF"
PROGS = {
    'hello': [
        E,
        'PRINT "HELLO";1+2',
        'GOTO 30',
    ],
    'vars': [
        E,
        'A=5:B$="X":C%=7:D#=1.5:PRINT A;B$;C%;D#',
        'DIM Q(10),W$(5):Q(3)=4:W$(2)="YZ":PRINT Q(3);W$(2)',
        'PRINT 10/4;7\\2;7 MOD 3;-3;2*3.5;&HFF;1E3',
        'GOTO 50',
    ],
    'flow': [
        E,
        'FOR I=1 TO 3:PRINT I;:NEXT:PRINT',
        'GOSUB 80',
        'ON 2 GOTO 50,60',
        'PRINT "NO"',
        'IF I=4 THEN PRINT "FOUR" ELSE PRINT "NOT"',
        'GOTO 70',
        'PRINT "SUB";:RETURN',
    ],
    'strs': [
        E,
        'A$="HELLO":PRINT LEFT$(A$,2);RIGHT$(A$,2);MID$(A$,2,3);LEN(A$);ASC(A$)',
        'PRINT CHR$(65);STR$(12);VAL("34");HEX$(255);STRING$(3,"*");SPACE$(2);"!"',
        'FOR I=1 TO 300:B$=A$+STR$(I):NEXT:PRINT B$',
        'GOTO 50',
    ],
    'data': [
        E,
        'READ A,B$,C%:PRINT A;B$;C%',
        'RESTORE 50:READ A:PRINT A',
        'DATA 1.5,TXT,3',
        'DATA 9',
        'GOTO 60',
    ],
    'mach': [
        E,
        'DEFINT A-Z:FOR I=0 TO 4:READ V:POKE &HD000+I,V:NEXT',
        'DEF USR=&HD000:X=USR(0)',
        'PRINT PEEK(&HD100);VPEEK(0);INP(&HA8)=INP(&HA8)',
        'DATA 175,50,0,209,201',
        'OUT &HAA,INP(&HAA):VPOKE 200,66:PRINT PEEK(-1)>=0',
        'GOTO 70',
    ],
    'scr': [
        'SCREEN 2,2:COLOR 15,1,1:SCREEN 1:SCREEN 0:WIDTH 40:LOCATE 5,5:PRINT "AT"',
        'LOCATE 0,8:PRINT SGN(-2);ABS(-3);INT(2.7);PEEK(&HF3E0)',
        'BEEP:CLS:PRINT "CLEAR"',
        'GOTO 40',
    ],
    'clear': [
        'CLEAR 100,&HD000',
        E,
        'MAXFILES=1:PRINT PEEK(&HFC4B)',
        'CLOSE:PRINT "OK"',
        'GOTO 50',
    ],
    'err': [
        'ON ERROR GOTO 50',
        E,
        'ERROR 11',
        'PRINT "BACK":GOTO 60',
        'PRINT ERR;ERL:RESUME NEXT',
        'GOTO 60',
    ],
    'math': [
        E,
        'PRINT 1/3;1E10;1D-5;123456789#',
        'PRINT 5 AND 3;5 OR 3;5 XOR 3;NOT 0;1<2;"A"<"B"',
        'PRINT 40000!-1;-5\\2;-5 MOD 3;32767+1',
        'DEFSNG A:DEFSTR S:DEFDBL D:A=1/3:S="Q":D=1/3:PRINT A;S;D',
        'A%=2.6:PRINT A%;INT(-2.5);SGN(0);ABS(-1.5)',
        'GOTO 70',
    ],
    'arr': [
        E,
        'DIM A(3,3),B$(20):FOR I=0 TO 3:FOR J=0 TO 3:A(I,J)=I*J:NEXT J,I:PRINT A(3,3);A(2,1)',
        'FOR I=1 TO 20:B$(I)=STRING$(I,64+I):NEXT:PRINT B$(20);B$(3)',
        'C(5)=7:PRINT C(5):E$=B$(2)+B$(1):PRINT E$',
        'A(9,9)=1',
    ],
    'loop': [
        E,
        'FOR I=10 TO 1 STEP -3:PRINT I;:NEXT',
        'FOR I=1 TO 3:FOR J=1 TO 2:PRINT I*J;:NEXT J:NEXT I',
        'I=0',
        'I=I+1:IF I<5 THEN 50 ELSE PRINT I',
        'FOR X=0 TO 1 STEP .25:PRINT X;:NEXT:STOP',
    ],
    'prnt': [
        E,
        'PRINT "A","B":PRINT "C";:PRINT "D"',
        'PRINT:PRINT 1;-1;"X";2.50',
        'REM NOTHING',
        "' ALSO",
        '?"Q";CHR$(13);CHR$(10);"R":END',
    ],
    'errs': [
        E,
        'ON ERROR GOTO 100',
        'X=1/0',
        'A$=1',
        'GOTO 9999',
        'READ Q',
        'X=VAL("12AB"):PRINT X',
        'ON ERROR GOTO 0:NEXT',
        'END',
        'PRINT ERR;ERL;:RESUME NEXT',
    ],
    'key': [
        E,
        'KEY ON:LOCATE 3,3:PRINT "K"',
        'LOCATE ,5,1:PRINT INKEY$;"I"',
        'GOTO 40',
    ],
    'vram': [
        'SCREEN 2:VPOKE 100,55:A=VPEEK(100):COLOR 15,4,7:SCREEN 1:SCREEN 0:KEY OFF:PRINT A',
        'PRINT PEEK(&HF3E9);PEEK(&HF3EA);PEEK(&HF3EB)',
        'OUT &H98,0:DEF USR3=&H9F:PRINT PEEK(&HF39A+6)',
        'X=TIME:PRINT X>=0',
        'GOTO 50',
    ],
    'long': [
        E,
        'T=0:FOR I=1 TO 2000:T=T+I:NEXT:PRINT T',
        'A$="":FOR I=1 TO 200:A$=A$+"X":NEXT:PRINT LEN(A$)',
        'GOSUB 60:GOSUB 60:PRINT Z',
        'GOTO 50',
        'Z=Z+1:RETURN',
    ],
    'vdp': [
        E,
        'PRINT VDP(0);VDP(1);VDP(7):VDP(7)=&H1F:PRINT VDP(7);PEEK(&HF3E6)',
        'VDP(1)=VDP(1) AND &HBF:VDP(1)=VDP(1) OR &H40:PRINT VDP(1);VDP(8)>=0',
        'ON ERROR GOTO 90',
        'VDP(8)=1',
        'VDP(1)=256',
        'PRINT VDP(9)',
        'GOTO 80',
        'PRINT ERR;ERL:RESUME NEXT',
    ],
    'strig': [
        E,
        'FOR I=0 TO 4:PRINT STRIG(I);:NEXT:PRINT STICK(0)',
        'ON ERROR GOTO 60',
        'PRINT STRIG(5)',
        'GOTO 50',
        'PRINT ERR;ERL:RESUME NEXT',
    ],
    'inputd': [
        E,
        'PRINT "?":A$=INPUT$(1):PRINT "[";A$;"]":A$=INPUT$(3):PRINT "[";A$;"]";LEN(A$)',
        'ON ERROR GOTO 60',
        'A$=INPUT$(0)',
        'GOTO 50',
        'PRINT ERR;ERL:RESUME NEXT',
    ],
    'nodisk': [
        E,
        'ON ERROR GOTO 60',
        'CALL FORMAT',
        '_XYZ',
        'GOTO 50',
        'PRINT ERR;ERL:RESUME NEXT',
    ],
    'fixed': [                                  # MS-BASIC's addresses that games enter: RUN, a plain return, FCERR
        E,
        'IF PEEK(&HD000)=1 THEN 50',
        'POKE &HD000,1:DEF USR=&H73AC:X=USR(0)',
        'PRINT "NO RUN":GOTO 40',
        'POKE &HD000,0:ON ERROR GOTO 90:PRINT "RUN AGAIN"',
        'DEF USR=&H4EF8:X=USR(0):PRINT "BACK"',
        'DEF USR=&H475A:X=USR(0)',
        'GOTO 80',
        'PRINT ERR;ERL:RESUME NEXT',
    ],
    'fre': [
        'CLEAR 100',
        E,
        'PRINT FRE("")',
        'A$=STRING$(30,"A"):PRINT FRE("")',
        'A$="":PRINT FRE(A$)',
        'A=FRE(0):DIM B(50):C=FRE(0):PRINT A-C;A>9999',
        'GOTO 70',
    ],
    'onstop': [                                 # Ctrl+STOP three times: trapped, trapped, a break
        E,
        'ON STOP GOSUB 60:STOP ON',
        'PRINT "START"',
        'I=I+1:GOTO 40',
        '',
        'N=N+1:PRINT "TRAP";N:IF N=2 THEN STOP OFF:PRINT "OFF"',
        'RETURN',
    ],
    'stophold': [                               # STOP STOP keeps the press for STOP ON
        E,
        'ON STOP GOSUB 60:STOP ON:STOP STOP',
        'PRINT "HELD":T=TIME',
        'IF TIME<T+300 THEN 40',
        'PRINT "ON":STOP ON:N=1:N=N:GOTO 70',
        'PRINT "TRAP":STOP OFF:RETURN',
        'GOTO 70',
    ],
    'noerr': [
        E,
        'FOR I=1 TO 2',
        'FOO=3:PRINT FOO',
        'NEXT:RETURN',
    ],
}
ONLY_SMALL = {                                  # what the small BASIC says to a statement it does not have
    "left": ([E, "PLAY \"C\""], ["Error 2 in 20"]),
    "left3": ([E, "TRON"], ["Error 2 in 20"]),
    "left4": ([E, "SOUND 7,56"], ["Error 2 in 20"]),
    "left2": ([E, "PRINT 2^3"], ["Error 2 in 20"]),
}


CTRL_STOP = "keymatrixdown 6 2; keymatrixdown 7 16; after time 0.1 {keymatrixup 6 2; keymatrixup 7 16}"
TYPED = {"onstop": "".join(f"after time {t} {{{CTRL_STOP}}}\n" for t in (6, 7, 8)),
         "stophold": f"after time 6 {{{CTRL_STOP}}}",
         "inputd": 'after time 7 {type "Q"}; after time 8 {type "XYZ"}'}


# a program saved as text: no tokeniser, and no line to name
KEYS_40, KEYS_32 = "color  auto   goto   list   run", "color auto  goto  list  run"
ONLY_SMALL_DISK = {"text": ["ZB Disk BASIC 1.0", "Error 2", KEYS_40]}


def bas(*lines):
    return bas_tokenise.make_basic_file([(10 * i + 10, t) for i, t in enumerate(lines)], 0x8001)


def binary(at, data):
    return b"\xfe" + struct.pack("<HHH", at, at + len(data) - 1, at) + data


CODE = bytes([0x3E, 42, 0x32, 0x00, 0xD1, 0xC9])     # ld a,42 / ld ($D100),a / ret
DISKS = {
    "auto": {"AUTOEXEC.BAS": bas(E, 'PRINT "AUTO"', "GOTO 30")},
    "run": {"AUTOEXEC.BAS": bas(E, 'PRINT "ONE"', 'RUN "NEXT.BAS"'), "NEXT.BAS": bas('PRINT "TWO"', "GOTO 20")},
    "load": {"AUTOEXEC.BAS": bas(E, 'LOAD "NEXT.BAS",R'), "NEXT.BAS": bas('PRINT "THREE"', "GOTO 20")},
    "bload": {"AUTOEXEC.BAS": bas(E, 'BLOAD "M.BIN"', "PRINT PEEK(&HD000)",
                                  "DEF USR=&HD000:X=USR(0):PRINT PEEK(&HD100)", "GOTO 50"),
              "M.BIN": binary(0xD000, CODE)},
    "bloadr": {"AUTOEXEC.BAS": bas(E, 'BLOAD "M.BIN",R', "PRINT PEEK(&HD100)", "GOTO 40"),
               "M.BIN": binary(0xD000, CODE)},
    "bloads": {"AUTOEXEC.BAS": bas(E, 'BLOAD "S.SCR",S', "GOTO 30"), "S.SCR": binary(200, b"FROM DISK TO SCREEN")},
    "offset": {"AUTOEXEC.BAS": bas(E, 'BLOAD "M.BIN",256:PRINT PEEK(&HD100)',
                                   'A$="M.BIN":BLOAD A$,R:PRINT PEEK(&HD100)', "GOTO 40"),
               "M.BIN": binary(0xD000, CODE)},
    "nofile": {"AUTOEXEC.BAS": bas(E, "ON ERROR GOTO 50", 'BLOAD "NONE.BIN"', "GOTO 40",
                                   "PRINT ERR;ERL:RESUME NEXT")},
    "files": {"AUTOEXEC.BAS": bas(E, "FILES", 'PRINT:PRINT "-":FILES "*.TXT"', 'PRINT:PRINT "-":ON ERROR GOTO 70',
                                  'FILES "NONE.*"', "GOTO 60", "PRINT ERR;ERL:RESUME NEXT"),
              "A.TXT": b"one", "B.TXT": b"two", "C.BIN": binary(0xD000, CODE)},
    "copy": {"AUTOEXEC.BAS": bas(E, "ON ERROR GOTO 90", 'COPY "M.BIN" TO "N.BIN"', 'BLOAD "N.BIN",R:PRINT PEEK(&HD100)',
                                 'COPY "*.TXT" TO "*.BAK":FILES "*.BAK":PRINT', 'COPY "NONE" TO "X"', 'COPY "M.BIN"',
                                 "GOTO 80", "PRINT ERR;ERL:RESUME NEXT"),
             "M.BIN": binary(0xD000, CODE), "A.TXT": b"one", "B.TXT": b"two"},
    "copybig": {"AUTOEXEC.BAS": bas("CLEAR 200,&HCFFF:" + E, 'COPY "BIG.BIN" TO "B2.BIN":COPY "B2.BIN" TO "B3.BIN"',
                                    'BLOAD "B3.BIN":PRINT PEEK(&HA000);PEEK(&HA8FF);PEEK(&HB6FF)', "GOTO 40"),
                "BIG.BIN": binary(0xA000, bytes((i * 7 + (i >> 8)) & 255 for i in range(0x1700)))},
    "call": {"AUTOEXEC.BAS": bas(E, "ON ERROR GOTO 60", "CALL SYSTEM", "CALL XYZ", "GOTO 50", "PRINT ERR;ERL:RESUME NEXT")},
    "text": {"AUTOEXEC.BAS": b'10 PRINT "T"\r\n20 GOTO 20\r\n\x1a'},
    "list": {"AUTOEXEC.BAS": bas("CLEAR 200,&HCFFF:" + E,
                                 "FOR I=1 TO 2:READ F$:BLOAD F$,R:PRINT F$;PEEK(&HD100):NEXT", "GOTO 30",
                                 "DATA M.BIN,N.BIN"),
             "M.BIN": binary(0xD000, CODE), "N.BIN": binary(0xD010, CODE.replace(b"\x2a", b"\x2b"))},
}

# Lines typed at the prompt; ^C at the end is CTRL+STOP instead of Enter.
SESSIONS = {
    "t_hello": ['PRINT "HELLO";1+2'],
    "t_prog": ["10 FOR I=1 TO 3", "20 PRINT I;", "30 NEXT", "LIST", "RUN"],
    "t_edit": ["10 A=1", "30 PRINT A", "20 A=A+4", "10", "15 A=7", "LIST", "RUN", "LIST 20-"],
    "t_errs": ["PRINT 1/0", "GOTO 99", "10 GOTO 99", "RUN", "FOO=", "NEXT"],
    "t_list": ['10 PRINT "A";&HFF;1.5#;-3;&O17:REM x', "20 IF A=1 THEN 10 ELSE GOSUB 10:' note",
               '30 DATA a b,"c:d":DEFINT A-Z', '40 A$=CHR$(65)+LEFT$("XY",1)', "LIST"],
    "t_ranges": ["10 A=1", "20 B=2", "30 C=3", "LIST 20", "LIST -20", "LIST 20-30", "LIST .", "LIST 25"],
    "t_delete": ["10 A=1", "20 B=2", "30 C=3", "40 D=4", "50 E=5", "DELETE 20", "LIST", "DELETE 30-40", "LIST", "DELETE -10", "LIST"],
    "t_delerr": ["10 PRINT 1:STOP", "20 PRINT 2", "DELETE 15", "DELETE 20-10", "DELETE 10,20", "DELETE", "RUN", "DELETE 99", "CONT"],
    "t_delrun": ["10 A=5", "20 DELETE 10:PRINT 9", "30 PRINT 7", "RUN", "PRINT A", "LIST", "DELETE .", "LIST"],
    "t_new": ["10 PRINT 5", "NEW", "LIST", "20 PRINT 6", "RUN"],
    "t_stop": ["10 PRINT 1:STOP", "20 PRINT 2", "RUN", "CONT", "CONT"],
    "t_vars": ["A=5:B$=\"X\"", "PRINT A;B$", "10 PRINT A", "RUN", "PRINT A"],
    "t_loop": ["10 GOTO 10", "RUN", "^C", "PRINT 7"],
    "t_break": ["PRINT 1^C", "PRINT 8"],
    "t_long": ['10 PRINT "ONE LINE THAT GOES ON TO THE NEXT ROW OF THE SCREEN"', "LIST", "RUN"],
    **{f"t_text{i}": [f"ERROR {n}" for n in codes] for i, codes in enumerate(
        [range(1, 8), range(8, 15), range(15, 22), range(22, 29), range(49, 56), range(56, 61), (70, 71, 72, 255)])},
    "t_inline": ["10 ERROR 13", "RUN", "20 ERROR 200", "RUN 20", "10 GOTO 30", "RUN"],
    "td_text1": [f"ERROR {n}" for n in range(59, 66)],
    "td_text2": [f"ERROR {n}" for n in range(66, 73)],
}


TEXTS = {"NEXT without FOR": 1, "Syntax error": 2, "RETURN without GOSUB": 3, "Out of DATA": 4,
         "Illegal function call": 5, "Overflow": 6, "Out of memory": 7, "Undefined line number": 8,
         "Subscript out of range": 9, "Division by zero": 11, "Type mismatch": 13, "Out of string space": 14}


# C-BIOS's other MSX1 variants, by the ending of the machine's name: the general one, Brazil and Japan
VARIANTS = {"GEN": "", "BR": "_BR", "JP": "_JP"}


def typing(lines, at):
    """Tcl that types `lines` from second `at` on; and when it is done."""
    out = ""
    for ln in lines:
        text = ln.removesuffix("^C")
        if text:
            out += f"after time {at:.2f} {{type {{{text}}}}}\n"
            at += len(text) * 0.14 + 0.6
        out += (f"after time {at:.2f} {{{CTRL_STOP}}}\n" if ln.endswith("^C") else
                f"after time {at:.2f} {{keymatrixdown 7 128; after time 0.1 {{keymatrixup 7 128}}}}\n")
        at += 1.2
    return out, at + 1


def install(tmp, prompt=False):
    """The machines in `tmp`, from the ones `make machines` installed. The small ROM is the same in each variant of C-BIOS;
    only the main ROM below $4000 is the variant's own. With a prompt it has code there too: an image for each variant."""
    share = os.path.join(tmp, "machines")
    os.makedirs(share)
    rom = open(os.path.join(REPO, "build", "loader-c-bios.rom"), "rb").read()
    for name, base in (("SMALL", "zerobas_CBIOS_MSX1_EU"), ("SMALLD", "zerobas_CBIOS_MSX1_EU_DISK"),
                       *((k + n, f"zerobas_CBIOS_MSX1{v}{d}") for n, v in VARIANTS.items()
                         for k, d in (("SMALL_", ""), ("SMALLD_", "_DISK"))),
                       ("FULL", "zerobas_MSX1_EU"), ("FULLD", "zerobas_MSX1_EU_DISK")):
        path = omsx_preflight.machine_xml(base)
        if not path:
            sys.exit(f"INSTRUMENT FAULT: no machine {base}: `make machines` first")
        text = open(path).read()
        if name.startswith("SMALL"):
            main = re.findall(r"<filename>([^<]*cbios_main_msx1\w*\.rom)", text)
            if len(main) != 1:
                sys.exit(f"INSTRUMENT FAULT: {base} has no C-BIOS main ROM to replace")
            small = os.path.join(tmp, name + ".rom")
            own = os.path.basename(main[0]).replace("cbios_main_msx1", "prompt-c-bios" if prompt else "cbios_with_basic")
            image = open(os.path.join(REPO, "build", own), "rb").read()
            if not prompt:
                image = image[:0x4000] + rom[0x4000:]
            if b"Init ROM in slot" in image:
                sys.exit(f"{own} names the slots of the ROMs it starts: a machine with a BASIC does not")
            open(small, "wb").write(image)
            text = text.replace(main[0], small)
        open(os.path.join(share, name + ".xml"), "w").write(text)


def screen(tmp, name, machine, media, secs, typed=None):
    script = os.path.join(tmp, f"{name}_{machine}.tcl")
    with open(script, "w") as f:
        f.write(f"""set renderer none; set sound_driver null; set throttle off; set power on
proc bye {{}} {{
  set o ""
  set wide [expr {{[peek 0xFCAF] == 1 ? 32 : 40}}]
  set from [expr {{$wide == 32 ? 0x1800 : 0}}]
  for {{set i 0}} {{$i<24*$wide}} {{incr i}} {{ append o [format %02X [debug read VRAM [expr {{$from+$i}}]]] }}
  puts stderr "SCR $wide $o"
  exit
}}
after time {secs} bye
{TYPED.get(name, "") if typed is None else typed}
""")
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, *media, "-script", script]),
                       capture_output=True, text=True, timeout=100, env=dict(os.environ, OPENMSX_USER_DATA=tmp))
    m = re.search(r"SCR (\d+) (\w+)", r.stderr + r.stdout)
    if not m:
        return ["<NO READING> " + (r.stderr + r.stdout)[-200:]]
    wide, b = int(m[1]), bytes.fromhex(m[2])
    rows = ["".join(chr(c) if 32 <= c < 127 else " " for c in b[i:i + wide]).strip() for i in range(0, len(b), wide)]
    return [t for t in rows if t]


def hook_open(tmp, machine):
    """How often the timer hook was written past its first byte with interrupts on while that byte was a CALLF: an
    interrupt there would call an address made of the old bytes. None = it was never written."""
    script = os.path.join(tmp, f"hook_{machine}.tcl")
    with open(script, "w") as f:
        f.write("""set renderer none; set sound_driver null; set throttle off; set power on
set all 0; set open 0
debug set_watchpoint write_mem {0xFDA0 0xFDA3} {[peek 0xFD9F] == 0xF7} {incr all; if {[reg iff] != 0} {incr open}}
after time 8 {puts stderr "HOOK $all $open"; exit}
""")
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", script]),
                       capture_output=True, text=True, timeout=100, env=dict(os.environ, OPENMSX_USER_DATA=tmp))
    m = re.search(r"HOOK (\d+) (\d+)", r.stderr + r.stdout)
    return int(m[2]) if m and int(m[1]) else None


# The start screen with a disk ROM: SCRMOD, LINLEN and LINL40 of the CF-3300 (Japan) and the VG-8020
START = {"_JP": "1 29 39", "": "0 37 37"}


def start_screen(tmp, machine):
    script = os.path.join(tmp, f"start_{machine}.tcl")
    with open(script, "w") as f:
        f.write("""set renderer none; set sound_driver null; set throttle off; set power on
after time 12 {puts stderr "START [peek 0xFCAF] [peek 0xF3B0] [peek 0xF3AE]"; exit}
""")
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", script]),
                       capture_output=True, text=True, timeout=100, env=dict(os.environ, OPENMSX_USER_DATA=tmp))
    m = re.search(r"START (\d+ \d+ \d+)", r.stderr + r.stdout)
    return m[1] if m else None


def alike(rows, prompt=False):
    """The full BASIC's screen as the small one would show it."""
    for text, n in () if prompt else TEXTS.items():
        rows = [re.sub("^" + text, f"Error {n}", t) for t in rows]
    return rows[:rows.index("ZB")] if "ZB" in rows and not prompt else rows


def main() -> int:
    prompt = "--prompt" in sys.argv[1:]
    only = set(sys.argv[1:]) - {"--prompt"}
    tmp = tempfile.mkdtemp(prefix="zb_loader_")
    install(tmp, prompt)
    # openMSX is started with this folder as its own, and the check of the machines reads the same variable
    os.environ["OPENMSX_USER_DATA"] = tmp
    jobs = {}
    kinds = ("", *("_" + v for v in VARIANTS))
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for n, prog in [*PROGS.items(), *((n, p) for n, (p, _) in ONLY_SMALL.items())]:
            if only and n not in only:
                continue
            rom = os.path.join(tmp, n + ".rom")
            cartridge(rom, [(10 * i + 10, t) for i, t in enumerate(prog)])
            for m in [*("SMALL" + k for k in kinds), *(["FULL"] if n not in ONLY_SMALL else [])]:
                jobs["cart", n, m] = pool.submit(screen, tmp, n, m, ["-carta", rom], 12)
        for n, files in DISKS.items():
            if only and n not in only:
                continue
            for m in [*("SMALLD" + k for k in kinds), *(["FULLD"] if n not in ONLY_SMALL_DISK else [])]:
                d = os.path.join(tmp, f"{n}_{m}")
                os.makedirs(d)
                for f, data in files.items():
                    open(os.path.join(d, f), "wb").write(data)
                jobs["disk", n, m] = pool.submit(screen, tmp, "d" + n, m, ["-diska", d], 45 if n == "copybig" else 16)
        for n, lines in SESSIONS.items() if prompt else ():
            if only and n not in only:
                continue
            typed, secs = typing([*([""] if n.startswith("td_") else []), E + ":CLS", *lines], 12.0 if n.startswith("td_") else 8.0)     # "": the date
            disk = "D" if n.startswith("td_") else ""
            for m in [*("SMALL" + disk + k for k in kinds), "FULL" + disk]:
                media = []
                if disk:
                    media = ["-diska", os.path.join(tmp, f"{n}_{m}")]
                    os.makedirs(media[1])
                jobs["typed", n, m] = pool.submit(screen, tmp, n, m, media, secs + 4 * bool(disk), typed)
        hooks = {m: pool.submit(hook_open, tmp, m) for m in (*("SMALLD" + k for k in kinds), "FULLD")} if not only or "hook" in only else {}
        starts = {k: pool.submit(start_screen, tmp, "SMALLD" + k) for k in kinds} if not only or "start" in only else {}
    bad = 0
    for k, job in starts.items():
        n, want = job.result(), START.get(k, START[""])
        bad += n != want
        print(f"start screen {k[1:] or 'EU':3} {'SAME' if n == want else 'DIFFERS'} SCRMOD, LINLEN, LINL40: {n}, the reference {want}")
    for m, job in hooks.items():
        n = job.result()
        bad += n != 0
        print(f"boot hook {m:10} {'SAME' if n == 0 else 'DIFFERS'} writes to a live timer hook with interrupts on: {n}")
    for (kind, n, m), job in jobs.items():
        if not m.startswith("SMALL"):
            continue
        got = job.result()
        want = ONLY_SMALL[n][1] if n in ONLY_SMALL else ONLY_SMALL_DISK[n] if n in ONLY_SMALL_DISK else alike(jobs[kind, n, "FULLD" if kind == "disk" or n.startswith("td_") else "FULL"].result(), prompt)
        if prompt and n in ONLY_SMALL:
            want = ["Syntax error in 20", "ZB"]
        if prompt and n in ONLY_SMALL_DISK:
            want = [want[0], "Syntax error", "ZB", want[-1]]
        if m.endswith("_JP") and n in ONLY_SMALL_DISK:      # it stays in the start screen: the CF-3300's key line there
            want = [KEYS_32 if t == KEYS_40 else t for t in want]
        same = got == want and bool(got) and not got[0].startswith("<NO")
        bad += not same
        variant = m.partition("_")[2] or "EU"
        if variant == "EU" or not same:
            print(f"{kind} {n:7} {variant:3} {'SAME' if same else 'DIFFERS'} {got if same else ''}")
        if not same:
            print(f"     small {got}\n     full  {want}")
    runs = [j for j in jobs if j[2].startswith("SMALL")]
    print(f"loader gate: {'PASS' if not bad else 'FAIL'} ({len(runs) // len(kinds)} programs on {len(kinds)} variants of C-BIOS, "
          f"{len(runs)} runs, {bad} differ)")
    return 1 if bad or not (jobs or hooks or starts) else 0


if __name__ == "__main__":
    raise SystemExit(main())
