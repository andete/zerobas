; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included in parts, FAR_PART, where the ROM has room (build with `pasmo -I disk`).
; The drives C: and D: of a later disk ROM, which leaves its drives and slot in DRVTBL ($FB21) and its parameter blocks
; in DPBLIST ($F355) at its INIT: this ROM keeps the file system and calls the other one's driver.
; CLEAN-ROOM: the published entries $4010 / $4013 and what the references hand each other there, black box
; (evidence/fardrive_calls.out, evidence/fardrive_ref.out); own code.

    IF FAR_PART = 0
; drv_aged -- dsk_aged for the selected drive. A later ROM answers it itself (DSKCHG: B = 1 unchanged); it asks for the
; diskette of D: when its one drive holds C:'s. Cy = 1: the disk may have changed. Clobbers all but IX, IY.
drv_aged:
                call    dpb_ptr             ; HL = its DPB, A = the drive
                call    own_drv
                jp      c, dsk_aged
                inc     hl
                ld      c, (hl)             ; the media ID
                dec     hl
                ld      b, 0
                call    dtag_clr            ; that ROM may read into ($F34D) = FAT_MBUF
                push    ix
                ld      ix, $4013
                scf
                call    far_call
                pop     ix
                ret     c
                dec     b
                ret     z
                scf
                ret
; far_call -- the entry IX of the disk ROM the selected drive belongs to: A = the unit there, interrupts off, Cy, BC, DE, HL
; as they are (DSKFMT: D = the unit, A = the choice given in E); out as it answers, interrupts as they were. IY kept.
far_call:
                push    iy
                ex      af, af'
                call    di_get
                push    af
                ld      a, (DSK_CURDRV)
                call    far_unit
                ld      iyl, a
                ld      a, ixl
                cp      $1C
                jr      nz, fcl_go
                ld      d, iyl              ; DSKFMT: the unit in D, the choice (E) in A
                ld      iyl, e
fcl_go:
                ex      af, af'
                ld      a, iyl
                call    CALSLT
                ex      af, af'
                push    hl
                ld      hl, HOOK_SLOT       ; P1_BLIT gives page 1 back to this ROM again
                ld      (WA_SEG_ROM + 2), hl
                pop     hl
                pop     af
                jp      po, fcl_out
                ei
fcl_out:
                ex      af, af'
                pop     iy
                ret
    ENDIF
    IF FAR_PART = 1
; far_unit -- A = a drive: out A = its number within its interface, IYh = that one's slot. BC, DE, HL, IX kept.
far_unit:
                push    hl
                ld      hl, DRVTBL_S
fun_lp:
                cp      (hl)
                jr      c, fun_hit
                sub     (hl)
                inc     hl
                inc     hl
                jr      fun_lp
fun_hit:
                inc     hl
                ld      (WA_SEG_ROM + 2), hl ; $F36E gives page 1 back to that ROM for the call (P1_BLIT's `ld a, (HOOK_SLOT)`)
                ld      h, (hl)
                push    hl
                pop     iy
                pop     hl
                ret
; phyd_ent -- H.PHYD: DSKIO for a drive of the whole machine; C: and D: are a later ROM's.
phyd_ent:
                push    af
                call    own_drv
                jr      nc, phd_far
                pop     af
                jp      DSKIO_ENTRY         ; refuses a drive the machine does not have
phd_far:
                inc     a
                call    dsel_keep           ; selected; what waits for the other drive is written first
                pop     af
                call    inval_wr            ; a write: the FAT image may not be the disk's any more
                jp      fio_regs
    ENDIF
    IF FAR_PART = 2
; init_dev -- INIT: our drives counted (drv_find), DRVTBL and DRVINT emptied behind our entry, and DEVICE = 1, as the
; references: a later disk ROM adds its drives, puts the H.TIMI it finds at DRVINT + 3 * DEVICE and counts DEVICE up.
; Each one takes bytes below HIMEM, 50 on the references (8 of its own and a DPB per drive) and 62 for this ROM as the
; later one (guest.asm): $F119-$F194 has room for two.
; Evidence: evidence/fardrive_calls.out. Out: HL = 0.
init_dev:
                call    drv_find
                ld      hl, DRVTBL_S + 2
                xor     a
                ld      bc, 17
                call    fill
                inc     a
                ld      (DEVICE), a
hl_zero:
                ld      hl, 0
                ret
    ENDIF
    IF FAR_PART = 3
; dpb_ptr -- HL = the selected drive's DPB, by DPBLIST: A: $F195, B: 21 bytes above, a later disk ROM's where that one put
; them. The drive is DSK_CURDRV, set by dsel_bdos from the operation's drive; not DK_FCB_DRV, whose numbering is 0 =
; default / 1 A: / 2 B:. Out: A = the drive. Trashes F, DE.
dpb_ptr:
                ld      a, (DSK_CURDRV)
                ld      e, a
                ld      d, 0
                ld      hl, DPBLIST
                add     hl, de
; dpb_at -- HL := the word at HL + DE; DE := that address + 1. hl_word: the word at HL.
dpb_at:
                add     hl, de
hl_word:
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                ex      de, hl
                ret
    ENDIF
    IF FAR_PART = 4
    ENDIF
    IF FAR_PART = 5
; login_body -- BDOS $18 LOGIN: the online-drive bitmap, a 1 for each of DRVCNT drives; B = 0 is part of the answer.
login_body:
                ld      a, (DRVCNT)
                ld      b, a
                xor     a
lgn_lp:
                scf
                rla
                djnz    lgn_lp
                ld      h, b
                ld      l, a
                ret
    ENDIF
    IF FAR_PART = 6
; stk_move -- the stack from SP to its top HL goes to end at the top DE. Nothing when that is 256 bytes or more: then HL is
; not its top. Clobbers AF, BC, DE, HL.
; lr_stk -- lr_abs with HIMEM = HL, and the stack goes down with it: it has to stay below STKTOP, which a kernel of MSX-DOS 2
; counts on at H.RUNC when it takes more memory itself.
BOOT_STKTOP     equ     $F0A0               ; STKTOP during the ROM scan, before a disk ROM's claim: every MSX measured
    ENDIF
    IF FAR_PART = 7
; dskio_any -- dskio for the selected drive: our own, or a later ROM's.
dskio_any:
                push    af
                ld      a, (DSK_CURDRV)
                call    own_drv
                jp      nc, far_io
                jp      db_go
    ENDIF
    IF FAR_PART = 8
    ENDIF
    IF FAR_PART = 9
    ENDIF
    IF FAR_PART = 10
; med_c -- C := the media ID in the selected drive's DPB when C gives none (below $F8). Clobbers AF.
med_c:
                ld      a, c
                cp      $F8
                ret     nc
                push    de
                ld      e, DPB_MEDIA
                call    dpb_w
                ld      c, e
                pop     de
                ret
    ENDIF
    IF FAR_PART = 11
; blk_pub -- $F36E's address := P1_BLIT. Clobbers HL.
blk_pub:
                ld      hl, P1_BLIT
                ld      (WA_JMPTAB + 7), hl
                ret
    ENDIF
    IF FAR_PART = 12
    ENDIF
    IF FAR_PART = 13
; abs_drv -- RDABS / WRABS: the drive L selected, with the swap prompt when the other diskette is in, as the references.
; A drive the machine does not have ends the call with code 12 (own choice: a CF-3300 hangs). A WRABS may write the FAT
; behind the engine's back, so the image is dropped. AF (the direction), BC, DE kept; clobbers HL.
; Evidence: evidence/fardrive_ref.out.
abs_drv:
                push    af
                ld      a, (DRVCNT)
                dec     a
                cp      l
                jr      c, abd_bad
                ld      a, l
                inc     a
                call    dsel_keep
                pop     af
; inval_wr -- Cy, a write: the FAT image may not be the disk's any more. Keeps all.
inval_wr:
                push    af
                call    c, img_inval
                pop     af
                ret
abd_bad:
                pop     af
                pop     af                  ; the return address
                ld      a, 12
abs_err:
                pop     bc
                pop     de                  ; the sector, handed back
                ld      b, a                ; preserve dskio's error code
                call     clr_f306   ; dispatcher-flag rule
                ld      a, b                ; restore error code
                jp      dc_fail             ; Cy; BASIC's error for it pending (bde_ret raises it)
    ENDIF
    IF FAR_PART = 14
    ENDIF
    IF FAR_PART = 15
; own_drv -- Cy = 1: drive A is one of our own (with CTRL held at power-on that is A: alone, and B: a later ROM's), or none
; at all. A kept.
own_drv:
                push    hl
                ld      hl, DRVTBL_S
                cp      (hl)
                jp      nc, drv_cnt         ; (disk/kernel-chanrand.asm)
wz_out:                                     ; WRZER's zero fill failed
                pop     hl
                ret
    ENDIF
    IF FAR_PART = 16
; same_drv -- Z: the drive codes A and C name the same drive (0, the default, is A: under Disk BASIC). Clobbers A, B.
same_drv:
                cp      1
                adc     a, 0
                ld      b, a
                ld      a, c
                cp      1
                adc     a, 0
                cp      b
                ret
; fmk_full -- fmk_dir found no slot: Cy = 1, and 67 (Too many files) pending unless reading the directory failed.
fmk_full:
                call    derr
                scf
                ret     nz
                ld      a,67
                ld      (DISKOP_ERR),a
                ret
    ENDIF
    IF FAR_PART = 17
; far_choice -- FORMAT's menu for drive A, CHOICE ($4019) of the disk ROM it belongs to, on a new line. Out: Cy = 1 printed;
; Cy = 0, A = '2': that ROM has one format and no text (HL = 0; the '2' is what the NMS 1200's dialogue passes then).
; Evidence: evidence/fardrive_ref.out.
far_choice:
                ld      hl, (DSK_CURDRV)
                push    hl                  ; not selected yet: the prompt for the other diskette comes after the questions
                ld      (DSK_CURDRV), a
                call    dsb_nl
                ld      ix, $4019
                call    far_call
                ld      a, h
                or      l
                jr      z, fch_out
                ld      a, (DSK_CURDRV)
                call    far_unit            ; IYh = the slot
fch_lp:
                ld      a, iyh
                call    RDSLT
                or      a
                jr      z, fch_end
                ld      e, a
                call    conout_emit_e
                inc     hl
                jr      fch_lp
fch_end:
                ld      hl, HOOK_SLOT
                ld      (WA_SEG_ROM + 2), hl ; as after far_call
                scf
fch_out:
                pop     hl
                ld      (DSK_CURDRV), hl
                ld      a, '2'
                ei
                ret
    ENDIF
