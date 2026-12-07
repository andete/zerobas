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
                jp      init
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
                jp      hdl_direct          ; the whole file in place (disk/runtime.asm); main walks it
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





