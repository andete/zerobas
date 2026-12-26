; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; calls.asm -- the kernel's start, and which routine does which function.
;
; A routine gets the caller's A, BC, DE and HL (r_ix: IX) and leaves its results there, with the error in A from function 40h on.

; B = the number of segments of the primary mapper, C = how many of the last ones are taken already. Interrupts are off.
kinit:  push bc
        ld hl,DATA
        ld de,DATA + 1
        ld bc,3FFFh
        ld (hl),0
        ldir
        ld hl,DTA
        ld (dtaptr),hl
        pop bc
        ld hl,segstat           ; the basic 64 KB is the system's, and so are the two highest and those above them
        ld a,SEG_SYS
        ld (hl),a
        inc l
        ld (hl),a
        inc l
        ld (hl),a
        inc l
        ld (hl),a
        ld l,b
        ld b,c
        inc b
        inc b
ki_top: dec l
        ld (hl),a
        djnz ki_top
        xor a
        ld (rd_set),a
        ld hl,records + R_NUM
        ld de,RECSIZE
        ld bc,RECORDS * 256 + 1
ki_num: ld (hl),c
        inc c
        add hl,de
        djnz ki_num
        call stdopen            ; handles 0 to 4
        jp drvinit

kbdos:  ld a,(r_bc)
        ld (fn),a
        cp FNCOUNT
        jr nc,k_none
        ld l,a
        ld h,0
        add hl,hl
        ld de,fntab
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        or h
        jr z,k_none
        ld de,k_done
        push de
        push hl
        ld hl,callno            ; a drive's disk is looked at once per call
        inc (hl)
        call z,newround
        ld bc,(r_bc)
        ld de,(r_de)
        ld hl,(r_hl)
        ld a,(r_a)
        ret
k_done: ld (r_bc),bc
        ld (r_de),de
        ld (r_hl),hl
        ld (r_a),a
        ld b,a
        ld a,(fn)
        cp 65h
        ret z                   ; it has just cleared the last error
        cp 40h
        ld a,b
        jr nc,k_err
        xor a                   ; the functions from CP/M give no error
k_err:  ld (lasterr),a
        ret
k_none: ld a,(fn)               ; the FCB functions are not made yet: they fail as such a call fails, with FFh
        cp 0Fh
        jr c,k_no
        cp 29h
        jr nc,k_no
        ld a,0FFh
        ld (r_a),a
        ld (r_hl),a
        ld a,E_IBDOS
        jr k_err
k_no:   ld a,E_IBDOS
        ld (r_a),a
        jr k_err

f_cpmver:                       ; 0Ch
        ld a,22h
        ld hl,0022h
        ld b,0
        ret
newround:
        inc (hl)
        ld hl,drvtab + D_CALL
        ld de,32
        ld b,MAXDRV
nr_1:   ld (hl),d
        add hl,de
        djnz nr_1
        ret
f_login:                        ; 18h: a bit per drive
        ld a,(DRIVES)
        ld b,a
        ld hl,0
        or a
        ret z
lg_1:   scf
        adc hl,hl
        djnz lg_1
        xor a
        ret
f_seldsk:                       ; 0Eh: E = the drive, 0 = A:. Out: L = the number of drives
        ld hl,(DRIVES)
        ld h,0
        ld a,e
        cp l
        jr nc,sd_no
        inc a
        ld (curdrv),a
sd_no:  ld a,l
        ret
f_curdrv:                       ; 19h
        ld a,(curdrv)
        dec a
        ld b,0
        ld h,b
        ld l,a
        ret
f_setdta:                       ; 1Ah
        ld (dtaptr),de
        ret
f_verify:                       ; 2Eh
        ld a,e
        or a
        jr z,fv_1
        ld a,0FFh
fv_1:   ld (verify),a
        ret
f_getdta:                       ; 57h
        ld de,(dtaptr)
        xor a
        ret
f_getvfy:                       ; 58h
        ld a,(verify)
        ld b,a
        xor a
        ret
f_error:                        ; 65h
        ld hl,lasterr
        ld b,(hl)
        xor a
        ld (hl),a
        ret
f_dosver:                       ; 6Fh: the kernel's version, and MSXDOS2.SYS's, which is not there
        ld bc,0220h
        ld de,0
        xor a
        ret

fntab:  dw f_term0,f_conin,f_conout,f_auxin,f_auxout,f_lstout,f_dirio,f_dirin                 ; 00
        dw f_innoe,f_strout,f_bufin,f_const,f_cpmver,f_dskrst,f_seldsk,0
        dw 0,0,0,0,0,0,0,0                                                              ; 10
        dw f_login,f_curdrv,f_setdta,f_alloc,0,0,0,0
        dw 0,0,0,0,0,0,0,0                                                              ; 20
        dw 0,0,f_gdate,f_sdate,f_gtime,f_stime,f_verify,f_rdabs
        dw f_wrabs,f_dparm,0,0,0,0,0,0                                                  ; 30
        dw 0,0,0,0,0,0,0,0
        dw f_ffirst,f_fnext,f_fnew,f_open,f_create,f_close,f_ensure,f_dup               ; 40
        dw f_read,f_write,f_seek,f_ioctl,f_htest,f_delete,f_rename,f_move
        dw f_attr,f_ftime,f_hdelete,f_hrename,f_hmove,f_hattr,f_hftime,f_getdta         ; 50
        dw f_getvfy,f_getcd,f_chdir,f_parse,f_pfile,f_chkchr,f_wpath,f_flush
        dw f_fork,f_join,f_term,0,0,f_error,f_explain,f_format                          ; 60
        dw f_ramd,f_buffer,f_assign,f_genv,f_senv,f_fenv,f_dskchk,f_dosver
        dw f_redir                                                                      ; 70
FNCOUNT equ ($ - fntab) / 2
