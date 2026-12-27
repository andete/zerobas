; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; A disk ROM with a driver only, for tests of the disk system's side towards a later interface: its INIT adds two drives
; to DRVTBL, their parameter blocks to DPBLIST and counts DEVICE up, as the references' later ROMs do
; (evidence/fardrive_ref.out). The "disk" is 16 sectors of the ROM's own; both units show the same one, and a write is
; counted, not kept. DSKFMT shows what it was asked: the choice and the unit. WAITS: the interrupts DSKIO waits for, with interrupts on, as a real driver does for its motor.
; CLEAN-ROOM: the published driver entries ($4010-$401F) and work-area cells; own code.
; Build: pasmo --bin probes/disk/fardrv.asm fardrv.rom.
WAITS           equ     3
DRVTBL          equ     $FB21
DEVICE          equ     $FD99
CHPUT           equ     $00A2
HIMEM           equ     $FC4A
DPBLIST         equ     $F355
DISINT          equ     $FFCF               ; the extended BIOS's hooks, which a driver calls around a transfer
ENAINT          equ     $FFD4
SECBUF          equ     $F34D               ; -> the disk system's 512-byte buffer, for the driver's own use
                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      $4010 - $, 0
                jp      dskio
                jp      dskchg
                jp      getdpb
                jp      choice
                jp      dskfmt
                ret                         ; $401F MTOFF
init:           ld      a, (DEVICE)
                or      a
                ret     z                   ; no disk system before this ROM
                ld      a, (DRVTBL + 2)
                or      a
                ret     nz                  ; the scan of page 2 finds this 16 KB ROM's mirror
                ld      a, c                ; our slot, as the BIOS's scan leaves it
                ld      (DRVTBL + 3), a
                ld      a, 2
                ld      (DRVTBL + 2), a
                ld      hl, (HIMEM)
                ld      de, -42
                add     hl, de
                ld      (HIMEM), hl
                ld      (DPBLIST + 4), hl
                push    hl
                ld      a, 2
                call    idpb
                ld      (DPBLIST + 6), hl
                ld      a, 3
                call    idpb
                pop     hl
                ld      hl, DEVICE
                inc     (hl)
                ret
; idpb -- a DPB at HL for drive A: out HL behind it
idpb:           ld      (hl), a
                inc     hl
                ex      de, hl
                ld      hl, dpb
                ld      bc, 20
                ldir
                ex      de, hl
                ret
; The driver's calls to DISINT and ENAINT, and DSKCHG's read into (SECBUF): the first disk ROM must have set up both.
; DSKIO: Cy write, A unit, B sectors, C media, DE first sector, HL buffer; out Cy 0, B 0
dskio:          jr      c, wr
                push    af
                call    DISINT
                pop     af
dio_lp:         push    bc
                push    de
                push    hl
                ex      de, hl
                ld      a, h
                or      a
                ld      a, l
                pop     de
                push    de
                ld      hl, s_empty
                jr      nz, dio_go
                cp      16
                jr      nc, dio_go
                add     a, a
                add     a, high disk
                ld      h, a
                ld      l, low disk
dio_go:         ld      bc, 512
                ldir
                ei
                ld      b, WAITS
dio_w:          halt
                djnz    dio_w
                di
                pop     hl
                inc     h
                inc     h
                pop     de
                inc     de
                pop     bc
                djnz    dio_lp
                call    ENAINT
wr:             ld      b, 0
                xor     a
                ret
dskchg:         ld      a, (SECBUF + 1)     ; no buffer in RAM: "not ready"
                add     a, 64
                ld      a, 2
                ccf
                ret     c
                ld      de, (SECBUF)
                ld      hl, disk
                ld      bc, 512
                ldir
                ld      b, 1                ; unchanged
                or      a
                ret
getdpb:         inc     hl
                ex      de, hl
                ld      hl, dpb
                ld      bc, 18
                ldir
                or      a
                ret
choice:         ld      hl, c_txt
                ret
dskfmt:         add     a, '0'
                call    CHPUT
                ld      a, d
                add     a, '0'
                call    CHPUT
                or      a
                ret
c_txt:          db      "1 - one", 13, 10, "2 - two", 13, 10, 0
; media, sector size, directory mask / shift, cluster mask / shift, first FAT, FATs, root entries, first data, max cluster,
; sectors per FAT, first root sector
dpb:            db      $F9, $00, $02, $0F, $04, $01, $02, $01, $00, $02, $70, $0E, $00, $CA, $02, $03, $07, $00, 0, 0
                ds      $4400 - $, 0
s_empty:        ds      512, 0
disk:           ; sector 0: the boot sector with its parameter block
                db      $EB, $FE, $90, "FARDRIVE"
                dw      512
                db      2
                dw      1
                db      2
                dw      112, 1440
                db      $F9
                dw      3, 9, 2, 0
                db      $D0, $ED
                ds      disk + 512 - $, 0
                ; 1-3 and 4-6: the FAT, one file of one cluster
                db      $F9, $FF, $FF, $FF, $0F
                ds      disk + 4 * 512 - $, 0
                db      $F9, $FF, $FF, $FF, $0F
                ds      disk + 7 * 512 - $, 0
                ; 7: the root directory
                db      "FAR     BAS", $20
                ds      10, 0
                dw      0, 0, 2
                dw      fend - fbeg, 0
                ds      disk + 14 * 512 - $, 0
                ; 14: the file
fbeg:           db      "10 PRINT 6*7", 13, 10, 26
fend:           ds      disk + 16 * 512 - $, 0
                ds      $8000 - $, $FF
