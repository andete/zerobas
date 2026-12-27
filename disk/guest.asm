; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; This ROM as the second disk ROM of a machine whose MSX-DOS 2 kernel came first in the ROM scan: only the floppy
; driver, its entries $4010 / $4013 / $401F and the motor's timer. disk2/docs/start.md, "Beside other disk ROMs".
; CLEAN-ROOM: MSX2 TH and MSX-DOS 2 published cells; what a disk ROM claims beside another one, black box
; (evidence/dos2k_slave_hbf700p_220.out, evidence/dos2k_slave_nms8250_220.out).

; g_init -- INIT after a kernel's: the first drives of DRVTBL are ours (one drive counts as two unless $F33F is 0), the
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
                push    bc
                ld      hl, (STKTOP)
                push    hl
                ld      de, DRVA_DPB - G_HIMEM
                add     hl, de
                ex      de, hl
                pop     hl
                call    stk_move
                call    drv_find
                pop     bc                  ; B = our slot
                ld      hl, DSK_CURDRV
                ld      a, (DRV_NUM)
                dec     a
                or      (hl)
                cp      1                   ; Cy: one drive, and it doesn't count as two
                sbc     a, a
                add     a, 2
                ld      e, a
                ld      d, b
                ld      (DRVTBL_S), de      ; the drives, our slot
                ld      a, b
                ld      de, SLTWRK_BASE
                push    af
                call    sw_put
                ld      hl, DEVICE
                inc     (hl)
                ld      hl, DRVA_DPB
                call    lr_abs              ; HIMEM, and MS-BASIC's layout below it
                ld      hl, DRVA_DPB           ; both drives' DPBs, a 720 KB disk's as on the references: the kernel sizes
                ld      (hl), 0             ; its sector buffer by them
                ld      b, $F9
                call    gdp_ext             ; DE = the byte behind the DPB, B = 0
                inc     de
                inc     de
                ld      (DPBLIST + 2), de
                ld      hl, DRVA_DPB
                ld      (DPBLIST), hl
                ld      c, 19
                ldir
                ld      a, b
                ld      (DSKCHG_CNT), a     ; 0: the first DSKCHG says unknown
                ld      de, DRVINT + 3      ; the kernel moves the entries one down when the ROM scan is over: ms_timi
                call    timi_to             ; finds it in the first
                ld      hl, H_TIMI
                ld      de, ms_timi
                pop     af                  ; our slot
                call    hook_a
                ei
                ret
; g_sel -- drive A (0 A:, 1 B:) in the mechanism, the kernel's prompt ($F24F, A = the letter) when the other one was.
; Then the cells from $F314 on, which the driver works with and which are the kernel's, go on the stack, and the caller
; returns through g_back, which puts them back. Every register kept, IY only at the end.
g_sel:
                push    af
                push    bc
                push    de
                push    hl
                ld      hl, G_DRV
                cp      (hl)
                ld      (hl), a
                jr      z, gsl_go
                call    drv_sw
                jr      nz, gsl_go          ; two drives: no prompt
                add     a, 'A'
                call    g_prm
gsl_go:
                pop     hl
                pop     de
                pop     bc
                pop     af
                ex      (sp), iy            ; IY = the return address
                push    hl
                ld      hl, (FDC_IFF)
                ex      (sp), hl
                push    hl
                ld      hl, (FDC_IFF + 2)
                ex      (sp), hl
                push    hl
                ld      hl, (FDC_IFF + 4)
                ex      (sp), hl
                push    hl
                ld      hl, (FDC_IFF + 6)
                ex      (sp), hl
                push    hl
                ld      hl, g_back
                ex      (sp), hl
                jp      (iy)
g_back:
                ex      (sp), hl
                ld      (FDC_IFF + 6), hl
                pop     hl
                ex      (sp), hl
                ld      (FDC_IFF + 4), hl
                pop     hl
                ex      (sp), hl
                ld      (FDC_IFF + 2), hl
                pop     hl
                ex      (sp), hl
                ld      (FDC_IFF), hl
                pop     hl
                pop     iy
                ret
; g_run -- the sectors, one by one. A buffer that touches page 1, which this ROM covers, goes through the kernel's
; sector buffer ($F34D) with its block copy ($F36E, page 1 the RAM): out before and in after, whichever the direction.
g_run:
                push    iy
                call    dio_set
                ld      hl, (DSK_MEDIA)     ; a cell of the kernel's: back at g_end (with the byte behind it)
                push    hl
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
                call    dskio_bump2         ; Z: the last one
                jr      nz, g_lp
                xor     a
g_end:
                pop     hl
                ld      (DSK_MEDIA), hl
                jp      dskio_err           ; the motor's run-on, B = the sectors left, IY
