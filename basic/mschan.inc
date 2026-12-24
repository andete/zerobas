; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; mschan.inc -- main's calls of MS-BASIC's channel hooks for a disk file (OPEN's H.NOFO and H.NULO), and the file
; ms_blk, the file block lookup, is in basic/nisrc.inc. Included by basic/files.asm.
; CLEAN-ROOM: own code; the hooks' registers and frames are this project's measurements
; (docs/archive/disk/disk-basic-hooks.md), the cells' addresses the MSX2 Technical Handbook's.

; ms_open -- OPEN's disk file on MS-BASIC's hooks, called as BASIC calls them. H.NOFO takes the mode in C, the
; file number in A and the text after `AS n` (a random file's `LEN=`); the statement must end there; then H.NULO
; opens the file at its block: HL = the block, A = the drive, E = the mode, FILNAM = the name. NULO's handler
; drops its return word and the two words pushed before it, and hands back the first of those in HL, so the
; cell's `ret` lands on the address pushed under them. NULO points PTRFIL at the block; it is 0 again after.
;   in: A = the file number, FCH_MODE = OPEN's mode (1 INPUT, 2 OUTPUT, 3 APPEND, 4 random), HL = the text
;   after `AS n`, DISK_FCB the drive and the name. Out: HL = the text at the statement's end.
; Evidence: docs/archive/disk/disk-basic-hooks.md, "How a channel handler returns".
ms_open:
                ld      c,a
                ld      a,(FCH_MODE)
                cp      3
                jr      nz,mso_mode
                ld      a,8                 ; APPEND is NULO's mode 8
mso_mode:
                ld      b,c
                ld      c,a
                ld      a,b                 ; A = the file number, C = the mode
                push    bc
                ld      a,(DISK_FCB_DRV)
                cp      EXT_DRV
                ld      a,b
                call    c,H_NOFO            ; a random file's LEN=, HL past it
                ei                          ; a CALLF returns DI
                call    mxf_require_end     ; anything after it: Syntax error, nothing opened
                pop     bc
; ms_nulo -- H.NULO alone: B = the file number, C = NULO's mode, HL = the text (handed back), DISK_FCB the
; drive and the name. Out: the file open at its block, PTRFIL = 0.
ms_nulo:
                push    hl                  ; [the text]
                push    bc                  ; [B = the file number, C = the mode]
                call    ms_filnam           ; the name, where NULO reads it
                pop     de                  ; D = the file number, E = the mode
msn_go:                                     ; the text on the stack, FILNAM set
                ld      a,d
                call    ms_blk              ; HL = the file's block
                ld      a,(DISK_FCB_DRV)
                cp      EXT_DRV
                jp      nc,ext_open
                pop     bc                  ; the text
                ld      ix,mso_back
                push    ix                  ; NULO comes back here
                push    bc                  ; the text: HL at mso_back
                ld      a,d
                push    af                  ; A = the file number: MS-BASIC's AF under the call, where a handler
                                            ; reads it (the NMS 1200's: Bad file number otherwise)
                ld      a,(DISK_FCB_DRV)
                scf                         ; CF as BASIC calls it: the NMS 1200's handler declines NC
                call    H_NULO
mso_back:
                ei
                jp      ms_xora             ; PTRFIL := 0

; ms_load_open -- LOAD's, RUN's and MERGE's file: file 0 opened with NULO's mode 1, as BASIC opens it. NZ = a
; tokenised program (block +7 bit 7: NULO read its $FF marker ahead). PTRFIL and FCH_ACTIVE name it. HL kept.
ms_load_open:
                push    hl
                ld      c,1                 ; mode 1
                call    ms_save_open        ; HL = the block
                ld      de,7
                add     hl,de
                bit     7,(hl)
                pop     hl
                ret

; ms_save_open -- file 0 opened with NULO's mode in C ($80 SAVE, 2 SAVE ,A, 1 LOAD), PTRFIL and FCH_ACTIVE
; naming it. Out HL = the block.
ms_save_open:
                ld      b,0
                call    ms_nulo
mso_ptr:
                xor     a
                ld      (FCH_ACTIVE),a
ms_blkptr:                                  ; PTRFIL := HL = file A's block
                call    ms_blk
                ld      (PTRFIL),hl
                ret

