; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; BASENT, ASCII LOAD, CALL FORMAT, CALL SYSTEM, init_gate and the RANDOM record writer.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== D-DOSBASIC (2026-10-02): BASENT, "start BASIC" from MSX-DOS ==========
; COMMAND.COM's BASIC command reaches the disk ROM's $4022 (traced: its handler at
; $D06E, the $F368 hook, then $4022 -- scratchpad/d06e_trace.out). The CF-3300
; then shows a fresh BASIC: the full banner, `Disk BASIC version 1.0`, `Ok`.
; Ours restarts BASIC the way the BIOS starts it: main's cartridge INIT (the
; `AB` header's $4002 word), with the state the BIOS hands it (measured at a
; normal boot, scratchpad/initstate.out: SP $F2EC, pages 0/1 the main ROM, DI),
; hooks refilled with RET as at power-on, and a request flag so the disk INIT it
; reruns keeps the DOS date and does not boot DOS again.

; basent_pending -- Z when a BASENT restart is pending (BASENT_REQ = 'B','A' from
; MSX-DOS, or 'B','D' from a boot loader's fallback -- D-BOOTDATE). Both keep the
; date and skip the DOS boot: skipping is what stops a boot loader that falls back
; to $4022 from looping. Out: HL = the mark (H tells the two apart). Trashes A.
basent_pending:
                ld      hl, (BASENT_REQ)
                ld      a, l
                cp      'B'
                ret     nz
                ld      a, h
                cp      'A'
                ret     z
                cp      'B'                 ; D-BASENTRUN: from a running program
                ret     z
                cp      'D'
                ret

; wrblk_huge -- D-BDOSSEQ (2026-11-10): a WRBLK / WRZER / WRRND whose start RR x RS
; is 1 MB or more -- RR's top byte set and RS >= 16 -- lies past any MSX disk: disk
; full (A = 1), as the CF-3300 answers. wrblk_off24's 24-bit product WRAPPED there,
; and the zero-record WRBLK applied the meaningless size (bdosset_probe.py, after our
; SETRND's RR $080002). Called from wrblk_rs_ok with DE = RS; leaves on the FULL path
; by dropping its own return.
wrblk_huge:
                ld      (WRBLK_RS), de      ; (wrblk_rs_ok's own store, moved here for room)
                ld      a, (ix+35)
                or      a
                ret     z
                ld      a, d
                or      a
                jr      nz, wh_full
                ld      a, e
                cp      16
                ret     c
wh_full:
                pop     hl
                jp      wrblk_full
; (moved here from kernel.asm by the D-DSKFMT defrag)
rdrnd_ex:
                ld      a, (ix+33)
                rla                         ; Cy = r0 bit 7
                ld      a, (ix+34)
                rla                         ; A = (r1 << 1) | (r0 >> 7)
                ld      (ix+12), a
                ld      (ix+14), 0
                ; (c) +28..31 = the record's cluster and its index in the chain (record
                ; 199 of a 200-record file -> $198 / $18 on the CF-3300): rrnd_position
                ; left FAT_CURCLUS on the record's cluster; the index comes from the
                ; record's sector in the file (RR >> 2: four 128-byte records a sector),
                ; through wrblk_fcb_keep's own cluster-cache tail.
                call    get_rr
                call    hl_shr1
                call    hl_shr1
                ld      (WRBLK_CURSEC), hl
                jp      wfk_cache
; (moved here from runtime.asm by the D-DSKFMT defrag)
; --- dos_clear_screen - OI-3: blank the SCREEN-1 name table + home the cursor -----
; Stock's DOS boot handoff clears the leftover BASIC power-on banner before the DOS
; sign-on via a DIRECT name-table fill of spaces (characterised black-box: 0 CHPUT
; form-feeds, no mode switch -- tier2-oi3-spec.md §2), and homes the cursor (stock's
; CSRY/CSRX = $01/$01 at COMMAND.COM $0100). Ours never cleared, so it inherited BASIC's
; screen (banner ROW10-13) and printed the sign-on from CSRY=$0F -> A> at ROW23. This
; reproduces BOTH halves so ours' A> lands at ROW09 matching stock.
;   (i) FILVRM ($0056): A=byte, BC=length, HL=VRAM addr -> fill VRAM[$1800..$1AFF] with
;       $20 (768 = 32*24 SCREEN-1 name-table cells; namebase=$1800 confirmed by the
;       `screen` probe on BOTH machines). Called via the main-ROM inter-slot path
;       (pg0_mainrom_in/out) exactly as conout_body calls CHPUT: page 0 is RAM here
;       (init.asm did page0_ram_in), so we page the main BIOS ROM back in from EXPTBL[0].
;   (ii) cursor-home: CSRY ($F3DC) := 1, CSRX ($F3DD) := 1 (documented work-area sysvars).
; STAY-DI (OI-3 §5.3): the caller (init.asm) holds DI across the whole page-0-RAM handoff
; until MSXDOS.SYS is entered (init.asm `init`); we restore page 0 but do NOT `ei` here, to
; avoid an interrupt firing mid-handoff while $0038 is not yet the BIOS handler.
; MUST preserve IX = $F195 (DRVA_DPB, required into MSXDOS.SYS, §8.31/M18) -- FILVRM does
; not contractually preserve IX -> push/pop guards it.
; CLEAN-ROOM: FILVRM $0056 + the $1800/768 SCREEN-1 name-table geometry + CSRY/CSRX
; $F3DC/$F3DD are all documented MSX BIOS ABI / work-area sysvars (cited, not decoded).
dos_clear_screen:
                push    ix                  ; IX=$F195 (DRVA_DPB) must survive into MSXDOS.SYS
                call    br_mainin_tmpl      ; main BIOS ROM -> page 0 (portable, EXPTBL[0])
                ld      a, $20              ; A = space
                ld      bc, $0300           ; BC = 768 = 32*24 name-table cells
                ld      hl, $1800           ; HL = SCREEN-1 name-table base
                call    $0056               ; FILVRM: VRAM[$1800..$1AFF] := $20
                call    pg0_mainrom_out     ; restore page 0 = RAM (STAY-DI: no ei)
                pop     ix
                ld      hl, $0101           ; D-DISKREREAD (2026-11-26): one word store, not two byte stores
                                            ; (the sole caller, dos_handoff, reloads HL and A next), 2 B
                ld      ($F3DC), hl         ; CSRY := 1, CSRX := 1 (home row/col, 1-based)
                ret
; dsk_aged -- DSKCHG's rule (D-DSKCHG; MOVED here by D-COMLOAD, 2026-12-02, for room): Cy = 1 when the last sector command (DSK_STAMP, fdc_prep) is 60
; timer interrupts old or more, Cy = 0 within them. 🔨 D-DSKCHGTIME (2026-12-03): it was 100 (2 s at 50 Hz); the
; CF-3300 answers B 1 at 56 and reads at 64 (probes/bios/spec/xdent9.asm / xdent8.asm, scratchpad/XDENT9_cf3300.out,
; XDENT8_cf3300.out) -- 60 is inside its 57 .. 64. (The VG-8020's NMS 1200 reads at 56 already: 49 .. 56; one count
; cannot be both, and the disk ROM follows the CF-3300.) A 16-bit difference: it wraps after 65536 interrupts, where
; the window recurs -- DSKCHG's answer has had that since D-DSKCHG. Keeps HL, DE; trashes F.
dsk_aged:
                push    hl
                push    de
                ld      hl, (JIFFY)
                ld      de, (DSK_STAMP)
                or      a
                sbc     hl, de              ; HL = jiffies since the last sector command
                ld      de, -60
                add     hl, de              ; Cy = 1: 60 interrupts or more (D-DSKCHGTIME)
                pop     de
                pop     hl
                ret
; hl_shr1 -- HL >>= 1 (Cy = the bit shifted out; A and the rest kept). 16 sites in disk.rom -- 💰 D-FOREIGNBASIC step
; 1a (2026-12-04): 1 B a site (`srl h / rr l` is 4 B), 18 B for its 5.
hl_shr1:
                srl     h
                rr      l
                ret
                ds      $5E10 - $, $00  ; pad up to the pinned $5E10 entry
mb_5e10:                        ; D-DISKROOM (2026-11-25): the pinned $5E10 entry FALLS INTO basent_body,
                                ; which follows at once -- it was a `jp` to the next byte (3 B for init_gate's guard)
; basent_body -- $4022. Runs in page 1 (this ROM), so the switch away from it
; happens in a copy of basent_tramp placed in page-3 RAM (SECTOR_BUF: scratch).
; D-BOOTDATE: when MSX-DOS never started (the mark is not DOS_SIG -- a boot code
; that could not open MSXDOS.SYS jumps here from inside dos_handoff, whose mark is
; DOS_TRY), the restart asks the date first, as both references do
; (scratchpad/bootdate_run.out); MSX-DOS's own `BASIC` (DOS_SIG) does not ask.
; 🔴 D-BASENTRUN (2026-10-22): a THIRD caller -- a BASIC program, after the boot is
; over (the mark is neither DOS_SIG nor DOS_TRY). The CF-3300 then shows a fresh
; BASIC and nothing else: no date question, and AUTOEXEC.BAS does NOT run again
; (scratchpad/basent_autoexec.out: our own AUTOEXEC.BAS counts its runs in RAM and
; calls $4022 -- the CF-3300 reads 1, zerobas read 4). MemMan's installer does
; exactly this on a machine with no mapper, and zerobas booted the disk round and
; round. 'B','B' asks for that plain restart; hk_auto clears it.
basent_body:
                di
                ld      hl, (BASENT_REQ)
                ld      a, l
                ld      l, 'B'
                cp      low DOS_SIG         ; 'D': DOS_SIG and DOS_TRY share it
                ld      a, h
                ld      h, 'B'              ; 'B','B': from a running program
                jr      nz, bb_mark
                cp      high DOS_SIG
                ld      h, 'A'
                jr      z, bb_mark          ; 'B','A': from MSX-DOS
                cp      high DOS_TRY
                ld      h, 'D'
                jr      z, bb_mark          ; 'B','D': from a boot loader
                ld      h, 'B'
bb_mark:
                call    dbuf_drop           ; D-WPFILE (a) S4: the trampoline goes over the held sector
                ld      (BASENT_REQ), hl
                ld      a, h                ; (kept across the copy)
                ld      hl, basent_tramp
                ld      de, SECTOR_BUF
                ld      bc, basent_tramp_end - basent_tramp
                ldir
                cp      'B'                 ; D-BASENTRUN: from a running program the
                jp      z, SECTOR_BUF + (bt_keep - basent_tramp) ; hooks STAY: the
                jp      SECTOR_BUF          ; CF-3300 keeps four planted ones across
                                            ; $4022 (scratchpad/basent_hooks.out)
; basent_tramp -- position-independent: no absolute jumps or calls inside it.
basent_tramp:
                ld      hl, $FD9A           ; every hook back to RET, as at power-on:
                ld      de, $FD9B           ; DOS's must not survive into BASIC; the
                ld      bc, $FFC9 - $FD9A   ; ROM INITs main reruns put theirs back
                ld      (hl), $C9
                ldir
                ; D-TPAPTAIL (c): and the two $F368 entries DOS pointed at its page-1
                ; bodies (install_dos_env) -- in BASIC they are BASIC's RAM again. A USR
                ; routine calling $F368 or $F368+3 after A>BASIC: on the CF-3300 the
                ; slots come back as they went in, before a DOS session and after one;
                ; zerobas rewrote slot 3's subslot register (scratchpad/f368use_run.out).
                ; C-BIOS has RETs here before any DOS.
                ld      a, (hl)             ; D-DISKREREAD (2026-11-26): $C9 -- the ldir ended with HL =
                                            ; $FFC9, a cell it just filled with $C9, 1 B
                ld      (WA_JMPTAB), a
                ld      (WA_JMPTAB + 3), a
bt_keep:
                ; 🔴 D-DISKROMHOST step 4(d): and HIMEM back to $F380, as at power-on. The INITs main reruns
                ; claim from it again, and init_gate's guard declines a HIMEM that is not $F380 -- MSX-DOS's
                ; $DF93 (or Disk BASIC's, from a program) left here read as "a cartridge claimed before us",
                ; and A>BASIC came up with no disk (scratchpad/AE_room_dosbasic.out).
                ; Scheme D (2026-11-26): STILL $F380, not $F380 - N, with a foreign claim. Main reruns EVERY
                ; cartridge INIT from here, the foreign one too, and it claims again from what it is handed:
                ; $F380 hands it the power-on state, so it takes its N again and init_gate measures the same N
                ; (the CF-3300 reruns no INIT and keeps $DE77 - N: the same HIMEM). $F380 - N would make a
                ; claimer that subtracts from HIMEM take 2N (scratchpad/AE_schemeD.md).
                ld      hl, $F380
                ld      (HIMEM), hl
                ld      sp, $F2EC           ; the SP the BIOS enters INIT with
                in      a, ($A8)
                and     $F0                 ; pages 0/1 -> primary slot 0, the BIOS
                out     ($A8), a            ; slot; pages 2/3 stay the RAM they are
                ld      hl, ($4002)         ; the main ROM's cartridge INIT
                jp      (hl)
basent_tramp_end:
; --- sav_fits / sav_full: tokenised SAVE's half of D-SAVEFULLSTAMP ------------
; Source: black-box measurement on the CF-3300 (entry, size and file bytes the
; machine wrote; no ROM byte read); own code over our own FAT engine.
; Sited here because basic/sv-savdisk.inc's region (pinned at $75A5) has no
; room. MEASURED on the CF-3300 (scratchpad/savefull_probe.py): a program that
; cannot fit is refused WHOLE -- the $FF marker alone, size 1, one cluster, NO
; Ctrl-Z (BSAVE's refusal has one) -- then 66.
sav_fits:
                ld      hl,(PRGEND)
                ld      de,(TXTTAB)         ; D-TXTTAB: the image starts at TXTTAB
                or      a
                sbc     hl,de
                ld      de,2
                add     hl,de               ; HL = marker + image - 1 (the image is
                                            ; TXTBASE..PRGEND+1), CF = bit 16
                                            ; D-DISKREREAD (2026-11-26): FALLS INTO fat_fits (the include
                                            ; below), not a `jr` to it, 2 B -- A = 0 fits, $FF does not
                include "basic/fatfits-body.inc"     ; fat_fits (D-SAVEFULLSTAMP): here,
                                                     ; not with fat-prim-body (no room)
; (sav_full is bsv_full's tail since D-CALLSTMT's carve, 2026-11-13: basic/sv-bsvdisk.inc)

; (hk_aopen/hk_agetb sited here since D-SAVEFULLSTAMP (2026-10-02): the region
;  pinned at $75A5 needed their bytes for fat_count_upto's early exit)
; --- hk_aopen: open an ASCII program file and prime the read (step 11) -------
; `MERGE` and ASCII `LOAD` arrive here. Main keeps the LINE loop and the
; tokeniser -- that is not a concession, it is what the reference does: its disk
; side never owns MERGE's line loop, the crossing is entered exactly ONCE for a
; 2-line file and once for a 100-line one, and the per-LINE cells sit in a band
; NEITHER measured vendor claims (expansion-protocol.md §8.6a, D-MERGESHAPE).
;
; 🔴 MOUNT AND FIND SEPARATELY, for hk_dpload's reason: their two carries are
; what tells `File not found` from a mount/I-O fault. `fat_io_find` is the
; open minus the mount (D-BLNF; the combined fat_io_open it once split is gone
; since S10.C), and it leaves the stream primed, which is why nothing else is
; needed here.
; ⚠️ DISKOP_STATUS IS WRITTEN ONCE, LAST, on every arm -- it is a SHARED channel
; (main's FAT primitives marshal through the same cell) and pre-setting it is
; what made `NAME ... AS ...` answer Syntax error at an empty drive (§6.6an).
hk_aopen:
                ei                          ; D-ASAVEDI (2026-11-06): the hook arrives DI
                                            ; (D-HOOKDI's class) -- the open's directory /
                                            ; FAT reads then ran fully masked: 258 ms on
                                            ; RUN "P2.BAS" (scratchpad/asavedi_pc_chain2.out)
                call    fat_mount           ; D-DISKREREAD (2026-11-26): each status loaded BEFORE its
                ld      a,3                 ; test (`ld` keeps the carry; neither call takes A), not in
                jr      c,hka_st            ; two stubs, 4 B -- 3: mount / I-O
                call    fat_io_find
                ld      a,1
                jr      c,hka_st            ; 1: not found
                call    f0_fill             ; FCB #0, as the CF-3300 (S6b)
                call    a0_ix               ; 🔨 S6c: the file is CHANNEL #0's, as on the CF-3300 --
                call    din_open            ; FCB #0 + block #0 (+26, the size, one byte read ahead)
                xor     a                   ; 0: open and primed
hk_claim_status:                            ; (the claimed-hook tail KILL and NAME share -- 💰 FB-ROOM (2026-12-03))
hka_st:
                ld      (DISKOP_STATUS),a
                scf                         ; CF=1: mine
                ret

; --- hk_agetb: one byte of the open ASCII file (step 11) ---------------------
; Sources: the per-byte shape is MEASURED, not chosen -- disk/docs/
; expansion-protocol.md §8.6a (D-MERGESHAPE) counts $FE8A (H.INDS) entered
; exactly once per byte of an ASCII LOAD or MERGE on both reference vendors,
; and zero times on the tokenised path. The register contract (BC crossing
; intact both ways) is spec-diskbasic-hook-rearchitecture.md's measured ABI.
; Clean-room: entry counts and register file only; no reference ROM byte read.
; 🔴 THE BYTE COMES BACK IN C, NOT IN CF+A, AND chan_gate IS WHY. The gate uses
; CF as the CLAIMED/unclaimed answer (`or a` / `jp (hl)` / `cg_back: ret c`), so
; a handler cannot also return a disposition in it. C carries the byte -- BC
; crosses intact both ways (the measured ABI) -- and DISKOP_STATUS carries EOF.
; Main's dsk_agetbyte turns the pair back into the `A = byte, CF = EOF` contract
; ARL_GETBYTE's other sources already honour.
hk_agetb:
                ei                          ; D-ASAVEDI: a refill is sector I/O (hk_chin's
                                            ; reason, disk/fat.asm)
                ; 🔨 D-COPYSLOW 2.4b-5 S6c (2026-12-01; Joost "Channel #0, measure FDC"): the byte
                ; comes from channel #0's record -- FCB #0 + block #0, din_peek / din_take, the
                ; INPUT channel's own reader -- as the CF-3300 reads an ASCII LOAD / MERGE
                ; (scratchpad/AE_bfiles_kind3.out: its block #0 fills; AE_fdcchan.out: its
                ; FDC commands are exactly LINE INPUT#'s). It was fat_io_getbyte from the
                ; FREAD_* / FAT_CURCLUS cells. A Ctrl-Z is the end, as din_peek's soft end.
                call    a0_getb             ; C = the byte, CF = the end (in front of $75A5)
                sbc     a,a                 ; D-DISKREREAD (2026-11-26): the status from the carry, not
                and     1                   ; a branch -- 1 = EOF, 0 = C holds a byte (only CF is read
                                            ; on return: main's cg_back; fopen_cross re-tests A)
                jr      hka_st              ; D-DISKROOM: hka_st's tail is this one, byte for byte

; --- hk_format: CALL FORMAT's geometry menu + tenant dispatch, RUNNING IN THE DISK ROM (docs/spec-basic-nodisk.md §9) ---
; D-FMTHOOK (C6-FORMAT-TO-DISKROM, 2026-10-03). Behind H_FORM ($FFAC): H.FORM in
; the MSX2 TH hook table, and one of the 35 cells the CF-3300's disk ROM claims
; (docs/spec-basic-nodisk.md §5.2). Main's do_format keeps only its DISKSLOT_OK
; gate and the chan_gate_bare crossing; what used to follow the gate in
; basic/format.asm -- the "1=360k 2=720k? " prompt, the re-prompt loop and the
; subrom_call to the sub-ROM page-1 format_tenant -- is here, same behaviour.
;   * The PROMPT goes through CHPUT (hke_pr's loop, BIOS page 0) because its
;     text is in THIS ROM: a call-back to main's print_string would run with
;     this ROM switched out and read main page 1 at the text's address.
;   * The LINE is read by main's read_line through `calbak` (an inter-slot
;     call, MSX2 TH): the wait in CHGET happens with MAIN in page 1, so PLAY
;     and the traps tick exactly as they did while the menu was resident
;     (basic/repl.asm read_line's own rule: a page-1 tenant must never wait).
;   * subrom_call is main's LOW-REGION dispatcher (disk/basic-resident-abi.inc),
;     callable by absolute address while this ROM holds page 1; CALSLT nests,
;     and page 1 comes back to this ROM when the tenant returns.
;   in   nothing (FOPEN_SEL is not consulted; the gate stored nothing)
;   out  FMT_RESULT  = 0 ok / 1 failed (D-DSKFMT: the format is DSKFMT's; the
;                      sub-ROM tenant this once dispatched to retired 2026-11-11)
;        CF = 1 (claimed), which is what chan_gate_bare tests
; 📍 SITED IN THE FILL ABOVE `ds $5FE5 - $` for hkc_resolve's reason: the tail
; after runtime.asm is nearly full, and code here shifts nothing downstream.
hk_format:
                ; 🔴 D-DSKFMT (2026-11-10): CALL FORMAT is the CF-3300's -- the dialogue and
                ; DSKFMT, as MSX-DOS's `format` ($4025); it was a quick format through the
                ; sub-ROM (format_tenant), system area only, "1=360k 2=720k? ".
                ld      hl,fmt_bkey         ; keys: ONE each, waited for in MAIN
                call    fmt_basic
                sbc     a,a
                and     1                   ; 0 done / 1 failed: main's do_format reads it
                ld      (FMT_RESULT),a      ; (basic/format.asm; a failure is its load error --
                scf                         ; the old disposition, TIER 6 to refine)
                ret                         ; claimed
; stmt_hdl -- the ROM header's STATEMENT handler ($4004): ANOTHER BASIC's CALL (the
; CF-3300's own; zerobas-BASIC reaches hk_format through H_FORM). PROCNM = the name,
; 0-terminated, HL = the text after it; out CF = 0 done (HL kept), CF = 1 not ours.
; D-CALLSTMT (2026-11-10): FORMAT only -- CALL SYSTEM's body calls back into
; zerobas-BASIC, so under another BASIC it is still "not ours" (Syntax error).
stmt_hdl:
                push    hl
                ld      hl,PROCNM
                ld      de,fmt_word
                ld      b,7
sh_lp:
                ld      a,(de)
                cp      (hl)
                jr      nz,sh_no
                inc     hl
                inc     de
                djnz    sh_lp
                ld      hl,innoe_body       ; keys through our own CHGET body
                call    fmt_basic
                pop     hl
                or      a                   ; done (a failed format: TIER 6)
                ret
sh_no:
                pop     hl
                scf
                ret
fmt_word:       db      "FORMAT",0
; fmt_basic -- the dialogue from BASIC (HL = the key routine): the work area is the
; free RAM from the arrays' end (STREND) to the STACK, less 256 B for the dialogue's
; own calls. 🔴 Not FRETOP: the stack lies between the arrays and the strings, so
; FRETOP - 64 (the first cut, 2026-11-10) reached over the live stack on a full
; machine; it only worked with much free memory.
fmt_basic:
                push    hl
                ld      hl,-256
                add     hl,sp
                ld      de,(STREND)
                sbc     hl,de               ; the room (CF: none); the add's CF (always set:
                                            ; SP > 256) takes one byte more -- harmless
                jr      nc,fbs_room
                ld      hl,0                ; none: DSKFMT answers 14
fbs_room:
                ld      b,h
                ld      c,l
                pop     hl
                jp      fmt_dlg

; --- hk_system: CALL SYSTEM / _SYSTEM -- back to MSX-DOS (D-CALLSYSTEM; oracle: CF-3300) ---
; Measured on the CF-3300 (scratchpad/callsystem_run.out, callsystem_dos2.out,
; callsystem_swap.out, callsystem_warm.out, callsystem_peek.out):
;   * booted from a data disk: Illegal function call (5);
;   * booted into MSX-DOS, then BASIC: back at A> -- a WARM return (no banner, no
;     date prompt, no AUTOEXEC.BAT; the screen and its mode kept), every open file
;     CLOSED first, MSXDOS.SYS and COMMAND.COM read from the disk again (with
;     MSXDOS.SYS deleted the disk's own boot code says Boot error; without
;     COMMAND.COM, MSXDOS.SYS asks for the DOS disk);
;   * a disk in the drive that does not boot: Syntax error; `SYSTEM("DIR")` or any
;     tail: Syntax error; a program line behaves as a typed one.
; So this runs INIT's own hand-off (init.asm boot_disk_go: steps 4-7) from BASIC,
; with MSX-DOS's cold/warm seed $F340 set non-zero (WARM) and without
; dos_handoff's screen clear. Without the seed DOS starts COLD here -- banner,
; date prompt (scratchpad/callsystem_gate_noseed.out). 🔴 Knife K-CS4 first said the store
; moved NOTHING: its probe run had died on that very date prompt, and the
; harness scored the rows it never printed as unmoved (callsystem_knives_r1.out).
; On the CF-3300 $F340 reads 243 after BOTH kinds of boot (callsystem_peek.out),
; so the cell is DOS's warm flag, not a "booted DOS" mark.
; BASIC's stack ($F380 down, sysvars.inc FN_STK_FLOOR) is already in the area
; INIT's boot stack uses, clear of everything the boot loads, so it stays.
; "Booted into MSX-DOS" is the work-area cell $F346 since D-F346, as on the
; CF-3300: set_ramad clears it, MSXDOS.SYS's $50A9 call sets it to 255, and a
; program may POKE it (it was our own DOS_SIG mark in BASENT_REQ, which $4022
; still uses). 📍 In the fill above `ds $5FE5 - $`, beside hk_format.
;   in   STRSCR+1 = main's cursor at the CALL name (basic/format.asm exc_name)
;   out  never returns: MSX-DOS, or an error raised in main (DISKOP_ERR, disk_error)
hk_system:
                ld      hl,(STRSCR+1)
                ld      de,hsy_name
                ld      b,6
hsy_lp:
                ld      a,(de)
                xor     (hl)
                and     $DF                 ; the same letter, either case
                jr      nz,hsy_syn          ; another name: Syntax error, as before
                inc     hl
                inc     de
                djnz    hsy_lp
hsy_end:
                ld      a,(hl)              ; the name must END the statement
                inc     hl
                cp      ' '
                jr      z,hsy_end
                or      a
                jr      z,hsy_ok
                cp      ':'
                jr      nz,hsy_syn
hsy_ok:
                ; D-F346 (Joost 2026-10-23: "if you boot into basic and not into dos
                ; first, if you do poke &hf346,1 you can do call system"): the CF-3300
                ; goes by the work-area cell $F346 -- 0 after a data-disk boot, 255
                ; once MSX-DOS ran; POKE 1 then CALL SYSTEM boots DOS, POKE 0 after a
                ; DOS boot is Illegal function call (scratchpad/f346_run.out).
                ld      a,(DOS_F346)
                or      a
                ld      a,5                 ; MSX-DOS never booted: Illegal function call
                jr      z,hsy_err
                ld      ix,fch_close_all
                call    calbak              ; close every file, as the CF-3300 does
                di                          ; D-HOOKDI: calbak returns EI now; the
                                            ; DOS boot below has always run masked
                ; The function-key row goes, BEFORE the disk is tried: at A> the
                ; CF-3300 has CRTCNT 24 / CNSDFG 0 (ours had 23 / $FF and the row
                ; still painted), and after a refused disk BASIC is back without it
                ; (scratchpad/callsystem_cells.out, callsystem_swap.out `gone`).
                ; The 5 above keeps it, as there. Documented work-area cells; the
                ; row is blanked here because C-BIOS's ERAFNK is not ours to rely on.
                xor     a
                ld      ($F3DE),a           ; CNSDFG: the key row is hidden
                ld      a,24
                ld      ($F3B1),a           ; CRTCNT: the console gets all 24 rows
                ld      a,($FCAF)           ; SCRMOD: only the two text modes have the row
                ld      hl,($F3B3)          ; TXTNAM (SCREEN 0) + 23 rows of 40
                ld      de,23*40
                ld      bc,40
                or      a
                jr      z,hsy_row
                dec     a
                jr      nz,hsy_rd
                ld      hl,($F3BD)          ; T32NAM (SCREEN 1) + 23 rows of 32
                ld      de,23*32
                ld      c,32
hsy_row:
                add     hl,de
                ld      a,' '
                call    $0056               ; FILVRM: the bottom row, blank
hsy_rd:
                call    boot_rd             ; drive A's sector 0 to $C000, as INIT does
                jr      c,hsy_syn           ; (disk/runtime.asm, D-DISKCARVE3)
                jr      nz,hsy_syn
hsy_boot:
                or      a                   ; Cy = 0: the step-5 call
                ; CALL SYSTEM calls the boot sector it just read: code from the disk, in no image;
                ; the boot protocol hands it Cy, and DE / HL as on the CF-3300 (D-BOOTREGS)
                ; z80flow: targets external reads=DE,HL,F
                call    BOOT_ENTRY
                di
                call    page0_ram_in
                call    lay_page0_env
                ld      ix,(DPBLIST)        ; D-CLAIM473: the DPB's address as published ($F195, or $F194 at N = 473)
                ld      a,1
                ld      ($F340),a           ; MSX-DOS's cold/warm seed: WARM
                call    dos_handoff_keep    ; a DOS disk does not come back
                call    page0_ram_out
                ei
hsy_syn:
                ld      a,2                 ; Syntax error
hsy_err:
                jp      dwr_seterr
hsy_name:       db      "SYSTEM"

; --- init_gate: SHIFT held at power-on keeps the disk ROM out (D-BOOTKEYS; oracle: CF-3300) ---
; On the CF-3300 SHIFT held from power-on leaves Disk BASIC out entirely: HIMEM
; stays $F380, FRE(0) +5385 B, DSKF is Illegal function call (scratchpad/
; bootkeys_run.out). The ROM header's INIT word points here: SHIFT (keyboard row
; 6 bit 0, low when held -- SNSMAT $0141, MSX2 TH) held -> touch nothing (no
; hooks, no work area, no DOS boot) and leave DISKSLOT_OK ($FB21, DRVTBL's drive count) 0:
; a diskless machine (main's scan writes nothing there since D-DRVTBLNODISK). Else the
; normal INIT, with A (this ROM's slot byte, which init reads) intact.
init_gate:
                push    af
                ld      a, 6
                call    $0141               ; SNSMAT: A = row 6, a 0 bit = held
                rrca                        ; SHIFT -> Cy
                jr      c, ig_init          ; not held: the normal INIT
ig_out:
                pop     af
                xor     a
                ld      (DISKSLOT_OK), a    ; 0: no disk ROM (D-DRVTBLNODISK: main no longer inc's it)
                ret
ig_init:
                ; 🔴 D-DISKROMHOST step 4(d), SCHEME D (2026-11-26, scratchpad/AE_schemeD.md; was THE GUARD
                ; of 2026-11-25, which declined any HIMEM but $F380). A cartridge scanned before us that
                ; claimed N bytes leaves HIMEM = $F380 - N. MEASURED on both references (black box:
                ; scratchpad/AE_wasize.md, AE_wasize_claimN.out, AE_wasize_threshold*.out): they install
                ; anyway, keep every cell of $F1C9-$F37F at its address (written over the claim) and move
                ; every NUMBER they publish -- HIMEM at each claim step, FRE, the $4030 value (and with it
                ; MSX-DOS's $0006), DRVTBL+1 / +3 -- down by exactly N. So do we, for N <= NMAX: our
                ; first own cell below $F1C9 is HOOK_SLOT ($F1C8), which N = 440 reaches. Above NMAX (or a
                ; HIMEM over $F380) decline exactly as SHIFT held does. Cy is SET here (the jr c above),
                ; so the sbc gives HIMEM - $F381 = -N-1, and adding NMAX+1 carries iff 0 <= N <= NMAX.
                ; CLEAN-ROOM: HIMEM ($FC4A, MSX2 TH work area) and the references' published cells,
                ; read as a black box; own code. HL / DE are free: init reads A only.
                ; 🔴 D-CLAIM473 (2026-11-27): NMAX is the CF-3300's 473 now (our own cells left $F1C5-$F1C8), and
                ; past it we decline AS THE CF-3300 DOES (Joost: "Copy the CF-3300 exactly"): HIMEM and our
                ; SLTWRK entry := $F1BF - N, no drive (scratchpad/AE_claim473_1.out, N = 474).
                ld      hl, (HIMEM)
                ld      de, $F380
                sbc     hl, de              ; HL = -N-1
                ld      de, CLAIM_NMAX + 1
                add     hl, de              ; HL = NMAX - N; Cy: 0 <= N <= NMAX
                jr      nc, ig_out          ; a claim we do not follow (N > NMAX, or N < 0): decline
                ld      de, GETWRK_AREA - CLAIM_NMAX
                add     hl, de
                ld      (CLAIM_D), hl       ; GETWRK_AREA - N (disk/equates.inc)
                call    ig_dpb              ; DPBLIST := the drive-A DPB's address (D-CLAIM473); HL kept
                xor     a
                ld      (VERIFY_F), a       ; D-VERIFYREAD: VERIFY starts OFF (an own cell, nothing else clears it)
                jp      sltwrk_pub          ; publish SLTWRK, then init (the room is there)

; (calslt_body, CALSLT for a page-0 target under MSX-DOS -- D-DOSMODE40 -- was here;
; D-TPAP1's br_calslt enters the main BIOS's own CALSLT, which covers that case.)

frp_full:                                   ; fat_rand_put's record past any disk (D-RECBIG): Disk
                jp      fac_full            ; full, pending -- fac_full's tail byte for byte (D-DISKROOM)

; (write_sector stood here until D-DISKROOM (2026-11-25) moved it in front of the $7F7C pin,
; disk/runtime.asm: this region needed the bytes for bt_keep's HIMEM reset.)
; (bcw_own -- D-SEQMIX2's "FCLOSE ends write mode only for the writer's own file" -- is gone
; with BDOS_WRMODE, D-COPYSLOW 2.4b-2 S4: there is no write mode to end.)
; swr_r -- 🔨 D-COPYSLOW 2.4b-2 S4: SEQWRITE's record, HL = min(R, size >> 7), R = the FCB's
; EX * 128 + CR (fcb_rec). A record inside the file or at its end goes where the CF-3300
; puts it (scratchpad/AE_s4wrmode.out). One PAST the end -- a gap, as +32 $FF on an empty
; file, or +12 $FF -- still goes AT THE END, as before S4: the CF-3300 fills such a gap with
; clusters, or answers 1 for extent 255 (docs/bdos/FILES.md R-BF-SEQ3 / R-BF-EXTENT), and
; this body extends a chain by one cluster only -- D-FCBEXTENT, still open. The size's byte
; 3 is ignored (a 720 KB disk). In: IX = the FCB, FAT_FILESIZE its size. Clobbers A, DE.
swr_r:
                ld      hl, (FAT_FILESIZE + 1)
                ld      a, (FAT_FILESIZE)
                rla
                adc     hl, hl              ; HL = size >> 7
                ex      de, hl
                call    fcb_rec             ; HL = R
                or      a
                sbc     hl, de
                add     hl, de              ; CF: R is before the end
                ret     c
                ex      de, hl              ; past it (or at it): the end
                ret
; (fmt_err -- FORMAT's error exit -- moved in front of $4FB8 by D-COPYSLOW 2.4b-5 S6c, for this region's bytes.)
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $501E pad's region), for the room in front of $75A5.
; 📍 D-COPYALL (2026-11-06): MOVED HERE from the $5602..$5E10 fill, which COPY's
; every-match walk outgrew by 56 B; entered only by call / jp, so it can live
; in any hole.
; hkc_body's result tails (A = hk_copy's status).
hkc_ill:        ld      a,3                 ; refused -> ERR 5
                ret
; (💰 FB-ROOM (2026-12-03): hkc_io -- 2, mount / full / I-O -> load_error -- is fren_ioerr's `ld a,2 / ret` tail,
; disk/fat.asm; hkc_nf -- 0, source not found -> ERR 53 -- is dpb_mnt's `xor a / ret`. 5 B.)
; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
; 🔴 D-DISKFULL (2026-10-02): THE FIRST FAILURE ENDS THE SAVE. sv_load_error used
; to set the status and `ret` -- to whoever had `jp`'d into it, i.e. back INTO
; sav_disk_write's loop, which wrote on. After a failed create the write state was
; never initialised (BDOS_WRBUFLEN read $FFFF): the old putbyte stored one byte at
; SECTOR_BUF+$FFFF and wrapped, and the flush-first putbyte retried a doomed flush
; on EVERY byte -- a write-protected SAVE took long enough that wprotect-acceptance
; captured before it answered (scratchpad/dfwp_trace.py). Resident, sv_load_error
; is disk_error and raises; here it now unwinds to hk_dpsave the same way.
hkds_run:
                ld      (DPSAVE_SP),sp      ; = the return address into hk_dpsave
                ; hk_dpsave loads HL = sav_disk_write, the BSAVE entry HL = bsv_open
                ; z80flow: targets sav_disk_write bsv_open
                jp      (hl)                ; sav_disk_write, or BSAVE's bsv_open
                ds      $5FE5 - $, $00  ; pad to the first free-region kernel entry
                jp      k_5FE5          ; $5FE5
; --- S10.D: the RANDOM record writer, in the free region after the $5FE5 veneer
; (no canonical entry inside; hk_dget and its helpers are in the fill above
; `ds $5FE5 - $`). IX = the channel's FCB row throughout.

; fat_rand_put -- write the record (block+9 [0..reclen), D-FLDDESC; it was
; FAT_DBUF[0..reclen) while the record travelled) as record GP_RECNO: a
; read-modify-write of each sector it touches, the chain extended as needed, the
; size grown to recno * reclen. 🔴 D-PUTDIR: NO DIRECTORY WRITE -- the CF-3300
; leaves the entry alone until CLOSE (hk_chclose stamps it, once).
; 🎯 D-STRADDLE: a record that crosses a sector boundary is written in TWO
; passes (tests/test_rand_straddle.py builds the expected image independently).
;   in:  GP_RECNO, GP_FLAGS = 1 (hk_dget), IX = the row
;   out: CF = 0 written; CF = 1 disk full / I/O (the code pending in DISKOP_ERR)
fat_rand_put:
                call    frnd_calc           ; GP_SEC, GP_WITHIN, GP_RECLEN, the cursor
                jr      c, frp_full         ; past any disk: Disk full, nothing touched
frp_pass:
                call    frnd_locate         ; GP_PHYS, the chain extended
                ret     c
                ; did the file already have this sector? GP_SEC * 512 < size --
                ; the sub-ROM's `GP_SEC < ceil(size / 512)` (GP_OLDNSEC), asked of
                ; the row's size directly: it does not move until the record is
                ; written (frnd_update_size), so it is still the OLD size here.
                ld      hl, (GP_SEC)
                ld      a, h
                ld      h, l
                ld      l, 0
                sla     h
                rla                         ; A:HL = GP_SEC << 9
                call    rnd_cmp
                jr      c, frp_readold      ; yes: read it first
                call    rh_flush            ; D-PUTCACHE: a held sector out first --
                ret     c                   ; fill_sec is about to overwrite FAT_MBUF
                ld      hl, FAT_MBUF
                call    fill_sec            ; past the old end: start from spaces
                jr      frp_overlay
frp_readold:
                call    rnd_rd
                ret     c
frp_overlay:
                call    frnd_pass_len       ; BC = what fits in this sector
                ex      de, hl              ; DE = FAT_MBUF + within
                ld      hl, (GP_SRC)        ; the record, advanced per pass
                ldir
                ld      (GP_SRC), hl
                ; D-PUTCACHE (W4, docs/spec-diskwcache.md): the sector is HELD in
                ; FAT_MBUF, not written -- as the CF-3300, which writes a data sector
                ; once per 512 B the records fill and at CLOSE (scratchpad/fdcput_cf.out).
                ; read_sector writes it before any other read, and serves a re-read
                ; of it (the next PUT / GET in the same sector) from the buffer.
                ld      hl, (GP_PHYS)
                ld      (RND_HSEC), hl
                call    rnd_step
                jr      nz, frp_pass        ; the record's second sector
                ; FALLS INTO frnd_update_size

; frnd_update_size -- size := max(size, recno * reclen), 32 bits, in the row
; (+16..19), where H_CHIN op 6 reads LOF (S10.E; main's mirror of it, dout_mirror,
; is gone): D-LOF §4c, a RANDOM PUT moves LOF live, before the directory knows.
; CF = 0.
frnd_update_size:
                call    frnd_off            ; A:HL = k * reclen (CF = 0: it was
                ld      de, (GP_RECLEN)     ; checked before the write)
                add     hl, de
                adc     a, 0                ; A:HL = (k + 1) * reclen
                call    rnd_cmp
                ccf                         ; (CF must come back 0: hk_dget reads
                ret     nc                  ;  CF = 1 as a failed write) -- the file
                                            ;  already reaches past it
                ld      (ix+16), l
                ld      (ix+17), h
                ld      (ix+18), a
                xor     a                   ; CF = 0 (and A = 0, as dout_mirror's
                ld      (ix+19), a          ; tail left them) -- D-DISKREREAD (2026-11-26): the
                ret                         ; zero from A, 1 B

; rnd_rd -- FAT_MBUF := sector GP_PHYS. CF = the read failed.
rnd_rd:
                ld      de, (GP_PHYS)
                jp      rs_mbuf

; rnd_step -- the next pass of a straddling record: Z = the record is done; else
; GP_WITHIN := 0, GP_SEC += 1, NZ. CF = 0 either way.
rnd_step:
                ld      hl, (GP_LEFT)
                ld      a, h
                or      l
                ret     z
                ld      hl, 0
                ld      (GP_WITHIN), hl
                ld      hl, (GP_SEC)
                inc     hl
                ld      (GP_SEC), hl        ; (inc hl leaves the flags: NZ)
                ret

; fill_sec -- 512 bytes at HL := spaces. fill_sp -- BC+1 bytes at HL := spaces.
; CF = 0. Clobbers BC, DE, HL. (fill_rec, the record's own fill, is beside
; hk_lrset: this fill has no room before the $607B veneer.)
fill_sec:
                ld      bc, 511
fill_sp:
                ld      (hl), ' '
                ld      d, h
                ld      e, l
                inc     de
                ldir
                or      a
                ret

; cpmver_body -- BDOS $0C CPMVER (D-DISKCARVE's move; here since D-CALSLTP0). Entered
; only by `jp` from the BDOS dispatch.
cpmver_body:
                ld      a, $22
                ld      b, 0
                ret
; 📍 (D-FOREIGNBASIC step 3b, FILES: moved here from the $4C29 run -- fb_fname's split needed its bytes.)
; f83_end -- A = (HL); Z at the closing `"` or a NUL.
f83_end:
                ld      a, (hl)
                cp      '"'
                ret     z
                or      a
                ret
; iw_fail -- the image writer's failure exit (img_wr, below $75A5): the copy's frame and the read-back flag
; dropped; A and Cy = 1 are the failed transfer's. Moved here 2026-12-03 (room before $75A5, the FCB mode bytes).
iw_fail:
                pop     hl
                pop     hl
                pop     hl
wz_out:                                     ; (wrrnd's zero-fill exit: `pop hl / ret`, the same bytes)
                pop     hl
                ret
                ds      $607B - $, $00
                ret                     ; $607B  (BDOS callback; spec §5.2): k_607B is the shared `ret` --
                                        ; the same answer, 2 B (D-DISKCARVE 2026-12-02)

; ===== FDC-window P0 fix (2026-07-04): position-free bodies relocated OUT of the
; $7F80-$7FBF FDC register window into this free-region corridor ==================
; The National WD2793 FDC registers ($7FB8-$7FBF) are memory-mapped AND mirrored x8
; across the whole $7F80-$7FBF window, so ROM bytes there read back as register
; values. fdc_useslot_body (create's dir-slot claim) and p0_env_tab's head had drifted
; into that window (~M27), silently breaking create/write persistence. All three
; blocks are reached only by label -- their absolute address is irrelevant -- so they
; live here, in the 5.4 KB of dead $00 pad between the $607B and $75A5 COMMAND.COM-load
; kernel veneers (0 canonical entries, no FDC window). The trailing `ds $75A5 - $`
; still pins k_75A5 exactly -> net-zero canonical addresses. Spec:
; disk/docs/tier2-remediation-spec.md Phase B.

; fdc_entloop_body / fdc_useslot_body — create's directory-slot scan + claim.
; Position-free: reached only by fat.asm's `fdc_entloop`/`fdc_useslot` veneers.
; Kept contiguous, same relative order (M21a-RC-1 convention). Neither falls through
; (each ends in an absolute jp), so the relocation is byte-for-byte behaviour-neutral.
; p0_env_tab — the page-0 RST/CALLF/INT vector template, read by lay_page0_env
; THROUGH the ROM page (`ld hl, p0_env_tab`; pageenv.asm). Formerly pinned at $7FB7,
; straddling the FDC window (its head entries read back as register garbage, tolerated
; only empirically); now fully clear of every window so EVERY entry reads correctly.
; The slot entries point at the page-3 bridges (BR_*), $0038 at the high-RAM handler.
; (cell, handler) pairs; terminated by a 0 cell. No two JP triples overlap.
p0_env_tab:
                dw      $000C, BR_RDSLT ; RST 8  RDSLT  -- D-TPAP1: page-3 bridges to the
                dw      $0014, BR_WRSLT ; RST 10 WRSLT     main BIOS's own entries
                dw      $001C, BR_CALSLT ; RST 18 CALSLT    (br1_tmpl, pageenv.asm)
                dw      $0024, BR_ENASLT ; ENASLT
                dw      $0030, BR_CALLF ; RST 30 CALLF
                ; (no $0005 entry -- D-BOOTP0, 2026-11-27: the CF-3300's page 0 has none at the boot code's
                ;  entry; $F37D's door is a CALLF through the $0030 entry below -- D-COPYSLOW 2.1)
                dw      $0038, INT_H_HIRAM ; maskable-int vector -> A-3 high-RAM handler
                                           ; (NOT page-1 int_h: page 1 is reclaimed by the TPA)
                dw      0               ; end of table

