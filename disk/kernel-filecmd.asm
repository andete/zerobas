; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; KILL, NAME, COPY, FILES and the AUTOEXEC.BAS probe.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- hk_kill: KILL's body, RUNNING IN THE DISK ROM --------------------------
; D-DISKVERB, spec-diskbasic-hook-rearchitecture.md phase 2. The first verb whose
; body follows its hook, which is what the reference does on all 35 of its cells
; (D-CFARCH) and what Joost directed.
;
; Main's ex_kill is now the cursor hand-off and the status decode; everything
; between is here. Two things it used to do are GONE rather than moved:
; `chan_gate`'s presence test (we ARE the answer to it) and `diskslot_test`
; (likewise). The diskless ERR 5 is unaffected -- it comes from chan_gate finding
; the cell UNCLAIMED, which is exactly the case where this body does not exist.
;
;   in   FN_RESUME = the statement cursor, just past the KILL token
;   out  DISKOP_STATUS = the dirverb disposition; FN_RESUME = the resume cursor;
;        CF = 1 (claimed), which is what chan_gate tests
;
; 🔴 THERE IS NO `ei` HERE, AND 0c PREDICTED THERE WOULD BE. 0c measured that a
; handler is entered with interrupts OFF and that this stops the clock outright
; (~1 s of disk-ROM work advanced TIME by 3 frames), and concluded the call-back
; ABI should let them back on. So an `ei` was written here -- and then MEASURED,
; with and without, one line apart: `KILL "NOSUCH.XYZ"` against a real disk
; advanced TIME by 2 frames BOTH WAYS (scratchpad/xslot_kill_ei.py).
; It changed nothing, for two reasons worth keeping:
;   * this verb is ~33 ms, so any freeze is below the resolution of the thing
;     being protected; 0c's figure was for a ~1 s window.
;   * `subrom_call` already does `di / call CALSLT / ei` UNCONDITIONALLY, so the
;     moment dirverb_op runs, interrupts come back on regardless of us. The only
;     window an `ei` here would have covered is entry -> the first call-back:
;     a handful of instructions.
; It is not shipped, because a byte whose measured effect is zero should not be.
; ⚠️ THAT IS A STATEMENT ABOUT *THIS* VERB'S SIZE, NOT A GENERAL ONE. A phase-3
; body that does long work in THIS ROM rather than inside a call-back re-opens
; it, and 0c's numbers are the ones to re-read then.
hk_kill:
                ; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): MS-BASIC's statement hook on ANY BASIC -- HL = the text past
                ; KILL; the name through fb_fname (may RAISE 13 / 56 / 62), the end through hkn_done.
                call    fb_fname            ; DISK_FCB_NAME; HL = the text past the name
                push    hl                  ; hkn_done's slot: the cursor
                ; 🎯 EVERY CALL-BACK IS BEHIND US, AND THAT IS THE WHOLE POINT
                ; OF THE SLICE (D-KILLLOCAL, spec-diskcode-eviction.md §6.6ay).
                ; What stood here was `ld a,DISKOP_SEL_KILL / ld ix,dirverb_op /
                ; call calbak` -- a call-back into MAIN that marshalled on to
                ; `sub.rom`'s dirverb tenant, so one KILL crossed
                ; main -> disk.rom -> main -> sub.rom and back. The loop below is
                ; the tenant's body verbatim, running on THIS ROM's fat_mount /
                ; fat_delete, and nothing in the window has to survive a
                ; call-back because no call-back happens in it.
                ; 🔴 `FAT_DBUF`, NEVER `FSECTOR_BUF` -- the body spells the
                ; per-ROM name and this ROM bound it to $E2A0 (§6.6c; one
                ; address since D-BUFMERGE, the name stays). The
                ; sub-ROM tenant's own callees are identical source.
                call    fat_mount       ; LOCAL primitive body
                ld      a,2             ; 2 = mount / DSKIO error -> disk_error
                jr      c,hkk_done
                ; 🔴 D-KILLOPEN (2026-09-28): AN OPEN FILE IS REFUSED, BEFORE
                ; ANYTHING IS DELETED. This loop used to delete whatever matched,
                ; open or not -- `OPEN "K1.TXT" FOR OUTPUT AS #1 : KILL "K1.TXT"`
                ; freed the chain under a live channel. Measured on the CF-3300
                ; (scratchpad/killopen_probe.py): 64 `File still open` for a file
                ; open FOR OUTPUT or FOR INPUT, on the live channel or a saved one,
                ; and through a wildcard; a CLOSEd file deletes. The refusal comes
                ; back the way hkn_exists's 65 does: DISKOP_ERR + status 2, which
                ; main's kill_status already sends to disk_error -- no main byte.
                call    hkk_open_check  ; CF=1: an open file matches the pattern
                jr      c,hkn_open      ; File still open: DISKOP_ERR := 64, status 2, the
                                        ; shared tail -- NAME's arm, the same 9 bytes this
                                        ; carried (D-DISKREREAD 2026-11-26, 9 B)
                ld      c,0             ; C = deleted-any flag
hkk_loop:
                push    bc
                call    fat_delete      ; frees + $E5-marks the FIRST match
                pop     bc
                jr      c,hkk_end       ; no (further) match -> stop
                ld      c,1             ; deleted at least one
                jr      hkk_loop
hkk_end:
                ld      a,c
hkk_done:
                ; 🔴 DISKOP_STATUS IS WRITTEN ONCE, HERE. It is a SHARED
                ; channel -- main's FAT primitives marshal their own disposition
                ; through the same cell -- and pre-setting it is what made NAME
                ; answer `Syntax error` at an empty drive (see hkn_done). The
                ; pre-set that used to stand above was harmless only because the
                ; tenant it guarded overwrote the cell itself.
                jr      hkn_done        ; 0 none matched / 1 deleted / 2 mount
                                        ; or refused (DISKOP_ERR says which)

; --- hkk_open_check: does an OPEN disk file match DISK_FCB_NAME? (D-KILLOPEN) --
; The RULE is the CF-3300 oracle's, measured (scratchpad/killopen_probe.py); the
; walk below is our own design over our own channel table.
; Walks FCH_MODES[1..15]. For each DISK channel (mode 1..LPT_MODE-1) it matches
; the name in the channel's FCB row (hoc_dout) against the KILL pattern with the
; very name_cmp fat_find uses, so `KILL "K*.TXT"` sees an open K1.TXT as the
; reference does.
; 🧭 S10.C (2026-10-15): EVERY disk mode has its FCB in the row now -- OUTPUT /
; APPEND since S10.B, RANDOM since S10.D, INPUT since S10.C -- so the arm that
; took an INPUT channel's directory position from main's engine globals (live) or
; its saved row (main_FWR_DIRSEC / main_FWR_DIROFF), re-read that directory
; sector and matched the entry is gone, and with it a sector read per open INPUT
; channel on every KILL / NAME / COPY / OPEN.
;   out: CF=1 a match is open; CF=0 none. Clobbers everything.
hkk_open_check:
                ld      b,1                 ; B = channel
hoc_loop:
                ld      a,b
                cp      7                   ; disk channels are #1-#6 (step 1b: the six FCB slots)
                ret     nc                  ; walked them all: none open (CF=0)
                add     a,low FCH_MODES     ; D-DISKCARVE (2026-12-02): A = B < 7, and FCH_MODES[0..6]
                ld      l,a                 ; is in one page (disk/disk.asm asserts it); DE is dead
                ld      h,high FCH_MODES    ; (hoc_dout reloads it), 2 B
    IF (low FCH_MODES) + 6 > 255
                db      DISK_FCH_MODES_0_6_MUST_SHARE_A_PAGE
    ENDIF
                ld      a,(hl)
                or      a
                jr      z,hoc_next          ; closed
                cp      LPT_MODE
                jp      c,hoc_dout          ; a disk channel: its name is in its FCB
                                            ; (mode 2 is never stored, D-MODE2DEAD)
hoc_next:                                   ; a device or cassette channel
                inc     b
                jr      hoc_loop

; ⚠️ STILL CONFLATED, AND IT TRAVELS WITH THE CODE: a DSKIO failure INSIDE
; fat_delete, after the mount and before anything was deleted, returns C = 0 and
; reads as "nothing matched" (ERR 53) rather than as an I-O error. That is
; fat_delete's own contract -- `Cy = 1 not found / mount / I-O error`, one bit for
; three outcomes -- and separating it is a primitive-layer change D-DSKMSG
; declined to make. The mount is split out here exactly as it was in the tenant,
; which is what keeps a disk-offline KILL answering `Disk offline`.

; --- hk_name: NAME's body, RUNNING IN THE DISK ROM (MSX2 TH hook) -----------
; D-DISKVERB2, spec-diskbasic-hook-rearchitecture.md phase 3. The second verb to
; follow its hook, on the pattern hk_kill established.
;
;   in   FN_RESUME = the statement cursor, just past the NAME token
;   out  DISKOP_STATUS, and main's ex_name decodes it; CF = 1 (claimed)
;
; 🎯 NAME'S THREE OUTCOMES ARE ALREADY KILL'S THREE, so main shares kill_status
; rather than keeping NAME's own tails: nm_notfound was `jp df_notfound` (ERR 53)
; = status 0, nm_fail/nm_fail2 were `jp disk_error` = status 2, and success was
; `jp exec_stmt` = status 1. Only the missing-`AS` syntax error needs a fourth
; value, and main tests for it before handing over to the shared decode.
; ⚠️ THE TENANT'S OWN STATUS HAS THE OPPOSITE POLARITY and is translated here,
; not passed through: for NAME_STAMP the dirverb tenant answers 0 = OK, nonzero =
; I/O error, where kill_status reads 0 as `File not found`. Forwarding it raw
; would turn every successful rename into ERR 53.
;
; 🎯 THE `AS` KEYWORD IS READ STRAIGHT OUT OF THE PROGRAM TEXT. That is RAM, and
; RAM is mapped throughout -- so two characters do not need a call-back apiece,
; and skip_spaces/upcase stay where they are.
hk_name:
                call    fb_fname            ; D-FOREIGNBASIC step 3b: the OLD name; HL past it
                push    hl                  ; hkn_done's slot (the new name's start goes in at AS)
                call    skip_sp             ; skip blanks before `AS` (carve 34)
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
                ex      (sp),hl             ; the NEW name's text starts here: into the slot
                ; 🔴 D-COPYNAMEOPEN (2026-09-28): an OPEN old file is 64, and it
                ; outranks the new name's 65 -- measured on the CF-3300
                ; (scratchpad/killopen_probe.py n_oldin/n_oldout/n_both).
                ; 🏗️ D-ROMSIZE step 1 (2026-10-19): MOUNT AND FIND ARE THIS ROM'S
                ; OWN NOW, as KILL's and COPY's already were. This used to mount
                ; locally for the open check and then mount AGAIN and find through
                ; call-backs into main's fat_mount / fat_find shims (the sub-ROM's
                ; FAT tenant), because the stamp below read the entry's position
                ; from MAIN's FWR_DIRSEC / DIROFF. A failed local mount went on to
                ; main's, which then reported it; now the one mount reports it --
                ; the same DSKIO read, the same DISKOP_ERR mapping (one engine
                ; body, basic/fat-prim-body.inc), one attempt instead of two. The
                ; open check reads only the channel rows' FCB names (hoc_dout), so
                ; its order against the find no longer matters either.
                call    fat_mount
                jr      c,hkn_io            ; no disk / bad BPB
                call    hkk_open_check      ; CF=1: the OLD name is open
                jr      c,hkn_open
                call    ff_name            ; locate the OLD file: FWR_DIRSEC / DIROFF
                jr      c,hkn_nf
                pop     hl                  ; the NEW name's text
                call    fb_fname            ; -> DISK_FCB_NAME (may RAISE); HL past it
                push    hl                  ; the slot: the cursor
                ; 🔴 D-NAMEEXIST (2026-09-28): A NEW NAME THAT ALREADY EXISTS IS
                ; `File already exists` (65), AND IT USED TO BE STAMPED OVER: the
                ; directory then held TWO entries of that name. Measured on the
                ; CF-3300 (scratchpad/t6enum_b8_zb.out, `NAME "N1.TXT" AS
                ; "N2.TXT"` with both present). Look the new name up with the same
                ; fat_find -- but it records its hit in FWR_DIRSEC/DIROFF, which is
                ; exactly where hkn_stamp is about to write, so the OLD file's
                ; location is kept across it and put back. (This ROM's own cells
                ; since 2026-10-19, BDOS_DIRSEC / BDOS_DIROFF; the two call-backs
                ; above touch neither, as COPY_CLUS's note in the ABI says of
                ; COPY's.)
                call    new_taken           ; CF clear = the new name is taken
                jr      nc,hkn_exists
                call    hkn_stamp           ; LOCAL now -- no call-back, no sub-ROM
                jr      c,hkn_io
                ld      a,1                 ; renamed
                jr      hkn_done
hkn_open:                                   ; (KILL's and COPY's open arms too: D-DISKREREAD)
                ld      a,64                ; `File still open` (D-COPYNAMEOPEN)
                jr      hkn_err
hkn_exists:
                ld      a,65                ; `File already exists`, raised by
hkn_err:
                ld      (DISKOP_ERR),a      ; disk_error from status 2 (hkn_io) -- falls into it
hkn_io:                                     ; (D-DISKCARVE 2026-12-02: moved up, the `jr` gone, 2 B)
                ld      a,2                 ; mount / I-O -> the mapped disk code
                jr      hkn_done
hkn_nf:
                xor     a                   ; 0 = old file not found -> ERR 53
                jr      hkn_done
hkn_noas:
                ; 🔴 D-NOASTO (2026-09-29): with no `AS` the CF-3300 looks the OLD
                ; name up FIRST -- `NAME "NOPE.TXT"` is 53 there, `NAME "HI.TXT"` 2
                ; (scratchpad/noasto_run.out). This read 2 for both.
                ; D-NOASTOFOLD: the same lookup COPY's no-TO path makes -- one
                ; helper, LOCAL FAT. (Written when the rename path still found
                ; through main's FAT for its entry-location record; since
                ; 2026-10-19 both paths are this ROM's.)
                ld      hl,DISK_FCB_NAME
                call    hk_srcfind
                jr      c,hkn_done          ; A = 2 (I/O) or 0 (missing -> 53)
hkn_syn:
                ld      a,4                 ; no `AS` -> Syntax error
hkn_done:
                ; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): KILL's, NAME's and COPY's end, decoded HERE -- main's
                ; kill_status / ex_name / ex_copy did it from DISKOP_STATUS (the history below). A = 1 done: the next
                ; statement (fb_stmt_end); 0 -> 53 File not found; 2 -> the code pending in DISKOP_ERR; 3 -> 5 Illegal
                ; function call; 4 -> 2 Syntax error -- raised through ERROR. The text cursor is the slot on the stack.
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
                jp      hk_err_exit
                ; (It FELL THROUGH into hk_claim_status, the DISKOP_STATUS tail FILES and the others still use.)
                ; 🔴 DISKOP_STATUS IS WRITTEN ONCE, HERE, AFTER EVERY CALL-BACK.
                ; The first cut PRE-SET it to 2 and let the later paths overwrite
                ; it -- which could not work, because main's fat_mount and fat_find
                ; were `ld a,DISKOP_SEL_* / jr fatprim_bounce` shims that marshalled
                ; their own disposition THROUGH THIS SAME CELL (basic/fat.asm; both
                ; gone 2026-10-19 -- the rule stands for the call-backs left).
                ; So a failed mount wrote the FAT primitive's status over mine and
                ; main decoded whatever that happened to be: measured, `NAME "A.BAS"
                ; AS "B.BAS"` at an EMPTY DRIVE answered `Syntax error` instead of
                ; `Disk offline`, because the cell held 4. The cell is a SHARED
                ; channel, not ours; the only safe time to write it is last.
                ; D-ERRKEEP: through the tail KILL shares (header below).
                ; FALLS THROUGH into it.

; --- hk_claim_status: the claimed-hook tail KILL and NAME share (D-ERRKEEP) -----
; A = the verb's DISKOP_STATUS. Stores it, returns CF=1 (claimed). Our own design;
; its history was measured (scratchpad/killopen_probe.py, n_open and the k_* rows).
; 🗑️ S10.E (2026-10-19): IT NO LONGER MARKS "NO CHANNEL LIVE" ON A PENDING CODE.
; That arm (D-ERRKEEP / D-ERRKEEP2, 2026-09-28) existed for MAIN'S RESTORE: with
; a file OPEN, chan_gate reloaded the live channel after the crossing
; (chan_restore_st -> fch_load_ctx -> the sub-ROM's t_fch_load), and that
; crossing's fatprim dispatch zeroed DISKOP_ERR, so a status-2 code reached main
; as 0 and fell to load_error's print-and-continue -- the handler saw `ERR 0
; ERL 0` where the CF-3300 traps 64 / 65. FCH_ACTIVE = 0 made chan_restore
; return at its `ret z`. The
; restore existed only to bring back main's LOF / LOC mirror, which S10.E
; retired (LOF / LOC read the FCB: disk/fat.asm din_lofloc), and chan_gate's
; claimed path now reads DISKOP_STATUS and returns -- nothing runs between this
; tail and main's decode, so the pending code survives with the channel left
; live, as it is on the CF-3300.
; (💰 FB-ROOM (2026-12-03): hk_claim_status is hka_st's label now; it was a lone `jp hka_st`, 3 B.)


; --- hk_copy: COPY's body, BOTH HALVES, in the disk ROM (MSX2 TH hook) ------
; D-DISKVERB3, spec-diskbasic-hook-rearchitecture.md phase 3, third verb.
;
; 🎯 THIS ONE PAYS IN THE SCARCER CURRENCY. COPY's parse half was `copy_parse` in
; the page-0 LOW REGION, which stands at 0 B free -- and `fname_fcb`, its only
; caller's only helper, goes with it now that KILL and NAME no longer route
; through either. Both leave, so the saving is low-region bytes, not page-1 ones.
;
;   in   FN_RESUME = the statement cursor, just past the COPY token
;   out  DISKOP_STATUS, decoded by main's ex_copy; CF = 1 (claimed)
;
; Dispositions are the dirverb tenant's own 0/1/2 plus 3, and main maps 3 to ERR 5
; before handing 0/1/2 to the shared kill_status. A MISSING `TO` folds into 3
; because that is what the reference answers -- ERR 5, measured on the CF-3300,
; the one-argument form PARSING and being refused rather than ERR 2 (D-COPY).
;
; ⚠️ THE ONE 8.3 BUFFER IS REUSED, which is why the source is stashed first:
; DISK_FCB_NAME moves into COPY_SRC so the destination can overwrite it. Getting
; that order wrong copies a file onto itself.
;
; 🧭 D-COPYLOCAL (disk/docs/spec-diskcode-eviction.md §6.6az): BOTH HALVES ARE
; LOCAL NOW. This used to make TWO `ld ix,dirverb_op / call calbak` crossings --
; one to stash eleven bytes, one to run the copy -- each going back into MAIN so
; main could marshal on to `sub.rom`'s tenant. The stash is an `ldir` here and
; the body is `hkc_body` below, so `COPY` reaches no other ROM at all.
hk_copy:
                call    fb_fname            ; D-FOREIGNBASIC step 3b: the SOURCE; HL past it
                push    hl                  ; hkn_done's slot (the cursor after the destination goes in)
                ld      hl,DISK_FCB_NAME    ; stash the SOURCE, LOCAL now
                ld      de,COPY_SRC         ; a disk-claim cell owned by COPY alone,
                call    ldir_11
                ex      (sp),hl             ; HL = the text past the source (the slot: stale until TO)
                call    skip_sp             ; skip blanks before `TO` (carve 34)
hkc_to:
                cp      TO_TOKEN
                jr      nz,hkc_noto         ; no `TO` -> ERR 5 (measured), not ERR 2
                inc     hl
                call    fb_fname            ; DESTINATION name -> DISK_FCB_NAME (may RAISE); HL past it
                ex      (sp),hl             ; the slot := the cursor
                ; 🔴 D-COPYNAMEOPEN (2026-09-28): an OPEN source OR destination is
                ; 64 on the CF-3300 (scratchpad/killopen_probe.py c_srcin, c_srcout,
                ; c_dstout, c_wild) and was copied here. Both names are parsed, so
                ; no syntax outcome moves. DISK_FCB_NAME holds the destination and
                ; COPY_SRC the source; hkk_open_check matches DISK_FCB_NAME, so the
                ; source is swapped in for its turn and swapped straight back.
                call    fat_mount           ; LOCAL, for hkk_open_check's reads;
                jr      c,hkc_go            ; on failure hkc_body reports it
                call    hkk_open_check      ; the destination
                jr      c,hkn_open          ; `File still open`: NAME's arm (DISKOP_ERR := 64,
                call    hkc_swap            ; status 2, hk_claim_status) -- hkc_open was the
                call    hkk_open_check      ; same 9 bytes (D-DISKREREAD 2026-11-26, 9 B)
                call    hkc_swap            ; DISK_FCB_NAME = the destination again (D-DISKCARVE 2026-12-02: no
                jr      c,hkn_open          ; push / pop af -- the swap's loads, 16-bit incs and djnz keep Cy, 2 B)
hkc_go:
                call    hkc_body            ; LOCAL: A = 0/1/2/3
                jr      hkc_done
hkc_noto:
                ; 🔴 D-NOASTO (2026-09-29): ...but only if the SOURCE exists. The
                ; CF-3300 looks it up first: `COPY "NOPE.TXT"` is 53 there,
                ; `COPY "HI.TXT"` 5 (scratchpad/noasto_run.out). This read 5 for both.
                ld      hl,COPY_SRC
                call    hk_srcfind          ; D-NOASTOFOLD: shared with NAME's no-AS
                jr      c,hkc_done          ; A = 2 (I/O) or 0 (missing -> 53)
hkc_ref:
                ld      a,3                 ; refused -> ERR 5
hkc_done:
                ; DISKOP_STATUS written ONCE, LAST -- see hk_name for why that is
                ; not a style choice: the cell is a channel main's FAT primitives
                ; marshal through too. ⚠️ hkc_body RETURNS its disposition in A
                ; rather than storing it, for the same reason: the tenant it
                ; replaces wrote the cell itself, and two writers on one channel
                ; is what §6.6aw's empty-drive `Syntax error` was.
                jr      hkn_done            ; D-FOREIGNBASIC step 3b: 0 / 1 / 2 / 3 decoded there

; hkc_swap -- exchange the 11-byte names in DISK_FCB_NAME and COPY_SRC
; (D-COPYNAMEOPEN). Clobbers A, BC, DE, HL.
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

; hk_srcfind -- D-NOASTOFOLD (2026-09-29): mount, then look the 8.3 name at HL up,
; LOCALLY. NAME's no-AS and COPY's no-TO paths both need exactly this (the
; CF-3300 looks the source up before refusing the missing connective,
; scratchpad/noasto_run.out), and D-NOASTO had written it twice -- the
; duplicate Joost's 2026-09-29 rule forbids. Our own code.
;   out: CF=0 found; CF=1 with A = 2 (mount failed -> I/O) or 0 (missing -> 53)
hk_srcfind:
                ei                          ; D-FWDWIN: as hk_ochk (disk/driver.asm) -- the
                                            ; mount's reads masked otherwise (FW5_stack.out)
                push    hl
                call    fat_mount
                pop     hl
                ld      a,2                 ; (flags kept) mount failure -> I/O
                ret     c
                call    fat_find
                ld      a,0                 ; (flags kept) 0 = not found -> 53
                ret

; --- hk_auto: AUTOEXEC.BAS's silent presence probe (H_FOPEN, FOPEN_SEL_AUTO) ---
; D-ROMSIZE step 1 (2026-10-19). Main's cold start (basic/cload.asm autoexec_run)
; asks here, after the banner and before the REPL, whether to RUN AUTOEXEC.BAS;
; it then loads it the way RUN "file" does (disk_prog_load -> hk_dpload) and
; runs it. The probe was main's -- name staged from a main island, mount and
; find through main's fat_mount / fat_find shims into the sub-ROM's FAT tenant
; -- and is this ROM's own FAT now, where the CF-3300 keeps it. The contract is
; disk/docs/autoexec-bas-spec.md §2: absent, empty (all four size bytes 0) or no
; disk / a bad boot sector are SILENT; only a present, non-empty file runs.
; DISK_FCB_NAME is left holding the name, which is what disk_prog_load opens.
; No `ei`: the old probe ran DI too (a sub-ROM tenant behind CALSLT), and
; cg_back gives main its EI back on the way out.
;   out  DISKOP_STATUS = 0 run it / nonzero skip; CF = 1 (claimed)
hk_auto:
                ld      hl, (BASENT_REQ)    ; D-BASENTRUN: a restart a running program
                ld      de, 'B' * 256 + 'B' ; asked for (basent_body) -- the CF-3300
                or      a                   ; does not run AUTOEXEC.BAS again; the
                sbc     hl, de              ; restart is over, so the mark goes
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
; CF = 0: found (FAT_FILESIZE holds its size). Shared with boot_date (fat.asm),
; which asks no date when the file is there, whatever its size (D-BOOTDATE).
auto_find:
                ld      hl,hka_name
                ld      de,DISK_FCB_NAME
                push    de
                call    ldir_11
                pop     hl
                jr      hk_srcfind
; The upcased 11-byte 8.3 dirent name, no padding needed: "AUTOEXEC" (8) + "BAS"
; (3) -- disk/docs/autoexec-bas-spec.md §2. (Main's island copy, autoexec_name,
; went with the probe.)
hka_name:       db      "AUTOEXECBAS"



; --- hk_files: FILES and LFILES, in the disk ROM (MSX2 TH hook) -------------
; D-DISKVERB4, spec-diskbasic-hook-rearchitecture.md phase 3, the last of the
; FAT-light four.
;
; 🎯 ONE HOOK, TWO VERBS, AND THE TOKEN SAYS WHICH. H_FILE is the only cell the
; reference gives this pair, so the selector cannot come from the hook. It is
; read from the PROGRAM TEXT instead: FN_RESUME points just past the verb's own
; token, so the byte before it is FILES_TOKEN or LFILES_TOKEN. Same trick as
; NAME's `AS` and COPY's `TO` -- the text is RAM and mapped throughout, so no
; call-back and no new sysvar.
;
;   in   FN_RESUME = the statement cursor, just past the FILES/LFILES token
;   out  DISKOP_STATUS 0/1/2, decoded by the shared kill_status; CF = 1 (claimed)
;
; ⚠️ THE SELECTOR RIDES THE STACK ACROSS THE EVALUATOR, and that is D-FNEXPR2's
; finding carried over rather than re-learned: the filespec is a string
; EXPRESSION, and `FILES INPUT$(5,#1)` reaches the drive through fatprim_bounce,
; whose FIRST instruction is `ld (DISKOP_OP),a`. Writing the selector before the
; evaluator hands the dirverb tenant a FAT-primitive selector. An abort inside
; the evaluator cannot leak the pushed word: raise_error resets SP from SAVSTK.
hk_files:
                ; 🔁 D-FOREIGNBASIC step 3b (2026-12-03): MS-BASIC's statement hook on ANY BASIC -- HL = the text past
                ; the token; A = 1 for LFILES, else CHRGTR's byte (scratchpad/AE_fbfiles_entry.out). It read the verb's
                ; token back at FN_RESUME - 1.
                ei                          ; D-HOOKDI: the hook arrives DI (CALSLT)
                dec     a                   ; Z: LFILES
                ld      a,DISKOP_SEL_FILES
                jr      nz,hkf_sel
                ld      a,DISKOP_SEL_LFILES
hkf_sel:
                push    af                  ; the selector, ACROSS the evaluator
                xor     a
                ld      (FILES_HASPAT),a    ; no pattern yet
                ld      (DK_FCB_DRV),a      ; D-DSKIB: and the default drive (A:) until one is typed
                call    skip_sp             ; skip blanks before the filespec (carve 34)
hkf_chk:
                or      a
                jr      z,hkf_run           ; end of statement -> whole directory
                cp      COLON
                jr      z,hkf_run           ; `FILES:...` -> ditto
                call    fb_fstr             ; an EXPRESSION (may RAISE 13 / 24): HL = the name, DE = past it
                push    de
                call    hkf_pat             ; D-FILESBARE: the name, or none (the fill)
                pop     hl                  ; the text past the pattern
hkf_run:
                pop     af                  ; the selector, asserted only now
                push    hl                  ; hkn_done's slot: the cursor
                ld      (DISKOP_OP),a       ; op AND sink AND layout, all three
                call    hkf_body            ; LOCAL: writes DISKOP_STATUS itself
                ld      a,(DISKOP_STATUS)
                jp      hkn_done            ; 0 none -> 53 / 1 -> the next statement / 2 -> the pending code

; --- hkf_body: the root-directory walk and the 8.3 emit, IN THIS ROM --------
; D-FILESLOCAL (disk/docs/spec-diskcode-eviction.md §6.6ba). `tnt_files` and its
; four helpers, moved verbatim except for the buffer name. This was
; `ld ix,dirverb_op / call calbak` -- back into MAIN so main could `subrom_call`
; on to `sub.rom`, the last of step 13's four round trips.
;
;   in   DISKOP_OP = DISKOP_SEL_FILES | DISKOP_SEL_LFILES (op AND sink AND
;        layout); FILES_HASPAT = 1 if DISK_FCB_NAME holds an 8.3 wildcard
;   out  DISKOP_STATUS = 0 nothing matched / 1 ok / 2 mount or DSKIO error
;
; 🔴 THIS BODY USES `DISKOP_STATUS` AS WORKING STATE, AND THAT IS NOT THE
; §6.6aw VIOLATION IT LOOKS LIKE. The once-and-last rule exists because main's
; FAT primitives are shims that marshal their own disposition through the same
; cell, so a SECOND writer can land between yours. No call-back happens after
; `hkf_run`, so no shim runs, and the cell is exclusively ours for the walk --
; exactly as it was for the tenant. `df_end` READS it back (it must know whether
; anything was emitted), which is why the seed and the df_do_emit store stay.
;
; 🔴 `FAT_DBUF`, NOT `FSECTOR_BUF`. The tenant spelled the per-ROM name in
; CODE at two sites (the sector read and df_entptr's base); in THIS ROM that is
; main's buffer at $E5C0 rather than ours at $E2A0, and it would have assembled
; clean and walked a directory nobody read (§6.6c, §6.6ao). Since D-BUFMERGE
; (2026-09-24) the two names are one address; the neutral one stays.
;
; ⚠️ INTERRUPTS. A hook handler is entered with them OFF and nothing here turns
; them back on: this ROM's `read_sector` is a plain local `call dskio`, where the
; sub-ROM tenant's crossed by CALSLT. Measured either side of the move rather
; than argued -- scratchpad/filesei_probe.py, and §6.6ba carries the numbers.
; Clean-room: our own code, relocated; see basic/files.asm's header for the
; FILES/LFILES provenance and the CF-3300 oracle citations (R-LF1/R-LF2/R-LF7,
; docs/spec-basic-lfiles.md, docs/lptverb-msx1-characterization.md §4.2).
hkf_body:
                ; Seed the matched-any flag at "nothing matched", ALWAYS: the
                ; walk sets it to 1 at df_do_emit the first time it emits, so a
                ; listing that emits nothing raises ERR 53 whether or not the
                ; caller gave a filespec. R-LF7 measured that the CF-3300 answers
                ; `File not found` to a bare FILES over an empty volume too --
                ; the same disposition, not a different one.
                xor     a
                ld      (DISKOP_STATUS),a
                call    fat_mount           ; LOCAL primitive body
                jr      c,hkf_io
                call    fat_dir_start       ; DIRSEC / DIRREM: the whole root
df_secloop:
                call    dirrem_z
                jr      z,df_end            ; scanned every root sector
                ld      de,(FAT_DIRSEC)
                call    rs_dbuf         ; LOCAL primitive body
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
                call    name_cmp            ; LOCAL; DE=pattern, HL=entry
                pop     hl                  ; restore entry ptr (flags preserved)
                jr      nz,df_nextent       ; no match -> skip
df_do_emit:
                call    df_first            ; D-FILESNL: the first entry starts a fresh row
                call    df_emit
df_nextent:
                ld      hl,FILES_ENTIDX     ; (HL dead here: df_entloop / dir_nextsec rebuild it -- D-DISKCARVE 2026-12-02)
                inc     (hl)
                ld      a,(hl)
                cp      16                  ; 512 / 32 entries per sector
                jr      c,df_entloop
                call    dir_nextsec         ; 💰 D-DISKCARVE6: FAT_DIRSEC += 1, FAT_DIRREM -= 1
                jr      df_secloop
df_end:
                ; D-DFEND: the SCREEN form leaves the cursor where the last entry
                ; ended (measured three ways on the CF-3300); the PRINTER form
                ; puts the head column back to 0, but ONLY when something was
                ; emitted -- on a no-match both machines print `File not found`,
                ; send nothing, and leave the head parked for R-LP16 to flush.
                ; Zeroing unconditionally fixes one arm and breaks the other.
                call    op_lfiles
                ret     nz                  ; SCREEN: leave the cursor put
                ld      a,(DISKOP_STATUS)
                dec     a                   ; 1 = at least one entry emitted
                ret     nz                  ; nothing emitted -> head never moved
                ld      (LPTPOS),a          ; A is 0 here
                ret
hkf_io:
                ld      a,2
                ld      (DISKOP_STATUS),a   ; -> main's kill_status does load_error
                ret


; df_emit -- print one directory entry's 8.3 name field. HL -> the 32-byte
; directory entry (name at +0..10). Clobbers regs; the entry index lives in RAM
; so the caller re-derives the pointer.
; R-LF1: the printer form has no separator and no wrap -- the wrap decision reads
; CSRX and LINLEN, the SCREEN cursor and the SCREEN width, so on the printer it
; would be reading an unrelated device.
df_emit:
                call    op_lfiles
                jr      z,de_field
                ld      a,(CSRX)
                dec     a                   ; 0-based column (0 = line start): Z = first
                ; D-DFEND: the space is a TRAILING one shared with the printer,
                ; not a separator emitted BEFORE the next field -- the two are
                ; indistinguishable row by row and differ where the cursor comes
                ; to REST, which is the one place the reference could be read.
                ; The `cp 13` is DELIBERATELY UNCHANGED: requiring field+space to
                ; fit is what keeps the trailing space off the last column.
                ; D-DISKREREAD (2026-11-26): the room test is the tail's own (df_room
                ; below: `ret nc` = room, else it falls into df_crlf and wraps), 12 B
                call    nz,df_room          ; mid-line: wrap unless 13 columns are left
de_field:
                ld      b,8                 ; 8 name chars, raw off the disk
de_name:                                    ; D-DISKREREAD (2026-11-26): no push / pop round
                ld      a,(hl)              ; df_out here or in de_ext -- it keeps HL / DE / BC
                call    df_out              ; itself (below), 8 B
                inc     hl
                djnz    de_name
                push    hl                  ; '.' between name and extension -- or a
                ld      a,(hl)              ; SPACE when the extension is blank: D-FILESNOEXT
                inc     hl                  ; (2026-10-27), the CF-3300 lists `Q` with no
                or      (hl)                ; dot, the 12-column field kept
                inc     hl                  ; (scratchpad/filesnoext_run.out). Directory
                or      (hl)                ; bytes are printable, so the OR of the three is
                cp      ' '                 ; exactly ' ' only when all three are spaces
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
                ; R-LF2, widened by D-DFEND: the trailing space is emitted on
                ; BOTH sinks; only the CR/LF after it stays printer-only.
                ld      a,' '
                call    df_out
                call    op_lfiles
                jr      z,df_crlf           ; the printer: CR/LF after every entry
                ; ✅ D-FILESNL (2026-10-09): THE SCREEN FORM ENDS A FULL ROW AT
                ; ONCE. After a row with no room for another field (3 at WIDTH
                ; 40, 2 at WIDTH 37) the CF-3300 starts a new line, so a PRINT
                ; after FILES begins on its own row; zerobas wrapped only before
                ; the NEXT field, so the cursor stayed at the end of a full last
                ; row (scratchpad/filesnl_run.out). A partly filled row still
                ; leaves the cursor on it, on both. The same `cp 13` as the
                ; pre-check above: field + its trailing space.
                ld      a,(CSRX)
                dec     a                   ; 0-based column
df_room:                                    ; (df_emit's pre-check calls here, D-DISKREREAD)
                ld      b,a
                ld      a,(LINLEN)
                sub     b                   ; columns left on this line
                cp      13                  ; need 12 (field) + 1 (its space)
                ret     nc                  ; room for another field: stay here
                ; fall through -> CR/LF

; df_crlf -- end the current line on the active sink. This is print_crlf's body;
; print_crlf itself is main PAGE 1, and the head/body fork it forced is exactly
; what kept FILES out of the Phase-2 eviction.
df_crlf:
                ld      a,13
                call    df_out
                ld      a,10
                ; fall through -> df_out (its `ret` is this routine's)

; df_out -- emit the byte in A to the active sink: CHPUT for FILES, LPTOUT for
; LFILES. Preserves HL/DE/BC exactly as main's `pchar` does, so it is a drop-in
; for the `call CHPUT` sites this code carried while it was resident.
; ⚠️ A PLAIN `call` REACHES BOTH. Page 0 holds the main ROM while BASIC runs --
; `calbak`'s own `jp CALSLT` ($001C) already depends on it. The MSX-DOS side of
; this ROM pages the BIOS in by hand because THERE page 0 is RAM; that is a
; different environment, not a precedent for this one.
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
                jp      dbf_out             ; pop bc / de / hl, ret (slice B's room, 1 B)

; --- S10.D: two RANDOM record-engine helpers (disk/kernel-chanrand.asm hk_dget), at the
; end of this corridor; frnd_locate (in the $77BB fill) calls both.
; (frl_alloc moved to disk/fat.asm's $46CB fill by D-RECSLOW: this region's 2 B of slack could
; not take the FAT scan's new calls. frnd_next, moved with it, is gone: D-COPYSLOW step 3 S1.)

; (fat_locate -- a cluster -> its FAT sector, FAT_PARITY, FAT_BYTEIDX -- is GONE with every sector-cached FAT
; reader and writer, D-COPYSLOW step 3 S1 (2026-12-01): an entry's place is FAT_IMG + cluster * 3/2 now
; (fat_entaddr, basic/fat-prim-body.inc).)
; hd_last / hd_end -- hdl_direct's tail (disk/runtime.asm), here for the room: the
; last partial sector through FAT_DBUF, then END into CLPTR; the walk is main's
; (sub/loadwalk.asm lw_tenant, D-FOREIGNBASIC step 3, 2026-12-04: ~150 B out of disk.rom).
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
hd_end:         ld      (CLPTR),de          ; END, for main's walk (lw_tenant, sub/loadwalk.asm,
                jp      hdl_ok              ; which starts at TXTTAB)
; 🔴 D-CALSLTP0 (2026-11-08): br6 -- CALSLT for a page-1 / page-2 target WITH PAGE 0
; LEFT THE CALLER'S RAM. The $001C stub used to enter the BIOS's own CALSLT with the
; BIOS mapped into page 0 (br_go), so the target ran under it: a DOS program's buffer
; below $4000 was the BIOS while the callee wrote it -- GETDPB's DPB went into ROM
; (scratchpad/getdpb_entry.out). The CF-3300 runs the callee with page 0 the
; program's RAM. Page 3 cannot switch itself, so the slot work stays the BIOS's, through
; BR_ENASLT (which maps the BIOS in for the switch only and puts page 0 back): save the
; caller's slot for page p, ENASLT the target, call it, ENASLT the caller's back. The
; save word rides the STACK (a callee that itself CALSLTs cannot clobber it). A page-0
; or page-3 target keeps the old path (the BIOS's CALSLT: page 3 holds this code).
; Interrupts: BR_ENASLT leaves them off, as the CF-3300's CALSLT returns.
; LDIR'd to BR6_RAM by install_dos_env; runs from page-3 RAM -- `jr` within, the
; BR_* / BC_* equates for every absolute reference to itself.
;   in: IYH = the slot, IX = the address, AF / BC / DE / HL for the target
br6_tmpl:
br_cals_tmpl:
                push    af
                ld      a, ixh
                and     $C0
                jr      z, bcs_old          ; page 0: the BIOS's CALSLT, as before
                cp      $C0
                jr      z, bcs_old          ; page 3: likewise (this code lives there)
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
; 🔴 D-DSKCHG (2026-11-08): dskchg_body -- DSKCHG ($4013, via dskchg in disk/fat.asm),
; the CF-3300's TIMED answer (probes/disk/dskchg.asm; scratchpad/dskchg_stock2.out):
; within 60 timer interrupts (D-DSKCHGTIME, 2026-12-03; ~2 s before) of the last sector command B = 1 "unchanged", A = 0, HL / DE kept; after
; it "unknown" -- dc_unk (disk/driver.asm) refreshes the DPB at HL through getdpb, B = 0.
; Cy = 0 unless the disk cannot be read. The SAFE scheme: never "unchanged" long after an
; access. DSK_STAMP is 16-bit (fdc_prep sets it): 8 bits would wrap after ~5 s and say
; "unchanged" after a swap. The cut-off is in timer interrupts: 60 (dsk_aged; the CF-3300's 57 .. 64).
; 🔴 The first build (reverted) answered "unknown" WITHOUT the DPB and clobbered HL / DE:
; MSX-DOS calls DSKCHG while booting and no DOS program reached its anchor.
; 💰 D-DISKCARVE6 (2026-11-08): dir_nextsec -- the "next directory sector" step five
; directory walks carried verbatim (scratchpad/diskngram.py: 15 B x5 -- hkm_next,
; ff_skip, fdcr_entloop, df_nextent, dsm_skip). Each site follows it with an
; unconditional `jr`; inc / dec hl set no flags, so nothing read a flag from it.
; 🔴 D-RNDFCB (b) + (c) (2026-11-08): rdrnd_ex -- RDRND's other FCB side effects on the
; CF-3300 (probes/disk/rndfcb.asm, scratchpad/rndfcb_stock.out): +12 = the CP/M extent,
; RR >> 7 (record 199 -> 1), and +14 cleared (wrzer.asm: a record size of 128 read back
; 0). CR (+32 = r0 mod 128) is rdrnd_body's own. IX = the FCB copy. Here for room.
; 💰 D-DISKCARVE7 (2026-11-08): hk_fname2 -- the 17-byte prologue KILL, NAME and COPY
; carried verbatim (scratchpad/diskngram.py, 17 B x3): the file-name EXPRESSION at
; main's staged cursor -> STRSCR, then -> DISK_FCB_NAME (8.3, wildcards). Either calbak
; may RAISE and not return: main's error path resets SP, so this frame's return
; address is dropped with the statement, as the handler's own was.
; 🗑️ hk_fname2 / fname_fcb ARE GONE (D-FOREIGNBASIC step 3b, 2026-12-03): KILL, NAME and COPY take their names
; through fb_fname (disk/fat.asm) -- FRMEVL / FRESTR and this ROM's own parser, on any BASIC. fname_ev (FILES) stays.
; (fname_ev -- MOVED by D-DISKCARVE6 step 2 to the pad in front of $436C, disk/driver.asm.)
; (skip_sp -- MOVED by D-DISKCARVE6 step 3 to the pad in front of $47B2, disk/fat.asm.)
; seq_flush / seq_dirty -- the start of a random positioning.
; seq_dirty (k47b2_seek, RDBLK -- BASIC's own file reads come through here too): a
; READ-open file's iterator moves, so BDOS_SEQREC := $FFFF makes srd_pos re-position
; the next SEQREAD from the FCB (D-BDOSFCB B2); a WRITE-open one is left alone.
; seq_flush (rrnd_position: the BDOS's RDRND / WRRND only) also, for a WRITE-open file,
; writes the SEQWRITE records still buffered FIRST (D-BDOSSEQ, 2026-11-10): the random
; call reads its sector into that same buffer, and FCLOSE's flush then zero-padded
; over what it wrote (record 1 read back $00 here, $22 on the CF-3300 --
; scratchpad/bdosseq_run2.out). 🔴 NOT from k47b2_seek: BDOS_WRMODE can read 1 there
; while a BASIC output file is open, and flushing then broke BASIC's sequential files
; (the first cut: inpquote-, programs-, kwsweep ... red in the FULL gate,
; scratchpad/bisect_A_inpquote.out). Clobber A, HL; flushing, BC and DE too.
; D-COPYSLOW 2.4b-2 S2 (2026-11-30): k47b2_seek's call is gone and SEQREAD no longer
; reads BDOS_SEQREC, so the $FFFF this writes is seen by nobody (SEQWRITE runs only
; with WRMODE <> 0, where this returns at once); rrnd_position's call and this
; routine go with SEQREC in S3.
; 🗑️ seq_dirty IS GONE (D-COPYSLOW 2.4b-2 S3, 2026-11-30) with BDOS_SEQREC, its one cell:
; rrnd_position's call went too. The notes above are its history.
