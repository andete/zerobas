#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNCHAN move 1, step 3 (2026-12-03): the STRING INPUT # field through main too -- disk.rom's din_str
(D-INPQUOTE2, measured on the CF-3300) ported to main as ni_stritem over ni_take / ni_peek, ending through
ni_numitem's tail (nnm_tail / nnm_crlf / nnm_eat) as din_str ended through din_num's. It serves the DISK and the
TAPE: the tape's rules in read_into_strscr (D-INPQUOTE / D-INPQUOTE2, measured on the VG-8020) are the same rules
-- leading blanks and LFs shed, a comma or a CR ends an unquoted field, an LF in it dropped, CR / LF data inside
quotes, the byte after a closing quote (blanks aside) left for the next read -- so read_into_strscr's two
tape-only arms (the open quote's CR / LF, the put-back after a closing quote) die with the move; it keeps the
console (?Redo after a quote) and LINE INPUT. Out of disk.rom: din_str, dst_body, dst_put, dst_quoted, dnm_tail /
dnm_delim / dnm_eat and hk_chin's op 5. Anchored on text; checks every anchor BEFORE writing anything."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = {}


def get(path):
    if path not in files:
        files[path] = open(os.path.join(REPO, path)).read()
    return files[path]


def rep(path, old, new):
    s = get(path)
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    files[path] = s.replace(old, new)


def cut(path, start, end_incl):
    """Remove from the line `start` begins through the end of `end_incl` (both unique)."""
    s = get(path)
    if s.count(start) != 1 or s.count(end_incl) != 1:
        sys.exit(f"REFUSED {path}: cut anchors x{s.count(start)} / x{s.count(end_incl)}: {start[:50]!r}")
    a, b = s.index(start), s.index(end_incl) + len(end_incl)
    if not a < b:
        sys.exit(f"REFUSED {path}: cut order")
    files[path] = s[:a] + s[b:]


# --- main ------------------------------------------------------------------------------------------------------
rep("basic/vars.asm", """                call    ni_take             ; the CR ...
                call    ni_peek""", """                call    ni_take             ; the CR ...
nnm_crlf:                                   ; (ni_stritem: a CR already taken)
                call    ni_peek""")
rep("basic/input.asm", """                call    ni_isdisk
                jp      nz,read_into_strscr ; CAS: the field rule
                ld      a,5
                jp      din_call
""", """                jp      ni_stritem          ; a field: main's one parser, every device (D-FOREIGNCHAN)
""")
rep("basic/input.asm", """; inp_strread: one STRING INPUT # field -> STRSCR; CF = the end of the file. A
; DISK channel reads it in disk.rom (H_CHIN op 5, din_str, D-INPQUOTE2 2026-11-05),
; which can PEEK past a closing quote; a CAS: channel keeps main's reader.""",
    """; inp_strread: one STRING INPUT # field -> STRSCR; CF = the end of the file. A field is
; main's ni_stritem (basic/files.asm) for every device since D-FOREIGNCHAN (2026-12-03) -- until
; then a DISK channel read it in disk.rom (H_CHIN op 5, din_str) and a CAS: one in read_into_strscr.""")
# read_into_strscr: the open quote's tape arm
rep("basic/files.asm", """                jp     c,ris_done          ; EOF -> stop
                ; 📼 D-INPQUOTE2 (2026-11-07): INSIDE AN OPEN QUOTE ON TAPE, CR AND LF ARE
                ; DATA -- the VG-8020 reads `"AB,CD` on through the line ends to the end of
                ; the file (11 B, then 55; scratchpad/inpquote_cas_run.out qopen). Only a
                ; cassette reaches this state here: a disk field is disk.rom's din_str,
                ; the console ends at its CR, line mode never opens a quote.
                ld      c,a
                ld      a,(STRSCR)
                cp      '"'
                jr      nz,ris_nq
                ld      hl,(ARL_GETBYTE)
                ld      de,cas_in_getbyte
                or      a
                sbc     hl,de
                jr      z,ris_quoted        ; A = '"', C = the byte: kept as data
ris_nq:
                ld      a,c
                cp      $0A""", """                jp     c,ris_done          ; EOF -> stop
                ; (🔁 D-FOREIGNCHAN 2026-12-03: a FILE's field -- tape or disk -- is ni_stritem's, below;
                ; this reader serves the console's fields and every LINE INPUT. The tape's open-quote
                ; arm that lived here -- CR and LF are data inside a quote, scratchpad/
                ; inpquote_cas_run.out qopen -- is ni_stritem's quoted loop now.)
                cp      $0A""")
rep("basic/files.asm", """                ld      a,c
                cp      ' '
                jr      z,ris_lp
                ld      hl,(ARL_GETBYTE)
                ld      de,linebuf_getbyte
                or      a
                sbc     hl,de
                jr      nz,ris_putback      ; a cassette (D-INPQUOTE2, below)
                pop     af                  ; our return: both console callers hold
                jp      inpc_redo3          ; [varstart][textcur][key] -> ?Redo
ris_putback:
                ; 📼 D-INPQUOTE2: on tape the byte after a closing quote is the NEXT
                ; read's -- `"AB"CD` leaves CD, `"AB"CD,EF` leaves CD,EF on the VG-8020
                ; (it was dropped here). Put it back, and the field ends.
                ld      a,c
                ld      (CAL_SAVE),a        ; the byte, and CAL_NEEDFILL bit 7 = held
                ld      hl,CAL_NEEDFILL     ; (cal_getbyte, basic/cload.asm)
                set     7,(hl)
                jp      ris_done
ris_qhit:""", """                ld      a,c
                cp      ' '
                jr      z,ris_lp
                ; Only the console reaches here since D-FOREIGNCHAN (2026-12-03): a tape field's
                ; put-back of this byte (D-INPQUOTE2, `"AB"CD` leaves CD on the VG-8020) is
                ; ni_stritem's tail -- the same rule as the disk's.
                pop     af                  ; our return: both console callers hold
                jp      inpc_redo3          ; [varstart][textcur][key] -> ?Redo
ris_qhit:""")
rep("basic/files.asm", """past it everything up to the comma is DISCARDED (both
; references consume the rest of the field). CR and EOF already ended the read.""",
    """past it a blank is skipped and anything else is ?Redo
; (the console's rule -- the only field this reader still reads). CR and EOF already ended the read.""")
rep("basic/files.asm", """ris_done        equ     sidr_done
""", """ris_done        equ     sidr_done

; --- ni_stritem: ONE STRING INPUT # field into STRSCR = [len][bytes] -- every device's rules ----------------------
; 🔁 D-FOREIGNCHAN move 1 step 3 (2026-12-03): disk.rom's din_str (D-INPQUOTE2, measured on the CF-3300:
; scratchpad/inpquote_run.out) moved here, and the tape's read_into_strscr arms measured on the VG-8020
; (scratchpad/inpquote_cas_run.out) turned out to be the same rules: leading blanks and LFs are shed; an unquoted
; field ends at a comma (taken) or a CR (taken with its LF), an LF in it is dropped; a `"` as the first byte opens
; a quoted field, inside which every byte is data, CR and LF too, until the closing `"`; after it the blanks are
; eaten and ONE comma, or ONE CR with its LF -- any other byte (`"AB"CD`) is the NEXT read's and stays
; (ni_numitem's tail, basic/vars.asm). out: CF set when the file ended (seq_end makes that 55 only when nothing
; was read). Byte source: ni_take / ni_peek.
ni_stritem:
                xor     a
                ld      (STRSCR),a
nst_lead:
                call    ni_peek
                ret     c                   ; the end before any byte
                cp      ' '
                jr      z,nst_skip
                cp      $0A
                jr      z,nst_skip
                cp      '"'
                jr      nz,nst_body
                call    ni_take             ; the opening quote
nst_quoted:
                call    ni_take
                ret     c                   ; an unclosed quote: to the end, line ends included
                cp      '"'
                jp      z,nnm_tail          ; closed: what may follow it
                call    ni_put
                jr      nst_quoted
nst_skip:
                call    ni_take
                jr      nst_lead
nst_body:
                call    ni_take
                ret     c
                cp      ','
                ret     z                   ; the comma ends the field (Z: CF clear)
                cp      $0D
                jp      z,nnm_crlf          ; a CR ends it, with an LF after it
                cp      $0A
                call    nz,ni_put           ; an LF is dropped
                jr      nst_body
""")

# --- disk ------------------------------------------------------------------------------------------------------
rep("disk/fat.asm", """                ld      a, c
                cp      5
                jp      z, din_str          ; D-INPQUOTE2: a string field
                cp      2""", """                ld      a, c
                cp      2""")
cut("disk/fat.asm", "; dnm_tail -- after a field: the blanks are eaten",
    """                call    din_take            ; ... and its LF, or the comma
                or      a                   ; = din_ok, inlined: the lead-in grew past jr's reach
                ret
""")
rep("disk/fat.asm", """; 🔁 D-COPYSLOW step 1a slice 4 (2026-11-28): THE CF-3300'S ONE-BYTE READ-AHEAD""",
    """; (🔁 D-FOREIGNCHAN move 1, 2026-12-03: the numeric item (din_num) and the string field (din_str, with dst_body /
; dst_put / dst_quoted and the dnm_tail they ended through) are main's ni_numitem / ni_stritem now -- one INPUT #
; parser for every device, as MS-BASIC -- over hk_chin's ops 1 (raw) and 2 (the peek).)

; 🔁 D-COPYSLOW step 1a slice 4 (2026-11-28): THE CF-3300'S ONE-BYTE READ-AHEAD""")
cut("disk/fat.asm", "; dst_body -- din_str's unquoted field", """                add     hl, de
                ld      (hl), c
                ret
; hk_openfind -- the three file hooks' common start""")
rep("disk/fat.asm", """                jp      hdg_raise           ; raises; never returns (D-DISKCARVE 2026-12-02: its own two lines, 4 B)
""", """                jp      hdg_raise           ; raises; never returns (D-DISKCARVE 2026-12-02: its own two lines, 4 B)
; hk_openfind -- the three file hooks' common start""")
cut("disk/kernel.asm", "; din_str -- H_CHIN op 5: ONE STRING INPUT # field", """dst_skip:
                call    din_take
                jr      dst_lead
""")
cut("disk/driver.asm", "; dst_quoted -- din_str inside the quotes", """                call    dst_put
                jr      dst_quoted
""")

for path, s in files.items():
    open(os.path.join(REPO, path), "w").write(s)
print("edited", sorted(files))
