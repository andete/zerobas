; C-BIOS European MSX1 main ROM, for a machine with a BASIC merged into the main ROM
;
; Copyright (c) 2026 Joost Yervante Damad.  All rights reserved.
;
; Redistribution and use in source and binary forms, with or without
; modification, are permitted provided that the following conditions
; are met:
; 1. Redistributions of source code must retain the above copyright
;    notice, this list of conditions and the following disclaimer.
; 2. Redistributions in binary form must reproduce the above copyright
;    notice, this list of conditions and the following disclaimer in the
;    documentation and/or other materials provided with the distribution.
;
; THIS SOFTWARE IS PROVIDED BY THE AUTHOR ``AS IS'' AND ANY EXPRESS OR
; IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES
; OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED.
; IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY DIRECT, INDIRECT,
; INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT
; NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
; DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
; THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
; (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF
; THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
;

; MERGED_BASIC: see src/main.asm. zerobas builds its MSX1 machine from this
; variant and its partner (logo_msx1_basic); C-BIOS's Makefile does not build it.
MERGED_BASIC:   equ     1

; The BASIC's build switches, before C-BIOS: its code in C-BIOS's padding tests them.
                include "basic/switches.inc"

; The BASIC's code in C-BIOS's padding: src/main.asm expands each macro at its site.
merged_basic_pad_0200   MACRO
                include "basic/island-0160.asm"
                ENDM
merged_basic_pad_0d01   MACRO
                include "basic/island-0b18.asm"
                ENDM
merged_basic_pad_font   MACRO
                include "basic/island-font.asm"
                ENDM

; MS-BASIC keeps its double-precision add at $269A, and a disk ROM calls it there directly:
; src/inlin.asm expands this between two of its routines, on each generation the two
; that end just below that address.
merged_basic_dadd       MACRO
                ds      $269A - $
                jp      ms_dadd
                ENDM

                include "main_msx1_eu.asm"

; The BASIC, from the end of C-BIOS's page-0 code to $7FFF, plus its pieces in
; C-BIOS's padding. Its include paths are relative to the zerobas tree, which
; assembles this file (tools/build_main.py).
                include "basic/main.asm"

; vim:ts=8:expandtab:filetype=z8a:syntax=z8a:
