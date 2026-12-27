#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: a cartridge of our own with a DEVICE handler that logs how it is called: its registers, DEVICE ($FD99),
# PROCNM, PTRFIL and the first 9 bytes of the file block that points to. No reference ROM byte is read.
"""How BASIC calls a cartridge's DEVICE handler: OPEN, PRINT#, INPUT#, CLOSE, EOF, SAVE, LOAD ... on "FOO:".

usage: python3 evidence/devcart_probe.py [STATEMENT ...]      (about 40 s; exit 1 when a zerobas machine differs)
A `|` in a statement separates typed lines. ZEROBAS_RECORDED=record stores the two references' answers in
tests/recorded/devcart_probe.json, =replay reads them from there and starts only our machines.

A line of the log: the name in PROCNM (when asked, A = FF), the registers, DEVICE, PTRFIL and the block's first bytes.
Compared are the screen, A, C for a byte that is written, E and D at OPEN, DEVICE, and the block's mode and device.
"""
import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib")]
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402,F401

ASM = '''
        org $8000
        db "AB"
        dw 0,0,dev,0,0,0,0,0
LOG:    equ $C000       ; number of records, then 48 bytes a record
dev:    push hl
        push de
        push bc
        push af
        ld a,(LOG)
        cp 80
        jr nc,full
        inc a
        ld (LOG),a
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld d,h
        ld e,l
        add hl,hl
        add hl,de       ; *48
        ld de,LOG
        add hl,de
        ex de,hl
        ld hl,0
        add hl,sp
        ld bc,8
        ldir            ; F A C B E D L H
        ld a,($FD99)
        ld (de),a
        inc de
        ld hl,$FD89
        ld bc,16
        ldir            ; PROCNM
        ld hl,($F864)   ; PTRFIL
        ld a,l
        ld (de),a
        inc de
        ld a,h
        ld (de),a
        inc de
        ld bc,9
        ldir            ; its block's header
full:   pop af
        pop bc
        pop de
        pop hl
        cp $FF
        jr z,ask
        cp 8
        jr z,dinp
        or a
        jr nz,oth
        ld ($F864),hl   ; OPEN: PTRFIL and the mode are the device's to set
        ld (hl),e
        ret
oth:    cp 2
        jr nz,done
        ld hl,($F864)
        ld (hl),0
done:   or a
        ret
dinp:   ld hl,LOG+1
        ld a,(hl)
        inc (hl)
        ld hl,text
        add a,l
        ld l,a
        ld a,(hl)
        or a
        ret nz
        ld a,26
        scf
        ret
ask:    ld hl,$FD89
        ld de,name
cmp:    ld a,(de)
        cp (hl)
        jr nz,no
        inc hl
        inc de
        or a
        jr nz,cmp
        ld a,2
        or a
        ret
no:     scf
        ret
name:   db "FOO",0
text:   db "10 PRINT 5",13,10,"XY,Z",13,10,0
        ds $C000-$,255
'''
MACHINES = {"VG-8020": "Philips_VG_8020", "CF-3300": "National_CF-3300",
            "zerobas": "zerobas_MSX1_EU", "zerobas disk": "zerobas_MSX1_EU_DISK", "zerobas MSX2": "zerobas_MSX2_EU"}
REFS = ("Philips_VG_8020", "National_CF-3300")
DISK = ("National_CF-3300", "zerobas_MSX1_EU_DISK")
STATEMENTS = [
    'OPEN"FOO:"FOR OUTPUT AS#1:PRINT#1,"AB";:CLOSE#1',
    'OPEN"FOO:BAR.TXT"FOR INPUT AS#1:A$=INPUT$(2,#1):CLOSE',
    'OPEN"FOO:"FOR INPUT AS#1:LINEINPUT#1,A$:PRINTA$:INPUT#1,B$,C$:PRINTB$;C$',
    'OPEN"foo:"FOR OUTPUT AS#1',
    'OPEN"FOOD:"FOR OUTPUT AS#1',
    'OPEN"F1O:"FOR OUTPUT AS#1',
    'OPEN"FOO:"AS#1',
    'OPEN"FOO:"FOR APPEND AS#1',
    'OPEN"FOO:"FOR INPUT AS#1:PRINT EOF(1)',
    'OPEN"FOO:"FOR INPUT AS#1:PRINT LOC(1)',
    'OPEN"FOO:"FOR INPUT AS#1:PRINT LOF(1)',
    'OPEN"FOO:"FOR INPUT AS#1:PRINT FPOS(1)',
    'SAVE"FOO:X"',
    'LOAD"FOO:X"',
    'MERGE"FOO:X"',
    'RUN"FOO:X"',
    'BSAVE"FOO:X",0,1',
    'BLOAD"FOO:X"',
    'CLOAD"FOO:X"',
    'OPEN"F:"FOR INPUT AS#1',
    'OPEN"FO O:"FOR INPUT AS#1',
    'OPEN" FOO:"FOR INPUT AS#1',
    'OPEN"FOO"FOR INPUT AS#1',
    'OPEN"1FOO:"FOR INPUT AS#1',
    'OPEN"ABCDEFGHIJKLMNOPQ:"FOR INPUT AS#1',
    'OPEN"ABCDEFGHIJKLMNO:"FOR INPUT AS#1',
    'OPEN"F-O:"FOR INPUT AS#1',
    'OPEN"FOO:"FOR INPUT AS#1:PRINT#1,"A"',
    'OPEN"FOO:"AS#1:GET#1:PRINT 5:PRINT 6',
    'OPEN"FOO:"AS#1:PUT#1:PRINT"AB";:PRINT"C"',
    'OPEN"FOO:"FOR OUTPUT AS#1:A$=INPUT$(1,#1)',
    'OPEN"FOO:"FOR OUTPUT AS#1:INPUT#1,A$',
    'OPEN"FOO:"FOR OUTPUT AS#1:PRINT#1,1,2',
    'OPEN"FOO:"AS#1:PRINT#1,"A";:A$=INPUT$(1,#1):PRINTA$',
    'OPEN"FOO:"FOR INPUT AS#1:A$=INPUT$(20,#1)',
    'OPEN"FOO:"FOR INPUT AS#1:CLEAR',
    'OPEN"FOO:"FOR INPUT AS#1:MAXFILES=2',
    'OPEN"FOO:"FOR INPUT AS#1:NEW',
    'OPEN"FOO:"FOR INPUT AS#1:OPEN"FOO:"FOR INPUT AS#1',
    'OPEN"FOO:"FOR INPUT AS#1:GET#1',
    'OPEN"FOO:"FOR INPUT AS#1 LEN=5',
    'OPEN"FOO:"FOR INPUT AS#1:SAVE"FOO:Y"',
    'SAVE"FOO:Y",A',
    'KILL"FOO:Y"',
    'FILES"FOO:Y"',
    'OPEN"FOO:"FOR OUTPUT AS#1:PRINT#1,USING"##";5;',
    'OPEN"CRT:"FOR OUTPUT AS#1',
    'OPEN"CON:"FOR OUTPUT AS#1',
    'OPEN"FOO:A"FOR OUTPUT AS#1:PRINT#1,TAB(3)"X";',
    'OPEN"FOO:"FOR INPUT AS#1|70 REM',
    '10 REM|20 REM|OPEN"FOO:"FOR INPUT AS#1|10',
    '10 REM|20 REM|OPEN"FOO:"FOR INPUT AS#1|DELETE 20',
    '10 REM|20 REM|OPEN"FOO:"FOR INPUT AS#1|RENUM',
    '10 END|OPEN"FOO:"FOR INPUT AS#1|RUN',
    '10 OPEN"FOO:"FOR INPUT AS#1|RUN',
    '10 OPEN"FOO:"FOR INPUT AS#1:END|RUN',
    '10 OPEN"FOO:"FOR INPUT AS#1:STOP|RUN',
    '10 OPEN"FOO:"FOR INPUT AS#1:DELETE 20|20 REM|RUN',
    'OPEN"FOO:"FOR INPUT AS#1|END',
    'OPEN"FOO:"FOR INPUT AS#1|LOAD"FOO:A"',
    'OPEN"FOO:"FOR INPUT AS#1|MERGE"FOO:A"',
    'OPEN"BAR:X"FOR INPUT AS#1',
    'SAVE"BAR:X"',
    'LOAD"BAR:X"',
    '10 PRINT 1|20 A=2|SAVE"FOO:X"',
    'PRINT FPOS(0)',
    'PRINT FPOS(1)',
    'PRINT FPOS(2)',
    'PRINT FPOS("A")',
    'PRINT FPOS',
    'PRINT FPOS(-1)',
    'PRINT FPOS(300)',
    'PRINT FPOS(#1)',
    'OPEN"CRT:"FOR OUTPUT AS#1:PRINT FPOS(1)',
    'OPEN"GRP:"FOR OUTPUT AS#1:PRINT FPOS(1)',
    'OPEN"FOO:"FOR OUTPUT AS#1:CLOSE:PRINT FPOS(1)',
    '10 A=FPOS(1):FPOSX=2|LIST',
]
# the same on a text with every kind of line end
ENDS = [
    'OPEN"FOO:"FOR INPUT AS#1:LINEINPUT#1,A$:PRINTA$:LINEINPUT#1,B$:PRINTB$',
    'OPEN"FOO:"FOR INPUT AS#1:INPUT#1,A$,B$,C$:PRINTA$;"/";B$;"/";C$',
    'OPEN"FOO:"FOR INPUT AS#1:A$=INPUT$(12,#1):FORI=1TO12:PRINTASC(MID$(A$,I));:NEXT',
    'OPEN"FOO:"AS#1:PUT#1,3',
    'OPEN"FOO:"AS#1:FIELD#1,3 AS A$',
]
# where zerobas is known to answer otherwise: its disk ROM says Bad file name without asking
KNOWN = ('KILL"FOO:Y"', 'FILES"FOO:Y"')
RECORD = os.path.join(ROOT, "tests", "recorded", "devcart_probe.json")


def run(job):
    tmp, i, statement, machine = job
    script = os.path.join(tmp, f"{i}_{machine}.tcl")
    # with a disk ROM the date is asked first: a bare Enter
    lines = ([""] if machine in DISK else []) + ["SCREEN0:WIDTH37:KEYOFF", "POKE&HC000,0:POKE&HC001,0"]
    lines += (("CLS|" if "|" in statement else "CLS:") + statement).split("|")
    gap = 8 if len(lines) < 5 else 5
    end = 24 + gap * (len(lines) - 1) + 14
    s = "set renderer none; set sound_driver null; set throttle off; set power on\n"
    for k, line in enumerate(lines):
        for c in '\\"$[':
            line = line.replace(c, "\\" + c)
        s += f'after time {24 + k * gap} {{type "{line}\\r"}}\n'
    s += (f"after time {end} " "{set o {}; for {set i 0} {$i<960} {incr i} {append o [format %02X [debug read VRAM $i]]}; set l {}; "
          "for {set i 0} {$i<3900} {incr i} {append l [format %02X [debug read memory [expr {0xC000+$i}]]]}; "
          'puts stderr "SCR $o"; puts stderr "LOG $l"; exit}')
    open(script, "w").write(s)
    command = ["openmsx", "-machine", machine, "-carta", os.path.join(tmp, "ends.rom" if statement in ENDS else "d.rom"), "-romtype", "Page2", "-script", script]
    if machine in DISK:
        command += ["-diska", os.path.join(tmp, "dsk")]
    err = subprocess.run(omsx_preflight.guarded(command), capture_output=True, text=True, timeout=100).stderr
    scr, log = re.search(r"SCR (\w+)", err), re.search(r"LOG (\w+)", err)
    if not (scr and log):
        return "<NO READING> " + err[-200:], [], []
    v = bytes.fromhex(scr[1])
    rows = [" ".join("".join(chr(c) if 32 <= c < 127 else " " for c in v[k:k + 40]).split()) for k in range(0, 960, 40)]
    mem = bytes.fromhex(log[1])
    shown, compared = [], []
    for k in range(1, min(mem[0], 80) + 1):
        x = mem[k * 48:k * 48 + 48]
        _, a, c, b, e, d, lo, h = x[:8]
        name = x[9:25].split(b"\0")[0].decode("latin1")
        ptr = x[25] + 256 * x[26]
        shown.append((f"[{name}] " if a == 255 else "") + f"A={a:02X} BC={b:02X}{c:02X} DE={d:02X}{e:02X} HL={h:02X}{lo:02X} "
                     f"DEVICE={x[8]:02X} PTRFIL={ptr:04X}" + (f": {x[27:36].hex(' ')}" if ptr else ""))
        compared.append((a, name if a == 255 else x[8], c if a == 6 else 0, (d, e) if a == 0 else 0, (x[27], x[31]) if ptr else 0))
    return " | ".join(r for r in rows if r not in ("", "Ok", "ZB")), shown, compared


def main():
    mode = os.environ.get("ZEROBAS_RECORDED", "")
    statements = sys.argv[1:] or STATEMENTS + ENDS
    stored = json.load(open(RECORD)) if mode == "replay" else {}
    tmp = tempfile.mkdtemp(prefix="devcart_")
    os.mkdir(os.path.join(tmp, "dsk"))
    text = '"10 PRINT 5",13,10,"XY,Z",13,10'
    assert text in ASM
    for name, source in (("d", ASM), ("ends", ASM.replace(text, '"AB",13,"CD",10,"E,F",26,"GH",13,10'))):
        asm = os.path.join(tmp, name + ".asm")
        open(asm, "w").write(source)
        subprocess.run([os.environ.get("PASMO", "pasmo"), asm, os.path.join(tmp, name + ".rom")], check=True)
    print("# command: python3 evidence/devcart_probe.py")
    jobs = [(tmp, i, s, m) for i, s in enumerate(statements) for m in MACHINES.values()
            if not (stored and m in REFS)]
    with cf.ThreadPoolExecutor(6) as pool:
        got = dict(zip(((j[1], j[3]) for j in jobs), pool.map(run, jobs)))
    if mode == "record":
        json.dump({s: {m: got[i, m] for m in REFS} for i, s in enumerate(statements)}, open(RECORD, "w"), indent=0)
    for i, s in enumerate(statements if stored else []):
        for m in REFS:
            got[i, m] = stored[s][m]
    # as JSON gives them back: lists, no tuples
    got = {k: json.loads(json.dumps(v)) for k, v in got.items()}
    bad = known = 0
    for i, s in enumerate(statements):
        r = {n: got[i, m] for n, m in MACHINES.items()}
        refs = [(r[n][0], r[n][2]) for n in ("VG-8020", "CF-3300")]
        print("== " + s + ("" if refs[0] == refs[1] else "      (the references differ)"))
        for n, (scr, shown, compared) in r.items():
            ours = n.startswith("zerobas")
            wrong = ours and (scr, compared) not in refs
            is_known = wrong and s in KNOWN
            known += is_known
            bad += wrong and not is_known
            if ours and not wrong:
                print(f"  {n}: the same")
                continue
            print(f"  {n}{' differs, as known' if is_known else ' DIFFERS' if wrong else ''}: {scr}")
            for line in shown[:6]:
                print("      " + line)
            if len(shown) > 6:
                print(f"      ... {len(shown)} calls")
    print(f"RESULT: {len(statements)} statements, {bad} of {3 * len(statements)} zerobas runs differ, {known} more as known")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
