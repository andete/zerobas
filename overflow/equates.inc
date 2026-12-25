; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-overflow — equates.inc
; ===========================================================================
; Clean-room: own design. Every constant here is a zerobas layout decision --
; our own entry-table bases, our own tenant indices, our own RAM cells -- fixed
; by docs/spec-basic-overflow-rom.md. Nothing is derived from a disassembly or
; byte-copy of any reference ROM.
; ===========================================================================
; Shared constants for the overflow ROM (docs/spec-basic-overflow-rom.md).
; ===========================================================================

; The OVF_* bases and indices are defined once, in basic/sysvars.inc, which this build
; also includes; only OVF_IDX_PING is defined here.
; --- Entry-table bases (the $4010-style fixed dispatch contract, §3c) -----
; One `jp` table per page; a tenant is addressed by IX = base + 3*index.
; Page 0 tenants see main BASIC (slot-0 page 1) but not the BIOS and run under DI; page 1
; tenants see the BIOS but not main BASIC. Entry 0 of each is the round-trip PING.
; The page-0 table sits above the fixed $0038 IM1 vector so it cannot grow into it
; (docs/spec-rom-region-p0base.md). Keep the base in sync with the IFNDEF mirror in
; basic/sysvars.inc by hand: nothing cross-checks them, and a one-sided edit ships a main
; ROM dispatching into padding (spec §5.1).
; (OVF_ENTRY_BASE_P0: defined in basic/sysvars.inc)
; (OVF_ENTRY_BASE_P1: defined in basic/sysvars.inc)

; index 0 of each = the round-trip PING, kept as a standing discovery self-check. The others are in basic/sysvars.inc.
OVF_IDX_PING         equ     0
; Page-0 tenant indices
; (OVF_IDX_INTTEST: defined in basic/sysvars.inc)  the interrupt self-test tenant (overflow/overflow.asm ovf_int_selftest): checks that a
; page-0 tenant can run EI and have interrupts serviced through the overflow ROM's own $0038
; trampoline. It reads JIFFY, EIs, spins past one 50/60 Hz frame, DIs, and stores the JIFFY
; delta in OVF_INT_DELTA; the ovf-inttest gate asserts delta >= 1 (0 means the
; trampoline is absent or the tenant left interrupts off).
; docs/spec-basic-overflow-rom-trampoline.md.

; --- Boot-gate scratch (page-3 RAM, visible from either overflow ROM page) ------
; The PING tenants write a page-tag byte here so the boot-gate probe can confirm a
; CALSLT to each entry round-tripped through the correct page. An own-choice cell in
; slot 0's SLTWRK (basic/sysvars.inc lists its neighbours); the main ROM does not
; reference it.
OVF_PING                equ     $FD0C   ; PING page tag: $C0 (page 0) / $C1 (page 1) (1 B)
OVF_PING_P0             equ     $C0     ; written by the page-0 ping
OVF_PING_P1             equ     $C1     ; written by the page-1 ping

; CRT_ROWS -- main ROM page 0 (basic/float-arith.asm, a fixed pin): A := CRTCNT +
; CNSDFG, the console's bottom row as the VG-8020 bounds it. Mapped while a page-1
; tenant (readline) runs.
