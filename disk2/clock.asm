; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; clock.asm -- the clock chip (RP5C01; MSX2 Technical Handbook): 13 registers of one decimal digit each.

; DE = the time (hours, minutes, seconds / 2: 5, 6 and 5 bits), HL = the date (years from 1980, month, day: 7, 4 and 5 bits), A = 0.
readclock:
        ld a,13                 ; the mode register: block 0 is the time
        out (RTC_REG),a
        in a,(RTC_DATA)
        and 0Ch
        out (RTC_DATA),a
rk_1:   xor a
        out (RTC_REG),a
        in a,(RTC_DATA)
        ld b,a
        ld hl,rtcval
        ld c,0
rk_lp:  ld a,c
        out (RTC_REG),a
        in a,(RTC_DATA)
        and 0Fh
        ld (hl),a
        inc hl
        inc c
        ld a,c
        cp 13
        jr nz,rk_lp
        xor a                   ; a second went by: read again
        out (RTC_REG),a
        in a,(RTC_DATA)
        cp b
        jr nz,rk_1
        ld hl,rtcval + 5        ; the hours
        call digits
        ld d,a
        ld hl,rtcval + 3        ; the minutes
        call digits
        call shift5
        ld hl,rtcval + 1        ; the seconds
        call digits
        rra
        and 1Fh
        or e
        ld e,a
        push de
        ld hl,rtcval + 12       ; the years
        call digits
        ld d,a
        ld hl,rtcval + 10       ; the month
        call digits
        ld c,a                  ; the date: years * 512 + month * 32 + day
        ld a,d
        add a,a
        ld d,a
        ld a,c
        rrca
        rrca
        rrca
        ld c,a
        and 1
        or d
        ld d,a
        ld a,c
        and 0E0h
        ld e,a
        ld hl,rtcval + 8        ; the day
        call digits
        or e
        ld l,a
        ld h,d
        pop de
        xor a
        ret

; DE = the hours D and the minutes A in their places: D * 2048 + A * 32
shift5: ld l,a
        ld h,0
        ld a,d
        add a,a
        add a,a
        add a,a
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        or h
        ld d,a
        ld e,l
        ret

; A = the two digits that end at HL, the tens there and the ones before it
digits: ld a,(hl)
        add a,a
        ld c,a
        add a,a
        add a,a
        add a,c
        dec hl
        add a,(hl)
        ret
