; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — fcbname.asm  (8.3-FCB-name builder tenant)
; ===========================================================================
; build_83_name (+ bn_star_name/bn_star_ext/bn_star_fill), the disk 8.3-FCB-name
; builder, hosted in sub-ROM page 1 (docs/spec-basic-interrupt-traps.md §10.4).
; Source is basic/fcbname-body.inc, included only here; basic/bload.asm keeps a
; small shim that calls in through subrom_call.
;
; A page-1 tenant runs with main-ROM page 1 switched out, so it cannot reach the
; resident `upcase`. The body is a pure RAM leaf: it reads the source filename via
; HL and writes DISK_FCB_NAME, both always-mapped page-3 RAM. No BIOS, no
; eval/float, no page-0-low escape (tools/check_tenant_closure.py --page1).
;
; Marshalling: build_83_name takes HL in and returns HL (advanced) + CF (reject).
; subrom_call clobbers all registers and forces CF=0 on return, so both outputs
; ride through RAM. The resident stub (basic/bload.asm `build_83_name`, repack
; branch) stores HL -> BN_PTR before the call; this tenant reads BN_PTR into HL,
; runs the body, writes the advanced HL back to BN_PTR and the CF result to
; BN_STAT (0 = success / 1 = reject); the stub reloads HL <- BN_PTR and `rra`s
; BN_STAT back into CF. BN_PTR/BN_STAT alias the shared DISKOP_HL/DISKOP_STATUS
; cells (basic/sysvars.inc): the name build runs in the disk-verb parse phase,
; before any fat_io_* primitive, so the fatprim marshalling cells are dead then.
;
; CLEAN-ROOM: original code, extracted verbatim from our own basic/bload.asm (see
; basic/PROVENANCE.md §disk-BLOAD scratch FCB for the 8.3-name rules provenance).
; The dispatch/marshalling glue is own-design. No reference-ROM disassembly. See
; sub/PROVENANCE.md.
; ===========================================================================

; --- fcbname_tenant: the SUBROM_IDX_FCBNAME entry --------------------------
fcbname_tenant:
                ld      hl,(BN_PTR)         ; source filename ptr (from the stub)
                call    build_83_name       ; HL advanced -> closing quote; CF = reject
                ld      (BN_PTR),hl         ; advanced ptr back (ld preserves CF)
                ld      a,0                 ; `ld` keeps CF
                rla                         ; A = CF: 1 reject / 0 ok
fcbn_store:
                ld      (BN_STAT),a
                ret

; The body calls nothing outside itself: the name keeps its typed case and
; disk.rom upper-cases where it meets the disk.

                include "basic/fcbname-body.inc"    ; build_83_name..bn_star_fill
