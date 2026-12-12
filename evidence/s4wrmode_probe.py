#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW 2.4b-2 S4: does SEQWRITE need an FMAKE, or does the CF-3300 accept it on an FCB that FOPEN opened?
BDOS_WRMODE (one global, 1 after FMAKE, 0 after FOPEN) gates our SEQWRITE and picks FCLOSE's write path; the
CF's FCB has no write-open field. Our own code: a stub calls $F37D (C = function, DE = an FCB) from Disk BASIC.
  W1 FOPEN A.DAT, SEQWRITE x2, FCLOSE         -> the three A's, CR, size; A.DAT's records afterwards
  W2 FMAKE E, FCLOSE, FOPEN E, SEQWRITE x2, FCLOSE -> the same for an empty file reopened
  W3 FMAKE X, FMAKE Y, SEQWRITE X / Y, FCLOSE Y first, then X  -> both files
  W4 FMAKE Z, FOPEN A (a reader), SEQWRITE Z, FCLOSE the reader, SEQWRITE Z, FCLOSE Z -> Z and A
A.DAT holds 4 records of 128 bytes, record k all 'A'+k. Black box: our bytes, the published BDOS contract.
    python3 -u scratchpad/s4wrmode_probe.py [MACHINE ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "probes", "disk")]
import omsx_preflight  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

machines = sys.argv[1:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
# stub at $D000: C := (D100), DE := (D101), CALL $F37D, (D103) := A, (D104) := HL, RET
STUB = [0x3A, 0x00, 0xD1, 0x4F, 0xED, 0x5B, 0x01, 0xD1, 0xCD, 0x7D, 0xF3, 0x32, 0x03, 0xD1, 0x22, 0x04, 0xD1, 0xC9]
LINES = [
    "10 CLEAR 500,&HCFFF:DEFUSR=&HD000:FOR I=0 TO 17:READ X:POKE &HD000+I,X:NEXT",
    "20 DATA " + ",".join(str(b) for b in STUB),
    "30 F=26:D=&HD200:GOSUB 900",
    "40 GOTO 100",
    "50 FOR I=0 TO 36:POKE D+I,0:NEXT:FOR I=1 TO 11:POKE D+I,ASC(MID$(N$,I,1)):NEXT:RETURN",
    "60 FOR I=0 TO 127:POKE &HD200+I,L:NEXT:F=21:GOSUB 900:RETURN",
    "70 PRINT \"[\";T$;R1;R2;R3;R4;\"CR\";PEEK(D+32);\"SZ\";PEEK(D+16)+256*PEEK(D+17);\"]\":RETURN",
    # W1
    '100 N$="A       DAT":D=&HD300:GOSUB 50:F=15:GOSUB 900:R1=R:L=97:GOSUB 60:R2=R:L=98:GOSUB 60:R3=R',
    '110 F=16:GOSUB 900:R4=R:T$="W1":GOSUB 70',
    # W2
    '200 N$="E       DAT":D=&HD340:GOSUB 50:F=22:GOSUB 900:F=16:GOSUB 900:GOSUB 50:F=15:GOSUB 900:R1=R',
    '210 L=101:GOSUB 60:R2=R:L=102:GOSUB 60:R3=R:F=16:GOSUB 900:R4=R:T$="W2":GOSUB 70',
    # W3
    '300 N$="X       DAT":D=&HD380:GOSUB 50:F=22:GOSUB 900:N$="Y       DAT":D=&HD3C0:GOSUB 50:F=22:GOSUB 900',
    '310 D=&HD380:L=120:GOSUB 60:R1=R:D=&HD3C0:L=121:GOSUB 60:R2=R:F=16:GOSUB 900:R3=R',
    '320 D=&HD380:F=16:GOSUB 900:R4=R:T$="W3":GOSUB 70',
    # W4
    '400 N$="Z       DAT":D=&HD400:GOSUB 50:F=22:GOSUB 900:N$="A       DAT":D=&HD440:GOSUB 50:F=15:GOSUB 900',
    '410 D=&HD400:L=122:GOSUB 60:R1=R:D=&HD440:F=16:GOSUB 900:R2=R',
    '420 D=&HD400:L=119:GOSUB 60:R3=R:F=16:GOSUB 900:R4=R:T$="W4":GOSUB 70',
    '500 ON ERROR GOTO 560:FOR J=1 TO 5:READ G$:GOSUB 540:NEXT:END',
    '520 DATA "A.DAT","E.DAT","X.DAT","Y.DAT","Z.DAT"',
    '540 OPEN G$ FOR INPUT AS #1:S$="":L=LOF(1):FOR K=1 TO INT(L/128):A$=INPUT$(128,1):S$=S$+LEFT$(A$,1):NEXT',
    '550 CLOSE #1:PRINT "[F ";G$;" ";L;" ";S$;"]":RETURN',
    '560 PRINT "[F ";G$;" ERR";ERR;L;S$;"]":RESUME 570',
    '570 CLOSE #1:RETURN',
    "900 POKE &HD100,F:POKE &HD101,D AND 255:POKE &HD102,INT(D/256) AND 255:Z=USR(0):R=PEEK(&HD103):RETURN",
    "RUN"]
for m in machines:
    td = tempfile.mkdtemp()
    dsk = os.path.join(td, "d.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    img = bytearray(open(dsk, "rb").read())
    fat12_add(img, "A", "DAT", b"".join(bytes([0x41 + k]) * 128 for k in range(4)))
    open(dsk, "wb").write(img)
    fl = os.path.join(td, "out.txt")
    typed = "".join(ln.replace('"', '\\"').replace("$", "\\$").replace("[", "\\[").replace("]", "\\]") + "\\r"
                    for ln in LINES)
    tcl = "\n".join([
        "set throttle off", f"set ::fl [open {{{fl}}} w]",
        "proc rd16 {a} { expr {[debug read memory $a] + 256*[debug read memory [expr {$a+1}]]} }",
        "after time 14 { type \"\\r\" }",
        f"after time 22 {{ type \"{typed}\" }}",
        "after time 400 { if {[debug read memory 0xFCAF] == 0} {set b [rd16 0xF3B3]; set w 40} else {set b [rd16 0xF3BD]; set w 32}; "
        "binary scan [debug read_block VRAM $b [expr {$w*24}]] H* h; puts $::fl \"SCREEN $w $h\"; close $::fl; exit }"])
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
    print(f"== {m}   (log {td})")
    for ln in open(fl).read().splitlines():
        if ln.startswith("SCREEN "):
            w, b = int(ln.split()[1]), bytes.fromhex(ln.split()[2])
            txt = "".join(chr(c) if 32 <= c < 127 else " " for c in b)
            rows = [txt[i:i + w] for i in range(0, len(txt), w)]
            for r in rows:
                if r.strip():
                    print("   |", r.rstrip())
