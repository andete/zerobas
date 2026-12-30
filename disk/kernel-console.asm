; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; BSAVE / BLOAD to disk, LSET / RSET, DSKI$ / DSKO$ and the console kernel entries.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See zerobas's disk/PROVENANCE.md.



; --- MSX-DOS-1 kernel CONOUT-worker entry: $53A7 (disk/docs/bdos/CONOUT.md, Kernel entry) ---
; The relocated kernel calls this page-1 entry for every BDOS CONOUT ($02) character (char in E);
; it emits E via CHPUT with A := E, body = conout_body.
; Clean-room: $53A7 is a de-facto page-1 kernel-ABI address (class of $4010/$5454), known from
; call-target and register observation only; the body is conout_body (tier2-m8-spec.md).

; --- hk_dski / hk_dsko: DSKI$ / DSKO$ on MS-BASIC's hooks (H.DSKI / H.DSKO), one handler set for both BASICs ---
; Clean-room: the hook cells, CHRGTR / FRMEVL / NEWSTT / ERROR and DSKBUF_PTR are the MSX2 TH's published
; interface; the references are black-box oracles (registers, RAM >= $8000 and screens only).
; Contracts and errors: disk/docs/hooks/H.DSKI.md, H.DSKO.md. DSKO$'s arguments are read through FRMEVL,
; never by hand; DSKI$'s value "" is a length-0 descriptor in DAC itself (DAC+2 -> DAC, VALTYP 3). The
; sector moves with this ROM's own DSKIO; a disk that cannot be read raises the mapped code (DISKOP_ERR).
hk_dski:
                call    hkd_chr             ; HL -> `(`
                cp      '('
                jp      nz, hkd_syn
                call    hkd_chr             ; HL -> the drive
                call    hkd_ds              ; DE = the sector, C = the drive; HL at the byte after it
                cp      ')'
                jp      nz, hkd_syn
                call    hkd_chr             ; past `)`
                push    hl
                call    dtag_clr            ; the buffer is FAT_MBUF (FWBUF), the reference's own geometry
                or      a                   ; a read
                call    dsk_phyd
                ld      hl, FAC + 4         ; "": a length-0 descriptor in DAC itself
                ld      (FAC + 2), hl
                ld      (hl), 0
                ld      a, 3
                ld      (FACTYP), a         ; VALTYP 3
                pop     hl                  ; the text past `)`
; stmt_ret: a STATEMENT hook's end: HL = the text past the statement, SP = the handler's entry SP. It goes back to
; whoever called the statement: BASIC's loop, or a program's own machine code.
; Evidence: evidence/stmtcall_probe.out.
stmt_ret:
                ex      de, hl
                ei
; hk_fn_exit: a FUNCTION hook's exit under any BASIC. The result is in DAC typed by VALTYP; SP = the
; handler's entry SP. It returns through the CALLF, which puts the caller's slots back, the subslot register included: a program
; that has set it with POKE -1 finds its value again, as on the references. BASIC's own `call` word (MS-BASIC's), under the
; CALLF's frame, becomes the address of a RET: the end of WRPRIM ($F385, 7 bytes, page-3 RAM on every BIOS), so what comes
; after it on the stack is next: BASIC's evaluator.
; Evidence: disk/docs/overview/basic-hooks.md, evidence/AE_xcallf.out, evidence/subslot_ref.out.
hk_fn_exit:                                 ; in: DE = the HL BASIC gets back (DSKI$: the text past `)`)
                ld      l, 2
                call    cf_at               ; BASIC's word
                ld      (hl), low ($F385 + 6)
                inc     hl
                ld      (hl), high ($F385 + 6)
                ex      de, hl
                ret
hk_dsko:
                call    hkd_dse             ; DE = the sector, C = the drive, HL at the statement's end
                push    hl
                scf                         ; a write
                call    dsk_phyd
                pop     hl
                jr      stmt_ret

; ms_fiel -- H.FIELD. Contract and errors: disk/docs/hooks/H.FIELD.md. HL and A go to BASIC's GETBYT as they
; came (a numeric constant already read is BASIC's to resume). Each v$ points into the record at block+9 on.
; BASIC's own GETBYT and PTRGET: the published entries of the MSX2 TH.
ms_fiel:
                ei
                cp      '#'
                jr      nz,mfl_n
                inc     hl
mfl_n:
                call    hkd_byt             ; A = E = the file number
                jr      z,mfl_syn           ; nothing follows: 2, before the file is looked at
                push    hl
                call    ms_blk              ; HL = the block; raises 52 / 59
                push    hl
                call    mfl_rec             ; HL = the block's record; a device's file has none: 5
                ex      (sp),hl             ; [the record]
                ld      a,(hl)
                cp      4
; filo_mode: Bad file mode when NZ; also ms_filo's refusal (disk/kernel-chanout.asm), which jumps here with NZ:
; PRINT # to a file that is not open for output.
filo_mode:
                ld      a,61                ; Bad file mode
                jp      nz,hk_err_exit
                call    ms_row              ; IX = its FCB: +14 is the record length
                pop     hl
                ld      (FLD_CUROFF),hl     ; the record: where the first field starts
                ld      e,(ix+14)
                ld      d,(ix+15)
                add     hl,de
                ld      (FLD_END),hl        ; the overflow bound
                pop     hl
mfl_item:
                call    skip_sp
                cp      ','
                jr      nz,stmt_ret         ; the end of the list
                inc     hl
                call    hkd_byt             ; E = the width
                push    de
                call    skip_as
                jr      nz,mfl_syn
                call    ms_strvar           ; DE = the variable
                pop     bc                  ; C = the width
                push    hl
                push    de
                ld      hl,(FLD_CUROFF)
                push    hl
                ld      b,0
                add     hl,bc
                ex      de,hl
                ld      hl,(FLD_END)
                or      a
                sbc     hl,de               ; CF iff it runs past the record: the variable stays as it was
                ld      a,50                ; Field overflow
                jp      c,hdg_raise
                ld      (FLD_CUROFF),de
                pop     de                  ; its place in the record
                pop     hl
                ld      (hl),c              ; the descriptor: the width ...
                inc     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; ... and the place
                pop     hl
                jr      mfl_item
mfl_syn:
                jp      hkd_syn             ; Syntax error
; ms_strvar -- PTRGET from the name's first letter (blanks skipped): DE = the variable. ms_strfrm -- FRMEVL.
; Both: anything but a string is Type mismatch. HL past the text read.
ms_strvar:
                call    skip_sp
                ld      ix,$5EA4            ; PTRGET
                call    hkd_calbas
                jr      ms_strchk
ms_strfrm:
                call    hkd_frm             ; FRMEVL
ms_strchk:
                ld      a,(FACTYP)
                cp      3
                ret     z
                jr      mls_tm

; ms_lset / ms_rset -- H.LSET / H.RSET. Contract: disk/docs/hooks/H.LSET.md, H.RSET.md.
ms_rset:
                ld      a,1
                db      $01                 ; ld bc,nn: skips the next two bytes
ms_lset:
                xor     a
                ei
                or      a
                push    af                  ; [NZ = RSET]
                call    ms_strvar           ; DE = the target
                push    de                  ; [the target's descriptor]
                call    skip_sp
                cp      $EF                 ; `=`
                jr      nz,mfl_syn
                inc     hl
                call    ms_strfrm
                pop     de                  ; the target's descriptor
                ex      (sp),hl
                push    hl                  ; [the text] [NZ = RSET]
                push    de
                call    own_text            ; a target in the program's own text gets a copy first
                call    hkd_frestr          ; HL = the source's descriptor, its temporary freed
                pop     de                  ; DE = the target's descriptor
                ld      c,(hl)              ; C = the source's length
                call    str_at                 ; HL = the source's bytes
                ex      de,hl
                ld      b,(hl)              ; B = the target's length
                call    str_at
                ex      de,hl               ; DE = the target's bytes
                ld      a,c
                cp      b
                jr      c,mls_short
                ld      c,b                 ; a longer source: its first B bytes (an empty target: none)
mls_short:
                ld      a,b
                sub     c
                ld      b,a                 ; B = the blanks
                pop     af
                call    nz,mls_bl           ; RSET: the blanks first (B := 0)
                inc     c
mls_copy:
                dec     c
                jr      z,mls_end
                ld      a,(hl)
                ld      (de),a
                inc     hl
                inc     de
                jr      mls_copy
; f83_char -- may the character A = (HL) follow C in a field of a name? Cy = no: f83_chk refuses it, or C is a
; blank and A is not. A, BC, DE, HL kept.
f83_char:
                call    f83_chk
                ret     c
                cp      ' '
                ret     z                   ; NC
                ld      a, c
                call    is_blank            ; Cy = C is a blank
                ld      a, (hl)
                ret
mls_end:
                call    mls_bl              ; LSET: the blanks after the bytes
                pop     hl                  ; the text past the statement
                jp      stmt_ret
; num_chk -- the value's type (VALTYP): a string is Type mismatch, else CF = an integer. A = the type.
num_chk:
                ld      a,(FACTYP)
                cp      3
                ret     nz
mls_tm:
                ld      a,13                ; Type mismatch
hdg_raise:
                jp      hk_err_exit         ; A = the code; never returns
; skip_as -- blanks, then `AS` in either case, blanks inside it too: Z and HL past it; NZ: not there. Clobbers C.
skip_as:
                ld      c,'A'
                call    ska_ch
                ret     nz
                ld      c,'S'
ska_ch:
                call    skip_sp
                and     $DF
                cp      c
                ret     nz
                inc     hl
                ret
; same_drv -- Z: the drive codes A and C name the same drive (0, the default, is A: under Disk BASIC). Clobbers A, B.
same_drv:
                cp      1
                adc     a, 0
                ld      b, a
                ld      a, c
                cp      1
                adc     a, 0
                cp      b
                ret

; --- MSX-DOS-1 kernel console entries: $543C/$5445/$544E ---------------
; The relocated kernel calls these page-1 entries for BDOS CONST ($0B) / CONIN ($01) / INNOE ($08)
; (tier2-m22-cpmver-spec.md §4.5). Bodies: const_body / conin_body / innoe_body, over the same
; CHSNS/CHGET inter-slot primitives as conin_line_body / conout_body.
; Clean-room: published CONST/CONIN/INNOE contracts (map.grauw.nl) + our own pg0_mainrom_in/out
; inter-slot path; no stock routine internals decoded.
FAR_PART        defl    2
                include "far.asm"
FAR_PART        defl    16
                include "far.asm"
FAR_PART        defl    12
                include "far.asm"
; drv_ff -- fcb_drv's check: no such drive is answered here, for the body's caller, as a file that is not there.
drv_ff:
                call    drv_chk
                ret     nc
                pop     hl
                pop     hl                  ; the body's own return
                jp      fren_miss
boot_back:
                ld      hl, 0
                ld      (BASENT_REQ), hl
; page0_ram_out -- the BIOS back in page 0. Where the RAM has a primary slot of its own, page 0's subslot there stays the RAM's, as on
; the references after a disk's boot code: a program that puts that slot in page 0 by itself finds the RAM. Clobbers A..L.
; Evidence: evidence/subslot_ref.out.
page0_ram_out:
                jp      br_mainin_tmpl
; mpd_scan -- a name without a drive prefix: no `:` in it is a disk name on the default drive. HL = the
; name, E = its length; HL, DE and BC kept.
mpd_scan:
                ld      a,e
                or      a
                ret     z
                push    hl
                push    bc
                ld      b,e
mps_lp:
                ld      a,(hl)
                inc     hl
                cp      ':'
                jr      z,mps_no
                djnz    mps_lp              ; (NZ out of the loop: the last `cp`)
mps_no:
                pop     bc
                pop     hl
                ret     z                   ; a `:`: A = it, Z
                xor     a                   ; the default drive
; mpd_div -- A = the drive. When BASIC's slot 3 is the word BSAVE's or BLOAD's name parse returns to (the call,
; not the statement: a THEN clause or a nested call is told apart as on the reference), it := BSV_STUB, a CALLF
; to bsv_go. Called from ms_pard with one word pushed (so the handler's entry SP is 8 above this routine's
; after its two pushes). HL, DE kept.
; Evidence: evidence/AE_pardret_ref.out, evidence/AE_pardcaller_ref.out.
mpd_div:
                push    hl
                push    de
                ld      (BSV_DRV),a         ; the drive, for bin_open
                ld      l,2+8+6+1           ; the handler's entry SP, the inter-slot frame, slots 0..2, high byte
                call    cf_at
                cp      HO_BSAVE_RET >> 8   ; BLOAD's word has the same high byte
                jr      nz,mdv_out
                dec     hl
                ld      a,(hl)
                sub     HO_BLOAD_RET & $FF  ; BLOAD: 0
                jr      z,mdv_ok
                cp      (HO_BSAVE_RET - HO_BLOAD_RET) & $FF
                jr      nz,mdv_out          ; BSAVE: $CC, bit 7 set and bits 0, 1 (,R ,S) clear
mdv_ok:
                ld      (BSV_VERB),a
                ld      de,BSV_STUB
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ex      de,hl
                ld      de,bsv_go
                call    install_hook        ; RST 30h / this ROM's slot / bsv_go / RET
mdv_out:
                pop     de
                pop     hl
                ret
                ds      $535D - $, $00  ; entry at $535D
k_535D:
; ctl_echo -- $535D: MSX-DOS's break handler echoes its `^C` here (A = 03): the control character A printed as caret
; + letter, as the console shows control characters. Out: A = the letter (A + $40); BC, DE, HL kept.
; Measured on the CF-3300 with A = 03 only (registers at the entry and at the return point).
; Evidence: evidence/AE_breakctx.out.
ctl_echo:
                push    de
                ld      e, a
                call    cinl_echo           ; E < $20: `^`, then E := E + $40 (disk/pageenv.asm)
                ld      a, e
                pop     de
                ret
; hl_plus_dbuf -- HL += FAT_DBUF (= SECTOR_BUF), DE = FAT_DBUF; Cy as the add leaves it.
hl_plus_dbuf:
                ld      de,FAT_DBUF
                add     hl,de
                ret
; fmt_rle -- C runs (count, byte; a count of 0 is 256) from HL to DE.
fmt_rle:
                ld      b, (hl)
                inc     hl
                ld      a, (hl)
                inc     hl
fr_put:
                ld      (de), a
                inc     de
                djnz    fr_put
                dec     c
                jr      nz, fmt_rle
                ret
; conout_tab ($09): emit spaces to the next 8-column stop (at least one). conout_emit_e does
; col++ per space and returns A = the new column, so the loop re-tests A & 7. The stop is the
; LOGICAL column ($F237), not the screen cursor (§5.3). Exits A=$00 as stock does (§8.1).
; do{ emit ' '; col++ }while(col&7).
conout_tab:
                push    de                  ; preserve caller DE (loop clobbers E with $20)
conout_tab_loop:
                ld      e, $20              ; a space
                call    conout_emit_e       ; CHPUT ' ' + col++ ; returns A = the new column
                and     $07                 ; stop at an 8-column boundary
                jr      nz, conout_tab_loop
                pop     de                  ; restore caller DE
                pop     af                  ; restore caller AF/flags (pushed at conout_body entry)
                ld      a, 0                ; exit A := $00 (stock's post-TAB value, §8.1)
                ret
; dpb_ptr -- HL = the selected drive's DPB, by DPBLIST: A: $F195, B: 21 bytes above, a later disk ROM's where that one put
; them. The drive is DSK_CURDRV, set by dsel_bdos from the operation's drive; not DK_FCB_DRV, whose numbering is 0 =
; default / 1 A: / 2 B:. Out: A = the drive. Trashes F, DE.
dpb_ptr:
                ld      a, (DSK_CURDRV)
                ld      e, a
                ld      d, 0
                ld      hl, DPBLIST
                add     hl, de
; dpb_at -- HL := the word at HL + DE; DE := that address + 1. hl_word: the word at HL.
dpb_at:
                add     hl, de
hl_word:
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                ex      de, hl
                ret
; --- MSX-DOS-1 kernel CONOUT entry: $5454 ($4000 + $1454; a3 §8.38) ---------
; The relocated kernel calls $5454 to emit its sign-on banner one character at a time. It is the disk
; ROM's CONOUT: output the char in A via the BIOS CHPUT path ($00A2, through a genuine inter-slot call),
; preserving BC/DE/HL/IX/IY. MSXDOS.SYS reaches it by a fixed immediate call. Body = conout_body;
; `conout` just jumps to it.
; Clean-room: $5454 is a cross-vendor de-facto-standard entry, byte-identical across seven vendors'
; disk ROMs in the shared ASCII-kernel block ($4768-$576F), the same ABI class as $4010 DSKIO /
; $4016 GETDPB, never a byte copy (oracle-artifacts.md "Cross-vendor disk-ROM set";
; spec-diskrom-kernel.md §1.3).

FAR_PART        defl    3
                include "far.asm"
; ms_cvs -- H.CVS: ms_cv with C = 4 (disk/kernel-rdblk.asm).
ms_cvs:
                ld      c,4
                jp      ms_cv
; dta_init -- INIT: the transfer address, DOS_DTAPTR, starts at $0000, as both references' $F23D before any
; SETDTA. Every transfer takes its running address, BDOS_DTA, from it. DSKRST sets $0080
; (k_509F, bb_dskrst), as the CF-3300.
; Evidence: evidence/AE_dskrst_dta.out, evidence/bdosfcb_run1.out.
dta_init:
                ld      hl, 0
dta_set:
                ld      (DOS_DTAPTR), hl
                ret
; dhl_2 -- DE:HL := 2 x DE:HL, Cy the bit out.
dhl_2:
                add     hl, hl
                rl      e
                rl      d
                ret
                ds      $53A7 - $, $00  ; entry at $53A7
k_53A7:
                                        ; $53A7: BDOS $02 CONOUT canonical entry
; TAB expansion and the $F237 logical-column bookkeeping. The per-char emit
; (conout_emit_e) sits above the FDC window and is reached by absolute call.
; Contract: char in E, A := E.
conout_body:
                push    af                  ; preserve caller AF/flags before any check
conout_not_dispatch:
                call    con_chk             ; the waiting key looked at
                ld      a, (PRN_ECHO)       ; Ctrl-P's printer echo: the char to the
                dec     a                   ; printer too. Only when exactly 1: under BASIC the cell keeps
                call    z, lstout_body      ; the RAM fill $FF. lstout_body keeps BC/DE/HL.
                ld      a, e                ; char arrives in E ($5454 CONOUT contract)
                cp      $09                 ; TAB? -> expand to the next 8-column stop
                jr      z, conout_tab
                call    conout_emit_e       ; CHPUT the char + $F237 column bookkeeping
                pop     af                  ; restore caller AF/flags (pushed at entry)
                ld      a, e                ; return A := E (the emitted char, §5.1)
                ret
; msr_have -- A = B, Z when it is 0: a tail of disk/kernel-chanrand.asm's record read.
msr_have:
                ld      a,b
                or      a
                ret
; --- console / info functions at $F37D (oracle; MSX2 TH BDOS) ---
; Both references answer these from a BASIC program. Most bodies serve the same functions under
; MSX-DOS (the k_ entries); the DOS kernel finishes their registers there, so where the measured
; BASIC-side answer needs more, a small bb_ body gives it: VERSION HL = $0022, GTIME zeroes HL too, and DSKRST is not the DOS-side one (that marks MSX-DOS as booted).
; Evidence: evidence/bdosset_run.out.
bdos_tab:
                ; One word per function number, $00 to the last row; a function with no body
                ; points at bm_zero.
                dw      bb_term             ; $00
                dw      conin_body          ; $01
                dw      conout_body         ; $02
                dw      auxin_body          ; $03
                dw      auxout_body         ; $04
                dw      k_5465              ; $05
                dw      dirio54             ; $06
                dw      innoe_hold          ; $07
                dw      innoe_body          ; $08
                dw      RES_PRINT           ; $09
                dw      conin_line_body     ; $0A
                dw      con_chk             ; $0B
                dw      bb_version          ; $0C
                dw      bb_dskrst           ; $0D
                dw      seldsk_set          ; $0E
                dw      bdos_open           ; $0F
                dw      bdos_close          ; $10
                dw      bb_sfirst           ; $11
                dw      bb_snext            ; $12
                dw      fdel_body           ; $13
                dw      wrseq_rd            ; $14
                dw      wrseq_body          ; $15
                dw      bdos_create_body    ; $16
                dw      fren_wild           ; $17
                dw      login_body          ; $18
                dw      curdrv_body         ; $19
                dw      bdos_setdta_body    ; $1A
                dw      getalloc_body       ; $1B
                dw      bm_zero             ; $1C
                dw      bm_zero             ; $1D
                dw      bm_zero             ; $1E
                dw      bm_zero             ; $1F
                dw      bm_zero             ; $20
                dw      rdrnd_body          ; $21
                dw      wrrnd_body          ; $22
                dw      fsize_body          ; $23
                dw      bb_setrnd           ; $24
                dw      bm_zero             ; $25
                dw      wrblk_body          ; $26
                dw      k47b2_body          ; $27
                dw      wrz_ent             ; $28
                dw      bm_zero             ; $29
                dw      gdate_body          ; $2A
                dw      sdate_body          ; $2B
                dw      gtime_body          ; $2C
                dw      stime_body          ; $2D
                dw      verify_body         ; $2E
                dw      rdabs_body          ; $2F
                dw      wrabs_body          ; $30
bdos_more2:                                 ; A = C = the function
; The handler sees B = the function and the flags of an equal compare, as a row scan left them.
BDOS_TAB_N      equ     (bdos_more2 - bdos_tab) / 2
                push    hl                  ; the caller's HL rides through
                cp      BDOS_TAB_N          ; to the handler (RDABS / WRABS take the sector count in H)
                jr      nc, bm_none
                ld      b, a
                ld      hl, bdos_tab
                add     a, a
                add     a, l
                ld      l, a
                adc     a, h
                sub     l
                ld      h, a                ; HL = the function's word
                call    hl_at
                ld      a, b
                cp      b                   ; Z: the flags an equal compare leaves
                ex      (sp), hl            ; restores HL, leaves the handler's address
                ret                         ; -> the handler
                                            ; Evidence: evidence/f1sp3d_rdabs.out.
bm_none:
                pop     hl                  ; the caller's HL back
bm_zero:
                xor     a                   ; a function with no body answers A = 0 and B = 0
                ld      b, a
                ret                         ; (Z / P set, F $44) as the CF-3300; $31, $40, $5F,
                                            ; $6F (DOS 2's _DOSVER), $7F, $FF all measured
                                            ; Evidence: evidence/AE_f37d_high.out.
                ds      $543C - $, $00  ; entry at $543C
k_543C:
                jp      con_chk         ; $543C: BDOS $0B CONST canonical entry
; hr_rdmain: reached only by its two `call`s in hk_rdmain's caller.
hr_rdmain:
                ld      a, (EXPTBL)         ; the main ROM's slot (MSX2 TH: EXPTBL's first byte)
                jp      RDSLT
                ds      $5445 - $, $00  ; entry at $5445
k_5445:
                jp      conin_body      ; $5445: BDOS $01 CONIN canonical entry
; ent_first -- HL = a directory entry -> HL = its first cluster (+26). Clobbers DE.
ent_first:
                ld      de, 26
                jp      dpb_at
                ds      $544E - $, $00  ; entry at $544E
k_544E:
                                        ; $544E: BDOS $08 INNOE canonical entry
; --- innoe_body - the $544E INNOE canonical entry; $5462 DIRIN's is innoe_hold itself
; Contracts: disk/docs/bdos/INNOE.md, DIRIN.md. Both read a key without an echo; INNOE (and CONIN, through it)
; breaks on Ctrl-C, DIRIN returns it, as the CF-3300 (evidence/AE_dosctlc_fns.out). B / C / D / E kept.
; Clean-room: published INNOE/DIRIN contracts (map.grauw.nl) + CHGET; no oracle bytes.
innoe_body:
                call    innoe_hold          ; the held key, else CHGET (runtime.asm)
                jp      cc_chk              ; a Ctrl-C breaks (disk/runtime.asm)

                ds      $5454 - $, $00  ; entry at $5454
conout:
                                        ; DIRIO: a key for E = $FF, else conout_body (runtime.asm)
dirio54:
                push    af
                ld      a, e
                inc     a
                jp      z, c54_in
                push    hl
                jp      conout_dirio_out    ; (disk/kernel-dskfmt.asm) pops HL, then AF
; --- MSX-DOS-1 kernel DIRIN entry: $5462 (disk/docs/bdos/DIRIN.md, Kernel entry) ---
; The relocated kernel calls this page-1 entry for BDOS DIRIN ($07); the entry jumps to innoe_body (§4.6).
fmt_echo:
                ld      e,a
                jp      conout_emit_e
                ds      $5462 - $, $00  ; entry at $5462
k_5462:
                jp      innoe_hold      ; $5462: BDOS $07 DIRIN canonical entry
k_5465:
                call    con_chk         ; $5465: BDOS $05 LSTOUT canonical entry (k_5462 + 3)
                call    lstout_body
                ld      a, e            ; the character comes back in A
                ret

; --- lstout_body - the $5465 LSTOUT (BDOS $05) -----
; Output the char (in E) to the list device via the main-ROM LPTOUT ($00A5), preserving BC/DE/HL.
; E = char is the LSTOUT ABI (= the $5454 CONOUT contract; black box: the kernel func-5 worker entry
; has E = char, A = $00; docs/archive/disk/tier2-lstout-characterisation.md §3.3).
; Pages the main BIOS ROM into page 0 (bios_in), calls LPTOUT, restores (dirioin_done); DI
; spans the half-mapped window; EI on exit, as conout_body does for CHPUT.
;   in:  E = char ; out: BC/DE/HL preserved (IX/IY untouched)
; It delegates to the BIOS and never touches the printer ports ($90/$91). On the CF-3300 that drives
; the printer and blocks if none is attached (tight status poll on $90); C-BIOS's $00A5 is a stub, so
; LSTOUT no-ops there (tier2-lstout-characterisation.md §4). A no-printer poll on real hardware would
; block with interrupts off (no Ctrl-STOP escape); not reachable on our targets.
; Clean-room: E = char is the BDOS LSTOUT ($05) ABI; $00A5 LPTOUT is the published BIOS entry (the
; same documented class as CHPUT $00A2 in conout_body); no oracle bytes decoded.
                ds      $546E - $, $00
; $546E is BDOS $03 AUXIN's canonical entry. No AUX device on either target; the CF-3300 answers
; A = $1A, CP/M's end of file (black-box probe).
; Evidence: probes/disk/auxinx.asm, evidence/auxin_callwatch.out, evidence/auxinx_both1.out.
k_546E:
auxin_body:
                call    con_chk
                ld      a, $1A
                ret
                ds      $5474 - $, $00
; $5474 is BDOS $04 AUXOUT's canonical entry. No AUX device exists on either target; the CF-3300
; answers E = 'A' with A = $41 (black-box probe): the char comes back in A.
; Evidence: evidence/auxout_callwatch.out, evidence/bdosx9_stock.out.
k_5474:
auxout_body:
                call    con_chk
                ld      a, e
                ret
; ff_endslot -- fat_find's end mark: a free slot too (ff_slot), and where the search stopped; not found. The entry's
; index is on the stack.
ff_endslot:
                pop     de
                call    ff_slot
                ld      a, e
                ld      (DIR_LAST), a
                scf
                ret
; boot_call0 -- step 5: enters the boot sector's code at $C01E with Cy = 0 ("custom boot"); boot_callc with the
; caller's Cy. Under the DOS_TRY mark, so a boot loader that falls back to $4022 asks the date as the references do.
; It is jumped to: its return goes to our caller, as the stack's place asks (init.asm), which calls boot_back when no
; system was loaded: the mark cleared, the BIOS back in page 0.
; Evidence: evidence/diskcorpus_rerun2.out.
boot_call0:
                xor     a               ; A = 0, Cy = 0 -> step-5 "custom boot" call
boot_callc:
                ld      hl, DOS_TRY
                ld      (BASENT_REQ), hl
                ld      de, $F368       ; DE / HL as the CF-3300 hands them
                ld      hl, $F323       ; to the boot code at both steps
                jp      BOOT_ENTRY
; dpb_mnt: fat_mount's success tail: the drive number at +0, the encoding from +1 (dpb_fill), then
; A = 0 / Cy = 0 as fat_mount always returned. Trashes BC, DE, HL.
dpb_mnt:
                call    dpb_ptr
                ld      (hl), a             ; +0 = the drive (0 / 1)
                inc     hl
                jp      dpb_fill
; fcb_ixn / fcb_drv -- fcb_ix (disk/kernel-errtext.asm) for the calls that take a name: a drive that does not exist gives A = $FF.
fcb_ixn:
                push    de
                pop     ix
fcb_drv:
                call    drv_ff
                jp      fcb_go
; bb_setrnd -- SETRND from $F37D: the same RR; A = L = $12 there, on all three references
bb_setrnd:
                push    de
                call    setrnd_body
                pop     ix                  ; the FCB
                ld      a, (ix+14)
                rrca
                and     $80
                ld      h, a                ; H = RS's low bit, at bit 7 (RS 1: HL = $8012)
                ; Evidence: evidence/setrnd_run2.out.
                ld      a, $12              ; A = L = $12
                ld      l, a
                ret

