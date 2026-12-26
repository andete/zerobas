; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; data.inc -- the kernel's data segment, in page 2. INIT clears it.

DATA      equ 8000h
fn        equ DATA + 0          ; the function being done
lasterr   equ DATA + 1          ; what function 65h gives
verify    equ DATA + 2          ; 0 or FFh
dtaptr    equ DATA + 4
x_ptr     equ DATA + 6          ; a transfer: the caller's address, bytes to go, bytes done
x_count   equ DATA + 8
x_done    equ DATA + 10
linepos   equ DATA + 12         ; the line read from CON: the next byte to give, bytes left
lineleft  equ DATA + 14
nokeyat   equ DATA + 30         ; JIFFY when the keyboard last had nothing
rtcval    equ DATA + 16         ; 13 digits of the clock
linebuf   equ DATA + 100h       ; 255 characters, CR, LF
LINEMAX   equ 255

handles   equ DATA + 300h       ; per handle the address of its record, or 0
HANDLES   equ 63
records   equ DATA + 400h       ; one per open file or device
RECSIZE   equ 8
R_DEV     equ 0                 ; DEV_...
R_STAT    equ 1                 ; as IOCTL 0 gives it
R_REFS    equ 2                 ; handles on it; 0: the record is free
R_POS     equ 4                 ; 4 bytes: the file pointer
RECORDS   equ 63

DEV_CON   equ 0
DEV_NUL   equ 1
DEV_AUX   equ 2
DEV_PRN   equ 3
S_EOF     equ 6                 ; bits of R_STAT
S_ASCII   equ 5

segstat   equ DATA + 1000h      ; per mapper, in the variable table's order, 256 bytes: a segment's SEG_...
SEG_FREE  equ 0
SEG_USER  equ 1
SEG_SYS   equ 2
