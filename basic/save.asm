; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; save.asm -- the resident (main page 1) side of BSAVE / SAVE / CSAVE.
;
; The statement parsing for the three verbs is in sub/loadsave.asm and the disk
; writes are done by disk.rom. What stays here is what other verbs and the tenant
; share: cas_write_ea_header, cas_ascii_finish, cas_wbyte and cas_flush_block (the
; ASCII tape writer, also used by OPEN "CAS:" and PRINT #), sv_tenant (the call
; into the sub-ROM save tenant, which carries the tape writers), and the
; oo_fail_bfn / err_badfnum_raise error exits. basic/sv-tne.inc is included for
; the tape name writer.
;
; The verbs and what they write:
;
;   BSAVE "A:F",start,end[,exec]    -> disk binary: [$FE][start][end][exec] + data.
;   BSAVE "CAS:F",start,end[,exec]  -> tape binary: 10x$D0 + 6-char name (header
;                                       block); then start/end/exec + data (data block).
;   SAVE "A:F"                       -> disk tokenised: [$FF] + program image.
;   SAVE "CAS:F"                     -> tape ASCII: 10x$EA + 6-char name (header
;                                       block); then the LISTING in 256-byte data
;                                       blocks, Ctrl-Z terminated (docs/cassave-msx1-characterization.md,
;                                       decoded off a recorded tape on a VG-8020
;                                       and a CF-3300).
;   CSAVE "F"                        -> tape tokenised: 10x$D3 + 6-char name, then
;                                       the program image (the $D3 measured on the
;                                       reference machines). This, not SAVE"CAS:F", is
;                                       the tokenised tape form.
;
; All tape writes use the TAPOON/TAPOUT/TAPOOF BIOS entry points at $00EA/$00ED/$00F0
; (sysvars.inc). TAPOUT clobbers every register, so every loop counter and pointer
; must survive TAPOUT calls via RAM (TSV_PTR/TSV_END/TSV_CNT in page $E0).
;
; Cassette file format: two logical blocks per file (MSX2 Technical Handbook
; cassette chapter):
;   Block 1 header: TAPOON(long) + 10x file-type-id + 6-char filename + TAPOOF.
;     file-type-id = $D3 (BASIC_ID) for tokenised (CSAVE only).
;     file-type-id = $D0 (BINARY_ID) for binary (BSAVE"CAS:").
;   Block 2 data: TAPOON(short) + payload + TAPOOF.
;     Tokenised payload = program image TXTBASE..PRGEND+1 (the same line-link image
;     the disk SAVE writes after its $FF marker; no $FE/$FF disk markers on tape).
;     Binary payload = start(LE) + end(LE) + exec(LE) + RAM[start..end inclusive].
;
; Disk format:
;   BSAVE disk: [$FE][start:2 LE][end:2 LE][exec:2 LE] then raw data.
;   SAVE  disk: [$FF] then the line-link program image.
;
; The ,A ASCII-save form is supported for both disk (ascii_save) and cassette
; (cas_ascii_save): a line-numbered detokenised listing terminated by Ctrl-Z ($1A).
; On tape it is a $EA-header file in fixed 256-byte data blocks
; (§0.1 of basic/docs/spec-cas-ascii-saveload.md).
;
; CLEAN-ROOM: cassette format sourced from the MSX2 Technical Handbook cassette
; chapter (the same source as the BINARY_ID/BASIC_ID constants in sysvars.inc);
; cross-checked by cas_encode.py (our own code). CSAVE token $9A checked on
; the reference machines as a black box. TAPOON/TAPOUT/TAPOOF contracts from
; tape/tape.asm (our own code). No disassembly. See basic/PROVENANCE.md.

; ===========================================================================
; Only the two tape engines are the sub-ROM's: tokenised SAVE and BSAVE to disk
; are disk.rom's (FOPEN_SEL_SAVE / FOPEN_SEL_BSAVE, both crossing H_FOPEN through
; sv_cross). The four write engines (BSAVE disk, BSAVE tape, SAVE disk, the
; shared cassette tokenised writer) live in a sub-ROM page-1 tenant (sub/save.asm,
; SUBROM_IDX_SAVE) in the repack build, which frees main page 1.
;
; What does not move: every one of these verbs parses with `eval` and `str_eval`,
; which are main page 1 and so switched out while a page-1 tenant runs. The parse
; therefore stays resident, and the tenant needs no cursor or argument marshalling:
; by the time it is called every value already sits in its RAM home (DISK_FCB_NAME,
; TSV_NAME, CURPTR, DSV_END, TSV_END, EXECPTR, VRAM_FLAG). Only SV_OP and SV_STAT
; ride. The staged filename crosses in STRSCR, which is RAM mapped from both sides.
; The `,A` ASCII paths also stay: they drive list_walk/pchar, i.e. the page-0
; detokeniser tenant, which a page-1 tenant cannot reach.
;
; Each engine's repack-build stub re-declares the same entry label the resident
; parse reaches by `jr`/fall-through.
;
; Disk write errors raise through disk_error, not load_error: disk_error raises
; the mapped DSKIO code when one is pending (a write-protected disk gives 68, as
; on the CF-3300) and falls to load_error otherwise. SAVE ,A's create fails
; through fopen_cross -> `jp nz,disk_error`. In the tenant and in disk.rom
; sv_load_error is still each ROM's own reporter.

; ===========================================================================
; The parse is in sub/loadsave.asm (zerobas-sub2 page 0), which calls main back
; through p0cb: do_bsave, do_save and their arms, the disk and tape BSAVE
; arguments, SAVE's `,A` (sav_flag_a), the sv_cross tail, ascii_save,
; cas_ascii_save, do_csave and the tape name parsing. What stays here is what
; other verbs and the tenant share: the tape writers below (cas_write_ea_header
; also for OPEN "CAS:", cas_ascii_finish for its CLOSE, cas_wbyte as pchar's tape
; sink, cas_flush_block), tape_name_emit, and sv_tenant (its sub-ROM call carries
; an INLINE byte, which a p0cb'd caller cannot hand over).


; cas_write_ea_header -- write the $EA cassette header block for the file named in
; TSV_NAME: TAPOON(long leader) + 10x $EA (ASCII id) + 6-char name (tape_name_emit)
; + TAPOOF, then reset the data-block fill counter CAS_WCNT to 0. Shared by
; cas_ascii_save (SAVE"CAS:") and oo_dev_cas (OPEN"CAS:" FOR OUTPUT). The loops are
; tight so the inter-byte gaps are uniform.
;   out: CF set = a TAPOON/TAPOUT error (caller aborts).
; Evidence: scratchpad/errkeep2_probe.py.
cas_write_ea_header:
                ld      a,$FF               ; non-zero -> long leader (new file)
                call    TAPOON
                ret     c
                ld      a,10
                ld      (TSV_CNT),a
caw_id:
                ld      a,ASCII_ID          ; $EA
                call    TAPOUT
                ret     c
                ld      hl,TSV_CNT
                dec     (hl)
                jr      nz,caw_id
                call    tape_name_emit
                ret     c
                call    TAPOOF              ; end of header block
                xor     a
                ld      (CAS_WCNT),a        ; first byte opens block 1
                ret

; cas_ascii_finish -- end a cassette ASCII data stream: append the Ctrl-Z ($1A) EOF,
; then pad the current 256-byte block with $1A until it fills (cas_wbyte flushes it
; when the 256th byte lands). Shared by cas_ascii_save and the OPEN"CAS:" OUTPUT
; CLOSE (fch_do_close_ch). Clobbers all (via cas_wbyte).
cas_ascii_finish:
                ld      a,$1A               ; Ctrl-Z soft-EOF
                call    cas_wbyte
caf_pad:
                ld      a,(CAS_WCNT)
                or      a
                ret     z                   ; count wrapped to 0 -> block flushed
                ld      a,$1A
                call    cas_wbyte
                jr      caf_pad

; cas_wbyte -- buffer one program byte into the channel buffer for the current
; 256-byte tape data block. It does not TAPOUT per byte: cassette signalling is
; real-time, so emitting each byte as list_walk produces it would interleave
; TAPOUT with the detokenise work and stamp non-uniform inter-byte gaps into the
; tape, and TAPIN then loses sync on reload. Bytes accumulate in RAM and the 256th
; triggers cas_flush_block, which emits the whole block in one tight TAPOUT loop.
; Called from pchar's PRDEV=3 sink, which has already saved every register; all
; state is the RAM cell CAS_WCNT.
;   in: A = byte to buffer.
cas_wbyte:
                ld      c,a                 ; C = byte (survives the counter load)
                ld      a,(CAS_WCNT)
                ld      e,a
                ld      d,0
                ld      hl,(CAS_BUFP)       ; channel buffer
                add     hl,de               ; HL = buffer + CAS_WCNT
                ld      (hl),c              ; buffer the byte; no tape I/O
                inc     a
                ld      (CAS_WCNT),a        ; 255 -> 0 wraps (8-bit)
                ret     nz                  ; block not yet full
                ; wrapped 255->0: block full; fall into cas_flush_block

; cas_flush_block -- write the full 256-byte block to tape: TAPOON(short leader) +
; a tight TAPOUT*256 loop + TAPOOF. The loop position lives in CAS_WCNT (TAPOUT
; clobbers every register); it is 0 on entry and the loop leaves it 0 for the next
; block's fill. The body is a few fixed instructions, so the gaps between TAPOUTs
; are uniform, which the reader's TAPIN needs. A TAPOON carry is ignored.
cas_flush_block:
                xor     a                   ; short leader -> mid-file data block
                call    TAPOON
                xor     a
                ld      (CAS_WCNT),a        ; flush from position 0
cas_fb_lp:
                ld      a,(CAS_WCNT)
                ld      e,a
                ld      d,0
                ld      hl,(CAS_BUFP)       ; channel buffer; the same
                add     hl,de               ;  instructions every byte, so the gaps
                ld      a,(hl)              ;  between TAPOUTs stay uniform
                call    TAPOUT              ; emit the byte
                jp      c,dpl_dio           ; Ctrl-STOP: raise 19
                ld      hl,CAS_WCNT
                inc     (hl)
                jr      nz,cas_fb_lp
                jp      TAPOOF              ; block complete; CAS_WCNT = 0 for next fill

; ===========================================================================
; (csav_speed, do_csave, tape_parse_name, bsave_opt4, bsave_opt4_cas and
; expect_comma_eval are in sub/loadsave.asm.)
; ===========================================================================
                include "basic/sv-tne.inc"          ; tape_name_emit (copied into the tenant)

; ===========================================================================
; (tape_putword has no resident caller; the tenant's copy is basic/sv-tputw.inc,
; included by sub/save.asm. basic/sv-diskwr.inc is not included here either: the
; sub-ROM save tenant and disk.rom include their own copies.)
; ===========================================================================
; sv_tenant -- the one marshalling stub the tape engines are reached through
; (repack). Reached through p0cb from sub/loadsave.asm's ls_sv_tenant (CSAVE and
; the tape BSAVE); it returns on success, and the tenant then hands main's bp_ret
; back as the continuation.
;   in: A = SV_OP_* engine selector. Everything else is already in RAM.
;   SV_STAT is 0 (written) or 19 (a tape write broken); a nonzero status is the
;   error code itself.
sv_tenant:
                ld      (SV_OP),a
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_SAVE)
                ld      a,(SV_STAT)         ; 0 = written; 19 = a tape write broken
                or      a                   ; with Ctrl-STOP
                ret     z
                jp      raise_error         ; Device I/O error (motor off)

; Entered only by label (`jp` / `jp cc` from files.asm and the channel checks),
; with no `jr` across its edges; sited after sv_tenant's `jp` so nothing falls
; into it.
; Evidence: tools/pin_plan.py.
oo_fail_bfn:                                ; OPEN's bad-file-number reject (ERR 52)
err_badfnum_raise:                          ; PRINT#/INPUT# the wrong way (52)
                ld      a,52
                jp      raise_error
