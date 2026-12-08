; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; layout_rebuild, the shared FAT engine bodies and tokenised SAVE / LOAD.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- layout_rebuild: HIMEM := HL, and MS-BASIC's layout under it ---
; Cells: MSX2 TH work-area map. Own code; the values are measured (oracle: scratchpad/AE_diskhost2_ref.out;
; docs/concepts/disk-rom-host.md item 2). The file area sits on top: FCB #1 at HIMEM - 265, FCB #0 at
; HIMEM - $212, the pointer table FILTAB = FCB #0 - 4 holding the two, NULBUF = FCB #0 + 9; then
; MEMSIZ = FILTAB - 2, STKTOP = MEMSIZ - 200, SAVSTK = STKTOP - 2. FRETOP is left alone (BASIC's next
; CLEAR sets it); MAXFILES is 1. The main ROM recomputes the same cells at its next clear_vars, so this
; only moves a foreign MS-BASIC host's layout.
; in:  HL = HIMEM - GETWRK_AREA. The HIMEM stored is HL + CLAIM_D (= GETWRK_AREA - N), so every claim
;      step lands N below the constant, as both references do (scratchpad/AE_wasize.md).
; out: DE = FCB #1. FCB #0's mode byte is 0: MS-BASIC's start-up closes a non-0 one
;      (scratchpad/AE_bootgap_vg.out). Clobbers F, BC, DE, HL; A is kept.
; CLEAN-ROOM: HIMEM and the MS-BASIC layout cells (MSX2 TH work area), measured as a black box.
; Evidence: scratchpad/hookdiff_probe.py.
layout_rebuild:
                ld      de, (CLAIM_D)
                add     hl, de              ; the HIMEM of this claim step, N below the constant
                ld      (HIMEM), hl
                ld      bc, 9               ; (B = 0: FCB #0's mode below)
                ld      de, -265
                add     hl, de              ; FCB #1
                push    hl
                add     hl, de              ; FCB #0 (HIMEM - $212)
                ld      (hl), b             ; mode := 0 (closed): the RAM's $FF fill reads as an open file
                push    hl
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

; --- sltwrk_pub: our SLTWRK entry, then INIT ---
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
; INIT: it does `ld a,(SCAN_SLOT)` immediately before loading IY/IX and calling
; CALSLT, and CALSLT passes AF through to the target — black-box confirmed: at
; our INIT entry A = $87 (slot 3-1) on every C-BIOS_MSX1_*_BASIC_DISK machine.
; So we read the slot byte from A as the FIRST thing INIT does, before anything
; clobbers it. COUPLING: this depends on the caller delivering the slot in A,
; which both the standard BIOS scan and basic/initext.asm do (the latter is our
; own code; the dependence is documented here and in disk/PROVENANCE.md §INIT).
;
; Sources: SYSTEM $F37D — MSX2 TH, work area; C-BIOS systemvars.asm. HPHYD $FFA7,
; CALLF/RST 30h idiom — disk/docs/expansion-protocol.md (CF-3300 black-box trace)
; + MSX2 TH §2. Slot-in-A INIT convention — MSX2 TH + CF-3300/own-scan oracle.
init:
                ; --- capture this ROM's slot byte (A on INIT entry; see header) ---
                ; Do this FIRST, before anything clobbers A.
                ld      (HOOK_SLOT), a      ; HOOK_SLOT = our slot byte (e.g. $87 = 3-1)

                ; --- install the hooks this ROM claims -------------------------
                ; Each is the standard 5-byte CALLF stub `F7 <slot> <lo> <hi> C9`
                ; (RST 30h ; slot ; addr-lo ; addr-hi ; RET -- MSX2 TH §2), written
                ; by the shared `install_hook` helper through the table-driven loop
                ; `install_basic_hooks` (disk/kernel.asm), which also makes the HIMEM
                ; claim. 🔴 The pad before the $41EF pin has shaped this code three
                ; times (D-MKHOOK: inline installs overran it and pasmo emitted an
                ; EMPTY image, which tools/pad_rom.py refuses): every hook is a
                ; 3-byte table row there, none is inline here. The table holds HPHYD
                ; (so a foreign MSX-BASIC / MSX-DOS host reaches our DSKIO), the
                ; BASIC-extension hooks, and H.RUNC (init_p2).
                ;
                ; 🏗️ D-DISKROMHOST step 2 (2026-11-24): INIT IS PHASE 1 ONLY -- the
                ; slot byte, the HIMEM claim and the hooks, nothing else -- and
                ; everything below `init_p2` runs from H.RUNC ($FECB), as a stock disk
                ; ROM does it (docs/concepts/disk-rom-host.md items 1-3: the INIT runs
                ; on the host's boot-scan stack INSIDE the RAM a disk ROM claims, with
                ; MS-BASIC's layout still there; the stock ROMs patch H.RUNC in INIT
                ; and boot MSX-DOS from inside the cold start's H.RUNC call). zerobas's
                ; main ROM calls H.RUNC once after its scan (basic/interp.asm), so
                ; the order on the DISK machine is the one it had: phase 2 before the
                ; banner, the DOS boot before BASIC.
; The raw-sector buffer cell (DSKBUF_PTR) points at FWBUF, not FSECTOR_BUF (main's file-data sector): otherwise, with a file
; open, DSKI$ would read a raw sector over the channel's staged data and DSKO$ would write the channel's data over whatever
; sector it is given (DSKO$ 0,0 wrote the open file's records over sector 0). This is the reference's own geometry: the
; CF-3300 answers the same cell with $EB95, its directory/raw sector buffer, disjoint from its file-data buffer at $ED95
; (scratchpad/refbuf_*.out); FWBUF is our directory/metadata buffer. Nothing pins the value: every probe and gate row
; reaches the buffer through `PEEK(&HF351)+256*PEEK(&HF352)`, the MSX idiom. The buffer stays volatile across a later disk
; operation (a re-stage may re-read the FAT through FWBUF), as the reference's raw buffer is across directory work.
install_basic_hooks:
                ; The claim is in two steps, as the stock disk ROMs make it, and each step rebuilds MS-BASIC's layout under the new HIMEM
                ; (layout_rebuild). Measured black box (scratchpad/diskhost2_ref.py -> AE_diskhost2_ref.out): the CF-3300's INIT
                ; lowers HIMEM $F380 -> $F195 (the VG-8020 + HBD-F1's $F196) and its H.RUNC handler to $DF93 (/ $DF94), and both rewrite
                ; MEMSIZ / STKTOP / SAVSTK / FILTAB + its table / NULBUF by MS-BASIC's rule at each step. This INIT step reserves our
                ; cells from INIT_HIMEM up (DRVA_DPB $F195 is the lowest); hrunc_h makes the second, to the CF-3300's $DE77 (CTRL held:
                ; $E48D), which keeps the engine table rows 1..FCH_CEIL reserved (asserted there). Every HIMEM is passed as an offset from
                ; GETWRK_AREA; layout_rebuild adds CLAIM_D (= GETWRK_AREA - N).
                ; set_ramad (the drive count, DRVINT $FB21, DSKIO's seating, the RAMAD / DRVTBL cells) runs here in phase 1 too: C-BIOS
                ; calls H.STKE before H.RUNC, and a cartridge whose INIT points H.STKE at its own code found DRVINT 0 / 0 (no disk) where
                ; the CF-3300's disk ROM under the same C-BIOS has 2 / $87 (scratchpad/stkedrv_before.out). init_p2 still calls it on
                ; the first H.RUNC.
                call    set_ramad
                ld      hl, INIT_HIMEM - GETWRK_AREA
                call    layout_rebuild
                ld      hl, FWBUF           ; publish the DSKI$/DSKO$ buffer at the
                ld      (DSKBUF_PTR), hl    ; cell the MSX idiom PEEKs (docs/spec-basic-dskio.md)
                xor     a                   ; no disk-error handler under BASIC:
                ld      (DISKVE + 1), a     ; bdos_dskio's key
                ld      hl, hook_tab
ibh_lp:
                ld      a, (hl)             ; the hook cell's index ((cell - HOOK_LO) / 5)
                inc     a
                ret     z                   ; $FF terminates the table
                dec     a
                inc     hl
                ld      e, (hl)             ; ...and ITS OWN handler: the table is
                inc     hl                  ; pairs, because MKS$/MKD$ answer with a
                ld      d, (hl)             ; real body while the rest only report
                inc     hl                  ; presence
                push    hl
                ld      l, a
                ld      h, 0
                ld      b, h
                ld      c, l
                add     hl, hl
                add     hl, hl
                add     hl, bc              ; x 5: the MSX hooks are 5 B apart
                ld      bc, HOOK_LO
                add     hl, bc              ; HL = the hook cell
                call    install_hook
                pop     hl
                jr      ibh_lp
; sw_put -- our SLTWRK page-1 entry := DE (A = our slot byte, F000SSPP). The decline at N > NMAX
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
; st_de -- (HL) := DE, HL += 1 (at D). sw_put's tail; other callers share it.
st_de:
                ld      (hl), e
                inc     hl
                ld      (hl), d
                ret

; The FAT12 engine: the same source files sub.rom assembles. disk/fat.asm keeps only the BDOS-specific
; half and the trampolines, which resolve to these labels by name.
                ; Include paths are repo-root relative, not "../basic/...": tools/check_tenant_closure.py
                ; resolves any path containing "/" from the repo root, so a "../" path would silently drop
                ; the body from the disk closure.
                include "basic/fat-prim-body.inc"
                ; --- fat_delete, for the KILL loop below ----------------
                ; (disk/docs/spec-diskcode-eviction.md §6.6ay) The same shared body sub/fatprim.asm
                ; includes. Its callees (fat_mount, fat_find, fat_next_cluster, fat_write_fat_entry,
                ; read_sector, fatprim_write_sector) are all in the block above.
                include "basic/fat-delete-body.inc"

                ; --- the FAT STREAM layer, the primitives' caller ----
                ; (spec-diskcode-eviction.md §6.2c) The tokenised LOAD loop calls fat_io_getbyte once per
                ; byte, and an inter-slot crossing per byte costs 1.72x the whole load, so the stream layer
                ; is assembled here too. It names FAT_DBUF, the buffer this ROM fills, never FSECTOR_BUF
                ; (§6.6c). Its 6 bytes of cursor state are FREAD_OFF/FREAD_LEFT, aliased onto the RDBLK
                ; scratch in init.asm (§6.6f).
                include "basic/fatio-body.inc"
                ; --- the WRITE side, for hk_dpsave ----------------
                ; The same four bodies the SUB-ROM save tenant includes, in the same order: the sequential
                ; write cursor, the helpers over it, then SAVE's engine. fat_mount / fat_dir_create /
                ; fat_flush_data_sector / fat_dir_update are in-page calls here, as in the tenant.
                include "basic/fatiocreate-body.inc" ; fat_io_create
                include "basic/fatiow-body.inc"      ; fat_io_putbyte / fat_io_close
                include "basic/sv-diskwr.inc"        ; disk_write_begin/putbyte/
                                                     ; putword/write_end
                include "basic/sv-savdisk.inc"       ; sav_disk_write .. sav_data

; --- hk_dpsave: the tokenised SAVE write engine, in the disk ROM ------------
; (spec-diskcode-eviction.md §6.2) Reached through the same claimed cell as LOAD with
; FOPEN_SEL = FOPEN_SEL_SAVE ($53), so a cartridge that claims $FE5D gets the verb. The body is the
; same source main, sub and disk include; the names it spells resolve in all three because PRGEND,
; DSV_PTR, DSV_END and DISKSLOT_OK come from the generated basic-resident-abi.inc.
;
;   in   FOPEN_SEL = FOPEN_SEL_SAVE; DISK_FCB_NAME = the 8.3 name main parsed
;   out  CF = 1 claimed; DISKOP_STATUS = 0 written / 3 mount, disk-full or I-O
; BSAVE to disk shares this prologue and unwind: hk_dpbsave enters at hkds_go with HL = bsv_open.
hk_dpsave:
                ld      hl,sav_disk_write   ; the engine hkds_run jumps to
hkds_go:                                    ; hk_dpbsave enters here, HL = bsv_open
                ei                          ; the hook arrives DI (CALSLT); the save runs unmasked
                call    dc_ok               ; no DSKIO failure pending
                ld      (DISKOP_STATUS),a   ; assume written; sv_load_error flips it
                call    hkds_run            ; sv_load_error's `ret` lands here, from any depth
                ld      a,(DISKOP_STATUS)
                jp      hk_claim_status     ; shared tail, so a 68 survives an open file
sv_load_error:
                ld      a,3                 ; mount / disk full / write / I-O
                ld      (DISKOP_STATUS),a
                ld      sp,(DPSAVE_SP)      ; unwind to hk_dpsave, from any depth
                ret

; sv_load_error -- the disk-local reporter, rebound as the sub-ROM tenant rebinds it. Resident it is a
; zero-byte EQU onto `load_error`, which prints; here it must not print, because main's `disk_error`
; reports once from the status this leaves. No TAPIOF: a disk SAVE never armed the tape.



; --- hk_dpload: the tokenised LOAD loop, in the disk ROM ---------------------
; (disk/docs/spec-diskcode-eviction.md §6.2, §6.6m) The hook is the cell the reference uses ($FE5D,
; H_FOPEN); the verb comes from a selector.
;
;   in   FOPEN_SEL = FOPEN_SEL_LOAD; DISK_FCB_NAME = the 8.3 name main parsed
;   out  CF = 1 claimed; DISKOP_STATUS = 0 loaded / 1 not found / 2 not
;        tokenised (main's ASCII path takes it) / 3 mount or I-O / 4 out of
;        memory.  CF = 0 = "not my selector" -- main carries on as if unhooked.
;
; The code comes back in DISKOP_STATUS, not A, as for every other hook in hook_tab (hk_files, hk_kill,
; hk_copy). CF rides the CALLF return, which chan_gate relies on.
;
; The loop lives here, not just the open: with the byte loop in main every byte crosses the slot, 1.72x the
; whole load (§6.2c). fat_io_getbyte resolves locally (the stream layer is included above).
;
; No call-backs: the body reaches main only through RAM (CLPTR/CLINK/TXTBASE/TXTMAX from the generated
; basic-resident-abi.inc, so a repack that moves the text ceiling cannot leave the bounds check stale).
; Every decision main has to make it makes from A, on its own side. If an arm here ever needs `calbak`,
; re-read FOPEN_SEL's mutual-exclusion note in disk/equates.inc first.
hk_dpload:
                ld      a,(FOPEN_SEL)
                cp      FOPEN_SEL_SAVE
                jr      z,hk_dpsave         ; SAVE
                cp      FOPEN_SEL_BSAVE
                jp      z,hk_dpbsave        ; BSAVE to disk
                cp      FOPEN_SEL_BLOAD
                jp      z,hk_dpbload        ; BLOAD from disk
                cp      FOPEN_SEL_AOPEN
                jp      z,hk_aopen          ; ASCII program file: open
                cp      FOPEN_SEL_GETB
                jp      z,hk_agetb          ; ASCII program file: one byte
                cp      FOPEN_SEL_OCHK
                jp      z,hk_ochk           ; OPEN's same-file check
                cp      FOPEN_SEL_MAKE
                jp      z,hk_fmake          ; OPEN FOR OUTPUT
                cp      FOPEN_SEL_APND
                jp      z,hk_fapp           ; OPEN FOR APPEND
                cp      FOPEN_SEL_RAND
                jp      z,hk_frnd           ; OPEN RANDOM
                cp      FOPEN_SEL_INP
                jp      z,hk_finp           ; OPEN FOR INPUT
                cp      FOPEN_SEL_AUTO
                jp      z,hk_auto           ; AUTOEXEC.BAS's boot probe
                cp      FOPEN_SEL_LOAD
                ret     nz                  ; CF=0: not mine
                ei                          ; the hook arrives DI (CALSLT) and the driver keeps the caller's state
                                            ; per sector (fdc_di_save): without this the whole load runs masked and
                                            ; TIME stands still, where the CF-3300 runs between sectors
                                            ; (scratchpad/loadclock_run.out)
                ; mount and find separately: their two carries tell `file not found` from a mount/I-O
                ; fault (fatio-body.inc carries the zero-byte `fat_io_find` label for this). DISKOP_OP is
                ; not read on this path: it carries the selector.
                call    fat_mount
                jr      c,hdl_io            ; 3: mount / I-O
                call    fat_io_find
                jr      c,hdl_nf            ; 1: not found
                call    f0_fill             ; FCB #0, as the CF-3300
                ; seed the store cursor before the marker read: an EOF on the very first byte (a zero-byte
                ; file) must commit an empty program, which needs CLPTR set. Seeded after the open, so a
                ; failed load leaves these cells untouched.
                ld      hl,(TXTTAB)         ; at the base as it stands
                ld      (CLPTR),hl
                ld      hl,0                ; CLINK := 0: the saving machine's base is unknown, scan from line 1
                ld      (CLINK),hl
                ; first byte selects the format: $FF = tokenised.
                call    fat_io_getbyte
                jr      c,hdl_ok            ; EOF here is an empty program, not an error
                cp      BASIC_DISK_ID
                jr      nz,hdl_ascii        ; 2: main re-opens and tokenises
                                            ; the whole file in place; main walks it
; hdl_direct -- D-LOADDIRECT (2026-11-07): LOAD the way the CF-3300 does. Its read
; commands land each FULL sector straight at its final address -- HL steps $200 a
; command, one command per sector -- and only the first sector (the $FF marker's)
; and the last partial one pass through a buffer (scratchpad/fdccmd_cf1107.out:
; the `82` / `8A` reads; the `A2` / `AA` run before them is its SAVE). Ours read
; every sector into FAT_DBUF and parsed it there. Read this way, ours misses a
; revolution 11 times in 28 sector gaps (scratchpad/fdccmd_direct.out); the
; CF-3300's LOAD misses 4 of 26.
; Entered with the marker read: FAT_DBUF holds the first sector, FREAD_OFF = 1,
; FREAD_LEFT = the bytes after the marker, CLPTR = TXTTAB, CLINK = 0.
; 🎯 THE SAME ANSWER AS THE STREAM, NOT A NEW READER. When the file ends at or
; below TXTMAX-3, none of hdl_line's TXTMAX tests can fire (the tightest is
; hdl_len's CLPTR < TXTMAX-4 with two link bytes already read), so the stream's
; outcome is a function of the bytes alone -- and the walk (main's, after the
; answer: sub/loadwalk.asm) applies the
; stream's own rules to the same bytes in place: link deltas, the first line (and
; a $FFFF delta) scanned to its $00 over tok_payload, every EOF a loaded program
; with CLPTR where the stream's last store left it. A file that does not fit takes
; hdl_line, unchanged. A read that fails is an EOF at that sector, as
; fat_io_getbyte's is. The only new write is the file's tail past its $0000
; link, into the free space below TXTMAX.
hdl_direct:
                ld      hl,(FREAD_LEFT+2)
                ld      a,h
                or      l
                jp      nz,hdl_oom          ; 64 KB or more
                ld      bc,(FREAD_LEFT)
                ld      hl,(CLPTR)
                add     hl,bc               ; the file's end in memory
                jp      c,hdl_oom
                ld      de,TXTMAX+1
                sbc     hl,de
                jp      nc,hdl_oom          ; past TXTMAX: out of memory, nothing read
                ; the first sector's rest: min(511, LEFT) from the buffer
                ld      hl,(FREAD_LEFT)
                ld      bc,511
                or      a
                sbc     hl,bc
                jr      nc,hd_rest
                add     hl,bc
                ld      b,h
                ld      c,l                 ; BC = LEFT, all of it
                ld      hl,0
hd_rest:        ld      (FREAD_LEFT),hl
                ld      hl,FAT_DBUF+1
                ld      de,(CLPTR)          ; DE = the destination, throughout
                ld      a,b
                or      c
                jp      z,hd_end            ; the marker alone: an empty program
                ldir
; ⚠️ ONE DSKIO A SECTOR, ON PURPOSE. D-LOADRUNS (2026-11-07) read each run of
; consecutive clusters with ONE multi-sector DSKIO -- built on a misreading: the
; "B counts down from $1B" it copied was the CF-3300's SAVE, and its LOAD's DSKIO
; count is not visible (BC holds $7FBC there). Measured on its own it was SLOWER
; here (14 KB 3.45 s against 3.07 one call a sector, with the key-scan fix in both, scratchpad/loadclock_keyskip.out / loadclock_ab_persec.out):
; our driver's own per-sector path between two sectors is no shorter than this
; call's, so the run only moved the FAT walk, it did not remove a miss. What made
; the misses was the ~3 ms keyboard-scan interrupt, fixed in C-BIOS (D-KEYSKIP).
hd_full:        ld      hl,(FREAD_LEFT)     ; every full sector: in place
                ld      a,h
                sub     2
                jp      c,hd_last
                ld      h,a                 ; (2026-12-03: sub's result, 1 B)
                ld      (FREAD_LEFT),hl
                push    de
                ex      de,hl
                call    frs_to
                pop     de
                jp      c,hd_end
                inc     d
                inc     d
                jr      hd_full
hdl_ok:                                     ; each answer skips the next `ld a,n` with `db $01` (ld bc,nn; BC is dead here)
                xor     a                   ; 0: loaded
                db      $01
hdl_nf:
                ld      a,1                 ; 1: file not found
                db      $01
hdl_ascii:
                ld      a,2                 ; 2: not tokenised
                db      $01
hdl_io:
                ld      a,3                 ; 3: mount / I-O
; hdl_answer: the one exit. DISKOP_STATUS carries the code across the hook return (not A);
; CF=1 says "claimed".
hdl_answer:
                ld      (DISKOP_STATUS),a
                ; Disarm the selector on the way out: the cell is shared and $FE5D is reached by callers
                ; that are not this verb (§6.6p), so leaving it armed sends the next such call into a FAT
                ; mount. Cleared here, not in main, so no window opens between consume and retire.
                xor     a
                ld      (FOPEN_SEL),a
                scf
                ret





