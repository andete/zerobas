; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; Hook installation, layout_rebuild, the shared FAT engine bodies and tokenised SAVE / LOAD.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- install_hook: write one 5-byte CALLF stub into a hook slot -------------
; Layout source: MSX2 Technical Handbook §2 (inter-slot call / CALLF) --
; `RST 30H (0F7H) ; slot byte ; addr-lo ; addr-hi ; RET (0C9H)`, the same five
; bytes disk/equates.inc cites for HPHYD. CORROBORATED black-box: a diff of the
; hook region between the diskless VG-8020 and the CF-3300 shows exactly that
; shape in all 35 slots the reference disk ROM claims
; (scratchpad/hookdiff_probe.py, docs/spec-basic-nodisk.md §5.2). No stock
; routine internals decoded -- only the RAM cell's own byte layout, which is
; published interface.
; in:  HL = hook address (a RAM cell in $FD9A..$FFE7)
;      DE = target address in THIS ROM
; out: HL advanced past the stub. Clobbers A, HL.
; Sited here rather than in init.asm because the pad before the $41EF pin is only
; 25 B and one inline install already spent all of it.
; (fat_bufinit, the BDOS buffer pair's set-up, is inline in disk/init.asm's init_p2 since
; D-DISKROMHOST: its 13 B here went to hrunc_h, which now sits in front of hrunc_tail.)
; --- ftc_totsec: total sectors from the boot sector's BPB +19 ----------------
; disk/docs/spec-diskcode-eviction.md §6.4a. Split out of fat_total_clusters
; because that routine then sat in a region pinned by `ds $4B59 - $` with no slack (that pin is gone, 2026-10-15):
; the 3-byte `ld hl,(WBUF + 19)` it replaces could not grow in place. Reached by
; label only, so it is position-free here.
;   in   the boot sector is already in the METADATA buffer
;   out  HL = total sectors (16-bit, BPB +19). Clobbers DE.
; (hr_rdmain moved in front of the $46E6 pin by D-DISKCARVE for D-WPFILE (a) S4, 2026-12-02: room before $75A5)

; --- layout_rebuild: HIMEM := HL, and MS-BASIC's layout under it (D-DISKROMHOST step 2b; black-box oracle) ---
; Cells: MSX2 TH work-area map. Own code; the values below are measured, no reference byte read.
; The rule both references follow at each claim step (scratchpad/AE_diskhost2_ref.out; the
; same rule docs/concepts/disk-rom-host.md item 2 records at HIMEM $F380 and $DF95): the file
; area on top -- FCB #1 at HIMEM - 265, FCB #0 at HIMEM - $212, the pointer table FILTAB =
; FCB #0 - 4 holding the two, NULBUF = FCB #0 + 9 -- then MEMSIZ = FILTAB - 2 (= HIMEM -
; ((MAXFILES+1)*267 + 2)), STKTOP = MEMSIZ - 200, SAVSTK = STKTOP - 2; FRETOP is left alone,
; as the references leave it (BASIC's next CLEAR sets it). MAXFILES 1 and 200 string bytes
; are the values at both calls (INIT and the cold start's H.RUNC). On zerobas the main ROM
; recomputes the same cells from HIMEM at its next clear_vars (D-BOOTCELLS), so this only
; moves an MS-BASIC host's layout out of the claim. Clobbers AF? no: BC, DE, HL. Out: DE = FCB #1; FCB #0's mode
; byte is 0 (D-FOREIGNBASIC 2026-12-03, scratchpad/AE_bootgap_vg.out: MS-BASIC's start-up closes a non-0 one).
; 🔴 SCHEME D (D-DISKROMHOST 4 (d), 2026-11-26): HL comes in as HIMEM - GETWRK_AREA, and the
; HIMEM stored is that + CLAIM_D (= GETWRK_AREA - N), so every claim step lands N below the
; constant, as both references' do under a foreign claim of N bytes (scratchpad/AE_wasize.md).
; CLEAN-ROOM: HIMEM and the MS-BASIC layout cells (MSX2 TH work area), measured as a black box.
; (The F of "AF? no" above: its own `add hl,de`s always changed the carry; A is kept.)
layout_rebuild:
                ld      de, (CLAIM_D)
                add     hl, de              ; the HIMEM of this claim step, N below the constant
                ld      (HIMEM), hl
                ld      bc, 9               ; (B = 0: FCB #0's mode below)
                ld      de, -265
                add     hl, de              ; FCB #1
                push    hl
                add     hl, de              ; FCB #0 (HIMEM - $212)
                ld      (hl), b             ; its mode := 0, closed (D-FOREIGNBASIC 2026-12-03: the RAM's $FF fill
                push    hl                  ; read as an open file; FCB #1's is hrunc_h's -- see there)
                add     hl, bc
                ld      (NULBUF), hl        ; FCB #0 + 9
                ld      de, -13
                add     hl, de              ; FCB #0 - 4
                ld      (FILTAB), hl
                pop     de                  ; the table: FCB #0, FCB #1
                call    st_de_inc
                pop     de
                call    st_de               ; HL = FILTAB + 3; DE = FCB #1, kept to the end (hrunc_h's tail)
                ld      bc, -5
                add     hl, bc
                ld      (MEMSIZ), hl        ; FILTAB - 2
                ld      bc, -200
                add     hl, bc
                ld      (STKTOP), hl
                dec     hl
                dec     hl
                ld      (SAVSTK), hl
                ret

; --- sltwrk_pub: our SLTWRK entry, then INIT (D-DISKROMHOST 4 (d) scheme D; owner's ruling 2026-11-26) ---
; CLEAN-ROOM: SLTWRK ($FD09, MSX2 TH work area: 2 B per primary x secondary slot x page) and the value
; the references keep in their own page-1 entry, read as RAM cells only (scratchpad/AE_wasize_ref.out,
; AE_wasize_claimN.out): the CF-3300 $F1BF - N, written at its INIT (already there at its first H.RUNC).
; In: HL = CLAIM_D (GETWRK_AREA - N), the INIT's AF on the stack (A = our slot byte, F000SSPP).
sltwrk_pub:
                ld      de, SLTWRK_BASE - GETWRK_AREA
                add     hl, de
                ex      de, hl              ; DE = SLTWRK_BASE - N
                pop     af
                push    af
                call    sw_put
                pop     af
                jp      init
; sw_put -- our SLTWRK page-1 entry := DE (A = our slot byte, F000SSPP). D-CLAIM473: the decline at N > NMAX
; writes it too, as the CF-3300 does.
sw_put:
                ld      l, a
                and     $03
                rrca
                rrca
                rrca                        ; PP * 32
                ld      h, a
                ld      a, l
                and     $0C
                add     a, a                ; SS * 8
                or      h
                add     a, low (SLTWRK + 2) ; + page 1's word
                ld      l, a
                ld      h, high SLTWRK
; st_de -- (HL) := DE, HL += 1 (at D). sw_put's tail; 3 more sites (D-FOREIGNBASIC step 1a, 2026-12-04: 1 B each)
st_de:
                ld      (hl), e
                inc     hl
                ld      (hl), d
                ret

; 🏗️ D-FATENG Option 2 (Joost, 2026-09-18): ONE FAT12 ENGINE, ONE SOURCE, TWO
; ROMs -- the same file sub.rom assembles. disk/fat.asm keeps only the
; BDOS-specific half and the pinned M26 trampolines, which resolve to these
; labels BY NAME.
; ⚠️ INCLUDED **HERE**, IN THE FREE CORRIDOR, AND THE POSITION IS NOT A
; PREFERENCE. Placed after fat.asm it pushed kernel.asm past a pin and pasmo
; wrapped the image; appended after runtime.asm it overran the ROM by 1369 B,
; because disk.rom's 8314 B of free space is 32 INTERIOR HOLES, not a tail. This
; corridor was the largest when this was written (2712 B at $6B0D; by 2026-10-15
; the largest hole was ~843 B -- `make basic-reloc`, never this text) and is where install_hook below
; already lives for the same reason.
                ; ⚠️ REPO-ROOT RELATIVE, NOT "../basic/...". pasmo accepts
                ; both, but tools/check_tenant_closure.py's _resolve_include
                ; treats any path containing "/" as repo-root relative -- so
                ; "../basic/..." resolved ABOVE the repo and the body was
                ; SILENTLY DROPPED from the disk closure, leaving five of its
                ; labels looking like unresolved main references. sub/fatprim.asm
                ; uses this form for the same file.
                include "basic/fat-prim-body.inc"
                ; --- fat_delete, for the KILL loop below ----------------
                ; D-KILLLOCAL (disk/docs/spec-diskcode-eviction.md §6.6ay).
                ; The SAME shared body sub/fatprim.asm includes; it is a
                ; separate file only to preserve main's original byte order
                ; (see its header). Its six callees -- fat_mount, fat_find,
                ; fat_next_cluster, fat_write_fat_entry, read_sector,
                ; fatprim_write_sector -- are all in the block above, so this
                ; costs no marshalling either.
                include "basic/fat-delete-body.inc"

                ; --- the FAT STREAM layer, the primitives' caller ----
                ; D-DPLPORT (spec-diskcode-eviction.md §6.6b). Option 2
                ; brought the PRIMITIVE body here; the tokenised LOAD loop
                ; calls `fat_io_getbyte` ONCE PER BYTE, and §6.2c measured
                ; that an inter-slot crossing per byte costs 1.72x the
                ; whole load. So the stream layer is assembled here too --
                ; same file, same one source, second ROM.
                ; ⚠️ It names FAT_DBUF, never FSECTOR_BUF: this ROM fills
                ; $E2A0 while basic-resident-abi.inc binds FSECTOR_BUF to
                ; $E5C0, so the old spelling assembled clean and read a
                ; buffer nobody filled (§6.6c). [D-BUFMERGE, 2026-09-24: the
                ; two are now ONE address; the neutral name stays.] Its 6 bytes of cursor state
                ; are FREAD_OFF/FREAD_LEFT, aliased onto the RDBLK scratch
                ; in init.asm (§6.6f).
                include "basic/fatio-body.inc"
                ; --- the WRITE side, for step 12's hk_dpsave ----------------
                ; D-SAVEPORT. The same four bodies the SUB-ROM save tenant
                ; includes, in the same order, byte-identical: the sequential
                ; write cursor, then the helpers over it, then SAVE's engine.
                ; Beside fat-prim-body.inc above, fat_mount / fat_dir_create /
                ; fat_flush_data_sector / fat_dir_update are IN-PAGE calls here
                ; exactly as they are in the tenant -- which is the whole reason
                ; the move costs no marshalling.
                include "basic/fatiocreate-body.inc" ; fat_io_create
                include "basic/fatiow-body.inc"      ; fat_io_putbyte / fat_io_close
                include "basic/sv-diskwr.inc"        ; disk_write_begin/putbyte/
                                                     ; putword/write_end
                include "basic/sv-savdisk.inc"       ; sav_disk_write .. sav_data

; --- hk_dpsave: the tokenised SAVE write engine, in the disk ROM ------------
; D-SAVEPORT, step 12 of spec-diskcode-eviction.md §6.2, under the same ruling
; as step 9: *"we do as the reference does"*. Reached through the SAME claimed
; cell as LOAD with FOPEN_SEL = FOPEN_SEL_SAVE ($53).
;
; 🎯 WHY THIS IS A FAITHFULNESS MOVE AND NOT A CARVE. The body was ALREADY
; evicted from main page 1 -- `do_save` used to end `jp sv_tenant`, running
; `sav_disk_write` in the SUB-ROM (SUBROM_IDX_SAVE). So this frees no main byte.
; What it buys is §0.0's point (3): before it, `do_save` reached no hook at all,
; so a machine with a FOREIGN disk ROM still saved through OUR engine. Now the
; cell decides, and a cartridge that claims $FE5D gets the verb.
;
; 🔴 THE BODY IS THE SAME SOURCE, NOT A COPY. `basic/sv-savdisk.inc` and the
; helpers below it are included byte-identically by main, sub and disk; the
; names they spell resolve in all three because the four they needed from main
; (PRGEND, DSV_PTR, DSV_END, DISKSLOT_OK) are published through the GENERATED
; basic-resident-abi.inc. Forking the body for a third ROM was the alternative
; and it is exactly what that generator exists to avoid.
;
;   in   FOPEN_SEL = FOPEN_SEL_SAVE; DISK_FCB_NAME = the 8.3 name main parsed
;   out  CF = 1 claimed; DISKOP_STATUS = 0 written / 3 mount, disk-full or I-O
; 🆕 2026-10-19 (D-ROMSIZE step 1): BSAVE to disk shares this prologue and unwind.
; Its engine (basic/sv-bsvdisk.inc) sits in the hole after the pinned $50E0 entry
; -- this region (to $75A5) had 45 B -- and hk_dpbsave there enters at hkds_go
; with HL = bsv_open; SAVE loads HL = sav_disk_write here. hkds_run's `jp (hl)`
; replaced its `jp sav_disk_write`.
hk_dpsave:
                ld      hl,sav_disk_write   ; the engine hkds_run jumps to
hkds_go:                                    ; hk_dpbsave enters here, HL = bsv_open
                ei                          ; D-HOOKDI: the hook arrives DI (CALSLT),
                                            ; and the whole save follows
                call    dc_ok               ; D-DISKERR: no DSKIO failure pending
                ld      (DISKOP_STATUS),a   ; assume written; sv_load_error flips it
                call    hkds_run            ; sv_load_error's `ret` lands HERE, from
                                            ; any depth (D-DISKFULL, below)
                ld      a,(DISKOP_STATUS)   ; D-ERRKEEP2: out through the shared
                jp      hk_claim_status     ; tail, so a 68 survives an open file
; (sited here, beside its unwind point, since D-SAVEFULLSTAMP grew the engine
; above past the shared `disk_write_end`'s `jr c,sv_load_error` reach)
sv_load_error:
                ld      a,3                 ; mount / disk full / write / I-O
                ld      (DISKOP_STATUS),a
                ld      sp,(DPSAVE_SP)      ; D-DISKFULL: unwind to hk_dpsave, from
                ret                         ; whatever depth the failure was found at

; sv_load_error -- the disk-local reporter, rebound exactly as the sub-ROM
; tenant rebinds it. Resident it is a zero-byte EQU onto `load_error`, which
; PRINTS; here it must not print, because main's `disk_error` reports ONCE from
; the status this leaves behind -- the same contract step 9's arm already uses.
; No TAPIOF: a disk SAVE never armed the tape.



; --- hk_dpload: the tokenised LOAD loop, in the disk ROM ---------------------
; D-DPLMOVE. Step 9 of disk/docs/spec-diskcode-eviction.md §6.2, unblocked by
; Joost's ruling in §6.6m: the hook is the cell the REFERENCE uses ($FE5D,
; H_FOPEN), and the verb comes from a SELECTOR.
;
;   in   FOPEN_SEL = FOPEN_SEL_LOAD; DISK_FCB_NAME = the 8.3 name main parsed
;   out  CF = 1 claimed; DISKOP_STATUS = 0 loaded / 1 not found / 2 not
;        tokenised (main's ASCII path takes it) / 3 mount or I-O / 4 out of
;        memory.  CF = 0 = "not my selector" -- main carries on as if unhooked.
;
; THE CODE COMES BACK IN RAM, NOT IN A. §6.6h designed this hook as "CF=1 and
; A = a code"; this answers through DISKOP_STATUS instead, because that is what
; every hook already in hook_tab does -- hk_files, hk_kill and hk_copy all put
; their disposition there and main decodes it. CF still rides the CALLF return,
; which chan_gate has always relied on.
; ⚠️ HONESTY ABOUT WHY THIS CHANGED: it was my first guess at §6.6o's red
; `l.load` row and it was WRONG -- the row stayed red. The real cause was that
; disk.rom never wrote DISKOP_ERR at all. This is kept because consistency with
; the other four hooks is worth having, NOT because it fixed anything; a comment
; claiming otherwise would be the same class of unverified claim §6.6l is about.
;
; 🎯 WHY THE LOOP AND NOT JUST THE OPEN. §6.2c MEASURED the alternative: leaving
; the byte loop in main and reaching the stream across the slot costs one
; inter-slot crossing PER BYTE, 1.72x the whole load. `fat_io_getbyte` resolves
; LOCALLY here (the stream layer is included above), so every byte of a 14 KB
; program is an in-page call.
;
; 🔴 NO CALL-BACKS, AND THAT IS A PROPERTY TO KEEP. The body reaches main only
; through RAM -- CLPTR/CLINK/TXTBASE/TXTMAX out of the GENERATED
; basic-resident-abi.inc, so a repack that moves the text ceiling cannot leave
; the bounds check reading the old one. Every decision main has to make it makes
; from A, on its own side. If an arm here ever needs `calbak`, re-read
; FOPEN_SEL's mutual-exclusion note in disk/equates.inc first.
hk_dpload:
                ld      a,(FOPEN_SEL)
                cp      FOPEN_SEL_SAVE
                jr      z,hk_dpsave         ; step 12 (D-SAVEPORT)
                cp      FOPEN_SEL_BSAVE
                jp      z,hk_dpbsave        ; BSAVE to disk (2026-10-19) -- far: in
                                            ; the hole after $50E0, with its engine
                cp      FOPEN_SEL_BLOAD
                jp      z,hk_dpbload        ; BLOAD from disk (2026-10-19) -- far:
                                            ; beside hk_dpbsave, same hole
                cp      FOPEN_SEL_AOPEN
                jp      z,hk_aopen          ; step 11 (D-MERGEPORT) -- far: D-SAVEFULLSTAMP moved it
                cp      FOPEN_SEL_GETB
                jp      z,hk_agetb          ; step 11, once per BYTE -- far, likewise
                cp      FOPEN_SEL_OCHK
                jp      z,hk_ochk           ; D-OPENSAME: OPEN's same-file check
                cp      FOPEN_SEL_MAKE
                jp      z,hk_fmake          ; S10.B: OPEN FOR OUTPUT
                cp      FOPEN_SEL_APND
                jp      z,hk_fapp           ; S10.B increment 2: OPEN FOR APPEND
                cp      FOPEN_SEL_RAND
                jp      z,hk_frnd           ; S10.D: OPEN RANDOM
                cp      FOPEN_SEL_INP
                jp      z,hk_finp           ; S10.C: OPEN FOR INPUT (disk/fat.asm)
                cp      FOPEN_SEL_AUTO
                jp      z,hk_auto           ; AUTOEXEC.BAS's boot probe (2026-10-19)
                cp      FOPEN_SEL_LOAD
                ret     nz                  ; CF=0: not mine. Step 10 (OPEN) adds
                                            ; its arm right here.
                ei                          ; D-LOADDI: the hook arrives through
                                            ; CALSLT, which returns DI (as at
                                            ; hk_dpopen's calbak), and the driver
                                            ; keeps the CALLER's state per sector
                                            ; (fdc_di_save) -- so the WHOLE load ran
                                            ; masked: TIME stood still for 6.9 s,
                                            ; where the CF-3300's runs between
                                            ; sectors (scratchpad/loadclock_run.out)
                ; mount and find SEPARATELY: their two carries are what tells
                ; `file not found` from a mount/I-O fault, which is the whole
                ; reason fatio-body.inc carries the zero-byte `fat_io_find`
                ; label (D-BLNF). DISKOP_OP is not read on this path -- and it
                ; could not be, it is carrying the selector.
                call    fat_mount
                jr      c,hdl_io            ; 3: mount / I-O (`jr` since D-DSKCHG: the loop
                                            ; body that kept it `jp` moved out, D-LOADDIRECT)
                call    fat_io_find
                jr      c,hdl_nf            ; 1: not found
                call    f0_fill             ; FCB #0, as the CF-3300 (D-COPYSLOW S6b)
                ; seed the store cursor. ⚠️ HOISTED ABOVE THE MARKER READ for
                ; D-TRUNCLOAD's reason, unchanged by the move: an EOF on the
                ; very first byte (a ZERO-BYTE file) must commit an EMPTY
                ; program like every other EOF here, and cannot with CLPTR
                ; unset. Seeded AFTER the open, exactly where main seeded it,
                ; so a failed load leaves these cells as untouched as before.
                ld      hl,(TXTTAB)         ; D-TXTTAB: at the base as it stands
                ld      (CLPTR),hl
                ld      hl,0                ; D-LOADBASE: A_0 (the SAVING machine's
                ld      (CLINK),hl          ; base) is unknown: 0 = scan line 1
                                            ; (D-LOADFAT's FAT read cache -- FAT_DEFER bit 7,
                                            ; FAT_FCACHE -- went with D-COPYSLOW step 3 S1:
                                            ; the mount read the FAT into the RAM image)
                ; first byte selects the format: $FF = tokenised.
                call    fat_io_getbyte
                jr      c,hdl_ok            ; D-TRUNCLOAD: EOF here is an empty
                                            ; program, not an error
                cp      BASIC_DISK_ID
                jr      nz,hdl_ascii        ; 2: main re-opens and tokenises
                jp      hdl_direct          ; D-LOADDIRECT (disk/runtime.asm): the
                                            ; whole file in place; main walks it
; 🗑️ D-LOADDIRECT (2026-11-07): THE BYTE STREAM IS GONE. hdl_line / hdl_len /
; hdl_body / hdl_get_store parsed the file a byte at a time through
; fat_io_getbyte, with D-LOADRUN's hdl_run (disk/runtime.asm) and D-LOADBASE's
; hdl_scan (disk/driver.asm) beside them; hdl_direct + the walk (sub/loadwalk.asm) apply the same
; rules to the file read in place.
hdl_ok:                                     ; D-DISKCARVE (2026-12-02): each answer skips the next
                xor     a                   ; 0: loaded              `ld a,n` with `db $01` (ld bc,nn:
                db      $01                 ;                        BC is dead here), 3 B
hdl_nf:
                ld      a,1                 ; 1: file not found
                db      $01
hdl_ascii:
                ld      a,2                 ; 2: not tokenised
                db      $01
hdl_io:
                ld      a,3                 ; 3: mount / I-O
; hdl_answer: the ONE exit. DISKOP_STATUS carries the code across the hook
; return -- see the header for why it is not A -- and CF=1 says "claimed".
hdl_answer:
                ld      (DISKOP_STATUS),a
                ; 🔴 DISARM THE SELECTOR ON THE WAY OUT. The cell is shared and
                ; $FE5D is reached by callers that are not this verb (§6.6p);
                ; leaving it armed means the NEXT such call falls through into a
                ; FAT mount. Cleared here rather than in main because the side
                ; that CONSUMED the selector is the side that should retire it,
                ; and a main-side clear leaves a window between the two.
                ; 0 is DISKOP_OP's own idle value, and is not the magic.
                xor     a
                ld      (FOPEN_SEL),a
                scf
                ret





