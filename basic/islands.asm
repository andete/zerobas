; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; islands.asm -- BASIC code placed in C-BIOS's own alignment padding.
; ===========================================================================
; C-BIOS pads to pinned addresses with `ds`; BASIC's islands fill three of those
; runs, in the same slot as main and always mapped with it:
;   pad_font..$1BBE  src/main.asm `ds $1bbf - $` -- pad up to the font (island-font.asm)
;   $0160..$01FF     src/main.asm `ds $0200 - $` -- pad up to jump_table (island-0160.asm)
;   $0B18..$0D00     src/main.asm `ds $0D01 - $` -- pad up to the ISR tail (island-0b18.asm)
; In the merged build C-BIOS's source expands each island at its padding site
; (cbios/src/main_msx1_eu_basic.asm), so C-BIOS's following `ds` refuses an island
; that overruns. Assembled on its own, BASIC places them here at the same
; addresses, with C-BIOS's vector slots that name BASIC's entries, so the layout
; tools see the same symbols; tools/split_islands.py cuts these bytes out.
; CLEAN-ROOM: original code. The ranges come from the C-BIOS SOURCE -- a
; BSD-2 peer implementation this project already patches (cbios-repack/,
; docs/allowed-sources.md grade B) -- never from a reference ROM. No disassembly.
; What may live here: main code/data entered only by call/jp (no fallthrough in
; or out, no `jr` across the gap -- pasmo refuses those), not imported by the
; sub-ROM or disk.rom ABIs, and not needed while page 0 is switched away from
; the main slot (a sub-ROM PAGE-0 tenant cannot reach it).
; ===========================================================================
; --- island 1: before the font (C-BIOS's pad_font..$1BBE) ---
; Code BASIC reaches only with its own page 0 mapped, then the tenants from $1AF5.
                org     CBIOS_PAD_FONT
                include "basic/island-font.asm"

; --- island 2: before C-BIOS's internal jump table ($0160..$01FF) ---
                org     $0160
                include "basic/island-0160.asm"

                org     $0B18               ; the gap before the $0D01 pin
                include "basic/island-0b18.asm"

; --- the BIOS vectors that enter BASIC (BASIC assembled on its own) ---------
; The merged build has these in C-BIOS's own vector table (cbios/src/main.asm):
; the RSTs are BASIC's own text contracts; ISCNTC / CKCNTC, ISFLIO and CALBAS need
; BASIC (C-BIOS leaves its bodies out under MERGED_BASIC); SETC keeps the VG-8020's
; F and OUTDLP BASIC's Device I/O error.
; Evidence: evidence/AE_cbiosd23_vs_zerobas.out.
                org     $0008
                jp      synchr

                org     $0010
                jp      chrgtr

                org     $0018
                jp      outdo

                org     $0028
                jp      getypr

                org     $00BA
                jp      iscntc              ; ISCNTC: BASROM / INTFLG, `Break in`
                jp      iscntc              ; CKCNTC: the same entry on the VG-8020
                org     $0120
                jp      bios_setc           ; SETC: as the VG-8020
                org     $014A
                jp      isflio              ; ISFLIO: both bytes of PTRFIL
                jp      bios_outdlp         ; OUTDLP ($014D): BASIC's own (a failed print is Device I/O error)
                org     $0159
                jp      calbas              ; CALBAS: into zerobas's BASIC

; --- MS-BASIC's DADD ($269A), which a disk ROM calls directly --------------
; In the merged build: C-BIOS's dadd_slot (cbios/src/inlin.asm). The body is
; basic/pubent-math.inc's.
    IF BASICINT_PINS
                org     $269A
                jp      ms_dadd
    ENDIF

; --- C-BIOS's CHPUT stores CSRX-1 into TTYPOS, not CSRX -----------------------
; chput+27 is C-BIOS's `ld a,(CSRX)` just before `ld (TTYPOS),a` (src/chput.asm);
; the address comes from C-BIOS's own symbol table (basic/cbios-abi.inc). In the
; merged build the call is in C-BIOS's source (cbios/src/chput.asm).
                org     CBIOS_CHPUT+27
cbios_chput_ttypos:                         ; a root: C-BIOS enters it
                call    ttypos_col
