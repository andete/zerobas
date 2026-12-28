; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; FCBHID.COM -- D-FCBHIDDEN: FCB functions on hidden (02h) / system (04h) files, drive byte bit 7 clear and set.
; Each table row: the BDOS function, the FCB's drive byte, the 11-byte name, and a second 11-byte name at FCB+17
; (FREN's new name; blanks elsewhere). The last four rows: an entry with attribute 10h (a directory). The row's result is printed as hex;
; for SFIRST (11h) every name found is printed too (SNEXT until it answers FFh), then CR LF: a line holds the
; results of the rows since the last SFIRST, then that SFIRST's (so the whole table fits on one screen).
; Our own code, run as a black box on both machines (evidence/fcbhid_probe.py@75c35e018).
                org     0100h
start:          ld      hl, table
row:            ld      a, (hl)
                cp      0FFh
                ret     z
                ld      (fnc), a
                inc     hl
                push    hl
                ld      hl, fcb
                ld      b, 37
zero:           ld      (hl), 0
                inc     hl
                djnz    zero
                pop     hl
                ld      de, fcb
                ld      bc, 12
                ldir
                ld      de, fcb + 17
                ld      bc, 11
                ldir
                push    hl
                ld      de, dta
                ld      c, 1Ah              ; SETDTA
                call    5
                ld      a, (fnc)
                ld      c, a
                ld      de, fcb
                call    5
                call    hex
                ld      a, (fnc)
                cp      11h
                jr      nz, nxt
names:          ld      a, (last)
                or      a
                jr      nz, eol
                ld      hl, dta + 1
                ld      b, 8
name:           ld      e, (hl)
                push    hl
                push    bc
                ld      c, 2
                call    5
                pop     bc
                pop     hl
                inc     hl
                djnz    name
                ld      e, ' '
                ld      c, 2
                call    5
                ld      de, fcb
                ld      c, 12h              ; SNEXT
                call    5
                ld      (last), a
                jr      names
eol:            ld      de, crlf
                ld      c, 9
                call    5
nxt:            pop     hl
                jr      row
hex:            ld      (last), a
                push    af
                rrca
                rrca
                rrca
                rrca
                call    nib
                pop     af
                call    nib
                ld      e, ' '
                ld      c, 2
                jp      5
nib:            and     0Fh
                add     a, 90h
                daa
                adc     a, 40h
                daa
                ld      e, a
                ld      c, 2
                jp      5
table:          db      0Fh, 00h, "HID     TXT", "           "
                db      0Fh, 80h, "HID     TXT", "           "
                db      0Fh, 00h, "SYS     TXT", "           "
                db      0Fh, 80h, "SYS     TXT", "           "
                db      0Fh, 00h, "RO      TXT", "           "
                db      11h, 00h, "H??     TXT", "           "
                db      11h, 80h, "H??     TXT", "           "
                db      11h, 00h, "?Y?     TXT", "           "
                db      11h, 80h, "?Y?     TXT", "           "
                db      13h, 00h, "HS      TXT", "           "
                db      11h, 80h, "H??     TXT", "           "
                db      13h, 80h, "HS      TXT", "           "
                db      11h, 80h, "H??     TXT", "           "
                db      17h, 00h, "HID     TXT", "H3      TXT"
                db      17h, 80h, "HID     TXT", "H3      TXT"
                db      11h, 80h, "H??     TXT", "           "
                db      16h, 00h, "SYS     TXT", "           "
                db      11h, 80h, "?Y?     TXT", "           "
                db      0Fh, 00h, "SYS     TXT", "           "
                db      11h, 00h, "D???    TXT", "           "
                db      11h, 80h, "D???    TXT", "           "
                db      0Fh, 00h, "DIRX    TXT", "           "
                db      0Fh, 80h, "DIRX    TXT", "           "
                db      0FFh
crlf:           db      13, 10, "$"
fnc:            db      0
last:           db      0
fcb:            ds      37
dta:            ds      128
