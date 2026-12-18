; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; K5604C.COM -- the disk ROM's $5604 entry (a name-field copy MSXDOS.SYS calls; not published) as a
; black box, mapped in full: called through CALSLT (the disk interface's slot from $FB22) with
; HL = a source, DE = a target of 16 bytes of $EE.
;   Part 1, 16 rows at $0410 + 32 n: spaces, separators and $E5 at the field edges (the table `rows`);
;     recorded: A, F, B, C, then HL - source and DE - target, then the 16 target bytes, then a pad.
;   Part 2, 256 rows at $0610 + 4 v: the source is the byte v then 15 x "A", B = C = 0;
;     recorded: HL - source, DE - target, F, the first target byte.
; F is recorded as S Z H N C only (AND $D3): P/V and the two undocumented bits follow the reference's
; own internal steps (a table scan's count, the last compare), which no caller has a use for.
; Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; the entry is called as a black box: only the registers it returns and
; this program's own RAM are read. No ROM byte is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm k5604c.asm --dos-disk <disk>

                org     $0100

CALSLT          equ     $001C
DSKSLT          equ     $FB22

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      hl, outp
                ld      (optr), hl
                ld      ix, rows
                ld      a, NROWS
p1_lp:
                push    af
                ld      l, (ix+2)
                ld      h, (ix+3)               ; HL = the source
                ld      b, (ix+0)
                ld      c, (ix+1)
                push    ix
                call    one
                pop     ix
                ; record: A F B C (one left them in sv_*), HL - src, DE - tgt, the target
                ld      de, (optr)
                ld      hl, sv_af + 1
                ldi                             ; A
                ld      a, (sv_af)
                and     $D3                     ; F: S Z H N C (see the header)
                ld      (de), a
                inc     de
                ld      a, (sv_bc + 1)
                ld      (de), a
                inc     de
                ld      a, (sv_bc)
                ld      (de), a
                inc     de
                ld      hl, (sv_hl)
                ld      c, (ix+2)
                ld      b, (ix+3)
                or      a
                sbc     hl, bc
                ld      a, l
                ld      (de), a
                inc     de
                ld      hl, (sv_de)
                ld      bc, tgt
                or      a
                sbc     hl, bc
                ld      a, l
                ld      (de), a
                inc     de
                ld      hl, tgt
                ld      bc, 16
                ldir
                ld      hl, (optr)
                ld      bc, 32
                add     hl, bc
                ld      (optr), hl
                ld      bc, 4
                add     ix, bc
                pop     af
                dec     a
                jr      nz, p1_lp
                ; part 2
                ld      hl, outp2
                ld      (optr), hl
                xor     a
p2_lp:
                ld      (src_v), a
                ld      hl, src_v
                ld      bc, 0
                call    one
                ld      de, (optr)
                ld      hl, (sv_hl)
                ld      bc, src_v
                or      a
                sbc     hl, bc
                ld      a, l
                ld      (de), a
                inc     de
                ld      hl, (sv_de)
                ld      bc, tgt
                or      a
                sbc     hl, bc
                ld      a, l
                ld      (de), a
                inc     de
                ld      a, (sv_af)
                and     $D3                     ; F: S Z H N C (see the header)
                ld      (de), a
                inc     de
                ld      a, (tgt)
                ld      (de), a
                inc     de
                ld      (optr), de
                ld      a, (src_v)
                inc     a
                jr      nz, p2_lp
                ld      a, $A5
                ld      (fin), a
                jp      done

; one: the target := 16 x $EE, then $5604 with HL, B, C as given and DE = the target; the registers
; it returns go to sv_af / sv_bc / sv_de / sv_hl
one:
                push    hl
                push    bc
                ld      hl, tgt
                ld      b, 16
o_f:
                ld      (hl), $EE
                inc     hl
                djnz    o_f
                ld      a, (DSKSLT)
                ld      iyh, a
                ld      ix, $5604
                pop     bc
                pop     hl
                ld      de, tgt
                xor     a
                call    CALSLT
                ld      (sv_hl), hl
                ld      (sv_de), de
                ld      (sv_bc), bc
                push    af
                pop     hl
                ld      (sv_af), hl
                ret

optr:           dw      0
sv_af:          dw      0
sv_bc:          dw      0
sv_de:          dw      0
sv_hl:          dw      0
src_v:          db      0
                db      "AAAAAAAAAAAAAAA"
tgt:            ds      16, $EE

; rows: B, C, the source (B / C are ignored on entry: K5604B.COM measured that; kept 0)
NROWS           equ     16
rows:
                db      0, 0
                dw      s1
                db      0, 0
                dw      s2
                db      0, 0
                dw      s3
                db      0, 0
                dw      s4
                db      0, 0
                dw      s5
                db      0, 0
                dw      s6
                db      0, 0
                dw      s7
                db      0, 0
                dw      s8
                db      0, 0
                dw      s9
                db      0, 0
                dw      s10
                db      0, 0
                dw      s11
                db      0, 0
                dw      s12
                db      0, 0
                dw      s13
                db      0, 0
                dw      s14
                db      0, 0
                dw      s15
                db      0, 0
                dw      s16
s1:             db      " ABCDEFGHIJKLMNO", 0
s2:             db      "A BCDEFGHIJKLMNO", 0
s3:             db      "AB      CDEFGHIJ", 0
s4:             db      "ABCDEFGH IJKLMNO", 0
s5:             db      "ABCDEFGHI JKLMNO", 0
s6:             db      "A", 9, "BCDEFGHIJKLMNO", 0
s7:             db      "ABCDEFGH.TXTXYZW", 0
s8:             db      "ABCDEFGHI.TXYZWV", 0
s9:             db      $E5, "BCDEFGHIJKLMNOP", 0
s10:            db      "A", $E5, "CDEFGHIJKLMNOP", 0
s11:            db      "ABCDEFGH", $E5, "JKLMNOP", 0
s12:            db      "A ", 0, "XXXXXXXXXXXXXX"
s13:            db      "A        BCDEFG", 0
s14:            db      "AB ", 0, "XXXXXXXXXXXXX"
s15:            db      "ABCDEFGHIJ", 0, "XXXXXX"
s16:            db      "A B.C", 0, "XXXXXXXXXXX"

                ds      $0400 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0400

                ds      $0410 - $, $00
outp:           ds      16 * 32, $EE
outp2:          ds      256 * 4, $EE            ; $0610
fin:            db      $EE                     ; $0A10
