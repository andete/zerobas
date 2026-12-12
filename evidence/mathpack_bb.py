#!/usr/bin/env python3
"""Black-box MS-BASIC math-pack entries on a reference machine: a USR routine in RAM loads DAC, ARG, VALTYP
and BC:DE from a RAM block, CALLs the entry, and copies DAC, ARG, VALTYP and BC/DE/HL/AF back; BASIC prints
them. Inputs in, outputs out; no ROM byte is read.

    python3 -u scratchpad/mathpack_bb.py MACHINE ENTRY VALTYP DAC16hex ARG16hex BC DE [A SRChex]
With A and SRC: A is loaded too, and HL points at SRC's bytes (placed at $D180).
"""
import re, subprocess, sys
m, entry, vt, dac, arg, bc, de = sys.argv[1:8]
areg, src = (sys.argv[8], sys.argv[9]) if len(sys.argv) > 9 else (None, "")
entry = int(entry, 16); bc = int(bc, 16); de = int(de, 16)
IN, OUT = 0xD100, 0xD140
code = [0x21, IN & 255, IN >> 8, 0x11, 0xF6, 0xF7, 0x01, 8, 0, 0xED, 0xB0,          # ld hl,IN / ld de,DAC / ldir 8
        0x11, 0x47, 0xF8, 0x01, 8, 0, 0xED, 0xB0,                                   # ld de,ARG / ldir 8
        0x7E, 0x32, 0x63, 0xF6,                                                     # ld a,(hl) / ld (VALTYP),a
        0x01, bc & 255, bc >> 8, 0x11, de & 255, de >> 8,                           # ld bc / ld de
        ] + ([0x21, 0x80, 0xD1, 0x3E, int(areg, 16)] if areg else []) + [               # ld hl,$D180 / ld a,n
        0xCD, entry & 255, entry >> 8,                                              # call entry
        0xF5, 0xE5, 0xD5, 0xC5,                                                     # push af/hl/de/bc
        0x21, 0xF6, 0xF7, 0x11, OUT & 255, OUT >> 8, 0x01, 8, 0, 0xED, 0xB0,         # DAC -> OUT
        0x21, 0x47, 0xF8, 0x01, 8, 0, 0xED, 0xB0,                                   # ARG -> OUT+8
        0x3A, 0x63, 0xF6, 0x12, 0x13,                                               # VALTYP -> OUT+16
        0xE1, 0xEB, 0x73, 0x23, 0x72, 0x23, 0xEB,                                   # bc -> OUT+17
        0xE1, 0xEB, 0x73, 0x23, 0x72, 0x23, 0xEB,                                   # de
        0xE1, 0xEB, 0x73, 0x23, 0x72, 0x23, 0xEB,                                   # hl
        0xE1, 0xEB, 0x73, 0x23, 0x72, 0x23, 0xEB,                                   # af -> OUT+23
        0x21, 0x80, 0xD1, 0x11, (OUT + 25) & 255, OUT >> 8, 0x01, 8, 0, 0xED, 0xB0,  # $D180.. -> OUT+25
        0xC9]
inb = bytes.fromhex(dac) + bytes.fromhex(arg) + bytes([int(vt)])
srcb = bytes.fromhex(src)
h = "".join("%02X" % b for b in code)
hi = "".join("%02X" % b for b in inb)
lines = ['CLEAR 1000', 'A$="%s"' % h[:200], 'B$="%s"' % h[200:], 'C$="%s"' % hi,
         'D$=A$+B$:FOR I=0 TO LEN(D$)/2-1:POKE &HD000+I,VAL("&H"+MID$(D$,2*I+1,2)):NEXT',
         'FOR I=0 TO 16:POKE &HD100+I,VAL("&H"+MID$(C$,2*I+1,2)):NEXT',
         'S$="%s":FOR I=1 TO LEN(S$)/2:POKE &HD17F+I,VAL("&H"+MID$(S$,2*I-1,2)):NEXT' % srcb.hex().upper(),
         'DEF USR=&HD000', 'X=USR(0)',
         'FOR I=0 TO 32:PRINT RIGHT$("0"+HEX$(PEEK(&HD140+I)),2);:NEXT']
r = subprocess.run(["python3", "-u", "scratchpad/xchanload.py", "--machine", m, "--line", " || ".join(lines)],
                   capture_output=True, text=True, env=dict(__import__("os").environ, ZEROBAS_REFCACHE="0"))
scr = [l[4:].rstrip() for l in r.stdout.splitlines() if l.startswith("  |")]
hexrows = [l.strip() for l in scr if re.fullmatch(r"[0-9A-F]{8,}", l.strip())]
for i in [0] if hexrows else []:
    if True:
        o = "".join(hexrows).replace(" ", "")[:66]
        print("DAC=%s ARG=%s VALTYP=%s BC=%s DE=%s HL=%s AF=%s" % (o[0:16], o[16:32], o[32:34], o[36:38] + o[34:36],
              o[40:42] + o[38:40], o[44:46] + o[42:44], o[48:50] + o[46:48]) + " MEM=" + o[50:66])
        break
print("\n".join(scr[-1:]))
