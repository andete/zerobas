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
; The ROM is laid out around pinned addresses, so the file also holds several
; small routines sited here for room: srd_load (sequential-read sector load),
; din_fetch, wzp_seed, hkn_up, wrblk_off24, ram_p1bits, the $41EF CPMVER entry
; and gtime_body.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- step 6: the page-0 MSX-DOS environment (provider-oracle-scope.md §8.4/§8.6)
; With RAM switched into page 0 the page-0 BIOS ROM is gone, so the standard
; inter-slot primitives the boot code + MSXDOS.SYS reach through ($000C RDSLT,
; $0014 WRSLT, $001C CALSLT, $0024 ENASLT, $0030 CALLF) and the maskable-interrupt
; vector ($0038) no longer exist. lay_page0_env writes a JP-vector table into
; those page-0 cells pointing at OUR OWN handlers. None of them may live in page 1:
; MSX-DOS runs programs with RAM there, and $0038 fires asynchronously, including
; after COMMAND.COM reclaims page 1 as the TPA. So all of them are page-3 RAM code,
; copied from templates by install_dos_env: the slot entries are the bridges
; described at br1_tmpl below, and $0038 points at the INT_H_HIRAM handler.
;
; CLEAN-ROOM: the vector SHAPE is the documented MSX inter-slot layout (MSX2 TH
; ch.2; the §8.6 black-box trace confirmed live cells $000C/$001C/$0024/$0030/
; $0038 in the working boot's page 0). The reference kernel's $DDxx targets are
; opaque and never read/replicated — our targets are our own RAM-resident code.
;
; Each bridge pages the main BIOS into page 0 and enters the BIOS's own RDSLT /
; WRSLT / CALSLT / ENASLT / CALLF with the caller's registers, so a slot argument
; is honoured as on a stock machine.
lay_page0_env:
                ; A-3: install the maskable-interrupt handler into ALWAYS-MAPPED high RAM
                ; ($DDAE) BEFORE pointing $0038 at it, so the first interrupt after the
                ; COMMAND.COM handoff (page 1 -> RAM) has a live handler instead of $FF
                ; (tier2-a3-spec.md). Interrupts are OFF here; page 1 (LDIR source) is
                ; mapped; page 3 (dest) is RAM. Clobbers A/BC/DE/HL like the loop below.
                ; D-TPAP1: and the slot bridges + the $F368 table (install_dos_env,
                ; kernel.asm) -- every DOS entry, every host.
                call    install_dos_env
                ld      hl, p0_env_tab
lpe_loop:
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl              ; DE = page-0 cell address
                ld      a, d
                or      e
                ret     z               ; cell 0 -> table end
                ld      a, $C3          ; JP opcode
                ld      (de), a
                inc     de
                ld      a, (hl)         ; target low
                ld      (de), a
                inc     hl
                inc     de
                ld      a, (hl)         ; target high
                ld      (de), a
                inc     hl
                jr      lpe_loop
; p0_env_tab (cell, handler pairs; terminated by a 0 cell) lives in kernel.asm.
; Moving it out freed $41D6..$41F2 (the table's own span + the
; $0030 entry's 3-byte `jp callf_body_body` veneer) to make room for the BDOS
; $0C CPMVER canonical page-1 entry at $41EF, which the shared kernel calls
; directly. Previously un-wired: the CALL landed on the table's own zero-
; terminator byte and NOP-slid into the CALLF veneer, which misparsed 3 kernel
; CODE bytes as a CALLF operand and warm-booted the machine by GTIME
; (docs/tier2-m22-cpmver-spec.md §4.1). Every entry is a label reference, so
; moving the table changes nothing about lay_page0_env's own loop.
; (srd_same -- D-SEQMIX3's "is SEQREAD's iterator there already?", BDOS_SEQREC = this
; record and FAT_FIRSTCLUS = this FCB's +26 -- went with D-COPYSLOW 2.4b-2 S2: SEQREAD
; keeps no iterator, and the test was unsound besides -- an FSIZE or SFIRST in between
; left FIRSTCLUS and SEQREC alone while overwriting SECTOR_BUF.)
; din_fetch -- A = an INPUT channel's next record byte, +6 moved onto it; at the record's last index (255, or
; (size - 1) mod 256 once the random record has reached the size: the file's last record) the next record is
; loaded first (din_fill, disk/fat.asm). CF = none (the end, a failed read). IX = the row. Clobbers BC, DE, HL.
; D-COPYSLOW step 1a slice 4: the CF-3300's +6, the INDEX of the last byte fetched; sited here for room.
din_fetch:
                call    rr_at_size          ; Z = the file's last record (kernel.asm)
                ld      c, 255
                jr      nz, dft_cmp
                ld      c, (ix+16)
                dec     c                   ; its last index: (size - 1) mod 256
dft_cmp:
                call    dout_pos
                ld      a, (hl)
                cp      c
                jr      z, dft_fill
                inc     a
                ld      (hl), a
                jr      dft_get
dft_fill:
                call    din_fill            ; the next record, +6 = 0
                ret     c
                xor     a                   ; index 0
dft_get:
                ld      e, a
                ld      d, 0
                call    rnd_rec             ; HL = the record (block+9)
                add     hl, de
                ld      a, (hl)
                or      a                   ; CF clear
                ret
; wzp_seed -- D-WRBLK0STALE (2026-12-02): the end of every WRBLK with HL = 0 (wrblk_zero_path,
; disk/kernel.asm), grow, hold or shrink: BDOS_WRFIRST := FAT_FIRSTCLUS (wrblk_set_wrfirst), and
; the FCB's cluster cache +28/+29 := that first cluster, +30/+31 := 0 -- what the VG-8020 + NMS 1200
; and the CF-3300 both leave (measured 2026-12-02). WRBLK_CURVALID := 0, so wrblk_fcb_keep, next,
; keeps its hands off +28..+31 (a grow's positioning set it). IX = the FCB. Clobbers A, HL.
wzp_seed:
                call    wrblk_set_wrfirst   ; HL = FAT_FIRSTCLUS
wzp_c28:                                    ; (an FCB's cluster cache := HL / 0 -- fopen's too, D-FOREIGNBASIC)
                call    set_c28
                xor     a
                ld      (ix+30), a
                ld      (ix+31), a
                ld      (WRBLK_CURVALID), a
                ret
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $75A5 pad's region), for the room in front of $75A5.
cc_ctlc:        db      "^C", 0             ; no CR LF: the warm-started COMMAND.COM starts its own line
                                            ; (with CR LF here: a blank row more than the CF-3300, dosctl3)
; cinl_echo -- conin_line_body's echo of a STORED key (E): a control key shows as caret + letter (^E, ^S:
; AE_bufinctl_keys.out under MSX-DOS; under Disk BASIC too since D-CTLOUTPUT (2), AE_f37dbufin2.out); TAB and
; printable keys as they are.
cinl_echo:
                ld      a, e
                cp      $20
                jr      nc, ce_out          ; D-DISKCARVE (2026-12-02): to the `jp` below, 2 B
                cp      $09
                jr      z, ce_out
                push    de                  ; (D-CTLOUTPUT (2): under Disk BASIC too -- the CF-3300 echoes
                ld      e, '^'              ; `^E` / `^S` there, AE_f37dbufin2.out; the DISKVE test is gone)
                call    conout_body
                pop     de
                ld      a, e
                add     a, $40
                ld      e, a
ce_out:
                jp      conout_body
; img_inval -- the image may not be this disk's FAT any more: IMG_ST := 0, so the next fat_mount loads in full
; and mnt_if (WRBLK / RDBLK) mounts again. IMG_ST only, not FAT_SECPERCLUS: Disk BASIC's output channel
; (hk_chout / hk_chclose -> dout_write) mounts once at OPEN and uses the geometry cells at every later
; PRINT# / CLOSE without a test -- a 0 there would make clus_sec's `djnz` run 256 times and write a wrong
; sector. Called at every swap prompt (dsl_prompt, dsel_bdos's DOS arm), by FORMAT (dskfmt_body), WRABS
; (wrabs_body), DSKO$ (hk_dsk) and a write through the $4010 entry (dskio_ext). (bdos_dskio's failed transfer
; and mnt_keep's full mount clear bit 0 inline, keeping a dirty image.)
; A dirty image is written back first (img_flush), while its disk is still in the drive, and then dropped
; whatever the write-back answered: the image is not the next disk's FAT. A failed write-back leaves its code
; pending (DISKOP_ERR; DISKVE's Retry / Ignore / Abort under MSX-DOS) and the FAT on disk as it was; nothing
; here returns it (no caller has an error path at these points).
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
                xor     a
                ld      (IMG_ST), a
                ret
; p1_patch -- install_p1blit's tail: P1_BLIT's flip operand := our page-1 bits XOR the RAM's
p1_patch:
                call    ram_p1bits
                ld      hl, HOOK_SLOT
                xor     (hl)
                and     $0C
                ld      (P1_BLIT + (pb_flip - p1_blit_tmpl) + 1), a
                ret
                ds      $41EF - $, $00      ; pad (frees the old table tail + callf_body jp)
k_41EF:                                     ; $41EF: BDOS $0C CPMVER canonical entry
; cpmver_body -- BDOS $0C CPMVER. Entered only by `jp` from the BDOS dispatch.
cpmver_body:
                ld      a, $22
                ld      b, 0
                ret
; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
; hkn_up: upcase A. Six bytes of our own rather than a call-back for one
; character -- own-design, and the same fold main's `upcase` does.
hkn_up:
                cp      'a'
                ret     c
                cp      'z' + 1
                ret     nc
                sub     32
                ret
                ds      $41FD - $, $00      ; anchor the canonical address
                jp      k_41FD              ; $41FD: COMMAND.COM-load kernel veneer
; (fdh_rehold -- D-SAVEFAT's (2026-11-06) re-assertion of FAT_DEFER bit 0 before each mark and link while a
; SAVE held the FAT sector -- is gone, D-COPYSLOW step 3 S3 (2026-12-01): every FAT patch waits for img_flush.)
; wrblk_off24 -- (MOVED here by D-DISKCARVE6, 2026-11-17) WRBLK_REC (24 bits) := RR x RS, its low three bytes: the same product.
; 💰 D-DSKFMT carve 36 (2026-11-10): it had its own RAM shift-and-add loop.
wrblk_off24:
                call    wmr_core
                ld      (WRBLK_REC), hl
                ld      a, e
                ld      (WRBLK_REC + 2), a
                ret
; (moved here from the $607B..$75A5 region by D-DISKCARVE, 2026-12-02 -- D-WPFILE (a) S4's room; this pad is entered by nothing: scratchpad/AE_dc_padwatch.out)
; (p1_patch moved in front of the $77B8 pin by D-DISKCARVE for D-WPFILE (a) S4, 2026-12-02: room before $75A5)
; ram_p1bits -- A = the RAM's subslot in page-1 position (bits 3-2): page 3's, where the stack lives
; (set_ramad's rule), from the expander of page 3's primary.
ram_p1bits:
                ld      a, ($FFFF)
                cpl
                rrca
                rrca
                rrca
                rrca
                and     $0C
                ret
                ds      $4217 - $, $00      ; pad to rdslt_h (net-zero: stays $4217)

; --- D-TPAP1 (2026-10-23): THE PAGE-0 INTER-SLOT ENTRIES, BRIDGED TO THE MAIN BIOS ---
; CLEAN-ROOM: the entry addresses and their register contract are MSX2 TH ch.2; the
; CF-3300 is a black-box oracle (our own .COM, slot state and answers); own code.
; MSX-DOS runs a program with RAM in page 1 (the CF-3300: slot 3's subslots $00 at
; the program's first instruction), so the $000C / $0014 / $001C / $0024 / $0030
; entries cannot live in this ROM. They used to (rdslt_h .. enaslt_h here, the CALLF
; and CALSLT bodies in the kernel), reading and calling whatever was mapped -- a slot
; argument was never honoured, and CALLF only reached DSKIO. Now each is a stub in
; page-3 RAM that pages the main BIOS into page 0 and enters the BIOS's OWN RDSLT /
; WRSLT / CALSLT / ENASLT / CALLF with the caller's registers; br_back puts page 0
; back. ENASLT of PAGE 0 is done here (br_p0in): the BIOS cannot switch the page it
; runs in. Three pieces -- the int_h_hiram block (runtime.asm), this one, br2
; (fat.asm) -- LDIR'd end to end at INT_H_HIRAM by install_dos_env; `jp` across
; pieces, `jr` within one. Measured with probes/disk/p1vec.asm (scratchpad/
; p1vec_run.out): the CF-3300 runs all five from the TPA.
; D-TPAP1: where each piece of the page-3 slot bridges lands in RAM. All here, ABOVE
; every use: pasmo 0.5.3 assembles a use of a label-derived equ above its own line
; as 0 (D-PASMO053, tools/check_alias_order.py).
BR_MAININ       equ     INT_H_HIRAM + (br_mainin_tmpl - int_h_hiram_tmpl)
BR_P0IN         equ     INT_H_HIRAM + (br_p0in_tmpl - int_h_hiram_tmpl)
BR_BACK         equ     INT_H_HIRAM + (br_back_tmpl - int_h_hiram_tmpl)
BR_BACK_DI      equ     INT_H_HIRAM + (br_back_di_tmpl - int_h_hiram_tmpl)
BR1_RAM         equ     INT_H_HIRAM + (int_h_hiram_end - int_h_hiram_tmpl)
BR_RDSLT        equ     BR1_RAM + (br_rdslt_tmpl - br1_tmpl)
BR_WRSLT        equ     BR1_RAM + (br_wrslt_tmpl - br1_tmpl)
BR_CALSLT       equ     BR1_RAM + (br_calslt_tmpl - br1_tmpl)
BR_ENASLT       equ     BR1_RAM + (br_enaslt_tmpl - br1_tmpl)
BR2_RAM         equ     BR1_RAM + (br1_end - br1_tmpl)
BR_CALLF        equ     BR2_RAM + (br_callf_tmpl - br2_tmpl)
WA_SEG          equ     BR2_RAM + (br2_end - br2_tmpl)  ; the $F368 hook bodies: right after
                                ; br2 (install_dos_env's DE runs on) -- no width here: WA_SEG_ROM
                                ; shares the address and declares none, so one would only DISPUTE
WA_SEG_ROM      equ     WA_SEG + (wa_seg_rom_tmpl - wa_seg_rom_tmpl)   ; = WA_SEG
WA_SEG_RAM      equ     WA_SEG + (wa_seg_ram_tmpl - wa_seg_rom_tmpl)
WA_SEG_SET      equ     WA_SEG + (wa_seg_set_tmpl - wa_seg_rom_tmpl)   ; A = page-1 bits; [bc][af] pushed
BR5_RAM         equ     WA_SEG + (wa_seg_end_tmpl - wa_seg_rom_tmpl)  ; (br3 / BR_BDOS gone: D-COPYSLOW 2.1)
BR_GO           equ     BR5_RAM + (br_go_tmpl - br5_tmpl)
BR_FRAME        equ     BR5_RAM + (br_frame_tmpl - br5_tmpl)
BR_TGT          equ     BR5_RAM + (br_tgt_tmpl - br5_tmpl)
BR_FRM          equ     BR5_RAM + (br_frm_tmpl - br5_tmpl)
BR_HL           equ     BR5_RAM + (br_hl_tmpl - br5_tmpl)
BR_CFOP         equ     BR5_RAM + (br_cfop_tmpl - br5_tmpl)
; D-CALSLTP0 (2026-11-08): br6, the page-1 / page-2 CALSLT, right after br5 -- $DF18..,
; inside our own DOS reservation (DOS_RESV_TOP $DF93; $DF1C..$DF92 watched: 0 writes).
BR6_RAM         equ     BR5_RAM + (br5_end - br5_tmpl)
BR_CALS         equ     BR6_RAM + (br_cals_tmpl - br6_tmpl)
BC_FIELD        equ     BR6_RAM + (bc_field_tmpl - br6_tmpl)
BC_JPIX         equ     BR6_RAM + (bc_jpix_tmpl - br6_tmpl)
BC_TMP          equ     BR6_RAM + (bc_tmp_tmpl - br6_tmpl)
br1_tmpl:
br_rdslt_tmpl:
                push    hl
                ld      hl, $000C           ; RDSLT
                jp      BR_GO
br_wrslt_tmpl:
                push    hl
                ld      hl, $0014           ; WRSLT
                jp      BR_GO
br_calslt_tmpl:
                jp      BR_CALS             ; CALSLT: br6 (D-CALSLTP0) -- a page-1 / page-2
                                            ; target with page 0 the caller's RAM
br_enaslt_tmpl:
                push    af
                ld      a, h
                cp      $40
                jr      nc, br_ena_bios_tmpl
                pop     af                  ; page 0: switch it from here
                push    bc
                push    de
                push    hl
                di
                ld      c, a
                call    BR_P0IN
                pop     hl
                pop     de
                pop     bc
                ret
br_ena_bios_tmpl:
                pop     af
                push    hl
                ld      hl, $0024           ; ENASLT, pages 1-2
                jp      BR_GO
br1_end:
; 📍 D-LOADFAT (2026-11-06): MOVED HERE from the $607B..$75A5 region, where LOAD's
; FAT cache needed the room; entered only by call / jp, so it can live in any hole.
; df_entptr -- HL = FAT_DBUF + FILES_ENTIDX*32 (the current dir entry).
; Recomputed from RAM each time so the emit path's register clobber is harmless.
df_entptr:
                ld      a,(FILES_ENTIDX)
                ld      l,a
                ld      h,0
                call    hl_x32            ; *32
; hl_plus_dbuf -- HL += FAT_DBUF (= SECTOR_BUF), DE = FAT_DBUF; Cy as the add leaves it. df_entptr's tail, called
; from 7 more sites -- 💰 D-FOREIGNBASIC step 1a (2026-12-04): 1 B a site.
hl_plus_dbuf:
                ld      de,FAT_DBUF
                add     hl,de
                ret
; (moved here from kernel.asm by the D-DSKFMT defrag)
                ds      $4257 - $, $00      ; net-zero: keep dskio at its canonical offset

