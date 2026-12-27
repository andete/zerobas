#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""BIOS facts noted during C-BIOS 0.32's port, on the references and on our machines, from one test cartridge of our own:

    start    LINL40, LINL32 and BUFMIN as a cartridge's INIT finds them
    fstpos   FSTPOS's row ($FBCA) after a line feed that scrolls (from 16 and from 0), one that does not, and after ESC M
    setc     SETC in SCREEN 3 for 16 values of CMASK, ATRBYT $05 / $0F / $1A, over $00 and $C6
    grpprt   GRPPRT in SCREEN 2 with a font of our own, over bytes that are set already: pattern and colour bytes, in 16 combinations
    cls      CLS in SCREEN 0 (width 20) and in SCREEN 3 on a video memory full of $FF: the bytes that change

CLEAN-ROOM: published entries and work-area cells only; what is read back is what our own code stored, and the video memory.

    python3 evidence/oldfacts_probe.py > evidence/oldfacts_probe.out"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

REFS = ("Philips_VG_8020", "Philips_NMS_8250", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT")
OURS = ("zerobas_MSX1_EU", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP")
MASKS = (0x00, 0x01, 0x03, 0x07, 0x0F, 0x10, 0x18, 0x3C, 0x70, 0x7F, 0x80, 0x81, 0x8F, 0xC0, 0xF0, 0xFF)
ASM = """
CHPUT equ $00A2
CHGMOD equ $005F
FILVRM equ $0056
CLS equ $00C3
SETC equ $0120
GRPPRT equ $008D
WRTVRM equ $004D
RDVRM equ $004A
FSTPOS equ $FBCA
CSRY equ $F3DC
answers equ $E000
        org $4000
        db "AB"
        dw init, 0, 0, 0
        ds 6, 0
init:   ld a, $5A
        ld (answers+14), a
        ld a, ($F3AE)
        ld (answers), a
        ld a, ($F3AF)
        ld (answers+1), a
        ld a, ($F55D)
        ld (answers+2), a
        xor a
        call CHGMOD
        ld hl, answers+3
        ld bc, $1018            ; FSTPOS row 16, cursor row 24: it scrolls
        ld de, $0A00
        call fst
        ld bc, $0018
        call fst
        ld bc, $1003            ; row 3: no scroll
        call fst
        ld bc, $1003            ; ESC M on row 3
        ld de, $1B4D
        call fst
        ld a, 3
        call CHGMOD
        ld ix, answers+16
        ld iy, masks
        ld b, 16
nmask:  push bc
        ld hl, colors
        ld c, 3
ncol:   ld a, (hl)
        inc hl
        ld ($F3F2), a           ; ATRBYT
        xor a
        call one
        ld a, $C6
        call one
        dec c
        jr nz, ncol
        inc iy
        pop bc
        djnz nmask
        ld a, 2
        call CHGMOD
        ld a, 1
        ld ($F91F), a           ; CGPNT: the font in this cartridge
        ld hl, glyph - $41 * 8
        ld ($F920), hl
        ld ix, answers + 112
        ld iy, over
        ld b, 4
nover:  push bc
        ld hl, inks
        ld b, 4
nink:   ld a, (hl)
        inc hl
        ld ($F3E9), a           ; FORCLR
        call prt
        djnz nink
        inc iy
        inc iy
        pop bc
        djnz nover
        xor a                   ; the two CLS, the video memory looked at from outside
        call CHGMOD
        ld a, 20
        ld ($F3B0), a
        ld a, 1
        call fill
        ld a, 3
        call CHGMOD
        ld a, 2
        call fill
stop:   jr stop
fill:   push af
        ld hl, 0
        ld bc, $4000
        ld a, $FF
        call FILVRM
        xor a
        call CLS
        pop af
        ld (answers+15), a
        ld bc, 0
wait:   dec bc
        ld a, b
        or c
        jr nz, wait
        ret
fst:    ld a, b
        ld (FSTPOS), a
        ld a, c
        ld (CSRY), a
        push hl
        push de
        ld a, d
        call CHPUT
        ld a, e
        or a
        call nz, CHPUT
        pop de
        pop hl
        ld a, (FSTPOS)
        ld (hl), a
        inc hl
        ret
one:    push hl
        push bc
        ld hl, 0
        ld ($F92A), hl          ; CLOC
        call WRTVRM
        ld a, (iy+0)
        ld ($F92C), a           ; CMASK
        push ix
        push iy
        call SETC
        pop iy
        pop ix
        ld hl, 0
        call RDVRM
        ld (ix+0), a
        inc ix
        pop bc
        pop hl
        ret
prt:    push hl
        push bc
        ld hl, 0
        ld a, (iy+0)
        call put8
        ld hl, $2000
        ld a, (iy+1)
        call put8
        ld hl, 0
        ld ($FCB7), hl          ; GRPACX, GRPACY
        ld ($FCB9), hl
        xor a
        ld ($FB02), a           ; LOGOPR
        push ix
        push iy
        ld a, $41
        call GRPPRT
        pop iy
        pop ix
        ld hl, 0
        call get8
        ld hl, $2000
        call get8
        pop bc
        pop hl
        ret
put8:   ld bc, 8
        jp FILVRM
get8:   ld b, 8
get1:   call RDVRM
        ld (ix+0), a
        inc ix
        inc hl
        djnz get1
        ret
glyph:  db $FF, $81, $00, $C3, $3C, $00, $01, $80
over:   db $00, $F1, $FF, $14, $FF, $1A, $A5, $4F
inks:   db $0A, $01, $04, $0F
masks:  db {masks}
colors: db $05, $0F, $1A
        ds $8000 - $, $FF
"""


def one(tmp, rom, machine):
    script, out = (os.path.join(tmp, f"{machine}.{x}") for x in ("tcl", "out"))
    with open(script, "w") as f:
        f.write(f"""set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
set f [open {{{out}}} w]
proc ram {{}} {{ set s ""; for {{set i 0}} {{$i < 368}} {{incr i}} {{ append s [format %02X [peek [expr {{0xE000 + $i}}]]] }}; return $s }}
proc cleared {{}} {{
  set n 0; set lo -1; set hi -1; array set v {{}}
  for {{set i 0}} {{$i < 16384}} {{incr i}} {{ set b [vpeek $i]; if {{$b != 255}} {{ incr n; set v($b) 1; if {{$lo < 0}} {{ set lo $i }}; set hi $i }} }}
  return "$n bytes, [format %04X $lo]-[format %04X $hi], values [lsort -integer [array names v]]"
}}
debug set_watchpoint write_mem 0xE00F {{$::wp_last_value == 1 || $::wp_last_value == 2}} {{
  if {{[peek 0xE00E] == 0x5A}} {{ puts $::f "cls $::wp_last_value: [cleared]"; if {{$::wp_last_value == 2}} {{ puts $::f "ram [ram]"; close $::f; exit }} }}
}}
after time 40 {{ puts $f "TIMEOUT"; close $f; exit }}
""")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-cart", rom, "-script", script]),
                   capture_output=True, timeout=200)
    return open(out).read().split("\n") if os.path.exists(out) else ["NO READING"]


def show(lines):
    ram = next((bytes.fromhex(x[4:]) for x in lines if x.startswith("ram ")), None)
    if ram is None:
        return lines
    cls = {x[4]: x[7:] for x in lines if x.startswith("cls ")}
    rows = [f"start  LINL40 {ram[0]}, LINL32 {ram[1]}, BUFMIN {ram[2]:02X}",
            "fstpos " + ", ".join(f"{n} {v:02X}" for n, v in zip(("scroll from 16", "scroll from 0", "no scroll", "ESC M"), ram[3:7]))]
    for i, m in enumerate(MASKS):
        rows.append(f"setc   CMASK {m:02X}: " + " ".join(f"{b:02X}" for b in ram[16 + 6 * i:22 + 6 * i]))
    for i in range(16):
        b = ram[112 + 16 * i:128 + 16 * i]
        over, ink = ("00/F1", "FF/14", "FF/1A", "A5/4F")[i // 4], ("0A", "01", "04", "0F")[i % 4]
        rows.append(f"grpprt over {over}, FORCLR {ink}: {b[:8].hex(' ').upper()} | {b[8:].hex(' ').upper()}")
    return rows + [f"cls    SCREEN 0: {cls.get('1')}", f"cls    SCREEN 3: {cls.get('2')}"]


def main():
    print("# command: python3 evidence/oldfacts_probe.py")
    with tempfile.TemporaryDirectory(prefix="oldfacts_") as tmp, concurrent.futures.ThreadPoolExecutor(4) as pool:
        asm, rom = os.path.join(tmp, "c.asm"), os.path.join(tmp, "c.rom")
        with open(asm, "w") as f:
            f.write(ASM.format(masks=", ".join(f"${m:02X}" for m in MASKS)))
        subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", asm, rom], check=True, stdout=subprocess.DEVNULL)
        got = dict(zip(REFS + OURS, pool.map(lambda m: show(one(tmp, rom, m)), REFS + OURS)))
    for m in REFS:
        print(f"== {m}")
        print("\n".join(got[m]))
    worst = 0
    for m in OURS:
        ref = REFS[OURS.index(m)]
        diff = [f"  {a}\n    ours: {b}" for a, b in zip(got[ref], got[m]) if a != b]
        print(f"== {m}, against {ref}: {'the same' if not diff else 'DIFFERENT'}")
        if diff:
            print("\n".join(diff))
            worst = 1
    return worst


if __name__ == "__main__":
    sys.exit(main())
