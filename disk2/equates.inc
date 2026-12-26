; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; equates.inc -- addresses shared by the three parts of the DOS 2 ROM: rom.asm (bank 0), kernel.asm (bank 1), resident.asm (page 3).
; Published cells: MSX2 Technical Handbook, Program Interface Specification 2.20, System Specification 2.00.

; I/O ports
PSL       equ 0A8h              ; primary slot select
RTC_REG   equ 0B4h              ; clock chip: register number
RTC_DATA  equ 0B5h              ; clock chip: data, 4 bits
MAP_P0    equ 0FCh              ; mapper register of page 0; pages 1, 2 and 3 follow
MAP_P2    equ 0FEh
SSL       equ 0FFFFh            ; secondary slot select of the slot in page 3, read inverted
BANKSEL   equ 7FF0h             ; the ROM's bank in page 1

; BIOS
MSXVER    equ 002Dh             ; 3: turbo R
CHSNS     equ 009Ch
CHGET     equ 009Fh
CHPUT     equ 00A2h
LPTOUT    equ 00A5h
LPTSTT    equ 00A8h

; work area
DISKVECT  equ 0F323h            ; address of a word that holds the disk error routine
BREAKVECT equ 0F325h            ; the same for the abort routine
RAMAD0    equ 0F341h            ; the RAM's slot in page 0; pages 1, 2 and 3 follow
MASTER    equ 0F348h            ; the disk ROM's slot
SYSTEM    equ 0F37Dh            ; JP to the function calls
LINLEN    equ 0F3B0h
CRTCNT    equ 0F3B1h
CNSDFG    equ 0F3DEh            ; FFh: the function keys are shown
HOKVLD    equ 0FB20h            ; bit 0: EXTBIO is there
HIMEM     equ 0FC4Ah
JIFFY     equ 0FC9Eh            ; the timer interrupt counts here
EXPTBL    equ 0FCC1h            ; bit 7 of byte n: slot n is expanded
SLTTBL    equ 0FCC5h            ; what is in the secondary slot register of slot n
H_RUNC    equ 0FECBh            ; BASIC calls it at its start, when the ROM scan is over, and then at NEW and RUN
EXTBIO    equ 0FFCAh

; Page 3, as measured on kernel 2.20 (evidence/dos2k_devices_220.out, dos2k_map_220_zb.out). The parts between them are the kernel's own.
NOTOP     equ 0F380h            ; HIMEM when no ROM has taken memory yet
DOS2TOP   equ 0E61Ah            ; HIMEM with the kernel in
BOUNCE    equ 0E900h            ; what goes between the caller's memory and the kernel's passes here
BNCLEN    equ 128
KSTKLOW   equ 0EA00h
KSTACK    equ 0EB26h
OLDRUNC   equ BOUNCE            ; between INIT and the start: H.RUNC as INIT found it
RESIDENT  equ 0EB26h
VARTOP    equ 0EFB2h            ; the end of the mapper variable table: the 0 behind its last entry
DTA       equ 0EFB4h            ; the disk transfer address at the start
JUMPTAB   equ 0F200h

; the kernel's entries in page 0
K_BDOS    equ 0100h
K_ALLSEG  equ 0103h
K_FRESEG  equ 0106h
K_INIT    equ 0109h

; errors
E_EOF     equ 0C7h
E_FILEX   equ 0C1h
E_NOPEN   equ 0C2h
E_IHAND   equ 0C3h
E_NHAND   equ 0C4h
E_ISBFN   equ 0B8h
E_IPATH   equ 0D9h
E_IDRV    equ 0DBh
E_IBDOS   equ 0DCh
