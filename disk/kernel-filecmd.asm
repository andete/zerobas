; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; KILL, NAME, COPY, FILES and the AUTOEXEC.BAS probe.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- hk_kill: KILL's body, run in the disk ROM (spec-diskbasic-hook-rearchitecture.md phase 2) ---
; Main's ex_kill is the cursor hand-off and the status decode; everything between is here.
;
;   in   FN_RESUME = the statement cursor, just past the KILL token
;   out  DISKOP_STATUS = the dirverb disposition; FN_RESUME = the resume cursor;
;        CF = 1 (claimed), which is what chan_gate tests
;
; No `ei`: `KILL "NOSUCH.XYZ"` against a real disk advanced TIME by 2 frames with and without
; one (scratchpad/xslot_kill_ei.py). The verb takes ~33 ms, and subrom_call re-enables
; interrupts itself. A body that does long work in this ROM would need that measured again.
hk_kill:
                ; MS-BASIC's statement hook on any BASIC: HL = the text past KILL. fb_fname parses the
                ; name (may raise 13 / 56 / 62); hkn_done ends the statement.
                call    fb_fname            ; DISK_FCB_NAME; HL = the text past the name
                push    hl                  ; hkn_done's slot: the cursor
                ; Runs on this ROM's fat_mount / fat_delete; no call-back happens. The shared body
                ; spells the per-ROM buffer `FAT_DBUF`, never `FSECTOR_BUF`.
                call    fat_mount
                ld      a,2                 ; mount / DSKIO error -> disk_error
                jr      c,hkk_done
                ; An open file is refused before anything is deleted: 64 `File still open` for a file
                ; open for output or input, on the live channel or a saved one, and through a wildcard
                ; (CF-3300, scratchpad/killopen_probe.py). Returned as DISKOP_ERR + status 2.
                call    hkk_open_check      ; CF=1: an open file matches the pattern
                jr      c,hkn_open          ; File still open: NAME's arm
                ld      c,0                 ; C = deleted-any flag
hkk_loop:
                push    bc
                call    fat_delete          ; frees + $E5-marks the first match
                pop     bc
                jr      c,hkk_end           ; no (further) match -> stop
                ld      c,1                 ; deleted at least one
                jr      hkk_loop
hkk_end:
                ld      a,c
hkk_done:
                ; The disposition goes to hkn_done in A and is decoded once there. DISKOP_STATUS is a
                ; cell main's FAT primitives marshal through too; pre-setting it made NAME answer
                ; `Syntax error` at an empty drive.
                jr      hkn_done            ; 0 none matched / 1 deleted / 2 mount error or open file

; --- hkk_open_check: does an open disk file match DISK_FCB_NAME? (oracle: scratchpad/killopen_probe.py) ---
; Walks FCH_MODES[1..6]. For each disk channel (mode 1..LPT_MODE-1) it matches the name in the
; channel's FCB row (hoc_dout) against the pattern with fat_find's name_cmp, so `KILL "K*.TXT"`
; sees an open K1.TXT as the CF-3300 does.
;   out: CF=1 a match is open; CF=0 none. Clobbers everything.
hkk_open_check:
                ld      b,1                 ; B = channel
hoc_loop:
                ld      a,b
                cp      7                   ; disk channels are #1-#6
                ret     nc                  ; walked them all: none open (CF=0)
                add     a,low FCH_MODES     ; FCH_MODES[0..6] share a page (disk/disk.asm asserts it);
                ld      l,a                 ; DE is dead (hoc_dout reloads it)
                ld      h,high FCH_MODES
    IF (low FCH_MODES) + 6 > 255
                db      DISK_FCH_MODES_0_6_MUST_SHARE_A_PAGE
    ENDIF
                ld      a,(hl)
                or      a
                jr      z,hoc_next          ; closed
                cp      LPT_MODE
                jp      c,hoc_dout          ; a disk channel: its name is in its FCB
hoc_next:                                   ; a device or cassette channel
                inc     b
                jr      hoc_loop

; hk_kill's fat_delete answers Cy = 1 for not found, mount and I-O error alike, so a DSKIO
; failure inside it after the mount reads as "nothing matched" (ERR 53). The mount is done
; separately above, which is what keeps a disk-offline KILL answering `Disk offline`.

; --- hk_name: NAME's body, run in the disk ROM (MSX2 TH hook; spec-diskbasic-hook-rearchitecture.md phase 3) ---
;
;   in   FN_RESUME = the statement cursor, just past the NAME token
;   out  DISKOP_STATUS, and main's ex_name decodes it; CF = 1 (claimed)
;
; NAME's outcomes are KILL's three (0 not found, 1 done, 2 mount / I-O), decoded by hkn_done;
; the missing-`AS` syntax error is a fourth, status 4.
;
; `AS` is read straight out of the program text: it is RAM, mapped throughout, so no call-back.
hk_name:
                call    fb_fname            ; the old name; HL past it
                push    hl                  ; hkn_done's slot (the new name's start goes in at AS)
                call    skip_sp             ; skip blanks before `AS`
hkn_a:
                call    hkn_up
                cp      'A'
                jr      nz,hkn_noas
                inc     hl
                ld      a,(hl)
                call    hkn_up
                cp      'S'
                jr      nz,hkn_noas
                inc     hl
                ex      (sp),hl             ; the new name's text starts here: into the slot
                ; An open old file is 64, and it outranks the new name's 65 (CF-3300,
                ; scratchpad/killopen_probe.py n_oldin/n_oldout/n_both). Mount, open check and
                ; find all run on this ROM's FAT; the open check reads only the channel rows'
                ; FCB names, so its order against the find does not matter.
                call    fat_mount
                jr      c,hkn_io            ; no disk / bad BPB
                call    hkk_open_check      ; CF=1: the old name is open
                jr      c,hkn_open
                call    ff_name             ; locate the old file: FWR_DIRSEC / DIROFF
                jr      c,hkn_nf
                pop     hl                  ; the new name's text
                call    fb_fname            ; -> DISK_FCB_NAME (may raise); HL past it
                push    hl                  ; the slot: the cursor
                ; A new name that already exists is 65 `File already exists` (CF-3300,
                ; scratchpad/t6enum_b8_zb.out, `NAME "N1.TXT" AS "N2.TXT"` with both present).
                ; new_taken looks it up with fat_find, which records its hit in FWR_DIRSEC/DIROFF,
                ; where hkn_stamp is about to write, so the old file's location is kept across it.
                call    new_taken           ; CF clear = the new name is taken
                jr      nc,hkn_exists
                call    hkn_stamp
                jr      c,hkn_io
                ld      a,1                 ; renamed
                jr      hkn_done
hkn_open:                                   ; shared by KILL's and COPY's open arms
                ld      a,64                ; `File still open`
                jr      hkn_err
hkn_exists:
                ld      a,65                ; `File already exists`
hkn_err:
                ld      (DISKOP_ERR),a      ; reported by disk_error through status 2 (hkn_io)
hkn_io:
                ld      a,2                 ; mount / I-O -> the mapped disk code
                jr      hkn_done
hkn_nf:
                xor     a                   ; 0 = old file not found -> ERR 53
                jr      hkn_done
hkn_noas:
                ; With no `AS` the CF-3300 looks the old name up first: `NAME "NOPE.TXT"` is 53,
                ; `NAME "HI.TXT"` 2 (scratchpad/noasto_run.out). hk_srcfind is that lookup, shared
                ; with COPY's no-TO path.
                ld      hl,DISK_FCB_NAME
                call    hk_srcfind
                jr      c,hkn_done          ; A = 2 (I/O) or 0 (missing -> 53)
hkn_syn:
                ld      a,4                 ; no `AS` -> Syntax error
hkn_done:
                ; The end of KILL, NAME and COPY. A = 1 done: the next statement (fb_stmt_end);
                ; 0 -> 53 File not found; 2 -> the code pending in DISKOP_ERR; 3 -> 5 Illegal
                ; function call; 4 -> 2 Syntax error, raised through ERROR. The text cursor is
                ; the slot on the stack.
                pop     hl
                dec     a
                jp      z, fb_stmt_end      ; 1
                ld      b, a                ; 0 / 2 / 3 / 4 -> -1 / 1 / 2 / 3
                ld      a, 53
                inc     b
                jr      z, hnd_raise        ; 0: File not found
                ld      a, (DISKOP_ERR)
                dec     b
                dec     b
                jr      z, hnd_raise        ; 2: the pending disk code
                ld      a, 5
                dec     b
                jr      z, hnd_raise        ; 3: Illegal function call
                ld      a, 2                ; 4: Syntax error
hnd_raise:
; hk_err_exit: an error from a hook handler under any BASIC, A = the code: E := it and CALBAS ($0159) into ERROR ($406F,
; MS-BASIC's published entry). ERROR resets the stack, so the frames above are let go. Measured:
; scratchpad/AE_fbkill_err.out, AE_fbkill_err_zb.out.
hk_err_exit:
                ld      e, a
                ld      ix, $406F
                jp      $0159               ; CALBAS

; --- hk_claim_status: the claimed-hook tail (own design; behaviour measured, scratchpad/killopen_probe.py n_open and k_* rows) ---
; A = the verb's DISKOP_STATUS. Stores it, returns CF=1 (claimed). A pending code does not mark
; "no channel live": chan_gate's claimed path reads DISKOP_STATUS and returns, and nothing runs
; between this tail and main's decode, so the code survives with the channel left live, as on
; the CF-3300 (traps 64 / 65).


; --- hk_copy: COPY's body, both halves, in the disk ROM (MSX2 TH hook; spec-diskbasic-hook-rearchitecture.md phase 3) ---
;
;   in   FN_RESUME = the statement cursor, just past the COPY token
;   out  DISKOP_STATUS, decoded by hkn_done; CF = 1 (claimed)
;
; Dispositions are KILL's 0/1/2 plus 3 = ERR 5. A missing `TO` folds into 3: the CF-3300
; parses the one-argument form and refuses it with ERR 5, not ERR 2 (measured).
;
; The one 8.3 buffer is reused, so the source is stashed first: DISK_FCB_NAME moves into
; COPY_SRC so the destination can overwrite it. The other order copies a file onto itself.
hk_copy:
                call    fb_fname            ; the source; HL past it
                push    hl                  ; hkn_done's slot (the cursor after the destination goes in)
                ld      hl,DISK_FCB_NAME    ; stash the source
                ld      de,COPY_SRC         ; owned by COPY alone
                call    ldir_11
                ex      (sp),hl             ; HL = the text past the source (the slot: stale until TO)
                call    skip_sp             ; skip blanks before `TO`
hkc_to:
                cp      TO_TOKEN
                jr      nz,hkc_noto         ; no `TO` -> ERR 5 (measured), not ERR 2
                inc     hl
                call    fb_fname            ; destination name -> DISK_FCB_NAME (may raise); HL past it
                ex      (sp),hl             ; the slot := the cursor
                ; An open source or destination is 64 (CF-3300, scratchpad/killopen_probe.py c_srcin,
                ; c_srcout, c_dstout, c_wild). DISK_FCB_NAME holds the destination and COPY_SRC the
                ; source; hkk_open_check matches DISK_FCB_NAME, so the source is swapped in for its
                ; turn and swapped straight back.
                call    fat_mount           ; for hkk_open_check's reads;
                jr      c,hkc_go            ; on failure hkc_body reports it
                call    hkk_open_check      ; the destination
                jr      c,hkn_open          ; `File still open`: NAME's arm
                call    hkc_swap
                call    hkk_open_check
                call    hkc_swap            ; DISK_FCB_NAME = the destination again; Cy survives the swap
                jr      c,hkn_open
hkc_go:
                call    hkc_body            ; A = 0/1/2/3
                jr      hkc_done
hkc_noto:
                ; With no `TO` the CF-3300 refuses with 5, but only if the source exists:
                ; `COPY "NOPE.TXT"` is 53, `COPY "HI.TXT"` 5 (scratchpad/noasto_run.out).
                ld      hl,COPY_SRC
                call    hk_srcfind          ; shared with NAME's no-AS
                jr      c,hkc_done          ; A = 2 (I/O) or 0 (missing -> 53)
hkc_ref:
                ld      a,3                 ; refused -> ERR 5
hkc_done:
                ; hkc_body returns its disposition in A rather than storing it (see hkk_done).
                jr      hkn_done            ; 0 / 1 / 2 / 3

; hkc_swap -- exchange the 11-byte names in DISK_FCB_NAME and COPY_SRC. Clobbers A, BC, DE, HL.
hkc_swap:
                ld      hl,DISK_FCB_NAME
                ld      de,COPY_SRC
                ld      b,11
hks_lp:
                ld      a,(de)
                ld      c,(hl)
                ld      (hl),a
                ld      a,c
                ld      (de),a
                inc     hl
                inc     de
                djnz    hks_lp
                ret


; --- hk_auto: AUTOEXEC.BAS's silent presence probe (H_FOPEN, FOPEN_SEL_AUTO) ---
; Main's cold start (basic/cload.asm autoexec_run) asks here, after the banner and before the
; REPL, whether to RUN AUTOEXEC.BAS; it then loads it the way RUN "file" does (disk_prog_load
; -> hk_dpload). Absent, empty (all four size bytes 0), no disk and a bad boot sector are
; silent; only a present, non-empty file runs (disk/docs/autoexec-bas-spec.md §2).
; DISK_FCB_NAME is left holding the name, which disk_prog_load opens. No `ei`: cg_back gives
; main its EI back on the way out.
;   out  DISKOP_STATUS = 0 run it / nonzero skip; CF = 1 (claimed)
hk_auto:
                ld      hl, (BASENT_REQ)    ; a restart a running program asked for (basent_body):
                ld      de, 'B' * 256 + 'B' ; the CF-3300 does not run AUTOEXEC.BAS again, so
                or      a                   ; the mark is cleared and the probe skipped
                sbc     hl, de
                ld      a, 1                ; (flags kept) 1 = skip, silently
                jr      nz, hka_probe
                ld      (BASENT_REQ), hl    ; HL = 0
                jr      hka_done
hka_probe:
                call    auto_find           ; CF: no disk / bad BPB / not found
                ld      a,1                 ; (flags kept) 1 = skip, silently
                jr      c,hka_done
                ld      hl,FAT_FILESIZE
                ld      a,(hl)
                inc     hl
                or      (hl)
                inc     hl
                or      (hl)
                inc     hl
                or      (hl)                ; A = 0 iff the file is empty
                sub     1                   ; CF iff empty
                sbc     a,a                 ; $FF = empty: skip; 0 = run it
hka_done:
                jp      hk_claim_status
; auto_find -- is there an AUTOEXEC.BAS? CF = 1: no disk, a bad BPB, or not found;
; CF = 0: found (FAT_FILESIZE holds its size). Shared with boot_date (fat.asm), which asks
; no date when the file is there, whatever its size.
auto_find:
                ld      hl,hka_name
                ld      de,DISK_FCB_NAME
                push    de
                call    ldir_11
                pop     hl
; hk_srcfind -- mount, then look the 8.3 name at HL up. NAME's no-AS and COPY's no-TO paths
; both need it: the CF-3300 looks the source up before refusing the missing connective
; (scratchpad/noasto_run.out).
;   out: CF=0 found; CF=1 with A = 2 (mount failed -> I/O) or 0 (missing -> 53)
hk_srcfind:
                ei                          ; as hk_ochk (disk/driver.asm): the mount's reads are
                                            ; masked otherwise (scratchpad/FW5_stack.out)
                push    hl
                call    fat_mount
                pop     hl
                ld      a,2                 ; (flags kept) mount failure -> I/O
                ret     c
                call    fat_find
                ld      a,0                 ; (flags kept) 0 = not found -> 53
                ret
; The upcased 11-byte 8.3 dirent name: "AUTOEXEC" (8) + "BAS" (3), disk/docs/autoexec-bas-spec.md §2.
hka_name:       db      "AUTOEXECBAS"



; --- hk_files: FILES and LFILES, in the disk ROM (MSX2 TH hook; spec-diskbasic-hook-rearchitecture.md phase 3) ---
;
; MS-BASIC's statement hook on any BASIC: HL = the text past the token; A = 1 for LFILES,
; else CHRGTR's byte (scratchpad/AE_fbfiles_entry.out).
;
;   in   HL = the statement cursor, just past the FILES/LFILES token
;   out  DISKOP_STATUS 0/1/2, decoded by hkn_done; CF = 1 (claimed)
;
; The selector rides the stack across the evaluator: the filespec is a string expression, and
; `FILES INPUT$(5,#1)` reaches the drive through fatprim_bounce, whose first instruction is
; `ld (DISKOP_OP),a`. Writing the selector before the evaluator would hand the dirverb tenant
; a FAT-primitive selector. An abort inside the evaluator cannot leak the pushed word:
; raise_error resets SP from SAVSTK.
hk_files:
                ei                          ; the hook arrives DI (CALSLT)
                dec     a                   ; Z: LFILES
                ld      a,DISKOP_SEL_FILES
                jr      nz,hkf_sel
                ld      a,DISKOP_SEL_LFILES
hkf_sel:
                push    af                  ; the selector, across the evaluator
                xor     a
                ld      (FILES_HASPAT),a    ; no pattern yet
                ld      (DK_FCB_DRV),a      ; and the default drive (A:) until one is typed
                call    skip_sp             ; skip blanks before the filespec
hkf_chk:
                or      a
                jr      z,hkf_run           ; end of statement -> whole directory
                cp      COLON
                jr      z,hkf_run           ; `FILES:...` -> ditto
                call    fb_fstr             ; an expression (may raise 13 / 24): HL = the name, DE = past it
                push    de
                call    hkf_pat             ; the name, or none
                pop     hl                  ; the text past the pattern
hkf_run:
                pop     af                  ; the selector, asserted only now
                push    hl                  ; hkn_done's slot: the cursor
                ld      (DISKOP_OP),a       ; op, sink and layout
                call    hkf_body            ; writes DISKOP_STATUS itself
                ld      a,(DISKOP_STATUS)
                jp      hkn_done            ; 0 none -> 53 / 1 -> the next statement / 2 -> the pending code

; --- hkf_body: the root-directory walk and the 8.3 emit (spec-diskcode-eviction.md §6.6ba) ---
;
;   in   DISKOP_OP = DISKOP_SEL_FILES | DISKOP_SEL_LFILES (op AND sink AND
;        layout); FILES_HASPAT = 1 if DISK_FCB_NAME holds an 8.3 wildcard
;   out  DISKOP_STATUS = 0 nothing matched / 1 ok / 2 mount or DSKIO error
;
; DISKOP_STATUS is working state here: no call-back happens after `hkf_run`, so no FAT-primitive
; shim writes the cell during the walk. df_end reads it back to know whether anything was emitted.
;
; The sector buffer is `FAT_DBUF`, not `FSECTOR_BUF` (the per-ROM name).
;
; Interrupts: the hook is entered with them off and nothing here turns them on; read_sector is
; a plain local `call dskio` (scratchpad/filesei_probe.py).
; Clean-room: own code; see basic/files.asm's header for the FILES/LFILES provenance and the
; CF-3300 oracle citations (R-LF1/R-LF2/R-LF7, docs/spec-basic-lfiles.md,
; docs/lptverb-msx1-characterization.md §4.2).
hkf_body:
                ; Seed the matched-any flag at "nothing matched", always: df_do_emit sets it to 1 at
                ; the first emit, so a listing that emits nothing raises ERR 53 with or without a
                ; filespec (R-LF7: the CF-3300 answers `File not found` to a bare FILES over an empty
                ; volume too).
                xor     a
                ld      (DISKOP_STATUS),a
                call    fat_mount
                jr      c,hkf_io
                call    fat_dir_start       ; DIRSEC / DIRREM: the whole root
df_secloop:
                call    dirrem_z
                jr      z,df_end            ; scanned every root sector
                ld      de,(FAT_DIRSEC)
                call    rs_dbuf
                jr      c,hkf_io            ; FDC / DSKIO error
                xor     a
                ld      (FILES_ENTIDX),a    ; entry 0..15 within this sector
df_entloop:
                call    df_entptr           ; HL -> current 32-byte dir entry
                ld      a,(hl)
                or      a
                jr      z,df_end            ; $00 = first free slot -> end of dir
                cp      $E5
                jr      z,df_nextent        ; deleted entry
                push    hl
                ld      de,11
                add     hl,de
                ld      a,(hl)              ; attribute byte (+11)
                pop     hl
                and     $18                 ; volume-label | sub-dir -> skip
                jr      nz,df_nextent
                ld      a,(FILES_HASPAT)
                or      a
                jr      z,df_do_emit        ; bare listing -> everything
                push    hl                  ; name_cmp advances HL by 11
                ld      de,DISK_FCB_NAME
                call    name_cmp            ; DE=pattern, HL=entry
                pop     hl                  ; restore entry ptr (flags preserved)
                jr      nz,df_nextent       ; no match -> skip
df_do_emit:
                call    df_first            ; the first entry starts a fresh row
                call    df_emit
df_nextent:
                ld      hl,FILES_ENTIDX
                inc     (hl)
                ld      a,(hl)
                cp      16                  ; 512 / 32 entries per sector
                jr      c,df_entloop
                call    dir_nextsec         ; FAT_DIRSEC += 1, FAT_DIRREM -= 1
                jr      df_secloop
df_end:
                ; The screen form leaves the cursor where the last entry ended (CF-3300, measured
                ; three ways); the printer form puts the head column back to 0, but only when
                ; something was emitted: on no match both machines print `File not found`, send
                ; nothing, and leave the head parked for R-LP16 to flush.
                call    op_lfiles
                ret     nz                  ; screen: leave the cursor put
                ld      a,(DISKOP_STATUS)
                dec     a                   ; 1 = at least one entry emitted
                ret     nz                  ; nothing emitted -> head never moved
                ld      (LPTPOS),a          ; A is 0 here
                ret
hkf_io:
                ld      a,2
                ld      (DISKOP_STATUS),a   ; hkn_done raises the pending disk code
                ret


; df_emit -- print one directory entry's 8.3 name field. HL -> the 32-byte
; directory entry (name at +0..10). Clobbers regs; the entry index lives in RAM
; so the caller re-derives the pointer.
; R-LF1: the printer form has no separator and no wrap -- the wrap decision reads
; CSRX and LINLEN, the screen cursor and the screen width, so on the printer it
; would be reading an unrelated device.
df_emit:
                call    op_lfiles
                jr      z,de_field
                ld      a,(CSRX)
                dec     a                   ; 0-based column (0 = line start): Z = first
                ; The space is a trailing one shared with the printer, not a separator emitted
                ; before the next field: the two differ only where the cursor comes to rest. The
                ; `cp 13` in df_room requires field + space to fit, which keeps the trailing space
                ; off the last column.
                call    nz,df_room          ; mid-line: wrap unless 13 columns are left
de_field:
                ld      b,8                 ; 8 name chars, raw off the disk
de_name:
                ld      a,(hl)
                call    df_out              ; keeps HL / DE / BC
                inc     hl
                djnz    de_name
                push    hl                  ; '.' between name and extension -- or a
                ld      a,(hl)              ; space when the extension is blank: the CF-3300 lists
                inc     hl                  ; `Q` with no dot, the 12-column field kept
                or      (hl)                ; (scratchpad/filesnoext_run.out). Directory
                inc     hl                  ; bytes are printable, so the OR of the three is
                or      (hl)                ; exactly ' ' only when all three are spaces
                cp      ' '
                ld      a,'.'
                jr      nz,de_dot
                ld      a,' '
de_dot:
                call    df_out
                pop     hl
                ld      b,3                 ; 3 extension chars
de_ext:
                ld      a,(hl)
                call    df_out
                inc     hl
                djnz    de_ext
                ; R-LF2: the trailing space is emitted on both sinks; only the CR/LF after it is
                ; printer-only.
                ld      a,' '
                call    df_out
                call    op_lfiles
                jr      z,df_crlf           ; the printer: CR/LF after every entry
                ; The screen form ends a full row at once: after a row with no room for another
                ; field (3 at WIDTH 40, 2 at WIDTH 37) the CF-3300 starts a new line, so a PRINT
                ; after FILES begins on its own row (scratchpad/filesnl_run.out). A partly filled
                ; row leaves the cursor on it. The same `cp 13` as the pre-check: field + its
                ; trailing space.
                ld      a,(CSRX)
                dec     a                   ; 0-based column
df_room:                                    ; df_emit's pre-check calls here
                ld      b,a
                ld      a,(LINLEN)
                sub     b                   ; columns left on this line
                cp      13                  ; need 12 (field) + 1 (its space)
                ret     nc                  ; room for another field: stay here
                ; fall through -> CR/LF

; df_crlf -- end the current line on the active sink (print_crlf's body; print_crlf itself is
; main page 1).
df_crlf:
                ld      a,13
                call    df_out
                ld      a,10
                ; fall through -> df_out (its `ret` is this routine's)

; df_out -- emit the byte in A to the active sink: CHPUT for FILES, LPTOUT for
; LFILES. Preserves HL/DE/BC exactly as main's `pchar` does.
; A plain `call` reaches both: page 0 holds the main ROM while BASIC runs (calbak's own
; `jp CALSLT` ($001C) depends on it). The MSX-DOS side of this ROM pages the BIOS in by hand
; because there page 0 is RAM.
df_out:
                push    hl
                push    de
                push    bc
                ld      c,a                 ; C survives the DISKOP_OP load
                call    op_lfiles
                ld      a,c
                jr      z,dfo_lpt
                call    CHPUT
                jr      dfo_done
dfo_lpt:
                call    LPTOUT
dfo_done:
                jp      dbf_out             ; pop bc / de / hl, ret

; --- hd_last / hd_end: hdl_direct's tail (own code) ---
; The last partial sector through FAT_DBUF, then END into CLPTR; the walk is main's
; (sub/loadwalk.asm lw_tenant).
hd_last:        ld      hl,(FREAD_LEFT)
                ld      a,h
                or      l
                jr      z,hd_end
                push    de                  ; the partial sector: through the buffer
                call    fat_read_file_sector
                pop     de
                jr      c,hd_end
                ld      hl,FAT_DBUF
                ld      bc,(FREAD_LEFT)
                ldir
hd_end:         ld      (CLPTR),de          ; END, for main's walk (sub/loadwalk.asm lw_tenant)
                jp      hdl_ok
; br6_tmpl: CALSLT for a page-1 / page-2 target with page 0 left as the caller's RAM, so a DOS
; program's buffer below $4000 is not the BIOS while the callee writes it (GETDPB's DPB,
; scratchpad/getdpb_entry.out; the CF-3300 runs the callee this way). Page 3 cannot switch
; itself, so the slot work stays the BIOS's, through BR_ENASLT (which maps the BIOS in for the
; switch only and puts page 0 back): save the caller's slot for page p, ENASLT the target,
; call it, ENASLT the caller's back. The save word rides the stack (a callee that itself
; CALSLTs cannot clobber it). A page-0 or page-3 target uses the BIOS's CALSLT (page 3 holds
; this code). Interrupts: BR_ENASLT leaves them off, as the CF-3300's CALSLT returns.
; LDIR'd to BR6_RAM by install_dos_env; runs from page-3 RAM -- `jr` within, the
; BR_* / BC_* equates for every absolute reference to itself.
;   in: IYH = the slot, IX = the address, AF / BC / DE / HL for the target
br6_tmpl:
br_cals_tmpl:
                push    af
                ld      a, ixh
                and     $C0
                jr      z, bcs_old          ; page 0: the BIOS's CALSLT
                cp      $C0
                jr      z, bcs_old          ; page 3: likewise
                push    hl
                push    de
                push    bc
                ld      d, a                ; D = the page's address high byte ($40 / $80)
                rlca
                rlca
                ld      b, a                ; B = p (1 / 2)
                in      a, ($A8)
                call    BC_FIELD
                ld      c, a                ; C = the caller's primary slot for page p
                ld      hl, EXPTBL
                add     a, l
                ld      l, a
                bit     7, (hl)
                jr      z, bcs_have         ; not expanded: the primary is the slot
                ld      a, l
                add     a, SLTTBL - EXPTBL  ; SLTTBL[primary]
                ld      l, a
                ld      a, (hl)
                call    BC_FIELD            ; its subslot for page p
                rlca
                rlca
                or      c
                or      $80
                ld      c, a                ; C = $80 | sub << 2 | primary
bcs_have:
                ld      e, c                ; E = the caller's slot, D = the page
                ld      (BC_TMP), de
                ld      h, d
                ld      a, iyh
                call    BR_ENASLT           ; the target's slot into page p
                pop     bc
                pop     de
                pop     hl
                pop     af                  ; the caller's registers for the target
                ld      iy, (BC_TMP)        ; (IY is CALSLT's input only: free now)
                push    iy                  ; [the save word][the caller's return]
                call    BC_JPIX             ; the target -- page 0 the caller's RAM
                ex      (sp), hl            ; HL = the save word (H page, L slot);
                push    af                  ; the target's HL waits on the stack
                push    bc
                push    de
                ld      a, l
                call    BR_ENASLT           ; the caller's slot back into page p
                pop     de
                pop     bc
                pop     af
                pop     hl                  ; the target's answer, every register
                ret
bcs_old:
                pop     af
                push    hl
                ld      hl, $001C           ; CALSLT, through the BIOS (br_go)
                jp      BR_GO
bc_field_tmpl:                              ; A := (A >> 2B) AND 3 (B = p, kept)
                push    bc
bcf_lp:
                rrca
                rrca
                djnz    bcf_lp
                pop     bc
                and     3
                ret
bc_jpix_tmpl:
                jp      (ix)
bc_tmp_tmpl:    dw      0
br6_end:
