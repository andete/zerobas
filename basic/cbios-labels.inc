; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; The C-BIOS bodies zerobas's BASIC calls directly, by C-BIOS's own labels, for the
; build where BASIC is assembled inside C-BIOS's (MERGED_BASIC). The names match
; basic/cbios-abi.inc, which gives the same addresses as numbers for BASIC assembled
; on its own.
;
; CLEAN-ROOM: C-BIOS's own labels (C-BIOS: a peer clean-room implementation, BSD-2, zerobas's copy
; in cbios/; docs/allowed-sources.md grade B); no reference-ROM byte and no disassembly.
CBIOS_BREAKX    equ     breakx          ; C-BIOS's BREAKX body (basic/biosfnk.asm bios_breakx)
CBIOS_CLS       equ     cls             ; C-BIOS's CLS body, past cls_z's `ret nz` (basic/main.asm bios_cls)
CBIOS_GICINI    equ     gicini          ; C-BIOS's GICINI body, the PSG only (basic/main.asm bios_gicini)
CBIOS_TUPC      equ     tupc            ; C-BIOS's TUPC body (basic/biosfnk.asm bios_tupc)
CBIOS_TDOWNC    equ     tdownc          ; C-BIOS's TDOWNC body (basic/biosfnk.asm bios_tdownc)
CBIOS_NSETCX    equ     nsetcx          ; C-BIOS's NSETCX body (basic/biosfnk.asm bios_nsetcx)
CBIOS_CHPUT     equ     chput           ; C-BIOS's CHPUT: the TTYPOS store at +27 is patched (basic/islands.asm)
CBIOS_PAD_FONT  equ     pad_font        ; the start of C-BIOS's padding up to the font: island 1 (basic/islands.asm)
