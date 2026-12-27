; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; rom.asm -- bank 0 of the DOS 2 ROM: the cartridge header, and the start, which puts the kernel in place.
;
; The ROM is 64 KB, in banks of 16 KB that all appear in page 1, switched by a write to $7FF0, as openMSX models ASCII's cartridge.
; Without a memory mapper of 128 KB or more in the slot of page 3, it changes nothing: the kernel does not start (Program Interface
; Specification 2.20, 5.1).

        include "equates.inc"
        include "resident.inc"
        include "slots.inc"

        include "common.asm"
        db 0                    ; the bank
        jp init
        jp start
        jp bo_basic
        jp sysboot
        jp service

; INIT, from the ROM scan. The first disk ROM is the master, and counts in DEVICE that it is there; the disk ROMs after it see that, and
; only add their drives to DRVTBL (evidence/dos2k_slave_which.out). As kernel 2.20: it takes the memory from $F1C9, and claims H.RUNC. The
; kernel is put in place from there, when every ROM has had its turn: a turbo R has by then copied its ROMs to the RAM's highest segments.
init:   ld a,(DEVICE)
        or a
        ret nz                  ; an earlier disk ROM is the master
        di
        ld hl,NOTOP             ; what other ROMs have taken before us must leave room in page 3
        ld de,(HIMEM)
        sbc hl,de
        ret c
        ld a,h
        cp 4
        ret nc
        call ramslot
        ld a,d
        cp 8
        jp c,ram_off
        call ram_off
        ld bc,NOTOP - INITTOP
        call stackdown          ; the disk ROMs after us move the stack too, and count on it being just below STKTOP
        call lower
        ld hl,DEVICE
        inc (hl)
        ld hl,RAMAD0
        ld b,MASTER + 1 - RAMAD0
        call clear
        ld hl,DRVTBL
        ld b,20
        call clear
        ld a,6                  ; CTRL held: no second drive on a single mechanism
        call SNSMAT
        and 2
        ld (TWODRV),a
        ld hl,HOKVLD
        ld a,(hl)
        rra
        jr c,in_1
        set 0,(hl)              ; EXTBIO is valid from here on, with nobody behind it yet
        ld hl,EXTBIO
        ld de,EXTBIO + 1
        ld bc,3 * 5 - 1         ; and nobody behind the two after it, which a disk driver calls around a time without interrupts:
        ld (hl),0C9h            ; DISINT and ENAINT (System Specification, 3.1)
        ldir
in_1:   ld hl,rdslotreg         ; the disk ROMs after us call it
        ld de,RDPSL
        ld bc,3
        ldir
        ld hl,H_RUNC
        ld de,OLDRUNC
        ld bc,5
        ldir
        call romslot
        ld hl,H_RUNC
        ld (hl),0F7h            ; RST $30, the slot, the address, RET
        inc hl
        ld (hl),a
        inc hl
        ld de,e_start
        ld (hl),e
        inc hl
        ld (hl),d
        inc hl
        ld (hl),0C9h
        ret

rdslotreg:
        in a,(PSL)
        ret

clear:  ld (hl),0
        inc hl
        djnz clear
        ret

; HIMEM goes down by BC, and with it what BASIC has laid out below it: the file buffers, all closed, their table, the string space and the
; stack's place. Interrupts are off. Changes all but IX and IY.
lower:  ld (TMP + 2),bc
        ld de,(FILTAB)          ; the table, to its new place
        ld h,d
        ld l,e
        or a
        sbc hl,bc
        ex de,hl
        ld a,(MAXFIL)
        and 15
        inc a
        ld b,a
lo_lp:  push bc
        push de
        call lo_get
        ld (hl),0               ; closed
        ld b,h
        ld c,l
        pop hl
        ld (hl),c
        inc hl
        ld (hl),b
        inc hl
        ex de,hl
        pop bc
        djnz lo_lp
        ld hl,HIMEM
        call lo_one
        ld hl,MEMSIZ
        call lo_one
        ld hl,STKTOP
        call lo_one
        ld hl,SAVSTK
        call lo_one
        ld hl,NULBUF
        call lo_one
        ld hl,FILTAB
lo_one: push hl                 ; the word at HL less (TMP + 2)
        call lo_get
        ex de,hl
        pop hl
        ld (hl),e
        inc hl
        ld (hl),d
        ret
; HL = the word at HL, less (TMP + 2); DE = HL + 2. Changes AF, BC.
lo_get: ld c,(hl)
        inc hl
        ld b,(hl)
        inc hl
        ex de,hl
        ld h,b
        ld l,c
        ld bc,(TMP + 2)
        or a
        sbc hl,bc
        ret

; The stack goes down by BC, when it lies in the 2 KB below HIMEM; the stack pointer with it. Interrupts are off. Changes all but BC, IX, IY.
stackdown:
        pop de                  ; the way back
        ld (TMP),de
        ld (TMP + 2),bc
        ld hl,(HIMEM)
        or a
        sbc hl,sp
        jr c,sd_x
        ld a,h
        cp 8
        jr nc,sd_x
        ex de,hl                ; DE = how much
        ld hl,0
        add hl,sp
        push de
        push hl
        or a
        sbc hl,bc
        ld (TMP + 4),hl
        ex de,hl
        pop hl
        pop bc
        ldir
        ld sp,(TMP + 4)
        ld bc,(TMP + 2)
sd_x:   ld hl,(TMP)
        jp (hl)

; Page 2 as ramslot found it, from C and IX. Changes AF.
ram_off:
        ld a,1
        out (MAP_P2),a
        push hl
        push ix
        pop hl
        ld a,l
        bit 7,c
        jr z,ro_1
        ld (SSL),a
ro_1:   ld a,h
        out (PSL),a
        pop hl
        ret

; Selects the slot of page 3 in page 2 and counts the segments there. Out: C = the slot, D = the segments (0: no mapper), IX = for ram_off.
ramslot:
        call page3slot
        in a,(PSL)
        ld h,a
        ld a,(SSL)
        cpl
        ld l,a
        push hl
        pop ix
        call ram2
        jp countsegs

; The first H.RUNC: the kernel's start. The hook is given back first, and called, for who had it before.
start:  push af
        push bc
        push de
        push hl
        push ix
        push iy
        di
        ld hl,OLDRUNC
        ld de,H_RUNC
        ld bc,5
        ldir
        xor a
        ld (DEVICE),a
        ld (TWODRV),a
        ld hl,INITTOP           ; how much lower our places are, for what other ROMs have taken
        ld de,(HIMEM)
        or a
        sbc hl,de
        push hl
        ld bc,INITTOP - DOS2TOP
        call stackdown
        call lower
        pop hl
        ld (TMP + 6),hl
        call ramslot
        push bc
        push ix
        call install
        pop ix
        pop bc
        call ram_off
        call basicram
        ld a,(TXTTAB + 1)
        or a
        jr z,st_dos             ; a machine without BASIC
        call hooks
        ld b,16                 ; a BASIC program in a cartridge: BASIC runs it by itself
        ld de,4
        ld hl,SLTATR + 2
st_1:   bit 7,(hl)
        jr nz,st_end
        add hl,de
        djnz st_1
        ld a,(H_STKE)           ; a cartridge that wants to start after Disk BASIC: BASIC calls it when it runs our line
        cp 0C9h
        ld a,2
        jr nz,st_bas
st_dos: ld a,7                  ; the bell, and an empty screen
        rst 18h                 ; OUTDO, as 2.20
        ld a,12
        rst 18h
        call boot
        ld a,0F3h
        ld (WARMF),a
        ld a,(TXTTAB + 1)
        or a
        jr z,st_end
        ld a,1
st_bas: push af
        ei
        call H_RUNC             ; who had it before
        pop af
        jp hkent + 3 * H_DBASIC
st_end: pop iy
        pop ix
        pop hl
        pop de
        pop bc
        pop af
        jp H_RUNC

; Disk BASIC's part of page 3, between HIMEM and the kernel's: see equates.inc. Changes AF, BC, DE, HL.
basicram:
        ld hl,(DOSLOW)
        ld de,-512
        add hl,de
        ld (SECBUF),hl
        call basicvar
        ld hl,200h
        ld (SECSIZE),hl
        ld hl,(SSECBUF)
        inc h
        inc h
        ld (DTAEND),hl
        xor a
        ld (MBRFLAG),a
        ld (BOOTDRV),a
        ld (LOGDRV),a
        ret
; The 13 bytes below (SECBUF). MSX-DOS uses them, so also when BASIC starts from there. Changes AF, BC, DE, HL.
basicvar:
        ld hl,(SECBUF)
        ld de,-13
        add hl,de
        ld b,13
        push hl
        call clear
        pop hl
        ld de,CV_H1 - CV_STUB
        add hl,de
        dec b                   ; FFh
        ld (hl),b
        inc hl
        ld (hl),b
        inc hl
        ld (hl),b
        ld de,CV_X - CV_RL
        add hl,de
        ld (hl),'\'
        ret

; Disk BASIC's hooks: RST $30, this ROM's slot, the entry, RET. Changes AF, BC, DE, HL.
hooks:  ld hl,hooktab
        ld de,hkent
        ld b,HOOKN
hs_lp:  push bc
        ld c,(hl)
        inc hl
        ld b,(hl)
        inc hl
        push hl
        ld h,b
        ld l,c
        ld (hl),0F7h
        inc hl
        ld a,(MASTER)
        ld (hl),a
        inc hl
        ld (hl),e
        inc hl
        ld (hl),d
        inc hl
        ld (hl),0C9h
        inc de
        inc de
        inc de
        pop hl
        pop bc
        djnz hs_lp
        ret
hooktab:
        include "hooks.inc"

page3slot:
        in a,(PSL)
        rlca
        rlca
        and 3
        ld c,a
        ld b,0
        ld hl,EXPTBL
        add hl,bc
        ld a,(hl)
        and 80h
        ret z
        or c
        ld c,a
        ld a,(SSL)
        cpl
        and 0C0h
        rrca
        rrca
        rrca
        rrca
        or c
        ld c,a
        ret

; Slot C in page 2. Changes AF, B.
ram2:   ld a,c
        and 3
        rlca
        rlca
        rlca
        rlca
        ld b,a
        in a,(PSL)
        and 0CFh
        or b
        out (PSL),a
        ld a,c
        rlca
        ret nc
        ld a,c
        and 0Ch
        rlca
        rlca
        ld b,a
        ld a,(SSL)
        cpl
        and 0CFh
        or b
        ld (SSL),a
        ret

; D = the number of segments of the mapper in page 2, at most 255; 0: no mapper, or page 3 does not hold segment 0. Every byte is put back.
; A segment beyond the last one is an earlier one again, first of all segment 0, which page 3 shows.
countsegs:
        ld d,0
        ld hl,8000h
        xor a
        out (MAP_P2),a
        call alters
        ret nc
cn_lp:  inc d
        ld a,d
        inc a
        ret z                   ; 255
        ld a,d
        out (MAP_P2),a
        ld b,(hl)
        ld a,b
        cpl
        ld (hl),a
        cp (hl)
        ld (hl),b
        ret nz                  ; no RAM
        call alters
        jr nc,cn_lp
        ret

; Carry: another byte at HL is another byte at $C000. Changes AF, B, E.
alters: ld a,(0C000h)
        ld e,a
        ld b,(hl)
        ld a,b
        cpl
        ld (hl),a
        ld a,(0C000h)
        ld (hl),b
        cp e
        scf
        ret nz
        or a
        ret

; The kernel into its place. C = the slot, D = the segments, (TMP + 6) = how much lower the page-3 part lies than its nominal place.
; That part is made ready in the kernel's data segment, in page 2, 16 KB below its nominal place.
P2      equ 4000h
install:
        ld e,0                  ; a turbo R's last four segments stand in for its ROMs in the R800's DRAM mode
        ld a,(MSXVER)
        cp 3
        jr c,is_0
        ld e,4
is_0:   ld a,d                  ; below them the kernel's code and data
        sub e
        sub 2
        out (MAP_P2),a
        push bc
        push de
        ld hl,RESIDENT - P2
        ld de,RESIDENT - P2 + 1
        ld bc,DTA - RESIDENT - 1
        ld (hl),0
        ldir
        ld hl,resimage
        ld de,RESIDENT - P2
        ld bc,RESLEN
        ldir
        ld hl,slimage
        ld de,SLOTS - P2
        ld bc,SLLEN
        ldir
        pop de
        pop bc

        ld (p_data + 1 - P2),a
        inc a
        ld (p_code + 1 - P2),a
        ld a,c                  ; the slot, for pages 0 and 2
        call both
        ld (p_psl + 1 - P2),a
        and 0Fh
        rlca
        rlca
        ld (p_x1p + 1 - P2),a
        ld a,c
        rrca
        rrca
        call both
        ld (p_ssl + 1 - P2),a
        and 0Fh
        rlca
        rlca
        ld (p_x1s + 1 - P2),a
        ld a,c
        and 3
        add a,SLTTBL & 255
        ld (p_sl2 + 1 - P2),a
        ld (p_sl4 + 1 - P2),a
        ld (p_sl7 + 1 - P2),a
        bit 7,c
        jr nz,is_1
        xor a                   ; not expanded: no secondary register to write
        ld hl,p_sl2 - P2
        call nop3
        ld hl,p_sl4 - P2
        call nop3
        ld hl,p_sl7 - P2
        call nop3
        ld hl,p_wr1 - P2
        call nop3
        ld hl,p_wr2 - P2
        call nop3
        ld hl,p_wr4 - P2
        call nop3
        ld hl,p_wr5 - P2
        call nop3
        ld hl,p_wr6 - P2
        call nop3
        ld hl,p_wr7 - P2
        call nop3
is_1:   ld a,(EXPTBL)           ; the main ROM's slot
        and 3
        ld (p_mpri + 1 - P2),a
        ld b,a
        ld a,c
        and 83h
        xor b
        cp 80h                  ; the same primary slot as the RAM's, expanded
        jr nz,is_2
        ld a,(EXPTBL)
        rrca
        rrca
        and 3
        ld (p_msub + 1 - P2),a
        push bc
        push de
        ld hl,p_wr2 - P2        ; LD (SSL),A
        ld de,p_wr3 - P2
        ld bc,3
        ldir
        pop de
        pop bc
is_2:   push bc                 ; the mapper variable table: the primary one, then the others
        push de
        push bc
        ld hl,BOUNCE
        call down
        pop bc
        push hl
        call others
        pop de
        ld hl,VARTOP - P2
        jr is_6
is_5:   push bc                 ; the slot, the segments, and how many are free
        ld bc,-8
        add hl,bc
        ld a,(de)
        inc de
        ld (hl),a
        inc hl
        ld a,(de)
        inc de
        ld (hl),a
        inc hl
        ld (hl),a
        dec hl
        dec hl
        pop bc
is_6:   dec b
        jp p,is_5
        ld bc,-8
        add hl,bc
        push hl
        ld bc,P2
        add hl,bc
        ld (vartab - P2),hl
        pop hl
        pop de
        pop bc
        ld (hl),c
        inc hl
        ld (hl),d
        inc hl
        ld a,e
        add a,6
        ld b,a
        ld a,d
        sub b
        ld (hl),a
        inc hl
        ld (hl),b

        ld a,c
        ld hl,RAMAD0
        ld b,4
is_3:   ld (hl),a
        inc hl
        djnz is_3
        push de
        call romslot
        pop de
        ld (MASTER),a
        ld a,22h
        ld (DOSVER),a
        ld hl,DRVTBL            ; the drives of all disk ROMs
        ld bc,4 * 256
is_4:   ld a,(hl)
        add a,c
        ld c,a
        inc hl
        inc hl
        djnz is_4
        ld (DRIVES),a
        push de
        ld hl,DTA               ; every drive's parameter block gets the drive's number, and the address where the FAT can be seen
        call down
        ex de,hl
        ld hl,512 + 19
        add hl,de               ; the RAM disk's gets only that
        ld (hl),e
        inc hl
        ld (hl),d
        ld hl,DPBLIST
        ld a,(DRIVES)
        ld b,a
        ld c,0
        or a
        jr z,is_9
is_7:   push hl
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        or h
        jr z,is_8
        ld (hl),c
        push bc
        ld bc,19
        add hl,bc
        pop bc
        ld (hl),e
        inc hl
        ld (hl),d
is_8:   pop hl
        inc hl
        inc hl
        inc c
        djnz is_7
is_9:   ld a,c                  ; the drives that are not there have none
        cp 8
        jr nc,is_10
        ld (hl),b
        inc hl
        ld (hl),b
        inc hl
        inc c
        jr is_9
is_10:  pop de

        push de                 ; the page-3 part to its place
        ld hl,resreloc
        ld de,RESIDENT - P2
        call reloc
        ld hl,slreloc
        ld de,SLOTS - P2
        call reloc
        ld hl,SLOTS
        call down
        ld (DOSLOW),hl
        ld (DOSLOW + 2),hl      ; ASCII's MSXDOS2.SYS looks here
        ld hl,KSTACK
        call down
        ld (DOSSP),hl
        ld a,(BASRVN)
        rrca
        rrca
        rrca
        rrca
        and 7
        ld (DATEFMT),a
        ld hl,SLOTS
        call down
        ex de,hl
        ld hl,SLOTS - P2
        ld bc,SLLEN
        ldir
        ld hl,EXTBIO            ; EXTBIO: ours first, then who was there
        ld de,oldext - P2
        ld bc,5
        ldir
        ld hl,RESIDENT
        call down
        ex de,hl
        ld hl,RESIDENT - P2
        ld bc,DTA - RESIDENT
        ldir
        ld hl,jumps - P2
        ld de,JUMPTAB
        ld bc,16 * 3
        ldir
        ld hl,DISKHOOKS         ; the disk system's hooks do nothing until someone takes them; disk drivers call some
        ld de,DISKHOOKS + 1
        ld bc,DISKHOOKN - 1
        ld (hl),0C9h
        ldir
        ld hl,(v_prompt - P2)   ; but this one
        ld (DISKHOOKS + 1),hl
        ld a,0C3h
        ld (DISKHOOKS),a
        ld (EXTBIO),a
        ld (SYSTEM),a
        ld (XFER),a
        ld (RAMPAGE1),a
        ld (ROMPAGE1),a
        ld (DOSFN),a
        ld (AUXIN),a
        ld (AUXOUT),a
        ld hl,AUXINH
        ld (AUXIN + 1),hl
        ld (hl),3Eh             ; LD A,$1A; RET
        inc hl
        ld (hl),1Ah
        inc hl
        ld (hl),0C9h
        ld hl,AUXOUTH
        ld (AUXOUT + 1),hl
        ld (hl),0C9h
        ld hl,(v_dosfn - P2)
        ld (DOSFN + 1),hl
        ld hl,(v_rom1 - P2)
        ld (ROMPAGE1 + 1),hl
        ld hl,(v_xfer - P2)
        ld (XFER + 1),hl
        ld hl,(v_ram1 - P2)
        ld (RAMPAGE1 + 1),hl
        ld hl,DTA
        call down
        ld (SSECBUF),hl
        ld hl,(v_ext - P2)
        ld (EXTBIO + 1),hl
        ld hl,(v_bdos - P2)
        ld (SYSTEM + 1),hl
        ld hl,(v_err - P2)
        ld (DISKVECT),hl
        ld hl,(v_brk - P2)
        ld (BREAKVECT),hl
        ld hl,(v_start - P2)
        ld (TMP + 4),hl

        ld hl,KSTKLOW           ; bank 1 to the code segment; the copier runs in page 3
        call down
        push hl
        ex de,hl
        ld hl,copier
        ld bc,COPYLEN
        ldir
        pop hl
        ld a,(p_code + 1 - P2)
        out (MAP_P2),a
        call jphl
        ld hl,kerreloc
        ld de,8000h
        call reloc
        pop de
        ld b,d                  ; the kernel's own start
        ld c,e
        ld hl,(TMP + 4)
jphl:   jp (hl)

; The memory mappers in other slots than C, at most three: the slot and the segments of each go to HL. Out: B = their number. The data segment is
; in page 2 again. Page 0 is the BIOS.
others: ld a,(p_data + 1 - P2)
        push af
        push bc
        ld de,4 * 256           ; D = the slots to go; E = how many there are
        ld b,0                  ; B = the slot
ot_1:   ld a,b
        and 3
        push hl
        ld hl,EXPTBL
        add a,l
        ld l,a
        ld a,(hl)
        pop hl
        and 80h
        or b
        ld b,a
        cp c
        call nz,ot_look
        bit 7,b
        jr z,ot_2
        ld a,b                  ; the next secondary slot
        add a,4
        ld b,a
        bit 4,a
        jr z,ot_1
ot_2:   ld a,b
        and 3
        inc a
        ld b,a
        dec d
        jr nz,ot_1
        ld d,e
        pop bc
        call ram2
        pop af
        out (MAP_P2),a
        ld b,d
        ret
ot_look:
        ld a,e
        cp 3
        ret z
        push bc
        push de
        push hl
        ld a,b
        push af
        ld h,80h
        call 0024h              ; ENASLT
        call countother
        pop af
        pop hl
        ld b,d
        pop de
        ld c,a
        ld a,b
        cp 2                    ; one segment, or none: that is no mapper
        jr c,ot_4
        ld (hl),c
        inc hl
        ld (hl),b
        inc hl
        inc e
ot_4:   pop bc
        ret
; D = the segments of the mapper in page 2, at most 255; 0 when there is no RAM. As countsegs, but by its own segment 0.
countother:
        ld d,0
        ld hl,8000h
co_1:   ld a,d
        out (MAP_P2),a
        ld b,(hl)
        ld a,b
        cpl
        ld (hl),a
        cp (hl)
        jr nz,co_3              ; no RAM
        ld a,d
        or a
        jr z,co_2
        xor a                   ; is it segment 0 again?
        out (MAP_P2),a
        ld a,(hl)
        cp e
        ld a,d
        out (MAP_P2),a
        jr nz,co_3
co_2:   ld (hl),b
        xor a
        out (MAP_P2),a
        ld e,(hl)               ; what segment 0 has there
        inc d
        ld a,d
        inc a
        jr nz,co_1
        ret
co_3:   ld (hl),b
        ret

; A = this ROM's slot. Changes DE, HL.
romslot:
        in a,(PSL)
        rrca
        rrca
        and 3
        ld e,a
        ld d,0
        ld hl,EXPTBL
        add hl,de
        ld a,(hl)
        and 80h
        jr z,rs_1
        ld hl,SLTTBL            ; expanded: what is in its secondary register
        add hl,de
        ld a,(hl)
        and 0Ch
        or 80h
rs_1:   or e
        ret

both:   and 3                   ; bits 0 and 1 for page 0, and the same in bits 4 and 5 for page 2. Changes B.
        ld b,a
        rlca
        rlca
        rlca
        rlca
        or b
        ret

nop3:   ld (hl),a
        inc hl
        ld (hl),a
        inc hl
        ld (hl),a
        ret

; From the kernel's romcall: A = the service. HL = a place in page 3 to use, for the start has moved the kernel's part of it. The stack is there too; of the
; other pages nothing is known.
service:
        dec a
        jp z,bootpart
        dec a
        jp z,ramlay
        dec a
        jp z,clock
        jp explain

copier: ld a,1
        ld (BANKSEL),a
        ld hl,4000h
        ld de,8000h
        ld bc,4000h - 16        ; up to the switch: writing never happens there, and the kernel is shorter
        ldir
        xor a
        ld (BANKSEL),a
        ret
COPYLEN equ $ - copier

; The words that hold a page-3 address, less (TMP + 6). HL = the list: per word the distance from the one before, FFh for 254 and no word, 0 at
; the end; DE = where the part is.
reloc:  ld a,(hl)
        inc hl
        or a
        ret z
        cp 0FFh
        jr nz,re_1
        dec a
        add a,e
        ld e,a
        jr nc,reloc
        inc d
        jr reloc
re_1:   add a,e
        ld e,a
        jr nc,re_2
        inc d
re_2:   push hl
        ld h,d
        ld l,e
        push hl
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        call down
        ld b,h
        ld c,l
        pop hl
        ld (hl),c
        inc hl
        ld (hl),b
        pop hl
        jr reloc
; HL = HL - (TMP + 6). Changes BC.
down:   ld bc,(TMP + 6)
        or a
        sbc hl,bc
        ret
down_de:
        ex de,hl
        call down
        ex de,hl
        ret

resimage:
        incbin "resident.bin"
RESLEN  equ $ - resimage
resreloc:
        incbin "resident.rel"
slimage:
        incbin "slots.bin"
SLLEN   equ $ - slimage
slreloc:
        incbin "slots.rel"
kerreloc:
        incbin "kernel.rel"

        include "boot.asm"
        include "romtext.asm"
        include "bootprog.asm"
        include "ramlay.asm"
        include "clock.asm"
        end
