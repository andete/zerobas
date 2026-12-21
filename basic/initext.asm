; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; initext.asm -- documentation of the extension-ROM boot scan. This file holds no
; code: init_ext_roms and rdslt_scan are in basic/island-font.asm. It records why
; zerobas's own INIT has to initialise the extension ROMs (e.g. zerobas-disk)
; itself, before entering the REPL.
;
; On the combined machine, C-BIOS's boot scan reaches zerobas-BASIC (slot 0,
; page 1) before the disk ROM (slot 3-1). zerobas's INIT enters the REPL and never
; returns, so C-BIOS never scans the remaining slots and the disk ROM's INIT
; (which installs its DSKIO/PHYD hooks and the SYSTEM/BDOS vector) never runs.
; (Observed in openMSX: after boot the disk hooks + $F37D are still at C-BIOS
; defaults; see disk/TODO.md.) So zerobas's INIT performs the rest of the scan
; itself, without modifying C-BIOS: for every primary slot after its own, and
; every expanded subslot, it looks for the standard "AB" cartridge header at
; $4000 and CALSLTs the INIT entry (the word at $4002), as the BIOS boot scan
; would. A standard extension/disk INIT installs its hooks and RETs.
;
; Scanning only primaries after our own matches the BIOS scan order: slots before
; us were already initialised by C-BIOS, and our own non-returning INIT is never
; re-entered (which would recurse / hang). Limitation (own-design; see
; PROVENANCE.md): an extension ROM sharing zerobas's own (expanded) primary in a
; different subslot is not reached; not the case for the slot-3-1 disk reference,
; where zerobas is the slot-0 primary.
;
; SOURCES (allowed): RDSLT $000C, CALSLT $001C -- MSX2 Technical Handbook / MSX
; Assembly Page BIOS call list. EXPTBL $FCC1 (expanded-slot flags) -- MSX2 TH work
; area / C-BIOS. Port $A8 primary-slot-select (page-1 field = bits 3-2) and the
; slot-id byte format (bit7 expanded / bits3-2 secondary / bits1-0 primary) --
; MSX2 TH slot architecture. "AB" header + INIT word at $4002 -- MSX2 TH cartridge
; ROM format (the same header zerobas itself carries).

; init_ext_roms: run the remaining boot-scan INITs. Called from `init` just
; before `repl`. Clobbers AF/BC/DE/HL/IX/IY (pre-REPL, nothing live).
; init_ext_roms + rdslt_scan are in basic/island-font.asm, beside try_init_slot.
; `call init_ext_roms` is in basic/interp.asm, `call rdslt_scan` in
; basic/subrom-boot.asm.

; The sub-ROM discovery recorder (try_sub_slot) is in basic/subrom-boot.asm;
; init_ext_roms calls it after each try_init_slot, and the cold start clears
; SUBSLOT_OK. The dispatch helper and absence path (subrom_call /
; subrom_absent_error) are in basic/subromcall.asm. See docs/spec-basic-subrom.md
; (WAVE-1 AMENDMENT).
