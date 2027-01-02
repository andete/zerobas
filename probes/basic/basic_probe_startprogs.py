#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Small programs started in the three ways a program starts, against the real machines: the same screens.
`make startprogs-acceptance`, or this script with the names of the programs to run.

  cart   a program in a BASIC cartridge, no disk ROM: variables, strings, arrays, flow, errors, screen, VDP(),
         STRIG(), INPUT$, machine code. Against the VG-8020.
  disk   files on a disk: AUTOEXEC.BAS, RUN "name", LOAD ,R, BLOAD in its forms, FILES, COPY, CALL. Against the CF-3300.
  typed  lines typed at the prompt: direct statements, stored and changed lines, LIST, DELETE, RUN, CONT, NEW, CTRL+STOP, and
         the text of every error, against the VG-8020; `td_`: with a disk ROM, which has texts of its own, against the CF-3300.

And `hook`: no interrupt can come while the disk ROM's INIT has the timer hook half written, on each generation.

The references' answers are recorded (probes/lib/recorded.py). Clean room: our own programs, the screen.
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
import probe_refcache                                              # noqa: E402
import omsx_preflight                                              # noqa: E402
import bas_tokenise                                                # noqa: E402
from basic_probe_basicrom import build as cartridge                # noqa: E402
from disk_probe_bdos import fat12_add                              # noqa: E402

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
    # CTRL+STOP, Ctrl-C and STOP in a program from a cartridge: nothing stops it, INPUT and LINE INPUT take an empty line
    'romkeys': [
        E,
        'PRINT PEEK(&HFBB1);',
        'A$="OLD":INPUT A$:PRINT A$;PEEK(&HFC9B)',
        'A=5:B=6:INPUT A,B:PRINT A;B',
        'A$="OLD":LINE INPUT A$:PRINT "[";A$;"]"',
        'A$=INPUT$(1):PRINT ASC(A$)',
        'FOR I=1 TO 2500:NEXT:PRINT "END"',
    ],
    'romctrlc': [
        E,
        'A$="OLD":INPUT A$:PRINT A$',
        'A$="OLD":LINE INPUT A$:PRINT "[";A$;"]"',
    ],
    'romstop': [
        E,
        'PRINT "A":FOR I=1 TO 3000:NEXT:PRINT "B"',
        'STOP',
    ],
    'romlist': [                                # and the keys go on doing nothing at the prompt behind it
        E,
        'PRINT "A"',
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
CTRL_STOP = "keymatrixdown 6 2; keymatrixdown 7 16; after time 0.1 {keymatrixup 6 2; keymatrixup 7 16}"
# when keys are pressed: the VG-8020 is at the program after 5.5 seconds
CTRL_C = "keymatrixdown 6 2; keymatrixdown 3 1; after time 0.1 {keymatrixup 6 2; keymatrixup 3 1}"
STOP = "keymatrixdown 7 16; after time 0.1 {keymatrixup 7 16}"
TYPED = {"romkeys": "".join(f"after time {t} {{{CTRL_STOP}}}\n" for t in (8, 9, 10, 11, 12, 14)),
         "romctrlc": "".join(f"after time {t} {{{CTRL_C}}}\n" for t in (8, 9.5)),
         "romstop": f"after time 7 {{{STOP}}}",
         "romlist": 'after time 7 {type "?1:FORI=1TO3000:NEXT:?7\\r"}; after time 12 {' + CTRL_STOP + '}',
         "onstop": "".join(f"after time {t} {{{CTRL_STOP}}}\n" for t in (8, 9, 10)),
         "stophold": f"after time 7.5 {{{CTRL_STOP}}}",
         "inputd": 'after time 7 {type "Q"}; after time 8 {type "XYZ"}'}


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
    "text": {"AUTOEXEC.BAS": b'10 SCREEN 0:WIDTH 37:KEY OFF\r\n20 PRINT "T"\r\n30 GOTO 30\r\n\x1a'},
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


def screen(tmp, name, machine, media, secs, typed=None):
    """The text on the screen `secs` seconds after switching on, as its rows that are not empty."""
    script, out = (os.path.join(tmp, f"{name}_{machine}.{x}") for x in ("tcl", "out"))
    with open(script, "w") as f:
        f.write(f"""set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; set power on
proc bye {{}} {{
  set wide [expr {{[peek 0xFCAF] == 1 ? 32 : 40}}]
  set from [expr {{$wide == 32 ? 0x1800 : 0}}]
  set o ""
  for {{set i 0}} {{$i<24*$wide}} {{incr i}} {{ append o [format %02X [debug read VRAM [expr {{$from+$i}}]]] }}
  set f [open {{{out}}} w]; puts $f "$wide $o"; close $f
  exit
}}
after time {secs} bye
{TYPED.get(name, "") if typed is None else typed}
""")
    cmd = [omsx_preflight.find_omsx(), "-machine", machine, *media, "-script", script]
    env = dict(os.environ, ZEROBAS_DATE_PROMPT="keep")

    def launch():
        try:
            subprocess.run(omsx_preflight.guarded(cmd), capture_output=True, timeout=300, env=env)
        except subprocess.TimeoutExpired:
            return "TIMEOUT"
        return "ok"
    probe_refcache.cached_run(cmd, [out], launch, ok=lambda v: v == "ok")
    if not os.path.exists(out):
        return ["<NO READING>"]
    wide, b = open(out).read().split()
    wide, b = int(wide), bytes.fromhex(b)
    rows = ["".join(chr(c) if 32 <= c < 127 else " " for c in b[i:i + wide]).strip() for i in range(0, len(b), wide)]
    return [t for t in rows if t]


def image(tmp, name, machine, files):
    """An own copy of the empty disk with FILES on it."""
    img = bytearray(open(os.path.join(REPO, "disk", "empty720.dsk"), "rb").read())
    for f, data in files.items():
        stem, _, ext = f.partition(".")
        fat12_add(img, stem, ext, data)
    path = os.path.join(tmp, f"{name}_{machine}.dsk")
    open(path, "wb").write(img)
    return path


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
                       capture_output=True, text=True, timeout=300)
    m = re.search(r"HOOK (\d+) (\d+)", r.stderr + r.stdout)
    return int(m[2]) if m and int(m[1]) else None


OURS = {False: "zerobas_MSX1_EU", True: "zerobas_MSX1_EU_DISK"}
REFS = {False: "Philips_VG_8020", True: "National_CF-3300"}
HOOKS = ("zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK")


def main() -> int:
    only = set(sys.argv[1:])
    known = {*PROGS, *DISKS, *SESSIONS, "hook"}
    if only - known:
        sys.exit(f"no such program: {' '.join(sorted(only - known))}")
    tmp = tempfile.mkdtemp(prefix="zb_startprogs_")
    jobs = {}
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        for name in sorted(known - {"hook"}):
            if only and name not in only:
                continue
            disk = name in DISKS or name.startswith("td_")
            if name in PROGS:
                rom = os.path.join(tmp, name + ".rom")
                cartridge(rom, [(10 * i + 10, t) for i, t in enumerate(PROGS[name])])
            for m in (OURS[disk], REFS[disk]):
                if name in PROGS:
                    args = (["-carta", rom], {"long": 40, "romkeys": 24, "romlist": 24}.get(name, 14))
                elif name in DISKS:
                    args = (["-diska", image(tmp, name, m, DISKS[name])], 75 if name == "copybig" else 30)
                else:           # "": the date
                    typed, secs = typing([*([""] if disk else []), E + ":CLS", *SESSIONS[name]], 14.0 if disk else 9.0)
                    args = (["-diska", image(tmp, name, m, {})] if disk else [], secs + 4 * disk, typed)
                jobs[name, m] = pool.submit(screen, tmp, name, m, *args)
        hooks = {m: pool.submit(hook_open, tmp, m) for m in HOOKS} if not only or "hook" in only else {}
    bad = 0
    for m, job in hooks.items():
        bad += job.result() != 0
        print(f"{'ok  ' if job.result() == 0 else 'FAIL'} hook {m}: {job.result()} writes to a live timer hook with interrupts on")
    names = [n for n, m in jobs if m in OURS.values()]
    for name in names:
        ours, ref = (next(j.result() for (n, m), j in jobs.items() if n == name and m in side.values()) for side in (OURS, REFS))
        same = ours == ref and ours[:1] != ["<NO READING>"] and bool(ours)
        bad += not same
        print(f"{'ok  ' if same else 'FAIL'} {name:9} {ours if same else ''}"[:200])
        if not same:
            print(f"     ours      {ours}\n     reference {ref}")
    print(f"startprogs: {'PASS' if not bad else 'FAIL'} ({len(names)} programs, {bad} differ)")
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
