; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; basicrom.asm -- a BASIC program cartridge runs at boot.
; The published MSX cartridge header is `AB` at the ROM's start, then the INIT,
; STATEMENT, DEVICE and TEXT words; a non-zero TEXT is a tokenised BASIC program
; that BASIC runs at boot. Measured on the VG-8020 with our own
; synthetic cartridge (evidence/basicrom_synth.out) and with Vampier's report,
; 3D Golf Simulation (evidence/basicrom_golf.out, run, never decoded):
;   * the cartridge stays mapped in PAGE 2 for good;
;   * TXTTAB = TEXT + 1 (the program's first line; TEXT holds its 0 byte);
;   * the variables start at $C000 (VARTAB), the first byte past the ROM;
;   * it runs in SCREEN 1 at WIDTH 29, no SCREEN 0 header first, and at END
;     the prompt follows, the program still LIST-able from the ROM.
; zerobas booted to its own prompt and never looked at TEXT.
; Clean-room: the header layout is the published cartridge format; the rest is
; black-box measurement. No reference ROM byte read. See basic/PROVENANCE.md.

; --- brom_find: the slot of a cartridge with a BASIC program at $8000 ---------
; The boot scan (C-BIOS's search_roms) marks it in SLTATR, the published table: a byte for each
; page of each slot, bit 7 = a TEXT word. MS-BASIC's table is the same (measured:
; probes/basic/basic_probe_basicrom.py). The table stays valid, so BASIC can start a second time: a disk ROM
; does that when a program restarts it.
; out: Z = none; NZ, A = the slot id. Clobbers BC, DE, HL.
brom_find:
                ld      hl,SLTATR + 2       ; page 2 of slot 0
brf_lp:
                bit     7,(hl)
                jp      nz,slt_slot
                ld      de,4
                add     hl,de
                ld      a,l
                cp      low (SLTATR + 66)
                jr      nz,brf_lp
                ret                         ; Z

; --- brom_screen: the boot screen when a TEXT cartridge is present -----------
; out: Z = none (the caller shows its SCREEN 0 header); NZ = one is
; present and the screen is already SCREEN 1 at width 29, as on the VG-8020.
brom_screen:
                call    brom_find
                ret     z
                ld      a,29
                ld      (LINL32),a
                call    INIT32              ; SCREEN 1, LINLEN := LINL32
                or      1                   ; NZ
                ret

; --- brom_run: map the cartridge into page 2 and RUN its program -------------
; Returns at once without one; otherwise RUNs it, and its end is the prompt.
brom_run:
                call    brom_find
                ret     z
                ld      h,$80
                call    ENASLT              ; page 2 := the cartridge, for good
                ei
                ld      hl,($8008)          ; its TEXT word
                inc     hl
                ld      (TXTTAB),hl         ; the program starts at TEXT + 1
                ld      hl,$C000            ; as on the references (measured)
                ld      (VARTAB),hl
                ld      a,2
                ld      (PRMWANT),a         ; the prompt is shown at its end
                jp      run_prog
