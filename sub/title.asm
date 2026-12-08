; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — title.asm  (startup-header tenant)
; ===========================================================================
; show_title + banner_text, hosted in sub-ROM PAGE 1 (docs/spec-basic-input-devices.md
; §9.5). The body is basic/title-body.inc, included only here; basic/title.asm
; keeps a bare stub that calls in through subrom_call.
;
; Page 1 because the body's only outward edges are INITXT and CHPUT, which are
; page-0 BIOS: a page-1 tenant keeps page 0 mapped and can call them; a page-0
; tenant would have the BIOS switched out from under it.
;
; No marshalling: show_title takes no arguments, returns no value and touches no
; RAM state, so the resident side is a bare stub.
;
; CLEAN-ROOM: original code. The header text is zerobas's own; no reference-ROM
; text is copied. INITXT/CHPUT are published BIOS entries. No reference-ROM
; disassembly. See sub/PROVENANCE.md.
; ===========================================================================

; --- title_tenant: the SUBROM_IDX_TITLE entry ------------------------------
; `show_title` already ends in `ret`, so the entry is the body itself.
title_tenant:
                include "../basic/title-body.inc"
