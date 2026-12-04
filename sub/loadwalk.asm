; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; --- lw_tenant: LOAD's line walk over a program read in place (sub page 1, index 36) ----
; D-FOREIGNBASIC step 3 (2026-12-04, move 4 of the D-FOREIGNCHAN classification): MOVED
; from disk/kernel.asm hdl_walk, unchanged but for its exit. disk.rom (hk_dpload ->
; hdl_direct, disk/runtime.asm) reads the file into place and answers 0 with END in
; CLPTR; main's dpl_walk (basic/cload.asm) calls this before the commit. The walk is
; zerobas BASIC's own bookkeeping -- a foreign BASIC never takes this LOAD -- so it lives
; with the BASIC, and the disk ROM, the hard 16 KB budget, keeps only the disk work.
; tok_payload is this ROM's copy (sub/casmatch.asm).
; The walk applies the old byte stream's line rules to the file IN PLACE (D-LOADDIRECT):
; link deltas, the first line (and a $FFFF delta) scanned to its $00 over tok_payload.
;   in:  CLPTR = END (disk.rom's hd_end), TXTTAB = the start, CLINK = 0 (hk_dpload's seed);
;        END rides the stack through the walk (no RAM cell of disk.rom's is read)
;   out: CLPTR where the stream's last store would have left it -- at a line's start for an
;        EOF inside its link or for the $0000 link, at END for any other EOF; CLINK the last
;        link. AF / BC / DE / HL clobbered.
; CLEAN-ROOM: our own code, moved verbatim; the format is the published one (MSX2 TH) and the
; loading behaviour measured black-box on the CF-3300 (basic/tokpay-body.inc's .out files). No
; reference ROM byte read, no disassembly.
lw_tenant:
                ld      hl,(CLPTR)          ; END
                push    hl
                ld      hl,(TXTTAB)         ; the first line
lw_walk:
                ld      (CLPTR),hl          ; an EOF in the link: CLPTR = here
                ex      de,hl
                pop     hl
                push    hl                  ; HL = END
                or      a
                sbc     hl,de
                ld      b,h
                ld      c,l                 ; BC = the bytes left
                ex      de,hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the link (read before the test:
                ld      a,c                 ; past END it is never used)
                and     $FE
                or      b
                jr      z,lw_ok             ; fewer than 2 left: EOF in the link
lw_link:        ld      a,d
                or      e
                jr      z,lw_ok             ; the $0000 link: the program's end
                ld      hl,(CLINK)
                ld      (CLINK),de
                ex      de,hl               ; HL = the link, DE = the last one
                ld      a,d
                or      e
                jr      z,lw_scan           ; the first line: scanned (D-LOADBASE)
                sbc     hl,de               ; (CF = 0) HL = header + body
                ld      a,h
                or      a
                jr      nz,lw_cmp
                ld      a,l
                cp      3
                jr      z,lw_scan           ; a body of $FFFF: scanned, as hdl_line's
                jr      c,lw_eof            ; (L < 3: cp 3's carry) header + body >= 64 KB: past END
lw_cmp:         ex      de,hl               ; (Cy = 0 on both ways in: `or a` / cp 3 with L > 3)
                ld      h,b
                ld      l,c
                sbc     hl,de
                jr      c,lw_eof            ; runs past END
                ld      hl,(CLPTR)
                add     hl,de
                jr      lw_walk
lw_scan:        ld      hl,-4
                add     hl,bc
                jr      nc,lw_eof           ; fewer than 4 left: EOF in the header
                ld      hl,(CLPTR)
                ld      de,4
                add     hl,de               ; past the header
                pop     de
                push    de                  ; DE = END
                ld      c,0                 ; C = constant bytes still to pass
lw_sl:          or      a
                sbc     hl,de
                add     hl,de
                jr      z,lw_eof            ; END before its $00
                ld      a,c
                or      a
                ld      a,(hl)
                inc     hl
                jr      z,lw_tok
                dec     c                   ; inside a constant: any byte, $00 too
                jr      lw_sl
lw_tok:         or      a
                jr      z,lw_walk          ; its $00: HL = the next line
                call    tok_payload
                ld      c,a
                jr      lw_sl
lw_eof:         pop     hl
                push    hl                  ; HL = END
                ld      (CLPTR),hl          ; any other EOF: everything stored
lw_ok:          pop     hl                  ; drop END
                ret
