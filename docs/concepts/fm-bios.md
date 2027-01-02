<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# FM music from machine code

The music ROM of an MSX2+, a turbo R or an MSX-MUSIC cartridge has seven calls for machine code, the FM BIOS. A program hands it a tune as data, and the FM BIOS plays it
while the program does something else. The BASIC side is on [its own page](fm-music.md).

## Finding the ROM

The FM BIOS can be in any slot. It is there when the four bytes at `$401C` are `OPLL`. Read them with [`RDSLT`](../bios/RDSLT.md), in each slot and, where
[`EXPTBL`](memory-map.md) says that a slot is expanded, in each of its four secondary slots.

The four bytes before that say which kind it is: `APRL` for one built into the machine, `PAC2` for a cartridge. A machine can have both; take the built-in one first.

## The calls

Call them with [`CALSLT`](../bios/CALSLT.md), with the slot you found in IYh and the address in IX. The ROM is then in `$4000`–`$7FFF`, so the work area and the tunes have to be outside that.

| Address | Name | What it does | Give it | Changes |
|---|---|---|---|---|
| `$4110` | `WRTOPL` | writes one register of the FM chip | A = the register, E = the value | nothing |
| `$4113` | `INIOPL` | takes a work area and resets the chip. Call it once, before the others; on a cartridge it also turns the chip's ports on | HL = 160 bytes of RAM at an even address | everything |
| `$4116` | `MSTART` | starts a tune | HL = the tune, A = how many times, 0 = for ever | everything |
| `$4119` | `MSTOP` | stops it | | everything |
| `$411C` | `RDDATA` | copies one of the 64 voices | A = the voice, HL = 8 bytes of RAM | F |
| `$411F` | `OPLDRV` | plays the next 1/60 or 1/50 second. Call it from the timer hook `H.TIMI` (`$FD9F`) | | nothing |
| `$4122` | `TSTBGM` | is a tune playing? | | A = 0 for no, something else for yes |

"Changes" is about the calls themselves; going through `CALSLT` changes more. `INIOPL`, `MSTART` and `MSTOP` turn interrupts on, and `CALSLT` itself comes back with them off.

After `MSTOP`, `TSTBGM` goes on saying that a tune plays if it had not ended by itself. A program that stops a tune has to remember that it did.

## The tune

A tune is a table of addresses and then the parts. Each address is a word, counted from the beginning of the tune.

| Kind | The table | Its first byte |
|---|---|---|
| nine channels | the chip's channels 9 down to 1 | `$12` |
| six channels and drums | the drums, then channels 6 down to 1 | `$0E` |

The first part comes straight behind the table. That makes the first byte the table's size, and it is how the FM BIOS knows which kind it has. A part that plays nothing is
one byte `$FF`. The tune is over when every part has ended.

### A channel

| Bytes | What they do |
|---|---|
| `$00`, length | a rest |
| `$01`–`$5F`, length | a note. `$01` is the lowest C, each step is a semitone, and `$31` is the C of `O4` in BASIC |
| `$60`–`$6F` | the volume: `$60` is the loudest, `$6F` the softest |
| `$70`–`$7F` | the voice: `$71`–`$7F` are the chip's own fifteen, `$70` is the free voice |
| `$80`, `$81` | sustain on, off: with it on, a note dies away slowly after its end |
| `$82`, n | puts voice n (0 to 63) of the ROM in the free voice |
| `$83`, address | puts your own voice there: a word with the address of its 8 bytes |
| `$84`, `$85` | legato off, on: with it on, a note isn't ended before the next one |
| `$86`, n | how much of each note sounds, in eighths, 1 to 7; 0 is all of it |
| `$FF` | the end |

A length is a number of `OPLDRV` calls: 30 is half a second at 60 a second. For more than 254, write 255 and go on: 255, 20 is 275, and 255, 0 is 255.

There is one free voice for all channels: `$82` and `$83` change the sound of every channel that plays `$70`.

### The drums

Each drum has a bit: hi-hat 1, cymbal 2, tom-tom 4, snare drum 8, bass drum 16.

| Bytes | What they do |
|---|---|
| `$20` + the bits, length | strikes those drums; `$20` alone is a rest |
| `$A0` + the bits, volume | sets their volume, 0 the loudest, 15 the softest |
| `$FF` | the end |

## An example

This plays a short tune twice, in the background. In BASIC, after `CLEAR 200,&HBFFF` and `BLOAD`, `DEF USR=&HC000:U=USR(0)` starts it and `DEF USR=&HC003:U=USR(0)` stops it.

```asm
            org     $C000
RDSLT:      equ     $000C
CALSLT:     equ     $001C
EXPTBL:     equ     $FCC1
H_TIMI:     equ     $FD9F

            jp      play
            jp      stop

play:       call    find
            ret     nz                  ; no FM BIOS
            ld      (slot),a
            ld      (tick_slot),a
            ld      hl,work
            ld      ix,$4113            ; INIOPL
            call    fm
            di
            ld      a,(tick_old)        ; the hook is ours already?
            or      a
            jr      nz,start
            ld      hl,H_TIMI           ; what was in the hook goes on behind ours
            ld      de,tick_old
            ld      bc,5
            ldir
            ld      a,$C3
            ld      hl,tick
            ld      (H_TIMI),a
            ld      (H_TIMI + 1),hl
start:      ld      hl,tune
            ld      a,2                 ; twice
            ld      ix,$4116            ; MSTART
            call    fm
            ret

stop:       ld      a,(tick_old)
            or      a
            ret     z                   ; nothing was started
            ld      ix,$4119            ; MSTOP
            call    fm
            di
            ld      hl,tick_old         ; the hook as it was
            ld      de,H_TIMI
            ld      bc,5
            ldir
            xor     a
            ld      (tick_old),a
            ei
            ret

fm:         ld      iy,(slot - 1)       ; IYh = the slot
            call    CALSLT
            ei
            ret

tick:       push    af                  ; H.TIMI has the VDP's status in A
            rst     $30                 ; CALLF
tick_slot:  db      0
            dw      $411F               ; OPLDRV
            pop     af
tick_old:   ds      5,0

; Z and A = the slot of the FM BIOS
find:       ld      b,0                 ; the primary slot
find_slot:  ld      a,b
            add     a,EXPTBL & $FF
            ld      l,a
            ld      h,EXPTBL / 256
            ld      a,(hl)
            and     $80                 ; expanded?
            or      b
find_sub:   ld      c,a
            ld      hl,$401C
            ld      de,name
find_byte:  push    bc
            push    de
            ld      a,c
            call    RDSLT
            pop     de
            pop     bc
            ld      (byte),a
            ld      a,(de)
            or      a
            jr      z,found             ; all four are right
            push    hl
            ld      hl,byte
            cp      (hl)
            pop     hl
            inc     hl
            inc     de
            jr      z,find_byte
            ld      a,c
            bit     7,a
            jr      z,find_next
            add     a,4                 ; the next secondary slot
            bit     4,a
            jr      z,find_sub
find_next:  inc     b
            ld      a,b
            cp      4
            jr      nz,find_slot
            or      a                   ; NZ: not found
            ret
found:      ld      a,c
            cp      a
            ei
            ret
name:       db      "OPLL",0
byte:       db      0
slot:       db      0

tune:       dw      drums - tune        ; $0E: six channels and drums
            dw      melody - tune
            dw      bass - tune
            dw      none - tune, none - tune, none - tune, none - tune
drums:      db      $BF,4               ; all drums, volume 4
            db      $31,15, $21,15, $29,15, $21,15
            db      $FF
melody:     db      $73,$62,$86,6       ; piano, loud, three quarters of a note
            db      $31,15, $35,15, $38,15, $3D,15
            db      $FF
bass:       db      $7E,$61             ; the chip's voice 14
            db      $19,30, $20,30
            db      $FF
none:       db      $FF

            ds      $ & 1               ; to an even address
work:       ds      160
```

## Differences from the reference

The writes to the chip were compared for 33 pieces of music on the Panasonic FS-A1GT and FS-A1WSX and on a Philips NMS 8250 with an FM-PAC, call by call, and zerobas's are
the same in the same order ([measured](../../evidence/AE_xfm.out)). Two things differ:

- **The 64 voices** are C-BIOS's own and sound like their names, not exactly like the originals'. The chip's fifteen are the same everywhere.
- **`$4128`**: an original may have the address of a table behind this byte, which at least one game looks up. Ours says that there is none.

## Where it lives

[`cbios/src/fmbios.asm`](../../cbios/src/fmbios.asm). The calls and the form of a tune are from the MSX Datapack, volume 2, chapter 3.3.
`make biosl-acceptance` compares ours with the recorded answers, and `make fmcart-acceptance` also runs the example on this page.
