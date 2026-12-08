; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; readdata-body.inc -- the READ/DATA value engine: read_one_value + data_seek +
; data_parse_int. Included by the page-0 sub-ROM tenant sub/readdata.asm
; (SUBROM_IDX_READVAL); a thin resident stub is left behind in program.asm.
;
; Page-0 clean: it walks tokenised program RAM and parses ASCII, with no eval, no
; float pack and no BIOS (docs/spec-eviction-g7-space.md). Its three shared callees
; (skip_spaces, upcase, tok_skip) are duplicated sub-locally.
;
; Clean-room: this is our own code, relocated verbatim. No disassembly.

; --- read_one_value: fetch the next DATA item -------------------------------
; in:  (RDV_MODE) 0 = NUMERIC, 1 = STRING; see docs/spec-basic-readvar.md.
; out: A = status -- 0 = out of data, 1 = an item was read: STRSCR = [len][bytes]
;      in both modes (ex_read parses a numeric one), DE = its first byte in the
;      program text, the DATA cursor advanced to the following item. "Not a
;      number" is ex_read's to decide.
; Clobbers A, BC, DE, HL.
;
; The status is a byte rather than a carry flag because a CF/DE pair cannot carry
; the third answer (`DATA HELLO` / `READ A` is a Syntax error on both references).
rov_none:
                xor     a                   ; 0 -> out of data
                ; `Out of DATA` rewinds to the restore point, as the VG-8020 does:
                ; after RESUME NEXT the next READ starts over, from RESTORE n's line
                ; or the top. State 0 is "unpositioned, from RESTORE_LINE"; the error
                ; itself is raised by the caller. (`ld` keeps A = 0.)
                ; Evidence: scratchpad/datareset_probe.out.
                ld      (DATASTATE),a
                ret

read_one_value:
                ld      a,(DATASTATE)
                cp      2
                jr      z,rov_none          ; exhausted
                ; 3 = unpositioned from the program top, stored by vars_reset (RUN,
                ; NEW, CLEAR/MAXFILES and every program edit). RESTORE uses state 0
                ; with RESTORE_LINE naming the line it restored to.
                or      a
                jr      z,rov_unpos         ; 0: unpositioned, from RESTORE_LINE
                cp      3
                jr      nz,rov_at           ; 1: already positioned
rov_top:
                ld      hl,(TXTTAB)  ; the program start is TXTTAB (a cartridge program sits at TEXT+1)
                ld      (RESTORE_LINE),hl
rov_unpos:
                ; unpositioned: seek the first DATA item from RESTORE_LINE
                ld      hl,(RESTORE_LINE)
                ld      (DATALINE),hl
                ld      a,(hl)              ; empty program / no line -> no data
                inc     hl
                or      (hl)
                jr      z,rov_none
                inc     hl                  ; HL = body of RESTORE_LINE (link+4):
                inc     hl                  ; it is link+1 here already
                inc     hl
                call    data_seek           ; -> DATAPTR at first item, or CF clear
                jr      nc,rov_none
rov_at:
                ; Save the item's own line before the seek for the next item moves
                ; DATALINE on: ex_read restores it when it refuses the item, and
                ; names it in the error.
                ld      hl,(DATALINE)
                ld      (RDV_LINE),hl
                ld      hl,(DATAPTR)
                ; A numeric item is captured as text too and ex_read parses it with
                ; VAL's parser (inp_num), so `DATA 1.5`, `2E3`, `-.25` and `40000`
                ; read as on the VG-8020. rov_str sends a NUMERIC item to the
                ; unquoted loop even when it opens with '"': the quote is content
                ; there, so `DATA "5"` reaches the parser with its quote and is
                ; refused there, as on the reference.
; --- rov_str: the item's raw ASCII span -> STRSCR ([len][bytes]) ------------
; in: HL at the item start (DATAPTR). out: HL at the item's terminator, joining
; the numeric path's own comma / data_seek tail. STRSCR is page-3 RAM, so a page-0
; tenant may fill it; wrapping it as a descriptor may not happen here (RDV_MODE).
;
; The lexing rule is measured and not symmetric (spec §6.1, both references): skip
; leading spaces, then take bytes verbatim to the next comma or the end of the
; statement -- `DATA PAD  ,X` reads back as 'PAD  ', trailing spaces intact. A
; leading '"' delimits instead, so a comma inside quotes is content.
; The item is also returned by address: its bytes are one contiguous run of the
; DATA text (DATA is not crunched), so the start pushed below (after the leading
; spaces and any opening quote) is what the shared tail pops into DE (RDV_VAL), and
; ex_read points the variable there instead of copying the string, as both
; references do.
; Evidence: scratchpad/readflt_run.out.
rov_str:
                call    skip_spaces         ; leading spaces are not part of the item
                ld      de,STRSCR+1         ; DE -> the byte buffer
                ld      b,0                 ; B = length so far
                cp      '"'
                jr      nz,rovs_unq
                ld      a,(RDV_MODE)        ; a '"' opens a quoted item only for a
                or      a                   ; STRING target (RDV_MODE != 0)
                jr      z,rovs_unq
                inc     hl                  ; past the opening quote
                push    hl                  ; the item's first byte
rovs_qlp:
                ld      a,(hl)
                or      a
                jr      z,rovs_done         ; unterminated -> the EOL ends the item
                inc     hl
                cp      '"'
                jr      z,rovs_done         ; the closing quote ends it, and is eaten
                ld      c,a
                call    rovs_put
                jr      rovs_qlp
rovs_unq:
                push    hl                  ; the item's first byte
rovs_lp:
                ld      a,(hl)
                or      a
                jr      z,rovs_done
                cp      ','                 ; the separator is NOT consumed here --
                jr      z,rovs_done         ; the shared tail below steps over it
                cp      COLON               ; an unquoted ':' ends the DATA statement,
                jr      z,rovs_done         ; so it ends the item too. The quoted loop
                                            ; above must not have this arm: a ':'
                                            ; inside quotes is content.
                inc     hl
                ld      c,a
                call    rovs_put
                jr      rovs_lp
rovs_done:
                ld      a,b
                ld      (STRSCR),a          ; STRSCR = [len][bytes]; the start pushed
                                            ; above is the value the tail pops
                call    skip_spaces
                cp      ','
                jr      z,rov_comma
rov_seek:
                call    data_seek           ; seek the next DATA statement
                jr      c,rov_ok            ; DATAPTR updated, DATASTATE set below
                ld      a,2                 ; this was the last item (this read
                jr      rov_st              ;  still succeeds)
rov_comma:
                inc     hl                  ; step past the comma
                ld      (DATAPTR),hl
rov_ok:
                ld      a,1
rov_st:
                ld      (DATASTATE),a
                pop     de                  ; DE = value
                ld      a,1
                ret                         ; A = 1: an item was read
rovs_put:
                ld      a,b                 ; C = the byte. STRSCR holds STRMAX bytes;
                cp      STRMAX              ; a DATA item cannot reach that (LINEMAX is
                ret     nc                  ; 255 and crunching only shrinks), so this
                ld      a,c                 ; is a structural bound, not a live clamp
                ld      (de),a
                inc     de
                inc     b
                ret

; --- data_seek: scan forward for the next DATA statement --------------------
; in:  HL = a token position; DATALINE = link-field of the line containing it.
; out: CF set -> DATAPTR = first ASCII item after the next DATA token (DATALINE
;      updated if a line boundary was crossed); CF clear -> end of program.
; Token-aware via tok_skip so a constant's operand byte is never taken for a DATA
; token; a DATA statement's own ASCII body is never scanned (we stop at the DATA
; token and the caller resumes past the statement's ':' / EOL).
data_seek:
ds_lp:
                ld      a,(hl)
                or      a
                jr      z,ds_eol            ; end of line -> follow the link
                cp      DATA_TOKEN
                jr      z,ds_found
                call    tok_skip
                jr      ds_lp
ds_eol:
                ld      hl,(DATALINE)       ; advance to the next line
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ld      a,d
                or      e
                jr      z,ds_none           ; $0000 link -> program end
                ex      de,hl               ; HL = next line link-field
                ld      (DATALINE),hl
                inc     hl                  ; HL = its body (link+4)
                inc     hl
                inc     hl
                inc     hl
                jr      ds_lp
ds_found:
                inc     hl                  ; past the DATA token
                call    skip_spaces         ; skip spaces before the first item
                ld      (DATAPTR),hl
                scf
                ret
ds_none:
                or      a
                ret

