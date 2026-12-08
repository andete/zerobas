; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — fatprim.asm  (the FCB-header stamp tenant)
; ===========================================================================
; A page-1 sub-ROM tenant (SUBROM_IDX_FATPRIM) reached through subrom_call from
; the FAT shims in basic/fat.asm. One live operation, selected by DISKOP_OP:
; DISKOP_SEL_FCH_HDR (op 23), t_fch_hdr, which stamps the header a program can
; PEEK through VARPTR(#n) into a channel's FCB (+0 the mode, +4 the device,
; +6 the position). Any other op value just returns through fp_stash_ok with
; A = the op and the caller's HL.
;
; Result marshalling: Cy cannot ride back through subrom_call / CALSLT (its own
; `or a` always clears it), so the result is persisted in the DISKOP block
; (basic/sysvars.inc): fp_stash_ok stores {HL, A, STATUS = 0} and the resident
; shim reloads them. HL goes in untouched, since subrom_call passes the caller's
; HL through CALSLT.
;
; CLEAN-ROOM: original code (the dispatch/marshalling glue is own-design, the
; CALL FORMAT precedent + MSX2 Technical Handbook CALSLT/EXBRSA/sub-ROM-
; signature ABIs). No reference-ROM disassembly.
; ===========================================================================

; --- fatprim_tenant: the SUBROM_IDX_FATPRIM entry --------------------------
; Row 23 (DISKOP_SEL_FCH_HDR) runs t_fch_hdr with the caller's HL; every other
; op goes straight to fp_stash_ok.
fatprim_tenant:
                xor     a
                ld      (DISKOP_ERR),a      ; no DSKIO failure pending yet
                ld      a,(DISKOP_OP)
                cp      DISKOP_SEL_FCH_HDR
                jr      nz,fp_stash_ok      ; every other row is retired
t_fch_hdr:
                push    hl
                ld      a,(OO_DEVTYPE)
                add     a,a
                ld      e,a
                ld      d,0
                ld      hl,fhd_tab-2        ; FCH_MODES 1.. -> row 0..
                add     hl,de
                ld      c,(hl)              ; the mode code
                inc     hl
                ld      a,(hl)              ; the device code, 0 = the drive
                pop     hl
                ld      (hl),c              ; +0
                or      a
                jr      nz,fhd_dev
                ld      a,(DISK_FCB_DRV)
fhd_dev:
                ld      de,4
                add     hl,de
                ld      (hl),a              ; +4
                inc     hl
                inc     hl                  ; +6
                ld      a,(OO_DEVTYPE)
                cp      DOUT_MODE
                jr      z,fp_stash_ok       ; disk.rom's position stands
                ld      (hl),0
; --- uniform result-stash tail ---------------------------------------------
; Persist {HL, A, STATUS = 0} into the DISKOP block. A is stored as it came in,
; so DISKOP_A is the caller's own A.
fp_stash_ok:
                ld      (DISKOP_HL),hl
                ld      (DISKOP_A),a
                xor     a
                ld      (DISKOP_STATUS),a
                ret
; t_fch_hdr always succeeds, so there is no STATUS = 1 tail.

; t_fch_hdr: the FCB header a program PEEKs through VARPTR(#n), as the
; references write it at OPEN: +0 the MODE (1 INPUT, 2 OUTPUT -- APPEND too --
; 4 RANDOM), +4 the DEVICE ($FD CRT:, $FE LPT:, $FF CAS:, else the drive as
; typed: 0 none, 1 A:, 2 B:), +6 the position, 0 -- except a disk OUTPUT /
; APPEND channel, whose +6 disk.rom keeps (an APPEND opens at the size). Bytes
; +1..+3, +5, +7, +8 are a pointer into the reference's disk work area or
; leftover RAM there: not written.
;   in:  HL = the block (main's fch_ctx_addr), OO_DEVTYPE = the FCH_MODES value
;        (1 INPUT, 3 DOUT, 4 RANDOM, 5 LPT, 6 CRT, 7 CAS OUT, 8 CAS IN, 9 GRP).
fhd_tab:        db      1,0, 2,0, 2,0, 4,0, 2,$FE, 2,$FD, 2,$FF, 1,$FF
                db      2,$FC               ; 9 GRP: VARPTR(#1)+0 = 2, +4 = 252
                                            ; on the VG-8020
