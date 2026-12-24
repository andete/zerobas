; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; CLEAN-ROOM: own design; see docs/clean-room-policy.md.
;
; loader/pieces.asm -- the routines the small BASIC has instead of the full one's.
; tools/loader_rom.py takes every other routine from basic/ and sub/. A label here
; replaces the routine of that name. A piece goes into the ROM when something uses it; an empty
; line ends a piece.

; --- start-up: one ROM, so there is no second one to look for -----------------
; SCNCNT := 1 has the keyboard answer from here on; the envelope speed is the BIOS's.
sub_first:
                ld      a,1
                ld      (SCNCNT),a
                ld      a,$F1
                ld      ($F3E8),a
                ld      a,11
                out     ($A0),a
                ld      a,$8B
                out     ($A1),a
                call    is_japan
                ret     nz
                ld      a,39                ; SCREEN 0's columns on a Japanese machine; boot_wa has set 37
                ld      (LINL40),a
                ret

; the stack from STKTOP, a cartridge's program, then the disk ROM's start-up line
boot_run:
                ld      sp,(SAVSTK)
                ld      hl,$FFFF
                ld      (CURLIN),hl         ; no program line yet: an error names none
                ld      a,2
                ld      (PRMWANT),a         ; the build with a prompt shows it when the program ends
                call    brom_run
                call    autoexec_run
                jp      repl

; no line editor: a program that ends leaves its screen as it is
repl:
repl_done:
                ei
                jr      repl

; the disk ROM leaves RUN"AUTOEXEC.BAS at BUF+10 when that file is on the disk
autoexec_run:
                ld      hl,LINEBUF + 13
                ld      a,(hl)
                cp      '"'
                ret     nz
                jp      ls_run

; --- errors: a number, no texts ------------------------------------------------
rerr_msg:
                jp      rerr_unprintable

pm_sub:
                push    bc
                push    de
                push    hl
                ld      hl,pm_error
                call    print_string
                ld      a,(ERRFLG)
                ld      l,a
                ld      h,0
                call    ln_div_entry
                pop     hl
                pop     de
                pop     bc
                ret
pm_error:
                db      "Error ",0

; --- the string engine, called directly -----------------------------------------
; The parameter block is built on the stack as the full BASIC's sh_go does.
; Out: HL, DE, BC from the block, Z = no error. IY is kept.
sh_go:
                push    iy
                push    bc                  ; blk+6
                push    de                  ; blk+4
                push    hl                  ; blk+2
                ld      h,a
                push    hl                  ; blk+0 = L, blk+1 = the op
                ld      hl,0
                add     hl,sp
                call    she_dispatch
                pop     af                  ; A = blk+1: ERR
                pop     hl
                pop     de
                pop     bc
                pop     iy
                or      a
                ret

; a routine of the second ROM, its address in IX. Out: CF=0, "there is a second ROM"
subrom_call:
                call    p1cb
                or      a
                ret

; SIN, COS, TAN, ATN, RND: in A = the token
evmc_total:
                ld      hl,mt_table
mt_next:
                cp      (hl)
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                jr      nz,mt_next
                push    de
                call    evmc_prologue
                pop     hl
                jp      evmc_dispatch
mt_table:
                db      ATN_TOKEN
                dw      SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_ATN
                db      SIN_TOKEN
                dw      SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_SIN
                db      COS_TOKEN
                dw      SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_COS
                db      TAN_TOKEN
                dw      SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_TAN
                db      RND_TOKEN
                dw      SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_RND

; a call by the address in IX
p1cb:
                jp      (ix)

zb_chsns:
                jp      CHSNS

relink:
                jp      relink_body

; --- LOAD, RUN "name", BLOAD: disk only -------------------------------------------
ex_ls:                                      ; C = the statement's token, HL = the cursor
                ld      a,c
                cp      LOAD_TOKEN
                jr      z,ls_load
                cp      BLOAD_TOKEN
                jr      z,ls_bload
ls_run:
                call    ls_open
                ld      a,1
                ld      (RUNFLAG),a
                call    disk_prog_load
                jp      ls_run_top
ls_load:
                inc     hl                  ; past the LOAD token
                call    ls_open
                call    disk_prog_load
                ld      a,(RUNFLAG)
                or      a
                jp      nz,ls_run_top       ; ,R
                jp      end_line_end
ls_open:                                    ; the name, the disk ROM's file block, ,R
                call    fname_expr
                call    nodisk_dev
                call    ls_fcb_merg
                jp      ls_pcr_load
ls_bload:
                inc     hl                  ; past the BLOAD token
                call    fname_expr
                ld      (BL_PTR),hl
                call    nodisk_dev
                call    ls_fcb
; H.PARD takes BLOAD over: the disk ROM knows it by the return address $6EC9
ms_bload:
                ld      de,$6EC9
                jp      msb_go
ext_name:                                   ; a cartridge has no device here: always a file's name
                or      a
                ret

rnd_ext:
                jp      sid_badmode

pcz_file:                                   ; HL is on the stack
                jp      pcz_pop

nodisk_dev:                                 ; without a disk ROM there is no file to load
                call    diskslot_test
                ret     nz
                jp      stmt_error
disk_prog_load:
                call    ms_load_open
                jp      z,stmt_error        ; a program saved as text needs the tokeniser
                ld      a,(RUNFLAG)
                neg                         ; 1 -> $FF
                ld      (FILNAM),a
                ld      a,56
                or      a                   ; under H.BINL's return: an AF with Z clear, the sign of a LOAD
                push    af
                call    H_BINL
                pop     af
                jp      raise_error

; --- FRE, VDP(n)= -----------------------------------------------------------------
; FRE(n) leaves out what the evaluator itself holds on the stack: a few bytes more than the full BASIC says
fre_go:
                jp      sh_go
; VDP(n)= is the one drawing operation here: straight to the register write
spr_tenant:
                xor     a
                ld      (GFX_RES),a
                call    gfx_vdp_wr
                ld      a,(GFX_RES)
                or      a
                ret     z
                jp      raise_error

; --- CLOSE, MAXFILES, KEY, SCREEN's sprite size -------------------------------------
ex_close:
                jp      fs_close
ex_maxfiles:
                jp      fs_maxfiles
scr_key:                                    ; KEY ON and KEY OFF
                call    stmt_bare_end
                ld      ix,ERAFNK
                cp      OFF_TOKEN
                jr      z,sck_fnk
                ld      ix,DSPFNK
                cp      ON_TOKEN
                jp      nz,stmt_error
                jp      sck_fnk
scs_mode_save:
                ld      a,(RG1SAV)
                and     $03
                ld      (GFX_SSIZE),a
                ret
scs_mode_restore:
scs_spr:
                jp      gfx_spr_size_apply

; a disk ROM opens file 0 for BLOAD only, by the name its parse of the name just left: LOAD's own way does it
ms_open0:
                push    de
                push    hl
                ld      c,e
                call    ms_save_open
                pop     hl
                pop     de
                ret

; --- The start: C-BIOS's four MSX1 variants use this one ROM --------------------------
; Z-flag: a Japanese main ROM (the low half of $002B, the character set, is 0). Clobbers A.
is_japan:
                ld      a,($002B)
                and     $0F
                ret
; A Japanese machine starts in SCREEN 1, the others in SCREEN 0, as the CF-3300 and the VG-8020.
start_screen:
                call    is_japan
                jp      z,INIT32
                jp      INITXT

; --- MS-BASIC's fixed addresses that a disk ROM or a game enters ------------------------
at_406F:        jp      zb_error            ; ERROR
at_409B:        jp      repl                ; READYR
at_4173:        jp      boot_run            ; the line after BUF+9
at_4253:        jp      ms_linker           ; LINKER
at_4601:        jp      newstt_go           ; NEWSTT
at_4666:        jp      zb_chrgtr           ; CHRGTR
at_475A:        jp      usr_fcerr           ; Illegal function call
at_4AFF:        jp      ms_xora             ; the end of a disk ROM's FILES, COPY and BLOAD
at_4C64:        jp      zb_frmevl           ; FRMEVL
at_4EF8:        ex      de,hl               ; a game returns to these four instructions
                sub     c
                cpl
                ret
at_542F:        jp      zb_frmqnt           ; FRMQNT
at_67D0:        jp      zb_frestr           ; FRESTR
at_6A0E:        jp      ms_namfil           ; the file name at HL
at_6AFA:        jp      ms_open0            ; file 0 opened
at_6C1C:        jp      ms_clsall           ; the open files closed
at_6CF3:        jp      lh_back             ; after the program of a BLOAD,R
at_6EC9:        jp      ms_bload_ret        ; the word BLOAD's name parse returns to
at_6EF4:        jp      ms_bload_end        ; after a disk ROM's BLOAD
at_6F0B:        jp      zb_frmqnt           ; an address of BLOAD
at_6F1D:        jp      msf_node            ; after H.POSD
at_72D4:        push    bc                  ; a byte from the tape in A
                push    de
                push    hl
                call    TAPIN
                pop     hl
                pop     de
                pop     bc
                jp      c,dpl_dio
                ret
at_72E9:        push    bc                  ; the start of a block on the tape
                push    de
                push    hl
                call    TAPION
                pop     hl
                pop     de
                pop     bc
                jp      c,dpl_dio
                ret
at_7323:        ld      a,(TTYPOS)          ; a new line, unless at the line's start
                or      a
                ret     z
                jp      print_crlf          ; $7328: a new line
at_739A:        xor     a                   ; a disk ROM returns here to run what it loaded: file 0 closed first
                call    ms_close_a
                call    ms_linker
                jp      run_prog
at_73AC:        jp      $739E               ; RUN
at_7D2F:        dw      start_screen        ; the start-up screen
                jp      init_ceil           ; $7D31: the version line
