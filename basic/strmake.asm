; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; strmake.asm -- making a string: the space for it, its temporary, its bytes.
;
; CLEAN-ROOM: own design, on the published cells: FRETOP (the last free byte: the string
; space is used downward from there), STKTOP (its floor, the byte below the space) and the
; temporaries at TEMPPT. Checked black-box against the VG-8020 by
; probes/basic/basic_probe_strpeak.py and basic_probe_strtop.py.
;
; Every operation makes one new string from its operands where they are; then the operands
; leave the temporaries, the newer first, and the result goes on. Only a full string space
; calls the sub-ROM, to collect garbage. A descriptor stays put during that, a body does
; not: a body's address is read after str_room, never before.

; --- str_room: A = a length -> DE = that many bytes of string space (0 for length 0).
; Keeps A; clobbers BC, HL, and with a collection IX, IY. Out of string space is raised.
str_room:
                or      a
                ld      de,0
                ret     z
                ld      c,a
                call    srm_try
                jr      nc,srm_ok
                push    bc
                ld      a,SHOP_GC
                call    sh_go_g
                pop     bc
                call    srm_try
                ld      a,ERRNO_STROOM
                jp      c,raise_now
srm_ok:
                ld      a,c
                ret
srm_try:                                    ; C = the length -> DE; CF: no room
                ld      hl,(FRETOP)
                ld      b,0
                or      a
                sbc     hl,bc
    IF CLEARPOOL
                ld      de,(STKTOP)
    ELSE
                ld      de,(STREND)
    ENDIF
                rst     $20
                ret     c
                ld      (FRETOP),hl
                ex      de,hl
                inc     de                  ; (no string ends at $FFFF: CF stays clear)
                ret

; --- str_temp_alloc: A = a length -> HL = a new temporary, DE = its bytes, to fill (0 for
; length 0). --- str_push: A = a length, DE = its bytes -> HL = a new temporary for them.
; Both keep A and DE; clobber BC. No free one is String formula too complex.
str_temp_alloc:
                call    str_room
str_push:
                ld      hl,(TEMPPT)
                ld      bc,-(TEMPBASE-2)
                add     hl,bc
                ld      hl,(TEMPPT)
                jr      c,spu_full
                push    hl
                call    sst_put
                ld      (TEMPPT),hl
                pop     hl
                ret
spu_full:
                ld      a,16
                jp      raise_now

; --- str_own: (STRPTR) -> HL = STRPTR = a temporary with its value: itself if it is
; one already, else a new one with a copy. Clobbers everything.
; --- str_piece: HL = a string, D = where the piece starts (0 = the first character), E =
; its length, both inside the string -> HL = STRPTR = a new temporary.
; --- str_join: DE and HL = the left and the right string -> HL = STRPTR = both.
str_own:
                ld      hl,(STRPTR)
                call    str_is_temp
                ret     c
                ld      e,(hl)
                ld      d,0
str_piece:
                push    hl
                push    de
                ld      a,e
                call    str_room
                pop     bc                  ; B = the start
                pop     hl
                push    af                  ; [length]
                push    de                  ; [length][bytes]
                push    hl                  ; [length][bytes][source]
                or      a
                jr      z,sjn_last
                ld      c,a
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,b
                ld      b,0
                add     a,l
                ld      l,a
                jr      nc,spc_copy
                inc     h
spc_copy:
                ldir
                jr      sjn_last
str_join:
                ld      a,(de)
                add     a,(hl)
                jr      c,sjn_long          ; the length comes first: it costs no room
                push    hl
                push    de
                call    str_room
                pop     hl
                pop     bc
                push    af                  ; [length]
                push    de                  ; [length][bytes]
                push    hl                  ; [length][bytes][left]
                push    bc                  ; [length][bytes][left][right]
                call    str_copy
                pop     hl
                push    hl
                call    str_copy
                pop     hl
                call    str_drop
sjn_last:
                pop     hl
                call    str_drop
                pop     de
                pop     af
                call    str_push
                ld      (STRPTR),hl
                ret
sjn_long:
                ld      a,ERRNO_STRLONG
                jp      raise_now

; --- str_copy: HL = a string, DE = where -> its bytes copied, DE behind them.
str_copy:
                ld      a,(hl)
                or      a
                ret     z
                ld      c,a
                ld      b,0
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ldir
                ret

; --- str_drop: HL = a string: if it is the newest temporary, it goes. Clobbers A, DE.
str_drop:
                ld      de,(TEMPPT)
                dec     de
                dec     de
                dec     de
                rst     $20
                ret     nz
                ld      (TEMPPT),hl
                ret

; --- str_is_temp: CF iff HL is a temporary. Clobbers A, DE.
str_is_temp:
                ld      de,TEMPPOOL
                rst     $20
                ccf
                ret     nc
                ld      de,TEMPBASE
                rst     $20
                ret

; --- str_store: HL = a string, DE = a variable's descriptor: the variable gets it. A
; temporary's bytes change owner and are charged once, as on the VG-8020; any other string
; is copied. Clobbers everything.
str_store:
                push    de
                call    str_is_temp
                ld      a,(hl)
                jr      nc,sst_copy
                ld      (hl),0              ; the temporary keeps nothing
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                pop     hl
sst_put:                                    ; the string A, DE into HL; HL behind it
                ld      (hl),a
                inc     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d
                inc     hl
                ret
sst_copy:
                push    hl
                call    str_room
                pop     hl
                push    af
                push    de
                call    str_copy
                pop     de
                pop     af
                pop     hl
                jr      sst_put
