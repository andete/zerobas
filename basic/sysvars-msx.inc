; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; sysvars-msx.inc -- the standard MSX names BASIC shares with C-BIOS
; ===========================================================================
; Work-area cells, hooks and I/O ports that C-BIOS defines under the same names
; and with the same values (cbios/src/systemvars.asm, hooks.asm, hardware.asm).
; basic/sysvars.inc includes this file only when BASIC is assembled on its own
; (and for the sub-ROM); inside C-BIOS's build (MERGED_BASIC) C-BIOS's own
; definitions serve, since pasmo allows a name only one definition.
; CLEAN-ROOM: the same sources as basic/sysvars.inc, whose entries these were.
; ===========================================================================

; --- from basic/sysvars.inc ---
CSRX            equ     $F3DD   ; cursor column (1-based); C-BIOS sysvars / PRINT comma zones
CSRY            equ     $F3DC   ; cursor row (1-based); the CSRLIN pseudo-variable reads it
CRTCNT          equ     $F3B1   ; number of text rows on the screen (MSX work area)
SCNCNT          equ     $F3F6   ; key-scan countdown: the interrupt scans the keyboard when it reaches 0 (MSX work area)
NAMBAS          equ     $F922   ; name-table base of the current text mode (MSX work area)
LINTTB          equ     $FBB2   ; per-row continuation table, one byte per row: 0 = the row
                                ; continues onto the next (MSX work area; C-BIOS keeps it)
INSFLG          equ     $FCA8   ; published insert-mode flag: $FF on, 0 off (1 B)
VDP_DATA        equ     $98     ; VDP VRAM data port (write = store+autoinc; read = fetch+autoinc)
VDP_ADDR        equ     $99     ; VDP address/register port; READ = status S#0 (the ISR reads
                                ; this every VBLANK, which resets the addr latch flip-flop --
                                ; the race the 2-byte-latch DI guard closes)
GXPOS           equ     $FCB3   ; pending plot X (int16 LE)
GYPOS           equ     $FCB5   ; pending plot Y (int16 LE)
GRPACX          equ     $FCB7   ; last-referenced point X (int16 LE)
GRPACY          equ     $FCB9   ; last-referenced point Y (int16 LE)
CLOC            equ     $F92A   ; computed VRAM byte address of the current pixel (2)
GRPCGP          equ     $F3CB   ; SCREEN 2's pattern table VRAM address (2)
MLTCGP          equ     $F3D5   ; SCREEN 3's pattern table VRAM address (2)
CMASK           equ     $F92C   ; MSB-first bit mask of the current pixel (1)
ATRBYT          equ     $F3F2   ; current graphics attribute / plot colour (1)
EXPTBL          equ     $FCC1   ; expanded-slot flags, 1 byte/primary, bit7 = expanded
LINL40          equ     $F3AE   ; text columns for SCREEN 0 (WIDTH default)
LINL32          equ     $F3AF   ; text columns for SCREEN 1 (WIDTH default)
LINLEN          equ     $F3B0   ; current line length (active width)
CLMLST          equ     $F3B2   ; PRINT's last comma-zone column: LINLEN - LINLEN MOD 14 - 14,
                                ; floored at 0 (kept by SCREEN / WIDTH, 14 at boot)
CURLIN          equ     $F41C   ; the published current line NUMBER, $FFFF in direct mode;
                                ; a program can PEEK it. zerobas's own run loop keeps
                                ; CURLINE (a link-field POINTER, $E038); this copy is
                                ; written at the prompt and at program end, which is
                                ; also kwtime's "the program ended" signal.
FORCLR          equ     $F3E9   ; foreground colour
BAKCLR          equ     $F3EA   ; background colour
BDRCLR          equ     $F3EB   ; border colour
SCRMOD          equ     $FCAF   ; current screen mode (0..3)
TXTNAM          equ     $F3B3   ; SCREEN 0 name table base (2 B)
TXTCGP          equ     $F3B7   ; SCREEN 0 pattern generator base (2 B)
T32NAM          equ     $F3BD   ; SCREEN 1 name table base (2 B)
T32CGP          equ     $F3C1   ; SCREEN 1 pattern generator base (2 B)
CLIKSW          equ     $F3DB   ; keyboard click: 0 = off, nonzero = on (1)
CSRSW           equ     $FCA9   ; cursor display: 0 = off, 1 = on
CSAVEA          equ     $F942   ; published: SCANR's run start, the CLOC of its first pixel (2 B)
CSAVEM          equ     $F944   ; published: SCANR's run start, its CMASK (1 B)
PATBAS          equ     $F926   ; the sprite pattern table's VRAM address (2)
ATRBAS          equ     $F928   ; the sprite attribute table's VRAM address (2)
RG1SAV          equ     $F3E0   ; VDP register 1 mirror; bits 1..0 = SCREEN's sprite-size
                                ; argument (bit1 = 16x16, bit0 = magnify), which
                                ; PERSISTS across later SCREEN statements
RG0SAV          equ     $F3DF   ; VDP register 0..7 mirrors ($F3DF..$F3E6); RG1SAV = +1
STATFL          equ     $F3E7   ; VDP status-register copy kept by the frame ISR
ASPCT1          equ     $F40B   ; published: the aspect ratio's 1st word -- $100 at the prompt (2)
ASPCT2          equ     $F40D   ; published: the aspect ratio's 2nd word -- $100 at the prompt (2)
KBFMIN          equ     $F41E   ; TOKBUF-1 (checked in basic/sysvars.inc); a `:`, the byte before the direct-mode statement that SAVTXT names (1)
VARTAB          equ     $F6C2   ; published: variable-table base = (PRGEND)+2 (2 B)
ARYTAB          equ     $F6C4   ; published: scalar-region end == array base (2 B)
STREND          equ     $F6C6   ; published: array-region end = ARYEND (2 B)
SAVSTK          equ     $F6B1   ; 2 B: SP anchor for the trap unwind (the reference's SAVSTK)
                                ; Written by run_prog / dispatch_line's direct-exec path before any statement runs; raise_error's trap
                                ; branch does `ld sp,(SAVSTK)` to drop to a clean run-loop depth before jumping to the handler line, since the
                                ; trap fires from arbitrary call depth. No cold init: written before read.
ERRFLG          equ     $F414   ; 1 B: last error's MSX ERR code (0 = none yet).
                                ; Set by raise_error; read by the ERR function.
ERRLIN          equ     $F6B3   ; 2 B: last error's line number, or 65535 if it
                                ; happened in direct mode. Set by record_errline; read by the ERL function.
DOT             equ     $F6B5   ; 2 B: the line `.` names. Cold value 0 (init).
                                ; Published address and name.
ONELIN          equ     $F6B9   ; 2 B: ON ERROR handler line's LINK address (the
                                ; find_line_bc / GOTOTGT-shaped value, not the token body); 0 = no handler armed. Written by ex_on_error;
                                ; read by raise_error's trap decision.
                                ; A handler is disarmed exactly when the variable table is cleared: RUN, NEW, CLEAR (direct-mode and in-run, so
                                ; MAXFILES too) and every program edit. The zero is in vars_reset (basic/arrays.asm), which all of those funnel
                                ; through, plus init for cold boot; not clear_vars, which a program edit never reaches.
ONEFLG          equ     $F6BB   ; 1 B: $FF = currently inside a handler (no RESUME
                                ; yet) -- a second error while set is a forced abort with the inner message (real-MSX nested-error semantics,
                                ; via raise_error_forced / rerr_report).
                                ; Unlike ONELIN's re-entry hooks, it is also cleared on the way out:
                                ;   * any abort, run-mode and direct-mode, even while a run is only suspended (fre_abort_low, basic/arrays.asm);
                                ;   * any run termination: END (ex_end) and running off the end of the program.
                                ; It is kept across a STOP/Ctrl-STOP suspension, so CONT can resume inside the handler and its RESUME still works;
                                ; clearing it anywhere that also catches a STOP breaks that.
                                ; Evidence: probes/basic/basic_probe_error_trap.py.
SAVTXT          equ     $F6AF   ; 2 B: the current statement, as MS-BASIC keeps it: the `:` before it (es_sep), or
                                ; the line before's end byte at a line's start (rp_exec, savtxt_of); a THEN / ELSE clause
                                ; keeps its IF's. A disk ROM finds the statement's token from it; main's readers step past
                                ; it (stmt_start). The only source for the erroring statement's start (raise_error fires
                                ; from arbitrary call depth). No cold init: written before any raise_error reads it.
INTVAL          equ     $FCA0   ; 2 B, published: the INTERVAL period in frames (ON INTERVAL=n)
INTCNT          equ     $FCA2   ; 2 B, published: the interrupt's count to the next INTERVAL event; it counts every
                                ; frame and starts over from INTVAL at 0 (C-BIOS keyint)
FNKFLG          equ     $FBCE   ; 10 B, published: FNKFLG(n) = 1 while KEY(n) is ON, else 0 (OFF and
                                ; STOP). The BIOS scan diverts F-key n while it is non-zero and a program runs; cleared with ONGSBF at RUN.
CNSDFG          equ     $F3DE   ; function-key display flag: $FF = shown, 0 = hidden
TTYPOS          equ     $F661   ; BASIC's 0-based print column (1)
FNKSWI          equ     $FBCD   ; function-key set shown: 1 = F1..F5 (1)
FRETOP          equ     $F69B               ; heap low boundary; heap occupies (2 B)
                                            ; [FRETOP,C), grows DOWN as strings alloc. Reset to the ceiling C at cold start / NEW / RUN / CLEAR (heap_reset,
                                            ; str-engine.asm), called from clear_vars and from vars_reset (basic/arrays.asm), so it also runs on a bare relink
                                            ; (store_line edit / CLOAD without a full clear_vars): the scalar descriptors are wiped by the same call, so nothing
                                            ; valid can still reference the heap after it runs, and reclaiming it there is correct.
TEMPPT          equ     $F678               ; published cursor: next free slot (2 B)
TXTTAB          equ     $F676   ; sysvar: pointer to the BASIC text base
HIMEM           equ     $FC4A   ; highest RAM address BASIC may use (2 bytes)
USRTAB          equ     $F39A   ; 20 B total, 10 USR jump vectors of 2 B each.
                                ; The total leads: ram_map reads the first width it
                                ; finds, and "2 bytes each" first would print 2.
PROCNM          equ     $FD89   ; PUBLISHED: a CALL statement's name, 0-terminated, for an expansion ROM (16)
                                ; the reference's DRVINF+1 (the interface's slot)
LPTPOS          equ     $F415           ; printer head column, 0-based (1)
PRTFLG          equ     $F416           ; the published "output to the printer" flag: OUTDO
                                        ; reads it; zerobas's own LPRINT uses
                                        ; PRDEST / PRDEV and leaves it 0
QUETAB          equ     $F959   ; 4 x 6-byte ring descriptors (3 voice + 1 RS232)
QUEUES          equ     $F3F3   ; (2) the queue table's address: QUETAB as the boot leaves it
VOICAQ          equ     $F975   ; voice-0 packet buffer (128 B)
VOICBQ          equ     $F9F5   ; voice-1 packet buffer (128 B)
VOICCQ          equ     $FA75   ; voice-2 packet buffer (128 B)
VOICEN          equ     $FB38   ; voice currently being parsed (0..2)
MCLPTR          equ     $FB3C   ; address of the MML string being parsed (source cursor)
QUEUEN          equ     $FB3E   ; active queue # scratch (0..2)
MUSICF          equ     $FB3F   ; bitmask: bit v = voice v queue active (SET LAST)
PLYCNT          equ     $FB40   ; count of PLAY statements parsed, not yet executed
VCBA            equ     $FB41   ; Voice Control Block, voice 0 (37 B)
VCBB            equ     $FB66   ; Voice Control Block, voice 1
VCBC            equ     $FB8B   ; Voice Control Block, voice 2
H_READ          equ     $FF07   ; prompt printed ("Ok" / ZB)
H_STKE          equ     $FEDA   ; BASIC reset its stack (MSX2 TH hook list)
MEMSIZ          equ     $F672   ; MS-BASIC: top of string space = HIMEM - ((MAXF+1)*267 + 2), kept live (heap_cells) (2)
STKTOP          equ     $F674   ; MS-BASIC: top of BASIC's stack = MEMSIZ - POOLSIZE = the varceil, kept live (sh_ctl_reset) (2)
FILTAB          equ     $F860   ; MS-BASIC: file-table pointer = MEMSIZ + 2; its next word (NULBUF) FILTAB + 2*(MAXF+1) + 9, kept live (heap_cells) (4)
H_RUNC          equ     $FECB   ; BASIC clears its program state: NEW / a typed line / RUN / the cold start
H_MAIN          equ     $FF0C   ; about to read a line at command level
H_TIMI          equ     $FD9F   ; timer-interrupt hook, 5-byte inter-slot call area
H_DSKF          equ     $FE12   ; DSKF handler
H_CVI           equ     $FE3F   ; CVI handler
H_CVS           equ     $FE44   ; CVS handler
H_CVD           equ     $FE49   ; CVD handler
H_NAME          equ     $FDF9   ; NAME handler
H_KILL          equ     $FDFE   ; KILL handler
H_LSET          equ     $FE21   ; LSET handler
H_RSET          equ     $FE26   ; RSET handler
H_FILE          equ     $FE7B
H_DGET          equ     $FE80   ; GET / PUT handler
H_NOFO          equ     $FE58   ; OPEN's mode known: C = the mode, A = the file number, HL = the text after `AS n`
H_NULO          equ     $FE5D   ; open the file at the block HL: A = the drive, E = the mode, FILNAM = the name
H_NTFL          equ     $FE62   ; close the file at the block HL (= PTRFIL)
H_INDS          equ     $FE8A   ; the next byte of the input file at the block HL; BASIC pushed HL, DE, BC
H_BAKU          equ     $FEAD   ; give one byte (C) back to the input file at the block HL
H_EOF           equ     $FEA3   ; EOF of the file at the block HL, into DAC
H_LOC           equ     $FE99   ; LOC of the file at the block HL, into DAC
H_FILO          equ     $FE85   ; one byte to the output file at the block HL; BASIC pushed HL, DE, BC, AF (the byte)
H_PARD          equ     $FEB2   ; a file name's device prefix: HL = the name, A = E = its length
H_NODE          equ     $FEB7   ; the device of a name without one: A = $FF in, the device out
H_POSD          equ     $FEBC   ; a name that starts with `*`: a disk ROM goes on at $6F1D, else Bad file name
H_MERG          equ     $FE67   ; LOAD / RUN / MERGE's name parsed: A = D = the drive, E = 1, HL = the text past it
H_SAVE          equ     $FE6C   ; SAVE's name parsed: as H_MERG
H_BINS          equ     $FE71   ; SAVE of the program tokenised, to the file at PTRFIL that NULO opened ($80)
H_BINL          equ     $FE76   ; a tokenised program from the file at PTRFIL, opened by NULO; never returns
FILNAM          equ     $F866   ; = CAS_WANT (checked in basic/sysvars.inc); MS-BASIC: the 11-byte name BASIC parsed (8.3, blank-padded)
PTRFIL          equ     $F864   ; = PRDEST (checked in basic/sysvars.inc); MS-BASIC: the block of the file in use (2), 0 = none
H_DSKO          equ     $FDEF   ; DSKO$ handler -- the CF-3300 claims $FDEF and does
                                ; NOT claim $FDF4 (un-claiming $FDEF on it flips
                                ; `DSKO$ 0,0` from ERR 70 to ERR 5; un-claiming
                                ; $FDF4 changes nothing; docs/archive/disk/expansion-protocol.md
                                ; section 2). Our disk ROM claims whatever this equate
                                ; says, so a wrong address would read `ok` on every
                                ; nodisk side yet leave a foreign disk ROM's DSKO$
                                ; consulting an unclaimed cell.
                                ; The other six verb hooks were verified the same way:
                                ; FILE $FE7B, KILL $FDFE, NAME $FDF9, COPY $FE08,
                                ; DSKI $FE17, DSKF $FE12.
H_DSKI          equ     $FE17   ; DSKI$ handler
H_COPY          equ     $FE08   ; COPY handler (the standard slot)
H_ERRP          equ     $FEFD   ; error-print hook
H_ERRO          equ     $FFB1   ; PUBLISHED error hook: called on EVERY
                                ; error, before ERR is stored, with E = the code; the code
                                ; is RE-READ from E afterwards, so a hook may rewrite it.
                                ; RET by default.
NEWKEY          equ     $FBE5   ; key matrix snapshot, 11 B (row 6 bit 0 = SHIFT)
INTFLG          equ     $FC9B   ; STOP / CTRL-STOP latch (1)
OLDKEY          equ     $FBDA   ; the key matrix as of the last scan, 11 B, active low (1)
PUTPNT          equ     $F3F8   ; the key buffer's put pointer (2)
GETPNT          equ     $F3FA   ; the key buffer's get pointer (2)
BASROM          equ     $FBB1   ; != 0: a protected ROM BASIC, not breakable (1)
AUTFLG          equ     $F6AA   ; the standard AUTO-mode flag: with it set INLIN reads the line from column 1 (zerobas's BASIC never sets it) (1)
DAC             equ     $F7F6   ; = FAC (checked in basic/sysvars.inc); published decimal accumulator (FAC lives there)
FBUFFR          equ     $F7C5   ; published: number-conversion buffer (43 B)
H_CHRG          equ     $FF48   ; published hook CHRGTR calls first (MSX2 TH hook table)
H_OUTD          equ     $FEE4   ; published hook OUTDO calls first (MSX2 TH hook table)
GRPHED          equ     $FCA6   ; published: 1 = the previous character was a graphic header (1 B)
CGPNT           equ     $F91F   ; published: the font's slot (1 B) then address (2 B)
RNDX            equ     $F857   ; published 8 B seed; byte 0 reads 00 (1)
DEFTBL          equ     $F6CA   ; per-letter default-type map, A..Z (26) --
                                ; the published address ($F6CA..$F6E3)
JIFFY           equ     $FC9E   ; MSX software clock, bumped by the timer ISR (MSX2 TH work area)
EXBRSA          equ     $FAF8
; --- from basic/biosfnk.asm ---
NTMSXP          equ     $F417
