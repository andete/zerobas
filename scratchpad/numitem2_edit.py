#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNCHAN move 1, step 2 (2026-12-03): the DISK channel's numeric INPUT # item through main's ni_numitem too,
and din_num's lead-in and body out of the disk ROM. The disk's byte source for it is two H_CHIN ops: 2 (EOF's test,
which IS din_peek: the next byte, not consumed) and a new 1 (the next byte RAW -- op 0 swallows a CR's LF, which
would undo din_num's measured "an LF turns blank-skipping off" lead-in). ni_take / ni_peek choose by ARL_GETBYTE.
dnm_tail / dnm_delim / dnm_eat stay in the disk ROM: din_str's quoted and unquoted fields end through them (step 3).
Anchored on text; refuses on a missing or non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(path, old, new):
    p = os.path.join(REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


# --- main: the callers ----------------------------------------------------------------------------------------
edit("basic/input.asm", """                call    inp_numread         ; STRSCR <- the item; CF = the end""",
     """                call    ni_numitem          ; STRSCR <- the item; CF = the end (any device: D-FOREIGNCHAN)""")
edit("basic/input.asm", """; inp_numread: one numeric INPUT # item -> STRSCR; CF = the end of the file.
; A DISK channel reads it in disk.rom (H_CHIN op 4, hk_chin's din_num, S10.C),
; which can PEEK -- the rules need it (D-CHANSWITCH; it was the seqio tenant's
; sq_numitem). A CAS: channel has no peek and keeps the field rule (commas and
; CR split; a blank does not).
inp_numread:
                ld      a,4
inp_devread:                                ; A = the H_CHIN op (A survives the test)
                ld      hl,(ARL_GETBYTE)
                ld      de,fat_io_seqbyte
                or      a
                sbc     hl,de
                jp      nz,dev_cas_item    ; CAS: a numeric item through main's one parser (D-FOREIGNCHAN move 1,
                                            ; basic/vars.asm), a string item the field rule (FCH_RDMODE is 0)
                jp      din_call
""", """; A numeric INPUT # item is main's ni_numitem (basic/vars.asm) for EVERY device, as MS-BASIC has one parser:
; 🔁 D-FOREIGNCHAN move 1 (2026-12-03). Until then a DISK channel read it in disk.rom (H_CHIN op 4, din_num,
; S10.C -- it could PEEK, which the rules need) and a CAS: channel used the field rule, which the VG-8020's tape
; contradicts (a blank ends a number there too: scratchpad/AE_casnum.out). The peek is per device (files.asm ni_peek).
""")
edit("basic/input.asm", """                ld      a,5
                jr      inp_devread
""", """                call    ni_isdisk
                jp      nz,read_into_strscr ; CAS: the field rule
                ld      a,5
                jp      din_call
""")
# the one numeric parser takes through ni_take (the device's raw next byte)
p = os.path.join(REPO, "basic/vars.asm")
s = open(p).read()
a, b = s.index("ni_numitem:"), s.index("                ds      $475A - $, $00")
body = s[a:b]
n = body.count("call    arl_getbyte")
if n != 8:
    sys.exit(f"REFUSED basic/vars.asm: {n} arl_getbyte calls in ni_numitem, expected 8")
body = body.replace("call    arl_getbyte", "call    ni_take    ")
s = s[:a] + body + s[b:]
s = s.replace("""; out: CF set only when the end came before any byte (STRSCR empty).   Byte source: arl_getbyte (take) / ni_peek.""",
              """; out: CF set only when the end came before any byte (STRSCR empty).   Byte source: ni_take / ni_peek (files.asm).""")
open(p, "w").write(s)
edit("basic/files.asm", """; dev_cas_item -- inp_devread's tape arm (basic/input.asm), A = the H_CHIN op: 4 (a numeric item) is ni_numitem's,
; the string item (5) stays read_into_strscr's field rule until step 3.
dev_cas_item:
                cp      4
                jp      z,ni_numitem
                jp      read_into_strscr
; ni_peek -- A = the next byte, NOT consumed; CF = none. The tape's: take it, then hold it in cal_getbyte's own
; put-back (CAL_SAVE + CAL_NEEDFILL bit 7, D-INPQUOTE2); the next arl_getbyte returns it. Clobbers HL.
ni_peek:
                call    arl_getbyte
""", """; ni_isdisk -- Z = the live INPUT channel is a DISK one (its byte source fat_io_seqbyte). Clobbers DE, HL.
ni_isdisk:
                ld      hl,(ARL_GETBYTE)
                ld      de,fat_io_seqbyte
                or      a
                sbc     hl,de
                ret
; ni_take -- A = the device's next byte, RAW (no CR-LF rule: ni_numitem applies its own); CF = the end. A disk is
; H_CHIN op 1 (disk/fat.asm hk_chin), any other device its ARL_GETBYTE source. Clobbers BC, DE, HL.
ni_take:
                call    ni_isdisk
                jp      nz,arl_getbyte
                ld      a,1
                jp      din_call
; ni_peek -- A = the next byte, NOT consumed; CF = none. A disk: H_CHIN op 2 (din_peek, EOF's test). The tape's:
; take it, then hold it in cal_getbyte's own put-back (CAL_SAVE + CAL_NEEDFILL bit 7, D-INPQUOTE2); the next
; arl_getbyte returns it. Clobbers BC, DE, HL.
ni_peek:
                call    ni_isdisk
                ld      a,2
                jp      z,din_call
                call    arl_getbyte
""")

# --- disk: hk_chin's ops, din_num's lead-in and body out ------------------------------------------------------
edit("disk/fat.asm", """;        A = 4 one numeric INPUT # item into STRSCR (D-CHANSWITCH);""",
     """;        A = 1 the next byte RAW, no CR-LF rule (D-FOREIGNCHAN 2026-12-03: main's ni_numitem
;            takes through it and peeks through op 2 -- a numeric item is BASIC's, as in MS-BASIC);""")
edit("disk/fat.asm", """                ld      a, c
                cp      4
                jr      z, din_num
                cp      5
                jp      z, din_str          ; D-INPQUOTE2: a string field
                or      a
                jp      nz, din_peek        ; 2: EOF() is the peek's CF (`jp`: din_num sits between)
                ; 0: the next byte
                call    din_peek
                ret     c                   ; the end: nothing consumed
                call    din_take
                cp      $0D""", """                ld      a, c
                cp      5
                jp      z, din_str          ; D-INPQUOTE2: a string field
                cp      2
                jp      z, din_peek         ; 2: EOF() / main's peek -- the byte, not consumed
                ; 0 / 1: the next byte
                call    din_peek
                ret     c                   ; the end: nothing consumed
                call    din_take
                dec     c                   ; 1: raw (CF kept: din_peek cleared it)
                ret     z
                cp      $0D""")
p = os.path.join(REPO, "disk/fat.asm")
s = open(p).read()
a = s.index("; din_num -- A = 4: ONE NUMERIC INPUT # item into STRSCR")
b = s.index("dnm_tail:\n")
if s.count("dnm_tail:\n") != 1 or not a < b:
    sys.exit("REFUSED disk/fat.asm: din_num span")
s = s[:a] + """; dnm_tail -- after a field: the blanks are eaten, then ONE comma, or ONE CR with its LF; any other byte belongs
; to the NEXT read and stays (measured on the CF-3300, D-CHANSWITCH: `" 1  2 "` leaves "2 ", `"1   ,2"` leaves
; "2"). din_str's fields end here. 🔁 D-FOREIGNCHAN move 1 step 2 (2026-12-03): din_num's lead-in and body --
; the numeric item -- are main's ni_numitem now (basic/vars.asm), over ops 1 / 2.
""" + s[b:]
open(p, "w").write(s)
print("edited")
