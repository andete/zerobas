; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; title.asm -- zerobas startup header: the resident stub show_title, which calls the
; overflow ROM tenant that prints it.
;
; The few left-aligned lines printed at the top of the screen before the
; interpreter is ready, the same role as MSX-BASIC's "version / copyright /
; Bytes free" header. The text is original to zerobas: no header text is copied
; from any reference ROM (that would be a clean-room violation and a false
; copyright claim). See PROVENANCE.md.
;
; The body (show_title + banner_text) lives in basic/title-body.inc, which
; overflow/title.asm includes.

; --- show_title is an overflow ROM PAGE-1 tenant ----------------------------------
; docs/spec-basic-input-devices.md §9.5.
;
; No arguments, no return value, no RAM state, so this stub is the whole
; resident side. Called once, from `init` just before the REPL
; (basic/interp.asm).
show_title:
                call    sc_inl1
                db      low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_TITLE)
                ret
