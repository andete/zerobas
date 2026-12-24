; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; casmatch-body.inc — cas_open_match / cas_skip_data shared body (the
; cassette name-match / data-skip engine).
;
; docs/spec-eviction-g5-space.md. Included by basic/cload.asm and by the
; sub-ROM page-1 tenant sub/casmatch.asm, where cas_open_match is a
; resident marshalling shim that `subrom_call`s casmatch_tenant, which runs
; this body unchanged and converts CF to CM_STATUS.
;
; Clean-room: our own code, no disassembly (see basic/cload.asm's header for
; the cassette file-format provenance).

; --- cas_open_match: open the next MATCHING cassette file's header ------------
; Loops over the tape's files: TAPION each header block, read the file-type id
; (into CAS_HDRID) and the 6-char name (into CAS_HDRNAME). If CAS_WANT_ON = 0
; the first file of the right type matches (bare CLOAD / load-next); else the
; name is compared byte-exact against CAS_WANT (case-sensitive, CF-3300, spec
; §A.5). A non-matching file's data is consumed (cas_skip_data) and the next
; header is tried. Out of tape: the read stalls on silence and TAPION/TAPIN
; return CF.
; On a match the header is fully consumed and the tape sits at the start of
; the file's data; the caller dispatches on CAS_HDRID ($D3 tokenised / $EA
; ASCII).
;   out: CF clear = matched (CAS_HDRID set); CF set = not found / tape error.
; State lives in RAM (TAPIN clobbers every register): only loop counters are
; pushed across TAPIN, never a pointer.
cas_open_match:
com_next:
                call    TAPION              ; header block leader
                ret     c                   ; tape end / no file -> not found
                call    TAPIN               ; header byte 0 = file-type id
                ret     c
                ld      (CAS_HDRID),a       ; keep id for dispatch / skip
                ; header bytes 1..15 = 9 more id bytes + the 6-char name; store the
                ; last 6 (B = 6..1) into CAS_HDRNAME[0..5].
                ld      b,15
com_hdr:
                push    bc
                call    TAPIN
                pop     bc
                ret     c
                ld      c,a                 ; C = the header byte
                ld      a,b
                cp      7
                jr      nc,com_hdr_next     ; B >= 7 -> still an id byte -> skip store
                ld      a,6
                sub     b                   ; index = 6 - B (B = 6..1 -> 0..5)
                ld      e,a
                ld      d,0
                ld      hl,CAS_HDRNAME
                add     hl,de
                ld      (hl),c              ; store name[index]
com_hdr_next:
                djnz    com_hdr
                ; The type is checked first, and silently: the VG-8020 skips a file
                ; of the wrong type (CLOAD wants $D3, every other verb $EA) even
                ; under the wanted name, and prints no row for it. Bit 7 of
                ; CAS_WANT_ON = CLOAD ($D3), bit 6 = BLOAD ($D0), neither = the
                ; ASCII verbs ($EA).
                ; Evidence: probes/basic/basic_probe_castype.py.
                ld      a,(CAS_WANT_ON)
                add     a,a                 ; CF = bit 7, S = bit 6
                ld      a,BASIC_ID
                jr      c,com_type
                ld      a,BINARY_ID
                jp      m,com_type
                ld      a,ASCII_ID
com_type:
                ld      hl,CAS_HDRID
                cp      (hl)
                jr      nz,com_skip         ; wrong type: skip it, no row
                ld      a,(CAS_WANT_ON)
                and     1                   ; the name flag (bits 7/6 are the type)
                jr      z,com_match         ; bare form -> this file matches
                ld      hl,CAS_HDRNAME
                ld      de,CAS_WANT
                ld      b,6
com_cmp:
                ld      a,(de)
                cp      (hl)                ; byte-exact, case-sensitive
                jr      nz,com_miss
                inc     hl
                inc     de
                djnz    com_cmp
com_match:
                ld      hl,cm_s_found       ; progress row
                call    cm_say
                or      a                   ; CF clear = matched
                ret
com_miss:
                ld      hl,cm_s_skip        ; the skip row comes first, as the reference orders its rows
                call    cm_say
com_skip:
                call    cas_skip_data       ; consume the non-matching file's data
                ret     c                   ; tape error while skipping -> fail
                jr      com_next            ; ...and try the next file

; --- cas_skip_data: consume the data of the current (non-matching) file so the
; next TAPION locks onto the next file's header. Format-aware on CAS_HDRID:
;   $D3 tokenised -> one data block: TAPION, then walk the line-link chain
;        discarding until the $0000 end-link (length-driven; CLINK is scratch).
;   $EA ASCII    -> N 256-byte blocks: cal_refill each, scan the buffer for Ctrl-Z
;        ($1A); stop after the block that contains it (the soft-EOF in the last
;        block, spec-cas-ascii-saveload §0.1). See csd_ascii for the buffer.
;   $D0 binary   -> csd_bin.
;   else -> CF (an unknown file mid-tape is corruption; do not spin).
;   out: CF clear = data consumed; CF set = tape read error.
cas_skip_data:
                ld      a,(CAS_HDRID)
                cp      BASIC_ID
                jr      z,csd_tok
                cp      ASCII_ID
                jr      z,csd_ascii
                cp      BINARY_ID
                jr      z,csd_bin           ; a BSAVE file, stepped over
                scf                         ; unknown id -> error
                ret
; csd_bin -- skip a binary ($D0) file's data block: start, end, exec (LE
; words), then end - start + 1 bytes. The VG-8020 steps over one ahead of the
; file LOAD / CLOAD / BLOAD wants. The count rides the stack across TAPIN,
; which trashes registers.
csd_bin:
                call    TAPION              ; data block leader
                ret     c
                call    TAPIN               ; start low
                ret     c
                ld      (CLINK),a
                call    TAPIN               ; start high
                ret     c
                ld      (CLINK+1),a
                call    TAPIN               ; end low
                ret     c
                push    af
                call    TAPIN               ; end high
                pop     bc                  ; B = end low (flags kept)
                ret     c
                ld      h,a
                ld      l,b                 ; HL = end
                ld      de,(CLINK)
                or      a
                sbc     hl,de               ; end - start
                inc     hl
                inc     hl
                inc     hl                  ; + 1, + the exec word's 2
csdb_lp:
                push    hl
                call    TAPIN
                pop     hl
                ret     c
                dec     hl
                ld      a,h
                or      l
                jr      nz,csdb_lp
                ret                         ; CF clear (`or l`)
; cal_refill (cal-refill-body.inc) reads each block into file 0's buffer, and this loop scans it.
csd_ascii:
                ld      hl,(FILTAB)         ; the buffer of file 0
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ld      de,FCH_HDRSZ
                add     hl,de
                push    hl
                call    cal_refill
                pop     hl
                ret     c                   ; no block, or cut short
                ld      b,0                 ; 256-byte scan (djnz with b=0 -> 256)
csd_asc_scan:
                ld      a,(hl)
                cp      $1A                 ; Ctrl-Z -> file complete: `cp`'s
                ret     z                   ; equal leaves CF clear = consumed
                inc     hl
                djnz    csd_asc_scan
                jr      csd_ascii           ; no Ctrl-Z in this block -> next block
csd_tok:
                ; Stops at the $0000 end-link and does not read the seven $00 bytes
                ; every CSAVE writes after it (VG-8020, CF-3300 and zerobas alike),
                ; so the next TAPION must relock past them: its CAS_SKIP is long
                ; enough that a lock cannot complete inside them. A CLOAD that
                ; reads a file leaves the same seven.
                ; Evidence: evidence/csavetail_probe.out.
                call    TAPION              ; data block leader
                ret     c
                ld      hl,0                ; first line's address unknown ->
                ld      (CLINK),hl          ; 0 = scan the first line
csd_tok_line:
                call    TAPIN               ; link low
                ret     c
                push    af                  ; preserve link-low (TAPIN clobbers C)
                call    TAPIN               ; link high
                jr      c,csd_tok_perr      ; must pop before leaving
                ld      b,a
                pop     af
                ld      c,a                 ; BC = saved link word L_n
                ld      a,b
                or      c
                ret     z                   ; $0000 link -> file complete (`or`:
                                            ; CF clear = data consumed)
                ld      hl,(CLINK)          ; A_n
                ld      (CLINK),bc          ; advance CLINK = L_n
                ld      a,h                 ; A_n = 0 -> the first line
                or      l
                jr      z,csd_tok_scan
                ld      a,c
                sub     l
                ld      e,a
                ld      a,b
                sbc     a,h
                ld      d,a                 ; DE = L_n - A_n = full line length
                dec     de
                dec     de                  ; DE = bytes still to discard (lineno + body)
csd_tok_disc:
                ld      a,d
                or      e
                jr      z,csd_tok_line      ; whole line discarded -> next line
                push    de                  ; guard count across TAPIN
                call    TAPIN
                pop     de
                jr      c,csd_tok_err
                dec     de
                jr      csd_tok_disc
; csd_tok_scan -- discard the first line's number, then its body up to its $00,
; passing over each constant's bytes (tok_payload).
csd_tok_scan:
                call    TAPIN               ; line number low
                jr      c,csd_tok_err
                call    TAPIN               ; line number high
                jr      c,csd_tok_err
                ld      e,0                 ; E = constant bytes still to pass
csdts_lp:
                push    de
                call    TAPIN
                pop     de
                jr      c,csd_tok_err
                ld      d,a                 ; D = the byte
                ld      a,e
                or      a
                jr      z,csdts_tok
                dec     e                   ; inside a constant: any byte, $00 too
                jr      csdts_lp
csdts_tok:
                or      d
                jr      z,csd_tok_line      ; its $00: the first line is done
                call    tok_payload
                ld      e,a
                jr      csdts_lp
csd_tok_perr:
                pop     af                  ; rebalance the pushed link-low
csd_tok_err:
                scf                         ; tape read error while skipping
                ret

; --- cm_say: the tape-search progress row (docs/spec-basic-cassearch.md) ------
; Both references print one row per decision of the loop above while a tape
; search runs -- `Found:NAME` at com_match, `Skip :NAME` at com_miss, the name
; being the header just read, not the name the user asked for. Measured on the
; Philips VG-8020 and the National CF-3300, which agree row for row, for all
; four verbs that reach this loop: LOAD"CAS:" / RUN"CAS:", CLOAD, MERGE"CAS:"
; and OPEN"CAS:" FOR INPUT (docs/cassearch-msx1-characterization.md §1-§3).
; The emit is here, in the shared search engine, rather than at each verb.
;
; print_msg is unreachable from here: it lives in main page 1 and
; tools/check_tenant_closure.py --page1 forbids a page-1 sub tenant to call it.
; CHPUT ($00A2) is page-0 BIOS, which a page-1 tenant may call. So the two
; prefixes are this body's own bytes and the sink is BIOS.
;
;   in: HL -> a six-character prefix. Both prefixes are exactly six characters
;       (the reference's own spacing) and CAS_HDRNAME is six bytes, so one count-6
;       loop serves both halves.
; Clobbers AF/BC/HL -- safe at both call sites: com_match's `or a` runs after
; the call, and com_miss's cas_skip_data takes all its state from RAM.
;
; The 6 name bytes are emitted verbatim, pad spaces included: a trailing pad
; space is indistinguishable from unwritten screen, so no battery can score
; trimmed against padded (characterization §6).
cm_say:
                ; Only at the prompt: run from a program, all five verbs (CLOAD,
                ; LOAD"CAS:", MERGE"CAS:", RUN"CAS:", OPEN"CAS:" FOR INPUT) print
                ; no search row on the VG-8020 and the CF-3300 alike. CURLIN's
                ; high byte is $FF only in direct mode.
                ; Evidence: evidence/cassayprog_probe.out.
                ld      a,(CURLIN+1)
                inc     a
                ret     nz                  ; a program runs: no row
                call    cm_six              ; the 6-char prefix
                ld      hl,CAS_HDRNAME
                call    cm_six              ; the 6-char tape header name
                ld      a,13                ; CR/LF: the row stands alone, as on
                call    CHPUT               ; the reference
                ld      a,10
                jp      CHPUT
cm_six:
                ld      b,6
cm_six_ch:
                push    bc                  ; guard the counter and the pointer
                push    hl                  ; across the BIOS call
                ld      a,(hl)
                call    CHPUT
                pop     hl
                pop     bc
                inc     hl
                djnz    cm_six_ch
                ret
cm_s_found:     db      "Found:"
cm_s_skip:      db      "Skip :"
