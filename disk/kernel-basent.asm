; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; BASENT, ASCII LOAD, CALL FORMAT, CALL SYSTEM, init_gate and the RANDOM record writer.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== BASENT, "start BASIC" from MSX-DOS ======================================
; COMMAND.COM's BASIC command reaches the disk ROM's $4022 (traced: its handler at
; $D06E, the $F368 hook, then $4022 -- scratchpad/d06e_trace.out). The CF-3300
; then shows a fresh BASIC: the full banner, `Disk BASIC version 1.0`, `Ok`.
; Ours restarts BASIC the way the BIOS starts it: main's cartridge INIT (the
; `AB` header's $4002 word), with the state the BIOS hands it (measured at a
; normal boot, scratchpad/initstate.out: SP $F2EC, pages 0/1 the main ROM, DI),
; hooks refilled with RET as at power-on, and a request flag so the disk INIT it
; reruns keeps the DOS date and does not boot DOS again.

; basent_pending -- Z when a BASENT restart is pending (BASENT_REQ = 'B','A' from
; MSX-DOS, or 'B','D' from a boot loader's fallback). Both keep the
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
                cp      'B'                 ; from a running program
                ret     z
                cp      'D'
                ret

; wrblk_huge -- a WRBLK / WRZER / WRRND whose start RR x RS is 1 MB or more (RR's top byte set and
; RS >= 16) lies past any MSX disk: disk full (A = 1), as the CF-3300 answers. wrblk_off24's 24-bit product
; would wrap there, and the zero-record WRBLK would apply the meaningless size (bdosset_probe.py, after our
; SETRND's RR $080002). Called from wrblk_rs_ok with DE = RS; leaves on the FULL path by dropping its own return.
wrblk_huge:
                ld      (WRBLK_RS), de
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
; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
wrblk_full:                                 ; D-FULLWRITE (2026-12-02): A 1, HL 0 -- the CF-3300's answer to a
                ld      a, 1                ; WRBLK / WRRND that does not fit (nothing written: wrblk_fits checks
                ld      hl, 0               ; first, scratchpad/AE_g8_wrblk.out); it answered HL = the request
                ld      (ix+24), h          ; D-REFUSALREGS (1): +24 := 0 -- the CF-3300's FCB after a refusal (FMAKE's
                jp      wrblk_finish        ; $40 gone); IX = the FCB copy on every way in (wrblk_body's), 3 B
rdrnd_ex:
                ld      a, (ix+33)
                rla                         ; Cy = r0 bit 7
                ld      a, (ix+34)
                rla                         ; A = (r1 << 1) | (r0 >> 7)
                ld      (ix+12), a
                ld      (ix+14), 0
                ; (c) +28..31 = the record's cluster and its index in the chain (record 199 of a
                ; 200-record file -> $198 / $18 on the CF-3300): rrnd_position left FAT_CURCLUS on the
                ; record's cluster; the index comes from the record's sector in the file (RR >> 2: four
                ; 128-byte records a sector), through wrblk_fcb_keep's cluster-cache tail.
                call    get_rr
                call    hl_shr1
                call    hl_shr1
                ld      (WRBLK_CURSEC), hl
                jp      wfk_cache
; --- dos_clear_screen: blank the SCREEN-1 name table and home the cursor -----
; (tier2-oi3-spec.md §2) Stock's DOS boot handoff clears the leftover BASIC power-on banner before the DOS
; sign-on with a direct name-table fill of spaces (characterised black-box: 0 CHPUT form-feeds, no mode
; switch) and homes the cursor (stock's CSRY/CSRX = $01/$01 at COMMAND.COM $0100). Done here so A> lands at
; ROW09 as on stock, not at ROW23 from BASIC's screen.
;   (i) FILVRM ($0056): A=byte, BC=length, HL=VRAM addr -> VRAM[$1800..$1AFF] := $20 (768 = 32*24 SCREEN-1
;       name-table cells; base $1800 as on both machines, `screen` probe). Called via the main-ROM
;       inter-slot path (pg0_mainrom_in/out) as conout_body calls CHPUT: page 0 is RAM here (init.asm did
;       page0_ram_in), so the main BIOS ROM is paged back in from EXPTBL[0].
;   (ii) cursor-home: CSRY ($F3DC) := 1, CSRX ($F3DD) := 1 (documented work-area sysvars).
; Stays DI: the caller (init.asm) holds DI across the page-0-RAM handoff until MSXDOS.SYS is entered; page 0
; is restored without `ei`, as $0038 is not yet the BIOS handler.
; Must preserve IX = $F195 (DRVA_DPB, required into MSXDOS.SYS, §8.31): FILVRM does not contractually
; preserve IX, so push/pop guards it.
; CLEAN-ROOM: FILVRM $0056 + the $1800/768 SCREEN-1 name-table geometry + CSRY/CSRX
; $F3DC/$F3DD are all documented MSX BIOS ABI / work-area sysvars (cited, not decoded).
dos_clear_screen:
                push    ix                  ; IX=$F195 (DRVA_DPB) must survive into MSXDOS.SYS
                call    br_mainin_tmpl      ; main BIOS ROM -> page 0 (portable, EXPTBL[0])
                ld      a, $20              ; A = space
                ld      bc, $0300           ; BC = 768 = 32*24 name-table cells
                ld      hl, $1800           ; HL = SCREEN-1 name-table base
                call    $0056               ; FILVRM: VRAM[$1800..$1AFF] := $20
                call    pg0_mainrom_out     ; restore page 0 = RAM; no ei
                pop     ix
                ld      hl, $0101           ; one word store: the sole caller, dos_handoff, reloads HL and A next
                ld      ($F3DC), hl         ; CSRY := 1, CSRX := 1 (home row/col, 1-based)
                ret
; dsk_aged -- DSKCHG's rule: Cy = 1 when the last sector command (DSK_STAMP, fdc_prep) is 60
; timer interrupts old or more, Cy = 0 within them. The CF-3300 answers B 1 at 56 and reads at 64
; (probes/bios/spec/xdent9.asm / xdent8.asm, scratchpad/XDENT9_cf3300.out, XDENT8_cf3300.out), so 60 is
; inside its 57 .. 64. (The VG-8020's NMS 1200 reads at 56 already: 49 .. 56; one count cannot be both,
; and the disk ROM follows the CF-3300.) A 16-bit difference: it wraps after 65536 interrupts, where the
; window recurs. Keeps HL, DE; trashes F.
dsk_aged:
                push    hl
                push    de
                ld      hl, (JIFFY)
                ld      de, (DSK_STAMP)
                or      a
                sbc     hl, de              ; HL = jiffies since the last sector command
                ld      de, -60
                add     hl, de              ; Cy = 1: 60 interrupts or more
                pop     de
                pop     hl
                ret
; new_taken -- is DISK_FCB_NAME (the NEW name) already in the directory? fat_find,
; with FWR_DIRSEC / FWR_DIROFF (the OLD entry, which a rename then rewrites) kept.
; Out: CF clear = taken; HL clobbered (POP and LD (nn),HL touch no flag).
new_taken:
                ld      hl, (FWR_DIRSEC)
                push    hl
                ld      hl, (FWR_DIROFF)
                push    hl
                call    ff_name
                pop     hl
                ld      (FWR_DIROFF), hl
                pop     hl
                ld      (FWR_DIRSEC), hl
                ret
                ds      $5E10 - $, $00
; $5E10 is pinned: mb.dsk's boot code calls it (scratchpad/mb_5e10.out); on the VG-8020 + NMS 1200 it starts
; BASIC and AUTOEXEC.BAS runs without a date question (scratchpad/mbtime_run.out). It falls into basent_body,
; the boot-loader restart, which asks the date only when the disk has no AUTOEXEC.BAS.
mb_5e10:
; basent_body -- $4022. Runs in page 1 (this ROM), so the switch away from it
; happens in a copy of basent_tramp placed in page-3 RAM (SECTOR_BUF: scratch).
; When MSX-DOS never started (the mark is not DOS_SIG -- a boot code
; that could not open MSXDOS.SYS jumps here from inside dos_handoff, whose mark is
; DOS_TRY), the restart asks the date first, as both references do
; (scratchpad/bootdate_run.out); MSX-DOS's own `BASIC` (DOS_SIG) does not ask.
; A BASIC program calling $4022 after the boot (the mark is neither DOS_SIG nor DOS_TRY) gets a fresh
; BASIC and nothing else: no date question, and AUTOEXEC.BAS does not run again, as on the CF-3300
; (scratchpad/basent_autoexec.out; MemMan's installer does this on a machine with no mapper).
; 'B','B' asks for that plain restart; hk_auto clears it.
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
                call    dbuf_drop           ; the trampoline goes over the held sector
                ld      (BASENT_REQ), hl
                ld      a, h                ; (kept across the copy)
                ld      hl, basent_tramp
                ld      de, SECTOR_BUF
                ld      bc, basent_tramp_end - basent_tramp
                ldir
                ; Under another BASIC the main ROM's $4002 is not a cartridge INIT, so the restart is the host's
                ; own reset: its BIOS reruns every cartridge INIT, ours too, which finds the mark (kept across the
                ; reset, scratchpad/AE_fbreset.out) and comes back with the date kept and no DOS boot.
                call    zb_host_cmp         ; (A kept)
                jr      z, bb_zb
                ld      hl, SECTOR_BUF + (bt_boot - basent_tramp)
                ld      (hl), $C7           ; rst 0 over the copy's `ld hl,($4002)`
bb_zb:
                cp      'B'                 ; from a running program the hooks stay
                jp      z, SECTOR_BUF + (bt_keep - basent_tramp) ; (the CF-3300 keeps four planted
                jp      SECTOR_BUF          ; ones across $4022, scratchpad/basent_hooks.out)
; basent_tramp -- position-independent: no absolute jumps or calls inside it.
basent_tramp:
                ld      hl, $FD9A           ; every hook back to RET, as at power-on:
                ld      de, $FD9B           ; DOS's must not survive into BASIC; the
                ld      bc, $FFC9 - $FD9A   ; ROM INITs main reruns put theirs back
                ld      (hl), $C9
                ldir
                ; and the two $F368 entries DOS pointed at its page-1 bodies (install_dos_env) are BASIC's
                ; RAM again. A USR routine calling $F368 or $F368+3 after A>BASIC: on the CF-3300 the slots
                ; come back as they went in, before a DOS session and after one (scratchpad/f368use_run.out).
                ; C-BIOS has RETs here before any DOS.
                ld      a, (hl)             ; $C9: the ldir ended with HL = $FFC9, a cell it just filled with $C9
                ld      (WA_JMPTAB), a
                ld      (WA_JMPTAB + 3), a
bt_keep:
                ; and HIMEM back to $F380, as at power-on. The INITs main reruns claim from it again, and
                ; init_gate's guard declines a HIMEM that is not $F380: MSX-DOS's $DF93 (or Disk BASIC's, from a
                ; program) left here reads as "a cartridge claimed before us", and A>BASIC came up with no disk
                ; (scratchpad/AE_room_dosbasic.out). It is $F380, not $F380 - N, with a foreign claim: main reruns
                ; every cartridge INIT, the foreign one too, which claims again from what it is handed, so $F380
                ; hands it the power-on state and init_gate measures the same N (the CF-3300 reruns no INIT and
                ; keeps $DE77 - N: the same HIMEM). $F380 - N would make a claimer that subtracts from HIMEM
                ; take 2N (scratchpad/AE_schemeD.md).
                ld      hl, $F380
                ld      (HIMEM), hl
                ld      sp, $F2EC           ; the SP the BIOS enters INIT with
                in      a, ($A8)
                and     $F0                 ; pages 0/1 -> primary slot 0, the BIOS
                out     ($A8), a            ; slot; pages 2/3 stay the RAM they are
bt_boot:
                ld      hl, ($4002)         ; the main ROM's cartridge INIT
                jp      (hl)
basent_tramp_end:
; --- sav_fits: tokenised SAVE's fit check ------------
; Source: black-box measurement on the CF-3300 (entry, size and file bytes the
; machine wrote; no ROM byte read); own code over our own FAT engine.
; Measured on the CF-3300 (scratchpad/savefull_probe.py): a program that
; cannot fit is refused whole -- the $FF marker alone, size 1, one cluster, no
; Ctrl-Z (BSAVE's refusal has one) -- then 66.
sav_fits:
                ld      hl,(PRGEND)
                ld      de,(TXTTAB)         ; the image starts at TXTTAB
                or      a
                sbc     hl,de
                ld      de,2
                add     hl,de               ; HL = marker + image - 1 (the image is
                                            ; TXTBASE..PRGEND+1), CF = bit 16
                                            ; falls into fat_fits (the include below): A = 0 fits, $FF does not
                include "basic/fatfits-body.inc"     ; fat_fits

; --- hk_aopen: open an ASCII program file and prime the read ----------------
; (expansion-protocol.md §8.6a) `MERGE` and ASCII `LOAD` arrive here. Main keeps the LINE loop and the
; tokeniser, as the reference does: its disk side never owns MERGE's line loop, so the crossing is
; entered once for a 2-line file and once for a 100-line one, and the per-LINE cells sit in a band
; neither measured vendor claims.
;
; Mount and find separately, for hk_dpload's reason: their two carries tell `File not found` from a
; mount/I-O fault. `fat_io_find` is the open minus the mount, and leaves the stream primed.
; DISKOP_STATUS is written once, last, on every arm: it is a shared channel (main's FAT primitives
; marshal through the same cell), and pre-setting it made `NAME ... AS ...` answer Syntax error at an
; empty drive (§6.6an).
hk_aopen:
                ei                          ; the hook arrives DI, so the open's directory / FAT reads would run
                                            ; fully masked: 258 ms on RUN "P2.BAS" (scratchpad/asavedi_pc_chain2.out)
                call    fat_mount           ; each status is loaded before its test (`ld` keeps the carry; neither call takes A)
                ld      a,3                 ; 3: mount / I-O
                jr      c,hka_st
                call    fat_io_find
                ld      a,1
                jr      c,hka_st            ; 1: not found
                call    f0_fill             ; FCB #0, as the CF-3300
                call    a0_ix               ; the file is channel #0's, as on the CF-3300:
                call    din_open            ; FCB #0 + block #0 (+26, the size, one byte read ahead)
                xor     a                   ; 0: open and primed
hk_claim_status:                            ; the claimed-hook tail KILL and NAME share
hka_st:
                ld      (DISKOP_STATUS),a
                scf                         ; CF=1: mine
                ret

; --- hk_agetb: one byte of the open ASCII file ---------------------
; Sources: the per-byte shape is measured, not chosen -- disk/docs/
; expansion-protocol.md §8.6a counts $FE8A (H.INDS) entered exactly once per byte of an ASCII LOAD or
; MERGE on both reference vendors, and zero times on the tokenised path. The register contract (BC
; crossing intact both ways) is spec-diskbasic-hook-rearchitecture.md's measured ABI.
; Clean-room: entry counts and register file only; no reference ROM byte read.
; The byte comes back in C, not in CF+A, because of chan_gate: it uses CF as the claimed/unclaimed
; answer (`or a` / `jp (hl)` / `cg_back: ret c`), so a handler cannot also return a disposition in
; it. C carries the byte and DISKOP_STATUS carries EOF. Main's dsk_agetbyte turns the pair back into the
; `A = byte, CF = EOF` contract ARL_GETBYTE's other sources honour.
hk_agetb:
                ei                          ; a refill is sector I/O (hk_chin's reason, disk/fat.asm)
                ; the byte comes from channel #0's record -- FCB #0 + block #0, din_peek / din_take, the
                ; INPUT channel's own reader -- as the CF-3300 reads an ASCII LOAD / MERGE
                ; (scratchpad/AE_bfiles_kind3.out: its block #0 fills; AE_fdcchan.out: its FDC commands are
                ; exactly LINE INPUT#'s). A Ctrl-Z is the end, as din_peek's soft end.
                call    a0_getb             ; C = the byte, CF = the end
                sbc     a,a                 ; the status from the carry, not a branch
                and     1                   ; 1 = EOF, 0 = C holds a byte (only CF is read
                                            ; on return: main's cg_back; fopen_cross re-tests A)
                jr      hka_st              ; hka_st's tail is this one, byte for byte

; --- hk_format: CALL FORMAT's geometry menu, running in the disk ROM (docs/spec-basic-nodisk.md §9) ---
; Behind H_FORM ($FFAC): H.FORM in the MSX2 TH hook table, and one of the 35 cells the CF-3300's disk ROM
; claims (docs/spec-basic-nodisk.md §5.2). Main's do_format keeps only its DISKSLOT_OK gate and the
; chan_gate_bare crossing; the "1=360k 2=720k? " prompt and the re-prompt loop are here.
;   * The PROMPT goes through CHPUT (hke_pr's loop, BIOS page 0) because its
;     text is in THIS ROM: a call-back to main's print_string would run with
;     this ROM switched out and read main page 1 at the text's address.
;   * The LINE is read by main's read_line through `calbak` (an inter-slot
;     call, MSX2 TH): the wait in CHGET happens with MAIN in page 1, so PLAY
;     and the traps tick (basic/repl.asm read_line's rule: a page-1 tenant must never wait).
;   in   nothing (FOPEN_SEL is not consulted; the gate stored nothing)
;   out  FMT_RESULT  = 0 ok / 1 failed (DSKFMT's)
;        CF = 1 (claimed), which is what chan_gate_bare tests
hk_format:
                ; CALL FORMAT is the CF-3300's: the dialogue and DSKFMT, as MSX-DOS's `format` ($4025).
                ld      hl,fmt_bkey         ; keys: one each, waited for in MAIN
                call    fmt_basic
                sbc     a,a
                and     1                   ; 0 done / 1 failed: main's do_format reads it
                ld      (FMT_RESULT),a      ; a failure is main's load error (basic/format.asm)
                scf
                ret                         ; claimed
; stmt_hdl -- the ROM header's STATEMENT handler ($4004): another BASIC's CALL (the
; CF-3300's own; zerobas-BASIC reaches hk_format through H_FORM). PROCNM = the name,
; 0-terminated, HL = the text after it; out CF = 0 done (HL kept), CF = 1 not ours.
; FORMAT here; any other name goes to sys_stmt (CALL SYSTEM, disk/kernel-sysstmt.asm).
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
                or      a                   ; done, even if the format failed
                ret
sh_no:
                jp      sys_stmt            ; (which answers CF = 1 for any other name)
; fmt_basic -- the dialogue from BASIC (HL = the key routine): the work area is the
; free RAM from the arrays' end (STREND) to the STACK, less 256 B for the dialogue's
; own calls. Not FRETOP: the stack lies between the arrays and the strings, so
; FRETOP - 64 would reach over the live stack on a full machine.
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

; --- hk_system: CALL SYSTEM / _SYSTEM -- back to MSX-DOS (oracle: CF-3300) ---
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
; dos_handoff's screen clear. Without the seed DOS starts cold here -- banner,
; date prompt (scratchpad/callsystem_gate_noseed.out).
; On the CF-3300 $F340 reads 243 after both kinds of boot (callsystem_peek.out),
; so the cell is DOS's warm flag, not a "booted DOS" mark.
; BASIC's stack ($F380 down, sysvars.inc FN_STK_FLOOR) is already in the area
; INIT's boot stack uses, clear of everything the boot loads, so it stays.
; "Booted into MSX-DOS" is the work-area cell $F346, as on the CF-3300: set_ramad
; clears it, MSXDOS.SYS's $50A9 call sets it to 255, and a program may POKE it.
;   in   STRSCR+1 = main's cursor at the CALL name (basic/format.asm exc_name)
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
                ; The CF-3300 goes by the work-area cell $F346 -- 0 after a data-disk boot, 255
                ; once MSX-DOS ran; POKE 1 then CALL SYSTEM boots DOS, POKE 0 after a
                ; DOS boot is Illegal function call (scratchpad/f346_run.out).
                ld      a,(DOS_F346)
                or      a
                ld      a,5                 ; MSX-DOS never booted: Illegal function call
                jr      z,hsy_err
                call    zb_host_cmp         ; another BASIC has no disk file open: OPEN is still
                jr      nz,hsy_closed       ; zerobas-only (D-FOREIGNCHAN)
                ld      ix,fch_close_all
                call    calbak              ; close every file, as the CF-3300 does
hsy_closed:
                di                          ; calbak returns EI; the DOS boot below runs masked
                ; The function-key row goes before the disk is tried: at A> the
                ; CF-3300 has CRTCNT 24 / CNSDFG 0, and after a refused disk BASIC is back without it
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
                jr      c,hsy_syn
                jr      nz,hsy_syn
hsy_boot:
                or      a                   ; Cy = 0: the step-5 call
                ; CALL SYSTEM calls the boot sector it just read: code from the disk, in no image;
                ; the boot protocol hands it Cy, and DE / HL as on the CF-3300
                ; z80flow: targets external reads=DE,HL,F
                call    BOOT_ENTRY
                di
                call    page0_ram_in
                call    lay_page0_env
                ld      ix,(DPBLIST)        ; the DPB's address as published ($F195, or $F194 at N = 473)
                ld      a,1
                ld      ($F340),a           ; MSX-DOS's cold/warm seed: WARM
                call    dos_handoff_keep    ; a DOS disk does not come back
                call    page0_ram_out
                ei
hsy_syn:
                ld      a,2                 ; Syntax error
hsy_err:
                jp      hk_err_exit         ; ERROR ($406F): MS-BASIC's entry, which zerobas serves too

; --- init_gate: SHIFT held at power-on keeps the disk ROM out (oracle: CF-3300) ---
; On the CF-3300 SHIFT held from power-on leaves Disk BASIC out entirely: HIMEM
; stays $F380, FRE(0) +5385 B, DSKF is Illegal function call (scratchpad/
; bootkeys_run.out). The ROM header's INIT word points here: SHIFT (keyboard row
; 6 bit 0, low when held -- SNSMAT $0141, MSX2 TH) held -> touch nothing (no
; hooks, no work area, no DOS boot) and leave DISKSLOT_OK ($FB21, DRVTBL's drive count) 0:
; a diskless machine (main's scan writes nothing there). Else the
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
                ld      (DISKSLOT_OK), a    ; 0: no disk ROM
                ret
ig_init:
                ; A cartridge scanned before us that claimed N bytes leaves HIMEM = $F380 - N. Measured on
                ; both references (oracle: scratchpad/AE_wasize.md, AE_wasize_claimN.out, AE_wasize_threshold*.out):
                ; they install anyway, keep every cell of $F1C9-$F37F at its address (written over the claim)
                ; and move every number they publish -- HIMEM at each claim step, FRE, the $4030 value (and with
                ; it MSX-DOS's $0006), DRVTBL+1 / +3 -- down by exactly N. So do we, for N <= NMAX (the
                ; CF-3300's 473): our first own cell below $F1C9 is HOOK_SLOT ($F1C8), which N = 440 reaches.
                ; Above NMAX (or a HIMEM over $F380) decline as SHIFT held does (see ig_dpb). Cy is SET here
                ; (the jr c above), so the sbc gives HIMEM - $F381 = -N-1, and adding NMAX+1 carries iff
                ; 0 <= N <= NMAX.
                ; CLEAN-ROOM: HIMEM ($FC4A, MSX2 TH work area) and the references' published cells,
                ; read as a black box; own code. HL / DE are free: init reads A only.
                ld      hl, (HIMEM)
                ld      de, $F380
                sbc     hl, de              ; HL = -N-1
                ld      de, CLAIM_NMAX + 1
                add     hl, de              ; HL = NMAX - N; Cy: 0 <= N <= NMAX
                jr      nc, ig_out          ; a claim we do not follow (N > NMAX, or N < 0): decline
                ld      de, GETWRK_AREA - CLAIM_NMAX
                add     hl, de
                ld      (CLAIM_D), hl       ; GETWRK_AREA - N (disk/equates.inc)
                call    ig_dpb              ; DPBLIST := the drive-A DPB's address; HL kept
                xor     a
                ld      (VERIFY_F), a       ; VERIFY starts OFF (an own cell, nothing else clears it)
                jp      sltwrk_pub          ; publish SLTWRK, then init


frp_full:                                   ; fat_rand_put's record past any disk: Disk
                jp      fac_full            ; full, pending -- the same as fac_full's tail

; swr_r -- SEQWRITE's record, HL = min(R, size >> 7), R = the FCB's
; EX * 128 + CR (fcb_rec). A record inside the file or at its end goes where the CF-3300
; puts it (scratchpad/AE_s4wrmode.out). One past the end -- a gap, as +32 $FF on an empty
; file, or +12 $FF -- still goes at the end: the CF-3300 fills such a gap with
; clusters, or answers 1 for extent 255 (docs/bdos/FILES.md R-BF-SEQ3 / R-BF-EXTENT), and
; this body extends a chain by one cluster only. The size's byte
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
; (hkc_io -- 2, mount / full / I-O -> load_error -- is fren_ioerr's `ld a,2 / ret` tail,
; disk/fat.asm; hkc_nf -- 0, source not found -> ERR 53 -- is dpb_mnt's `xor a / ret`.)
; The first failure ends the save: sv_load_error unwinds to hk_dpsave (resident, it is disk_error and
; raises). Returning into sav_disk_write's loop would write on; after a failed create the write state
; is uninitialised (BDOS_WRBUFLEN reads $FFFF), so putbyte would store one byte at SECTOR_BUF+$FFFF and
; wrap, and the flush-first putbyte would retry a doomed flush on every byte (scratchpad/dfwp_trace.py).
hkds_run:
                ld      (DPSAVE_SP),sp      ; the return address into hk_dpsave
                ; hk_dpsave loads HL = sav_disk_write, the BSAVE entry HL = bsv_open
                ; z80flow: targets sav_disk_write bsv_open
                jp      (hl)                ; sav_disk_write, or BSAVE's bsv_open
                ds      $5FE5 - $, $00
                jp      k_5FE5
; --- the RANDOM record writer (own code) ---
; IX = the channel's FCB row throughout.

; fat_rand_put -- write the record (block+9 [0..reclen)) as record GP_RECNO: a
; read-modify-write of each sector it touches, the chain extended as needed, the
; size grown to recno * reclen. No directory write: the CF-3300
; leaves the entry alone until CLOSE (hk_chclose stamps it, once).
; A record that crosses a sector boundary is written in two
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
                call    rh_flush            ; a held sector out first --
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
                ; the sector is HELD in FAT_MBUF, not written -- as the CF-3300, which writes a data
                ; sector once per 512 B the records fill and at CLOSE (scratchpad/fdcput_cf.out; docs/spec-diskwcache.md).
                ; read_sector writes it before any other read, and serves a re-read
                ; of it (the next PUT / GET in the same sector) from the buffer.
                ld      hl, (GP_PHYS)
                ld      (RND_HSEC), hl
                call    rnd_step
                jr      nz, frp_pass        ; the record's second sector
                ; falls into frnd_update_size

; frnd_update_size -- size := max(size, recno * reclen), 32 bits, in the row
; (+16..19), where H_CHIN op 6 reads LOF: a RANDOM PUT moves LOF live, before the directory knows.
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
                xor     a                   ; CF = 0, A = 0
                ld      (ix+19), a          ; the zero from A
                ret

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
; CF = 0. Clobbers BC, DE, HL.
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

; f83_end -- A = (HL); Z at the closing `"` or a NUL.
f83_end:
                ld      a, (hl)
                cp      '"'
                ret     z
                or      a
                ret
; iw_fail -- the image writer's failure exit (img_wr): the copy's frame and the read-back flag
; dropped; A and Cy = 1 are the failed transfer's.
iw_fail:
                pop     hl
                pop     hl
                pop     hl
wz_out:                                     ; wrrnd's zero-fill exit shares it: `pop hl / ret`
                pop     hl
                ret
                ds      $607B - $, $00
                ret                     ; $607B: BDOS callback (spec §5.2); k_607B is the shared `ret`

; ===== position-free bodies, outside the FDC register window $7F80-$7FBF =======
; (tier2-remediation-spec.md Phase B) The National WD2793 FDC registers ($7FB8-$7FBF) are memory-mapped
; and mirrored x8 across the window, so ROM bytes there read back as register values; code or tables
; there silently break create/write persistence. These bodies are reached only by label, so their
; address is irrelevant.

; fdc_entloop_body / fdc_useslot_body -- create's directory-slot scan + claim, reached only by fat.asm's
; `fdc_entloop`/`fdc_useslot` veneers. Neither falls through (each ends in an absolute jp).
; p0_env_tab — the page-0 RST/CALLF/INT vector template, read by lay_page0_env
; THROUGH the ROM page (`ld hl, p0_env_tab`; pageenv.asm), so it must lie outside the FDC window.
; The slot entries point at the page-3 bridges (BR_*), $0038 at the high-RAM handler.
; (cell, handler) pairs; terminated by a 0 cell. No two JP triples overlap.
p0_env_tab:
                dw      $000C, BR_RDSLT ; RST 8  RDSLT  -- page-3 bridges to the
                dw      $0014, BR_WRSLT ; RST 10 WRSLT     main BIOS's own entries
                dw      $001C, BR_CALSLT ; RST 18 CALSLT    (br1_tmpl, pageenv.asm)
                dw      $0024, BR_ENASLT ; ENASLT
                dw      $0030, BR_CALLF ; RST 30 CALLF
                ; (no $0005 entry: the CF-3300's page 0 has none at the boot code's entry;
                ;  $F37D's door is a CALLF through the $0030 entry below)
                dw      $0038, INT_H_HIRAM ; maskable-int vector -> high-RAM handler
                                           ; (not page-1 int_h: page 1 is reclaimed by the TPA)
                dw      0               ; end of table

