#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNCHAN move 1, step 1 (2026-12-03): ONE numeric INPUT # item parser in main, as MS-BASIC has one for every
device -- disk/fat.asm din_num's rules (measured on the CF-3300, D-CHANSWITCH / D-COPYSLOW step 1 / D-INPLF), ported over
the device's byte source (arl_getbyte = take) and a peek (take, then put the byte back). Step 1 serves the TAPE with
it: the VG-8020's tape ends a number at a blank as its disk does, zerobas's read past it (scratchpad/AE_casnum.out).
The disk channel keeps H_CHIN op 4 until step 2. The tape's put-back is cal_getbyte's own held byte (CAL_SAVE +
CAL_NEEDFILL bit 7, D-INPQUOTE2): no RAM added. Sited in front of the $475A pin (basic/vars.asm). Anchored."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(path, old, new):
    p = os.path.join(REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


edit("basic/input.asm", """inp_numread:
                ld      a,4
inp_devread:                                ; A = the H_CHIN op (A survives the test)""", """inp_numread:
                ; 🔁 D-FOREIGNCHAN move 1 (2026-12-03): a TAPE numeric item goes through main's one parser
                ; (ni_numitem, basic/vars.asm) -- the VG-8020's tape ends a number at a blank as its disk does
                ; (scratchpad/AE_casnum.out); the field rule below read ` 1  2 ` as 12. The disk keeps op 4 (step 2).
                ld      hl,(ARL_GETBYTE)
                ld      de,fat_io_seqbyte
                or      a
                sbc     hl,de
                jp      nz,ni_numitem
                ld      a,4
                jp      din_call
inp_devread:                                ; A = the H_CHIN op (A survives the test)""")
edit("basic/vars.asm", """                ds      $475A - $, $00""", """; --- ni_numitem: ONE numeric INPUT # item into STRSCR = [len][bytes] -- every device's rules ---------------------
; D-FOREIGNCHAN move 1 (2026-12-03): MS-BASIC has one INPUT # parser for every device; zerobas had two -- the disk's
; (disk/fat.asm din_num, measured on the CF-3300: D-CHANSWITCH, D-COPYSLOW step 1, D-INPLF) and the tape's field rule,
; which the VG-8020 contradicts (scratchpad/AE_casnum.out). These are din_num's rules, line for line: leading blanks,
; CRs and LFs skipped -- but an LF turns blank-skipping off (a blank after it ends an EMPTY item and stays, a comma ends
; one and is taken); the item ends at a blank, a comma or a CR; an LF inside it is skipped; then the blanks after it
; are eaten and ONE comma, or ONE CR with its LF; any other byte stays for the next read (the put-back).
; out: CF set only when the end came before any byte (STRSCR empty).   Byte source: arl_getbyte (take) / ni_peek.
ni_numitem:
                xor     a
                ld      (STRSCR),a
                call    ni_peek
                ret     c                   ; already at the end: no item (Input past end)
nnm_lead:
                call    ni_peek
                jr      c,nnm_empty         ; the end after skipping: an empty item
                cp      ' '
                jr      z,nnm_skip
                cp      $0D
                jr      z,nnm_skip
                cp      $0A
                jr      nz,nnm_body
                call    arl_getbyte         ; an LF: from here on no blank is skipped
nnm_lf:
                call    ni_peek
                jr      c,nnm_empty
                cp      ' '
                jr      z,nnm_empty         ; a blank: an empty item, the blank left unread
                cp      ','
                jr      z,nnm_lftake        ; a comma: an empty item, the comma taken
                cp      $0D
                jr      z,nnm_lfskip
                cp      $0A
                jr      nz,nnm_body
nnm_lfskip:
                call    arl_getbyte
                jr      nnm_lf
nnm_lftake:
                call    arl_getbyte
nnm_empty:
                xor     a                   ; CF clear, STRSCR empty: 0
                ret
nnm_skip:
                call    arl_getbyte
                jr      nnm_lead
nnm_body:
                call    ni_peek
                jr      c,nnm_ok            ; the end closes the item
                cp      ' '
                jr      z,nnm_tail
                cp      ','
                jr      z,nnm_tail
                cp      $0D
                jr      z,nnm_tail
                call    arl_getbyte         ; A = the byte
                cp      $0A                 ; an LF inside a number is skipped (D-INPLF)
                call    nz,ni_put
                jr      nnm_body
nnm_tail:
                call    ni_peek
                jr      c,nnm_ok
                cp      ' '
                jr      nz,nnm_delim
                call    arl_getbyte         ; a blank after the number
                jr      nnm_tail
nnm_delim:
                cp      ','
                jr      z,nnm_eat
                cp      $0D
                jr      nz,nnm_ok           ; the NEXT item's byte: leave it
                call    arl_getbyte         ; the CR ...
                call    ni_peek
                jr      c,nnm_ok
                cp      $0A
                jr      nz,nnm_ok
nnm_eat:
                call    arl_getbyte         ; ... and its LF, or the comma
nnm_ok:
                or      a
                ret
; ni_peek -- A = the next byte, NOT consumed; CF = none. The tape's: take it, then hold it in cal_getbyte's own
; put-back (CAL_SAVE + CAL_NEEDFILL bit 7, D-INPQUOTE2); the next arl_getbyte returns it. Clobbers HL.
ni_peek:
                call    arl_getbyte
                ret     c
                ld      (CAL_SAVE),a
                ld      hl,CAL_NEEDFILL
                set     7,(hl)              ; (ld / set leave CF clear)
                ret
; ni_put -- A = a data byte -> STRSCR (a full one is dropped, reading goes on).
ni_put:
                ld      c,a
                ld      hl,STRSCR
                ld      a,(hl)
                cp      STRMAX
                ret     nc
                inc     (hl)
                ld      e,(hl)
                ld      d,0
                add     hl,de
                ld      (hl),c
                ret
                ds      $475A - $, $00""")
print("edited")
