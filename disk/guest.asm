; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; This ROM as the second disk ROM of a machine whose MSX-DOS 2 kernel came first in the ROM scan: only the floppy
; driver, its entries $4010 / $4013 / $401F and the motor's timer. disk2/docs/start.md, "Beside other disk ROMs".
; CLEAN-ROOM: MSX2 TH and MSX-DOS 2 published cells; what a disk ROM claims beside another one, black box
; (evidence/dos2k_slave_hbf700p_220.out, evidence/dos2k_slave_nms8250_220.out).

; g_init -- INIT after a kernel's: the first drives of DRVTBL are ours (two on the one mechanism unless $F33F is 0), the
; driver's memory is taken below HIMEM, at the addresses this ROM uses anyway, and H.TIMI switches the motor off.
; Another disk ROM's drives in DRVTBL already, or memory another cartridge took: this ROM stays out.
;   in: the INIT's AF on the stack (A = our slot byte)
g_init:
                pop     bc                  ; B = our slot
                ld      hl, (HIMEM)
                ld      de, -G_HIMEM
                add     hl, de
                ld      a, h
                or      l
                ret     nz
                ld      hl, DRVTBL_S
                cp      (hl)                ; (A = 0)
                ret     nz                  ; (Cy = 0 when it is)
                ; The stack goes down with HIMEM, as both references' disk ROMs move it: it has to stay below STKTOP,
                ; which 2.20 counts on at H.RUNC when it takes more memory itself.
                ld      hl, (STKTOP)
                sbc     hl, sp
                ld      a, b                ; A = our slot
                ld      b, h
                ld      c, l                ; BC = the bytes on it
                ld      hl, 0
                add     hl, sp
                ex      de, hl
                ld      hl, G_DPB - G_HIMEM
                add     hl, sp
                ld      sp, hl
                ex      de, hl
                ldir
                ld      b, a
                ld      a, (DSK_CURDRV)
                cp      1                   ; Cy: 0, one drive
                sbc     a, a
                add     a, 2
                ld      e, a
                ld      d, b
                ld      (DRVTBL_S), de      ; the drives, our slot
                ld      a, b
                ld      de, SLTWRK_BASE
                call    sw_put
                ld      hl, DEVICE
                inc     (hl)
                ld      hl, G_DPB
                call    lr_abs              ; HIMEM, and MS-BASIC's layout below it
                call    put_block           ; both drives' DPBs, a 720 KB disk's as on the references: the kernel sizes
                dw      19, G_DPB           ; its sector buffer by them
                db      0, $F9
                dw      512
                db      15, 4, 1, 2
                dw      1
                db      2, 112
                dw      14, 714
                db      3
                dw      7
                inc     de
                inc     de
                ld      (DPBLIST + 2), de
                ld      hl, G_DPB
                ld      (DPBLIST), hl
                ld      c, 19
                ldir
                ld      (G_SAVE + DSK_STAMP - DSK_MEDIA), hl ; long ago: the first DSKCHG says unknown
                call    timi_keep           ; DE = the cell behind it, G_DRV
                xor     a
                ld      (de), a
                ld      hl, H_TIMI
                ld      de, ms_timi
                ld      a, (DRVTBL_S + 1)
                di
                call    hook_a
                ei
                ret
; dpe_8 -- dp_err's B for a write past the disk: the count as entered. Under the kernel, which tells the program the
; sector by it, the sectors not done, as the HB-F700P. Evidence: evidence/dos2k_past_end.out.
dpe_8:
                call    gate
                ret     z
                ld      b, h
                ret
; g_sel -- drive A (0 A:, 1 B:) in the mechanism, the kernel's prompt ($F24F, A = the letter) when the other one was;
; then g_swap: the driver's cells at $F313, which are the kernel's, and our copy of them change places. Every register
; kept.
g_sel:
                push    af
                push    bc
                push    de
                push    hl
                ld      hl, G_DRV
                cp      (hl)
                ld      (hl), a
                jr      z, gsw_go
                add     a, 'A'
                call    g_prm
                jr      gsw_go
g_swap:
                push    af
                push    bc
                push    de
                push    hl
gsw_go:
                ld      hl, DSK_MEDIA
                ld      de, G_SAVE
                ld      b, G_CELLS
gsw_lp:
                ld      a, (de)
                ld      c, (hl)
                ld      (hl), a
                ld      a, c
                ld      (de), a
                inc     hl
                inc     de
                djnz    gsw_lp
                jp      wfk_pops
; g_run -- the sectors, one by one. A buffer that touches page 1, which this ROM covers, goes through the kernel's
; sector buffer ($F34D) with its block copy ($F36E, page 1 the RAM): out before and in after, whichever the direction.
g_run:
                push    iy
                call    dio_set
                ld      a, c
                ld      (DSK_MEDIA), a
                sbc     a, a
                and     CMD_WRITE - CMD_READ
                add     a, CMD_READ
                ld      (G_CMD), a
g_lp:
                ld      hl, (FDC_DEST)
                push    hl
                ld      a, h
                sub     $3E
                cp      $42                 ; Cy: $3E00 .. $7FFF
                push    af
                jr      nc, g_dir
                ld      de, ($F34D)
                ld      (FDC_DEST), de
                call    g_copy
g_dir:
                ld      hl, (FDC_LSEC)
                call    lsec_chs
                ld      iy, FDC_STATUS
                ld      a, (G_CMD)
                ld      b, a
                call    fdc_phys
                pop     de                  ; E = the flags: Cy = through the buffer
                pop     hl
                jr      c, g_end
                bit     0, e
                jr      z, g_next
                push    hl
                ex      de, hl
                ld      hl, ($F34D)
                call    g_copy
                pop     hl
g_next:
                inc     h
                inc     h
                call    dskio_bump          ; Z: the last one
                jr      nz, g_lp
                xor     a
g_end:
                jp      dskio_err           ; the motor's run-on, B = the sectors left, IY
