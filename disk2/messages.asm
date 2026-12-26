; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; messages.asm -- 66h: the text of an error (Program Interface Specification, chapter 6; as kernel 2.20 gives them).

f_explain:                      ; B = the error, DE = 64 bytes. Out: the text; B = 0, or B as it was when there is no text of its own
        ld a,b
        ld (x_ptr),de
        ld (e_size),a
        ld hl,errtab
xp_1:   ld c,(hl)               ; the code, the text with bit 7 set in its last character
        inc hl
        inc c
        jr z,xp_num
        dec c
        ld b,a
        ld a,c
        cp b
        ld a,b
        jr z,xp_got
xp_2:   bit 7,(hl)
        inc hl
        jr z,xp_2
        jr xp_1
xp_ff:  ld hl,errff
xp_got: ld de,BOUNCE
        call xp_text
        ld b,0
        jr xp_end
xp_num: ld a,(e_size)           ; the table's end
        inc a
        jr z,xp_ff
        dec a
        ld hl,t_user
        cp 40h
        jr c,xp_3
        ld hl,t_system
xp_3:   ld de,BOUNCE
        call xp_text
        ld a,(e_size)
        ld c,0                  ; no leading zeros
        ld b,100
        call xp_dig
        ld b,10
        call xp_dig
        add a,'0'
        ld (de),a
        inc de
        ld a,(e_size)
        ld b,a
xp_end: push bc
        xor a
        ld (de),a
        ld hl,BOUNCE
        ex de,hl
        or a
        sbc hl,de
        inc hl
        ld b,h
        ld c,l
        call give
        pop bc
        ld de,(r_de)
        xor a
        ret
xp_dig: ld h,'0' - 1
xp_4:   inc h
        sub b
        jr nc,xp_4
        add a,b
        ld l,a
        ld a,h
        cp '0'
        jr nz,xp_5
        inc c
        dec c
        jr z,xp_6
xp_5:   ld (de),a
        inc de
        ld c,1
xp_6:   ld a,l
        ret
xp_text:
        ld a,(hl)
        and 7Fh
        ld (de),a
        inc de
        bit 7,(hl)
        inc hl
        jr z,xp_text
        ret
t_user: db "User error"," " + 80h
t_system:
        db "System error"," " + 80h
errff:  db "Incompatible dis","k" + 80h
errtab:
        db 0FEh,"Write erro","r" + 80h
        db 0FDh,"Disk erro","r" + 80h
        db 0FCh,"Not read","y" + 80h
        db 0FBh,"Verify erro","r" + 80h
        db 0FAh,"Data erro","r" + 80h
        db 0F9h,"Sector not foun","d" + 80h
        db 0F8h,"Write protected dis","k" + 80h
        db 0F7h,"Unformatted dis","k" + 80h
        db 0F6h,"Not a DOS dis","k" + 80h
        db 0F5h,"Wrong dis","k" + 80h
        db 0F4h,"Wrong disk for fil","e" + 80h
        db 0F3h,"Seek erro","r" + 80h
        db 0F2h,"Bad file allocation tabl","e" + 80h
        db 0F0h,"Cannot format this driv","e" + 80h
        db 0DFh,"Internal erro","r" + 80h
        db 0DEh,"Not enough memor","y" + 80h
        db 0DCh,"Invalid MSX-DOS cal","l" + 80h
        db 0DBh,"Invalid driv","e" + 80h
        db 0DAh,"Invalid filenam","e" + 80h
        db 0D9h,"Invalid pathnam","e" + 80h
        db 0D8h,"Pathname too lon","g" + 80h
        db 0D7h,"File not foun","d" + 80h
        db 0D6h,"Directory not foun","d" + 80h
        db 0D5h,"Root directory ful","l" + 80h
        db 0D4h,"Disk ful","l" + 80h
        db 0D3h,"Duplicate filenam","e" + 80h
        db 0D2h,"Invalid directory mov","e" + 80h
        db 0D1h,"Read only fil","e" + 80h
        db 0D0h,"Directory not empt","y" + 80h
        db 0CFh,"Invalid attribute","s" + 80h
        db 0CEh,"Invalid . or .. operatio","n" + 80h
        db 0CDh,"System file exist","s" + 80h
        db 0CCh,"Directory exist","s" + 80h
        db 0CBh,"File exist","s" + 80h
        db 0CAh,"File is already in us","e" + 80h
        db 0C9h,"Cannot transfer above 64","k" + 80h
        db 0C8h,"File allocation erro","r" + 80h
        db 0C7h,"End of fil","e" + 80h
        db 0C6h,"File access violatio","n" + 80h
        db 0C5h,"Invalid process i","d" + 80h
        db 0C4h,"No spare file handle","s" + 80h
        db 0C3h,"Invalid file handl","e" + 80h
        db 0C2h,"File handle not ope","n" + 80h
        db 0C1h,"Invalid device operatio","n" + 80h
        db 0C0h,"Invalid environment strin","g" + 80h
        db 0BFh,"Environment string too lon","g" + 80h
        db 0BEh,"Invalid dat","e" + 80h
        db 0BDh,"Invalid tim","e" + 80h
        db 0BCh,"RAM disk (drive H:) already exist","s" + 80h
        db 0BBh,"RAM disk does not exis","t" + 80h
        db 0BAh,"File handle has been delete","d" + 80h
        db 0B8h,"Invalid sub-function numbe","r" + 80h
        db 09Fh,"Ctrl-STOP presse","d" + 80h
        db 09Eh,"Ctrl-C presse","d" + 80h
        db 09Dh,"Disk operation aborte","d" + 80h
        db 09Ch,"Error on standard outpu","t" + 80h
        db 09Bh,"Error on standard inpu","t" + 80h
        db 08Fh,"Wrong version of comman","d" + 80h
        db 08Eh,"Unrecognized comman","d" + 80h
        db 08Dh,"Command too lon","g" + 80h
        db 08Bh,"Invalid paramete","r" + 80h
        db 08Ah,"Too many parameter","s" + 80h
        db 089h,"Missing paramete","r" + 80h
        db 088h,"Invalid optio","n" + 80h
        db 087h,"Invalid numbe","r" + 80h
        db 086h,"File for HELP not foun","d" + 80h
        db 085h,"Wrong version of MSX-DO","S" + 80h
        db 084h,"Cannot concatenate destination fil","e" + 80h
        db 083h,"Cannot create destination fil","e" + 80h
        db 082h,"File cannot be copied onto itsel","f" + 80h
        db 0B7h,"Invalid File Control Bloc","k" + 80h
        db 07Fh,"Insert MSX-DOS2 disk in drive ",7,":" + 80h
        db 07Eh,"Press any key to continue..."," " + 80h
        db 081h,"Cannot overwrite previous destination fil","e" + 80h
        db 0FFh
