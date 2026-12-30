; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm (build with `pasmo -I disk`).
; The page-0 MSX-DOS environment. lay_page0_env writes a JP vector into each
; page-0 cell listed in p0_env_tab (kernel.asm): the inter-slot entries $000C,
; $0014, $001C, $0024, $0030 and the interrupt vector $0038. The slot entries
; point at the page-3 bridges whose templates (br1_tmpl: RDSLT / WRSLT /
; CALSLT / ENASLT) live here; the interrupt vector points at the int_h_hiram
; template in runtime.asm. install_dos_env (runtime.asm) copies the templates
; into RAM first.
; Also here: srd_load (sequential-read sector load), din_fetch, wzp_seed, hkn_up,
; wrblk_off24, the $41EF CPMVER entry and gtime_body.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See zerobas's disk/PROVENANCE.md.

; --- step 6: the page-0 MSX-DOS environment (provider-oracle-scope.md §8.4/§8.6)
; With RAM switched into page 0 the page-0 BIOS ROM is gone, so the standard
; inter-slot primitives ($000C RDSLT, $0014 WRSLT, $001C CALSLT, $0024 ENASLT,
; $0030 CALLF) and the maskable-interrupt vector ($0038) no longer exist.
; lay_page0_env writes a JP-vector table into those cells pointing at our own
; handlers. None may live in page 1: MSX-DOS runs programs with RAM there, and
; $0038 fires asynchronously, including after COMMAND.COM reclaims page 1 as the
; TPA. So all of them are page-3 RAM code copied from templates by
; install_dos_env: the slot entries are the bridges described at br1_tmpl below,
; and $0038 points at the INT_H_HIRAM handler.
;
; CLEAN-ROOM: the vector shape is the documented MSX inter-slot layout (MSX2 TH
; ch.2; the §8.6 black-box trace confirmed live cells $000C/$001C/$0024/$0030/
; $0038 in the working boot's page 0). The targets are our own RAM-resident code.
;
; Each bridge pages the main BIOS into page 0 and enters the BIOS's own RDSLT /
; WRSLT / CALSLT / ENASLT / CALLF with the caller's registers, so a slot argument
; is honoured as on a stock machine.
lay_page0_env:
                ; Install the maskable-interrupt handler into always-mapped high RAM
                ; ($DDAE) before pointing $0038 at it, so the first interrupt after the
                ; COMMAND.COM handoff (page 1 -> RAM) has a live handler (tier2-a3-spec.md).
                ; Interrupts are off; page 1 (LDIR source) is mapped; page 3 (dest) is RAM.
                ; Clobbers A/BC/DE/HL like the loop below. Also installs the slot bridges
                ; and the $F368 table (install_dos_env, kernel.asm).
                call    install_dos_env
                call    dos_top             ; what $4030 answers MSX-DOS: under the reserved top, which a program may have lowered,
                ld      de, GETWRK_AREA - DOS_RESV_TOP  ; as on the references. Evidence: evidence/ctrltop_ref.out.
                add     hl, de
                ld      (CLAIM_D), hl
                ld      hl, p0_env_tab
lpe_loop:
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                ld      a, d
                or      e
                ret     z               ; cell 0 -> table end
                ld      a, $C3          ; JP opcode
                ld      (de), a
                inc     de
                call    ldi2            ; the target
                jr      lpe_loop
; brk_go: a Ctrl-C break under MSX-DOS (cc_break, disk/runtime.asm): BREAKV's handler, entered as the CF-3300
; enters it: every page RAM, interrupts off, nothing printed yet. The handler echoes `^C` through $535D (ctl_echo,
; disk/kernel-console.asm) and ends the program itself: the warm start, or in a batch "Terminate batch file (Y/N)?"
; (N ends the program and keeps the batch). It never returned on the CF-3300; one that does gets the warm boot.
; Evidence: evidence/AE_breakctx.out.
brk_go:
                ld      hl, (BREAKV)
                call    vec_call
                rst     $00                 ; page 0 is RAM under MSX-DOS: the warm boot
vec_call:
                call    hl_word
; bdd_call -- bdos_dskio's call into MSX-DOS's disk-error handler, entered as on the references (every page RAM; the
; handler's own BDOS calls may switch page 1 through $F368 / $F36B and leave it on RAM): $F36B puts page 1 on RAM and
; returns into the handler, whose RET goes to $F368, which puts the disk ROM back and returns to the caller. Both are
; register-transparent (wa_seg_*_tmpl), so A, BC, DE and HL = the handler reach it and C comes back.
; Evidence: evidence/DSKERR_ownhandler.out (an MSX-DOS whose handler prints through $F368 / our console entries).
bdd_call:
                push    hl
                ld      hl, $F368
                ex      (sp), hl            ; the handler's RET: page 1 back to the disk ROM
                push    hl                  ; $F36B's RET: into the handler
                jp      $F36B
; p0_env_tab (cell, handler pairs; terminated by a 0 cell) lives in kernel.asm. DE above is
; the page-0 cell address. The BDOS $0C CPMVER page-1 entry at $41EF is called directly by
; the shared kernel, so it must not fall into the table's terminator or a veneer
; (docs/tier2-m22-cpmver-spec.md §4.1).
; vec_call -- HL = a handler vector's cell (DISKVE's or BREAKV's): its handler through bdd_call below, HL = the
; handler and DE = the cell + 1, the registers the CF-3300 enters both handlers with. Clobbers DE, HL.
; dbuf_hold -- the sector DE, written into FAT_DBUF, is held there unwritten: the buffer's header names it (the
; tag, the drive) and DBUF_HELD := 1, as the CF-3300 (evidence/WSEQHELD_cf.out). Out: Cy = 0; A trashed.
dbuf_hold:
                call    srd_tag
                ld      a, (DSK_CURDRV)
                ld      (DBUF_DRV), a
                ld      a, 1
                ld      (DBUF_HELD), a
                or      a
                ret
; fmt_sec -- one sector of the track: sync, the ID mark ($F5 writes A1), C H R (set per
; track by fmt_track) N = 2, the CRC ($F7), gap 2, sync, the data mark, 512 fill bytes, the
; CRC, gap 3. 14 runs; read by address (dskfmt_body).
fmt_sec:
                db      12, $00, 3, $F5, 1, $FE, 3, $00, 1, $02, 1, $F7, 22, $4E
                db      12, $00, 3, $F5, 1, $FB, 0, $40, 0, $40, 1, $F7, 80, $4E  ; data fill $40: the CF-3300's
set_rr:
                ld      (ix+33), l
                ld      (ix+34), h
                ret
; bdos_open ($0F) -- open the file named in the FCB (bdos_tab's row).
;   in:  DE = FCB pointer
;   out: A = $00 opened / $FF not found or I/O error (MSX2 TH, BDOS conventions)
; The FCB is filled as the kernel's FOPEN fills it -- +14..31, size, first cluster, the
; cluster cache, +24 / +25 -- so the kernel's random and block bodies work on a file opened
; from BASIC, as on the CF-3300. IX is clobbered. The body is fopen_fill_body (fat.asm).

; bdos_seqread ($14) — read the next 128-byte record into the DTA (BDOS_DTA).
; The stream is bounded by the true file size: the final partial record is delivered whole,
; n real bytes followed by zeros, with code $00; EOF ($01) comes on the NEXT read.
;   out: A = $00 record delivered / $01 end-of-file (MSX2 TH, BDOS conventions)
; Partial-record zero-fill: observed on real MSX-DOS 1.03 as a black box, on a 1500-byte
; file: the last record is 92 real bytes + 36 bytes of $00 (with the DTA pre-filled with $FF
; the tail still returns $00, so MSX-DOS zero-fills), code $00; the following read returns
; $01. The CP/M FCB sequential-I/O record model (MSX2 TH) supplies the record framing.
lr_stk:
                ld      de, (STKTOP)
                push    de
                call    lr_abs
                pop     hl
                ld      de, (STKTOP)
stk_move:
                or      a
                sbc     hl, sp
                ld      b, h
                ld      c, l
                ld      a, b
                or      a
                ret     nz
                ex      de, hl
                sbc     hl, bc
                ex      de, hl
                ld      hl, 0
                add     hl, sp
                ex      de, hl
                ld      sp, hl
                ex      de, hl
                ldir
                ret
; img_inval -- the image may not be this disk's FAT any more: IMG_ST := 0, so the next fat_mount loads in full
; and mnt_if (WRBLK / RDBLK) mounts again. IMG_ST only, not the geometry cells: Disk BASIC's output channel
; (hk_chout / hk_chclose -> dout_write) mounts once at OPEN and uses them at every later PRINT# / CLOSE
; without a test. Called at every swap prompt (dsel_bdos), by FORMAT (dskfmt_body), WRABS
; (wrabs_body), DSKO$ (hk_dsk) and a write through the $4010 entry (dskio_ext). (bdos_dskio's failed transfer
; and mnt_keep's full mount clear bit 0 inline, keeping a dirty image.)
; A dirty image is written back first (img_flush), while its disk is still in the drive, and then dropped
; whatever the write-back answered. A failed write-back leaves its code pending (DISKOP_ERR; DISKVE's
; Retry / Ignore / Abort under MSX-DOS) and the FAT on disk as it was; nothing here returns it (no caller
; has an error path at these points).
;   out: A = 0, Cy = 0. Keeps BC, DE, HL, IX.
img_inval:
                push    hl
                push    de
                push    bc
                push    ix
                call    img_flush
                pop     ix
                pop     bc
                pop     de
                pop     hl
img_none:
                xor     a
                ld      (IMG_ST), a
                ret
; rr_set -- the row's random record := A: the byte the next RDBLK reads first.
rr_set:
                ld      (ix+33),a
                xor     a
                ld      (ix+34),a
                ld      (ix+35),a
                ld      (ix+36),a
                ret
; fwr_sec -- DE = the absolute sector of the write cursor (FAT_CURCLUS / FAT_CLUSSEC); falls into
; clus_sec. Also entered by ffds_haveclus (basic/fat-prim-body.inc, disk.rom).
fwr_sec:
                ld      hl, (FAT_CURCLUS)
                ld      a, (FAT_CLUSSEC)
; clus_sec -- DE = the absolute sector of sector A of cluster HL:
; FIRSTDATA + (cluster - 2) * secPerClus + A. Clobbers A, B, HL.
clus_sec:
                dec     hl
                dec     hl
                ex      de, hl              ; DE = cluster - 2 (1 gives -1: the two sectors before the first)
                ld      l, a
                ld      h, 0                ; HL = the sector in the cluster
                call    spc_a
                ld      b, a
cs_mul:
                add     hl, de
                djnz    cs_mul              ; + (cluster - 2) * secPerClus
                ld      e, DPB_FIRREC
                call    dpb_w
                add     hl, de
                ex      de, hl
                or      a                   ; Cy = 0 (cluster 1 passes through -1)
                ret

; choice — CHOICE, the format menu. Contract: disk/docs/bios/CHOICE.md. The text is choice_txt
; (kernel-date.asm), the CF-3300's as a program is handed it (oracle): 82 bytes, CR LF first,
; ",double track" with no space, CR LF CR LF last.
choice:
                ld      hl, choice_txt
                ret
; fmt_err: the motor off, A / F kept (FORMAT's error exit).
fmt_err:
                push    af
                call    mtoff
                pop     af
                ret
; $5454 is the canonical BDOS $06 DIRIO entry (BDOS $02 CONOUT comes in at $53A7). Output through it is raw: the
; console column ($F237) is left alone whatever C and $F306 hold, for the DOS's DIRIO calls and for direct callers
; such as the early sign-on alike (evidence/C54_run.out). Output through conout_body gets the console checks, the
; printer echo, TAB expansion and the column count.
; The caller's AF is pushed first, before anything touches flags: callers rely on their entry
; flags surviving the call (the kernel path tests them for line-wrap bookkeeping).
; dirio54 -- the $5454 entry: E = $FF reads a key (or 0) without waiting, echo or a ^C check, for every
; caller and whatever C holds, as on the references; any other E is written raw (conout_dirio_out).
; BDOS $02 at $53A7 still prints $FF.
; Evidence: evidence/DIRIO54_run.out.
c54_in:
                pop     af
; DIRIO's input. Non-blocking read: CHSNS ($009C); if a key is queued, CHGET ($009F) it (no echo, per the
; published DIRIO contract) and return A=char; else A=$00. B/C/D/E survive (§5.3); HL is
; overwritten by the kernel's own exit mirror regardless (§5.2).
; CLEAN-ROOM: published DIRIO contract (map.grauw.nl) + CHSNS ($009C, the same
; documented MSX BIOS class as CHGET/CHPUT already used here); no oracle bytes.
                call    const_body          ; a waiting key into an empty hold; A = 0, Z: none held
                ret     z
                                            ; the held key, the hold emptied
; hold_get -- the console's held key (const_body, disk/runtime.asm): Z: A = the key, the hold emptied; NZ: none
; held (A clobbered). Other registers kept.
hold_get:
                ld      a, (HOLD_F)
                inc     a                   ; $FF -> 0
                ret     nz
                ld      (HOLD_F), a
                ld      a, (HOLD_K)
                ret
                ds      $41EF - $, $00      ; pad
k_41EF:                                     ; $41EF: BDOS $0C CPMVER canonical entry
; cpmver_body -- BDOS $0C CPMVER. Entered only by `jp` from the BDOS dispatch.
cpmver_body:
                ld      a, $22
                ld      b, 0
                ret
; drv_1 -- drv_ff's twin (disk/kernel-console.asm) for the calls that read or write a record (fcb_ix): A = 1.
drv_1:
                call    drv_chk
                ret     nc
                pop     hl
drv_one:
                pop     hl
                ld      a, 1
                ret
                ds      $41FD - $, $00      ; anchor the canonical address
                ret                         ; $41FD: a COMMAND.COM-load kernel entry, no body: returns at once

; --- D-TPAP1 (2026-10-23): THE PAGE-0 INTER-SLOT ENTRIES, BRIDGED TO THE MAIN BIOS ---
; CLEAN-ROOM: the entry addresses and their register contract are MSX2 TH ch.2; the
; CF-3300 is a black-box oracle (our own .COM, slot state and answers); own code.
; MSX-DOS runs a program with RAM in page 1 (the CF-3300: slot 3's subslots $00 at
; the program's first instruction), so the $000C / $0014 / $001C / $0024 / $0030
; entries cannot live in this ROM. Each is a stub in page-3 RAM that pages the main
; BIOS into page 0 and enters the BIOS's own RDSLT / WRSLT / CALSLT / ENASLT / CALLF
; with the caller's registers; br_back puts page 0 back. ENASLT of PAGE 0 is done
; here (br_p0in): the BIOS cannot switch the page it runs in. Their templates and the
; interrupt handler's are one block (int_h_hiram_tmpl, runtime.asm), copied to
; INT_H_HIRAM by install_dos_env. Measured
; on the CF-3300 as a black box: it runs all five from the TPA.
; Where each part of the block lands in RAM. All here, above every
; use: pasmo 0.5.3 assembles a use of a label-derived equ above its own line as 0
; (tools/check_alias_order.py).
; Evidence: probes/disk/p1vec.asm.
BR_MAININ       equ     INT_H_HIRAM + (br_mainin_tmpl - int_h_hiram_tmpl)
BR_P0IN         equ     INT_H_HIRAM + (br_p0in_tmpl - int_h_hiram_tmpl)
BR_P0OUT        equ     INT_H_HIRAM + (br_p0out_tmpl - int_h_hiram_tmpl)
BR_PNIN         equ     INT_H_HIRAM + (br_pnin_tmpl - int_h_hiram_tmpl)
BR_GO           equ     INT_H_HIRAM + (br_go_tmpl - int_h_hiram_tmpl)
BR_BACK         equ     INT_H_HIRAM + (br_back_tmpl - int_h_hiram_tmpl)
BR_BACK_DI      equ     INT_H_HIRAM + (br_back_di_tmpl - int_h_hiram_tmpl)
BR_RDSLT        equ     INT_H_HIRAM + (br_rdslt_tmpl - int_h_hiram_tmpl)
BR_WRSLT        equ     INT_H_HIRAM + (br_wrslt_tmpl - int_h_hiram_tmpl)
BR_ENASLT       equ     INT_H_HIRAM + (br_enaslt_tmpl - int_h_hiram_tmpl)
BR_CALLF        equ     INT_H_HIRAM + (br_callf_tmpl - int_h_hiram_tmpl)
WA_SEG_ROM      equ     P1_BLIT + (wa_seg_rom_tmpl - p1_blit_tmpl)     ; NOT-A-CELL: the $F368 body, inside P1_BLIT's block
WA_SEG_RAM      equ     P1_BLIT + (wa_seg_ram_tmpl - p1_blit_tmpl)     ; NOT-A-CELL: the $F36B body, there too
BR_TGT          equ     INT_H_HIRAM + (br_call_tmpl - int_h_hiram_tmpl) + 1 ; the operand of br_go's call
; BR_CALS: the page-1 / page-2 CALSLT. The block ends inside our own DOS reservation (DOS_RESV_TOP $DF93).
BR_CALS         equ     INT_H_HIRAM + (br_cals_tmpl - int_h_hiram_tmpl)
BR_P12_JP       equ     INT_H_HIRAM + (br_p12_jp - int_h_hiram_tmpl)
BC_P12          equ     INT_H_HIRAM + (bcs_p12 - int_h_hiram_tmpl)
BC_FIELD        equ     INT_H_HIRAM + (bc_field_tmpl - int_h_hiram_tmpl)
BC_SLOT         equ     INT_H_HIRAM + (bc_slot_tmpl - int_h_hiram_tmpl)
RAM_TST         equ     INT_H_HIRAM + (ram_tst_tmpl - int_h_hiram_tmpl)
BC_JPIX         equ     INT_H_HIRAM + (bc_jpix_tmpl - int_h_hiram_tmpl)
BC_TMP          equ     INT_H_HIRAM + (int_h_hiram_end - int_h_hiram_tmpl) ; behind the copy: written before it is read
; --- dos_go — the DOS-only cells + the step-7 "load the system" call ---
; Defaults the date-format cell $F30E to 0 (as stock's disk ROM, observed black-box; the cell
; below it is VERIFY's): COMMAND.COM reads $F30E at PC $CDA7 to format the boot date, and left $FF the
; date prints malformed and the prompt loops. (tier2-gdate-spec.md)
; Also zeroes the printer-echo cell $F23B: the main-BIOS RAM scan leaves it $FF, and
; COMMAND.COM's DIR line-end code then treats it as "a list device is attached" and echoes
; each line's CR/LF through BDOS $05 LSTOUT (2 extra calls per file). Stock zeroes it once in
; this boot phase (black-box write at $57BE, docs/archive/disk/tier2-m27-lstout-spec.md);
; COMMAND.COM's own save/restore keeps it 0 afterwards.
; dos_go is step 7 for INIT and CALL SYSTEM (hk_system, kernel-basent.asm): RAM into page 0, the page-0
; vectors and the $F368 table, IX = the drive-A DPB, then the boot call; a data disk returns and page 0 is
; the BIOS again (boot_back, the caller's). INIT clears the screen first (dos_clear_screen); the CF-3300 returns to MSX-DOS from
; CALL SYSTEM without clearing it. boot_callc marks BASENT_REQ for the call. The mark is DOS_TRY, not DOS_SIG: a boot code that
; cannot open MSXDOS.SYS jumps to $4022 from INSIDE this call, and $4022 must tell that apart
; from MSX-DOS's own `BASIC`. DOS_SIG is set when MSX-DOS really starts: MSXDOS.SYS calls
; $50A9 (w50a9_stub, kernel.asm), which no failing boot code does.
; Evidence: evidence/bootdate_run.out, evidence/callsystem_warm.out.
dos_go:
                di

; page0_ram_in -- page 0's RAM (RAMAD0) into page 0 with the bridges' own switch (br_p0in_tmpl, disk/runtime.asm),
; so the boot code/MSXDOS see RAM where the BIOS ROM was. Caller must DI (while page 0 is RAM the $0038 int vector
; is not the BIOS). page0_ram_out goes back. Clobbers A..L. (provider-oracle-scope.md §8.2)
                ld      hl, (RAMAD0)
                ld      a, h
                or      l
                add     a, a
                ret     m                   ; page 0 or 1 has no RAM (NO_RAM): no MSX-DOS
                ld      c, l
                call    br_p0in_tmpl
                call    lay_page0_env
                ld      ix,(DPBLIST)
dos_handoff_keep:
                xor     a
                ld      ($F23B), a          ; no printer echo
                ld      ($F237), a          ; the console's column: TAB expansion starts clean
                ld      ($F30E), a          ; the date format
                scf                         ; Cy = 1 -> step-7 "load the system" entry
                jp      boot_callc          ; a DOS disk JPs into MSXDOS.SYS (no return), a data disk returns to our caller
; rrnd_sector: recover the absolute logical sector number rrnd_position's seek loop last landed on
; (FAT_CLUSSEC - 1, FAT_CURCLUS as-is).
;   out: DE = absolute logical sector number; trashes AF, BC, HL
rrnd_sector:
                ld      a, (FAT_CLUSSEC)
                dec     a                   ; the seek loop's sector: FAT_CLUSSEC - 1
                ld      hl, (FAT_CURCLUS)
                jr      clus_sec            ; DE = the absolute sector
; dskio — DSKIO, the sector read / write (the $4010 entry and H.PHYD's target). Contract:
; disk/docs/bios/DSKIO.md; the MSX2 TH interface, PROVENANCE.md §FDC / §DSKIO interface. One
; physical drive: the drive number is not looked at; the media byte sets the seating (below).
dskio:
                push    iy                  ; the transfer's register base (dskio_route); the caller's back at the end
                push    ix
                push    af                  ; the frame: DF_DIR, and DF_IFF in A's place
                ; The media byte (C) decides the seating -- bit 0 two sides, bit 1 eight
                ; sectors a track -- as on both references, which read a single-sided disk
                ; past its first tracks. A C below $F8 is not a media ID: our own FAT layer
                ; passes 0 for the one in the selected drive's DPB (med_c), so two drives
                ; may hold disks of different formats.
                call    med_c
                push    hl                  ; DF_DEST
                push    de                  ; DF_LSEC
                push    bc                  ; DF_CNT, DF_MEDIA
                ld      ix, 0
                add     ix, sp
                ld      (ix+DF_IFF), 0      ; no interrupts to give back until fdc_di_save finds them on
                ; One setup for both directions; a zero count
                ; leaves by the loop head's own test.
                call    gate
                call    z, dio_own
                bit     0, (ix+DF_DIR)      ; the entry's Cy: the direction
                jr      nz, dskio_write
                ; --- read path ---
dskio_next:
                call    dskio_head      ; count 0: leaves DSKIO; else C/D/E = CHS, HL = dest
                call    dskio_route     ; IY; Cy: through FAT_MBUF
                jr      nc, dskio_rd
                ld      hl, (SECBUF)
                call    fdc_read_phys   ; into FAT_MBUF
                jr      c, dr_err
                ld      hl, (SECBUF)
                ld      e, (ix+DF_DEST)
                ld      d, (ix+DF_DEST+1)
                ld      bc, 512
                call    WA_BLOCK        ; to the buffer, page 1 RAM
                jr      dr_bump
