; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; CLEAN-ROOM: own design; see docs/clean-room-policy.md.
;
; loader/prompt.asm -- the routines the small BASIC with a prompt has on top of loader/pieces.asm, in the
; same form (tools/loader_rom.py --prompt).

; --- a line from the keyboard: C-BIOS's line editor reads it ----------------------
; Out: the line at LINEBUF. Carry: CTRL+STOP or CTRL+C ended it, and the cursor is on a new line.
read_line:
                call    BREAKX              ; a CTRL+STOP that ended a program is let go first
                jr      c,read_line
                xor     a
                ld      (INTFLG),a
                call    $00B1               ; INLIN
                ld      a,0
                ld      (TTYPOS),a          ; Enter has started a new line
                ld      a,2                 ; as the full BASIC's
                ret
repl_abort:
                xor     a
                ld      (INTFLG),a
                jp      repl_read

; --- the error texts --------------------------------------------------------------
; An error that no text belongs to is offered to the disk ROM first, as MS-BASIC does: the code in E, the text
; in HL, and the text to print comes back in HL (an empty one when the disk ROM has printed it).
pm_sub:
                push    bc
                push    de
                push    hl
                ld      a,(ERRFLG)
                ld      e,a
                ld      hl,err_none
                cp      23                  ; the one gap in 1..25
                jr      z,pm_offer
                jr      c,pm_low
                cp      26
                jr      c,pm_past
                sub     24                  ; 50..59 follow 25, less the gap's one
                cp      26
                jr      c,pm_offer
                cp      36
                jr      nc,pm_offer
pm_past:
                dec     a
pm_low:
                ld      b,a                 ; an error's code is never 0
                ld      hl,err_texts
pm_skip:
                dec     b
                jr      z,pm_print
pm_skip_lp:
                bit     7,(hl)              ; a text's last letter has bit 7 set
                inc     hl
                jr      z,pm_skip_lp
                jr      pm_skip
pm_print:
                ld      a,(hl)
                and     $7F
                call    pchar
                bit     7,(hl)
                inc     hl
                jr      z,pm_print
                jr      pm_done
pm_offer:
                call    H_ERRP
                call    print_string
pm_done:
                pop     hl
                pop     de
                pop     bc
                ret
err_none:
                db      "Unprintable error",0

; the texts of 1..25 (without 23) and 50..59, in that order
err_texts:
                db      "NEXT without FO","R"+$80       ; 1
                db      "Syntax erro","r"+$80           ; 2
                db      "RETURN without GOSU","B"+$80   ; 3
                db      "Out of DAT","A"+$80            ; 4
                db      "Illegal function cal","l"+$80  ; 5
                db      "Overflo","w"+$80               ; 6
                db      "Out of memor","y"+$80          ; 7
                db      "Undefined line numbe","r"+$80  ; 8
                db      "Subscript out of rang","e"+$80 ; 9
                db      "Redimensioned arra","y"+$80    ; 10
                db      "Division by zer","o"+$80       ; 11
                db      "Illegal direc","t"+$80         ; 12
                db      "Type mismatc","h"+$80          ; 13
                db      "Out of string spac","e"+$80    ; 14
                db      "String too lon","g"+$80        ; 15
                db      "String formula too comple","x"+$80; 16
                db      "Can't CONTINU","E"+$80         ; 17
                db      "Undefined user functio","n"+$80; 18
                db      "Device I/O erro","r"+$80       ; 19
                db      "Verify erro","r"+$80           ; 20
                db      "No RESUM","E"+$80              ; 21
                db      "RESUME without erro","r"+$80   ; 22
                db      "Missing operan","d"+$80        ; 24
                db      "Line buffer overflo","w"+$80   ; 25
                db      "FIELD overflo","w"+$80         ; 50
                db      "Internal erro","r"+$80         ; 51
                db      "Bad file numbe","r"+$80        ; 52
                db      "File not foun","d"+$80         ; 53
                db      "File already ope","n"+$80      ; 54
                db      "Input past en","d"+$80         ; 55
                db      "Bad file nam","e"+$80          ; 56
                db      "Direct statement in fil","e"+$80; 57
                db      "Sequential I/O onl","y"+$80    ; 58
                db      "File not OPE","N"+$80          ; 59

; Of DELETE, RENUM and AUTO only DELETE is here. It does not go by way of the call it shares with the screen
; statements: that one wants the address to go on at in DE.
ex_delete:      jp      pe_delete
