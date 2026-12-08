; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; sysvars.inc -- the shared equates for every ROM in the tree: BIOS entry points,
; the MSX work-area cells, zerobas's own RAM cells and their layout, token and error
; codes, sub-ROM tenant indices, and build switches (CLEARPOOL, SWAP_RESIDENT and
; others). It contains almost no code; the few `db` lines are assembly-time checks.
; It includes basic/cbios-abi.inc.
;
; CLEAN-ROOM: every address below is traced to an allowed source (see
; PROVENANCE.md). No value is taken from any MSX-BASIC / GW-BASIC disassembly
; or from a reference ROM disassembly.

; --- Screen / console BIOS entry points ------------------------------------
; Source: MSX Assembly Page BIOS call list / MSX2 Technical Handbook.
CHGMOD          equ     $005F   ; switch screen mode; A = mode 0..3 (SCREEN n)
WRTVDP          equ     $0047   ; write VDP register C with value B (and update RGnSAV)
SETWRT          equ     $0053   ; set the VDP address HL for writing
FILVRM          equ     $0056   ; fill BC bytes of VRAM from HL with A
GSPSIZ          equ     $008A   ; A := the sprite size (8 / 32), C set for 16 x 16
CHGCLR          equ     $0062   ; apply FORCLR/BAKCLR/BDRCLR; A = screen mode (COLOR)
INITXT          equ     $006C   ; init SCREEN 0 (TEXT1) and enable the display
INIT32          equ     $006F   ; init SCREEN 1 (TEXT2), LINLEN := LINL32 (published BIOS)
ENASLT          equ     $0024   ; map slot A into the page of address H (published BIOS)
TOTEXT          equ     $00D2   ; to the last text mode (OLDSCR) if SCRMOD >= 2, else nothing
CHSNS           equ     $009C   ; test the keyboard buffer -> Z if empty, NZ if a key waits
CHGET           equ     $009F   ; wait for a character from the keyboard -> A
CHPUT           equ     $00A2   ; output the character in A at the cursor
LPTOUT          equ     $00A5   ; print the character in A to the printer (Centronics);
                                ; supplied by zerobas-tape on the C-BIOS target
CLS             equ     $00C3   ; clear the screen; zero flag must be set on entry
ERAFNK          equ     $00CC   ; erase the function-key display line (KEY OFF)
DSPFNK          equ     $00CF   ; display the function-key line (KEY ON)
CSRX            equ     $F3DD   ; cursor column (1-based); C-BIOS sysvars / PRINT comma zones
CSRY            equ     $F3DC   ; cursor row (1-based); the CSRLIN pseudo-variable reads it
CRTCNT          equ     $F3B1   ; number of text rows on the screen (MSX work area)
SCNCNT          equ     $F3F6   ; key-scan countdown: the interrupt scans the keyboard when it reaches 0 (MSX work area)
NAMBAS          equ     $F922   ; name-table base of the current text mode (MSX work area)
LINTTB          equ     $FBB2   ; per-row continuation table, one byte per row: 0 = the row
                                ; continues onto the next (MSX work area; C-BIOS keeps it)
; BREAKX tests Ctrl-STOP by scanning keyboard matrix row 6 directly (no side effects,
; no ISR dependency); CF set on return = held. Source: MSX Assembly Page BIOS call
; list / MSX2 Technical Handbook; behaves as the VG-8020 on C-BIOS_MSX1.
BREAKX          equ     $00B7   ; check Ctrl-STOP via keyboard matrix; CF set = pressed
KILBUF          equ     $0156   ; empty the keyboard buffer

; --- input-device BIOS entry points (STICK / STRIG) ------------------------
; docs/spec-basic-input-devices.md §6. Published BIOS jump-table entries (MSX
; Assembly Page BIOS call list / MSX Technical Data Book), real in C-BIOS (keyboard
; row-8 scan + PSG joystick-port read) and matching the VG-8020, so STICK/STRIG are
; thin wrappers over them. Called from resident context (page 0 = BIOS).
; Evidence: scratchpad/i1_input_notes.md.
GTSTCK          equ     $00D5   ; A = device (0 cursors, 1/2 joystick port) -> A = 0..8
GTTRIG          equ     $00D8   ; A = trigger (0 space, 1..4 buttons) -> A = $00 or $FF
GTPAD           equ     $00DB   ; A = 4*device+sub -> A = touch-panel read (zerobas-tape)
GTPDL           equ     $00DE   ; A = paddle 1..12 -> A = 0..255 dial (zerobas-tape)

; --- VDP VRAM access BIOS entry points (VPOKE / VPEEK) ---------------------
; Source: MSX Assembly Page BIOS call list / MSX2 Technical Handbook, VDP I/O.
WRTVRM          equ     $004D   ; write A to VRAM address HL (VPOKE)
INSFLG          equ     $FCA8   ; published insert-mode flag: $FF on, 0 off (1 B)
RDVRM           equ     $004A   ; read VRAM address HL -> A (VPEEK)

; --- Graphics arc (SCREEN 2 geometry engine; docs/spec-basic-graphics.md) ----
; The graphics tenant (sub/graphics.asm, page-0) does direct VDP port I/O: it runs
; with the BIOS paged out so it cannot CALSLT WRTVRM, and a pixel engine must not
; pay a CALSLT per byte anyway. The ports are the fixed MSX VDP hardware contract
; (TMS9918A datasheet).
VDP_DATA        equ     $98     ; VDP VRAM data port (write = store+autoinc; read = fetch+autoinc)
VDP_ADDR        equ     $99     ; VDP address/register port; READ = status S#0 (the ISR reads
                                ; this every VBLANK, which resets the addr latch flip-flop --
                                ; the race the 2-byte-latch DI guard closes)
; SCREEN 2 (GRAPHIC-2) VRAM base tables (black-box, as BASE(10..14) reads them): pattern
; generator @ $0000, color @ $2000. (docs/spec-basic-graphics.md §11.2)
; Pixel byte addr = (y>>3)*256 + (x>>3)*8 + (y&7); color byte = pattern + $2000.
GFX_PGEN_BASE   equ     $0000   ; SCREEN 2 pattern generator (the pixel/pattern plane)
GFX_COLOR_OFST  equ     $2000   ; color-plane offset from the pattern byte (fg|bg per 8x1 group)
; Graphics work-area cells, at the published MSX2-TH work-area addresses.
; GXPOS/GYPOS = pending pixel target; GRPACX/GRPACY = the last-referenced point for
; LINE -(x,y)/STEP; CLOC/CMASK = computed VRAM addr+mask.
GXPOS           equ     $FCB3   ; pending plot X (int16 LE)
GYPOS           equ     $FCB5   ; pending plot Y (int16 LE)
GRPACX          equ     $FCB7   ; last-referenced point X (int16 LE)
GRPACY          equ     $FCB9   ; last-referenced point Y (int16 LE)
CLOC            equ     $F92A   ; computed VRAM byte address of the current pixel (2)
GRPCGP          equ     $F3CB   ; SCREEN 2's pattern table VRAM address (2)
MLTCGP          equ     $F3D5   ; SCREEN 3's pattern table VRAM address (2)
CMASK           equ     $F92C   ; MSB-first bit mask of the current pixel (1)
; ATRBYT: the shared graphics attribute (published work-area cell). Every graphics
; statement given an explicit colour stamps it, every colourless one stamps FORCLR,
; and DRAW reads it (writing only on `C n`). So `LINE ..,4 : DRAW"BM..R8"` draws in 4
; while `DRAW"C6.." : LINE ..` (colourless) draws in FORCLR. (docs/spec-basic-graphics-g6.md §6)
ATRBYT          equ     $F3F2   ; current graphics attribute / plot colour (1)
; Graphics floor self-test results (probe-only; docs/spec-basic-graphics-g1.md §5): the self-test tenant
; (SUBROM_IDX_GRAPHICS, GFX_OP=0) is never invoked by BASIC, only by a probe that
; reads these two bytes after the CALSLT. They live in BUF (statement-only), so a
; draw can never write into the BASIC text area.
GFX_DJ          equ     $F5F8   ; JIFFY delta observed while drawing under EI (1)
GFX_BAD         equ     $F5F9   ; VRAM read-back mismatch count (1)

; --- Slot access BIOS entry points + work area (extension-ROM INIT scan) ----
; Source: MSX Assembly Page BIOS call list / MSX2 Technical Handbook. The
; slot-id byte format is the MSX2 TH slot architecture convention: bit 7 = slot
; expanded, bits 3-2 = secondary slot, bits 1-0 = primary slot. RDSLT destroys
; AF/BC/DE and preserves HL/IX/IY; CALSLT performs the inter-slot call.
RDSLT           equ     $000C   ; A = byte at (slot=A, addr=HL); reads any slot
CALSLT          equ     $001C   ; inter-slot call (slot=IYh, addr=IX)
EXPTBL          equ     $FCC1   ; expanded-slot flags, 1 byte/primary, bit7 = expanded
PSLTREG         equ     $A8     ; I/O port: primary slot select (page-1 field = bits 3-2)

; --- Screen work-area system variables (C-BIOS; allowed) -------------------
; Source: C-BIOS system variables (BSD 2-clause), cross-checked against the MSX2
; Technical Handbook work-area appendix / MSX Assembly Page. CHGCLR reads the
; three colour bytes; CHGMOD/INITXT read the per-mode line lengths; SCRMOD holds
; the current screen mode (CHGMOD writes it).
LINL40          equ     $F3AE   ; text columns for SCREEN 0 (WIDTH default)
LINL32          equ     $F3AF   ; text columns for SCREEN 1 (WIDTH default)
LINLEN          equ     $F3B0   ; current line length (active width)
SNSMAT          equ     $0141   ; BIOS: A = keyboard row A's bits (0 = down) -- published (MSX2 TH)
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
; PUBLISHED screen-table bases (MSX work area; C-BIOS maintains all four):
TXTNAM          equ     $F3B3   ; SCREEN 0 name table base (2 B)
TXTCGP          equ     $F3B7   ; SCREEN 0 pattern generator base (2 B)
T32NAM          equ     $F3BD   ; SCREEN 1 name table base (2 B)
T32CGP          equ     $F3C1   ; SCREEN 1 pattern generator base (2 B)

; --- Cassette BIOS entry points -------------------------------------------
; Source: MSX Assembly Page BIOS call list / MSX2 Technical Handbook,
;         cassette I/O chapter.
TAPION          equ     $00E1   ; read tape header (motor on); CF set = fail
TAPIN           equ     $00E4   ; read one byte -> A;           CF set = fail
TAPIOF          equ     $00E7   ; stop the tape motor
; The cassette write entry points all clobber every register (A,BC,DE,HL,IX etc.),
; so state must live in RAM across every TAPOUT call.
TAPOON          equ     $00EA   ; write tape header; A=0 short, A!=0 long; CF=fail
TAPOUT          equ     $00ED   ; write one byte (A); all registers clobbered; CF=fail
TAPOOF          equ     $00F0   ; flush carrier + motor off

; Cassette-write baud selection work area (MSX2 TH cassette chapter; addresses
; also in tape/PROVENANCE.md + tape/docs/spec-cassette.md). Choosing a baud copies a
; reference LOW-signal-length word, CS120 (1200) or CS240 (2400), into the active
; slot; the tape write path's cas_baud reads the active slot to pick the rate.
; CSAVE"n",speed does that same copy.
CS120_LOW       equ     $F3FC   ; 1200-baud reference low-signal length word
CS240_LOW       equ     $F401   ; 2400-baud reference low-signal length word
ACT_LOW         equ     $F406   ; active low-signal length word (the live baud)
; Reference low-signal-length values, the ones the VG-8020 holds (captured black-box
; from work-area RAM; SCREEN,,,1 -> active LOW = 53 5C, SCREEN,,,2 -> 25 2D). Nothing
; seeds CS120/CS240 on C-BIOS + zerobas-tape (they stay 0), so CSAVE"n",speed seeds
; the tables itself before selecting. cas_baud only compares the active word to these
; for equality, so they need only be distinct.
; Evidence: probes/tape/cas_baud_oracle.py.
CAS_LOW_1200    equ     $5C53   ; CS120 active-LOW word (bytes 53 5C)
CAS_LOW_2400    equ     $2D25   ; CS240 active-LOW word (bytes 25 2D)

; --- Cassette file identifiers --------------------------------------------
; Source: MSX2 Technical Handbook, cassette file format: the 10-byte file-type
; block before the filename selects the file kind. Binary (BSAVE) = $D0 x10;
; tokenised BASIC = $D3 x10; ASCII = $EA x10. zerobas reads $D0 (BLOAD), $D3
; (CLOAD / LOAD"CAS:") and $EA (CLOAD / LOAD"CAS:" ASCII). The device half
; (TAPION/TAPIN) is byte-stream agnostic; the interpreter half interprets this id.
BINARY_ID       equ     $D0     ; BSAVE binary image
BASIC_ID        equ     $D3     ; tokenised BASIC program (CLOAD / LOAD"CAS:")
ASCII_ID        equ     $EA     ; ASCII program, SAVE"CAS:",A (CLOAD / LOAD"CAS:")

; --- Tokeniser / executor --------------------------------------------------
; Keyword tokens. Each value was observed in the reference's crunch buffer (KBUF)
; and cross-checked against the MSX Assembly Page token table / MSX2 TH Table 2.20.
; A $FF-prefixed function token is the prefix plus a selector byte; its selector may
; equal a single-byte statement token's value (SGN/DATA, INT/INPUT, FIX/ELSE,
; CDBL/WIDTH, ABS/DIM, CHR$/WAIT, ...) without collision, since the prefix
; disambiguates.
; Source: spec-tokenise.md (BLOAD) and spec-tokens-statements.md (REM/POKE/PEEK).
BLOAD_TOKEN     equ     $CF     ; spec-tokenise.md
; Cassette program-load keywords: single-byte statement tokens, the quoted
; filename kept verbatim like BLOAD's argument.
CLOAD_TOKEN     equ     $9B     ; CLOAD ["filename"] (cassette tokenised-BASIC load)
; CSAVE is adjacent to CLOAD ($9B), single-byte, filename kept verbatim ASCII.
CSAVE_TOKEN     equ     $9A     ; CSAVE "filename" (cassette tokenised-BASIC save)
LOAD_TOKEN      equ     $B5     ; LOAD "CAS:filename" (unified tape load)
; SAVE / BSAVE are single-byte statement tokens, not $FF-prefixed (PROVENANCE.md
; "SAVE / BSAVE statement tokens"). BSAVE_TOKEN ($D0) equals the cassette binary-file
; id BINARY_ID ($D0) by numeric coincidence only: one is a keyword token in the crunch
; stream, the other a cassette header byte, so they are separately named constants.
SAVE_TOKEN      equ     $BA     ; SAVE "device:name"[,A]   (statement)
BSAVE_TOKEN     equ     $D0     ; BSAVE "device:name",start,end[,exec] (statement)
; Disk BASIC file-channel verbs, matching the National CF-3300 Disk BASIC crunch.
; The handler lives in basic/files.asm.
FILES_TOKEN     equ     $B7     ; FILES ["filespec"] — list the directory (statement)
MERGE_TOKEN     equ     $B6     ; MERGE "name" — merge an ASCII program from disk (stmt)
; Sequential file-channel verbs (VG-8020 crunch). "AS" and "#" are not tokenised
; (kept verbatim ASCII). Handlers live in basic/files.asm.
OPEN_TOKEN      equ     $B0     ; OPEN "name" FOR INPUT AS #n           (statement)
INPUT_TOKEN     equ     $85     ; INPUT #n,var$ (file form) / LINE INPUT (statement)
LINE_TOKEN      equ     $AF     ; LINE (only "LINE INPUT #n" supported in Phase 2)
CLOSE_TOKEN     equ     $B4     ; CLOSE [#n]                            (statement)
; PUT token: the 2nd half of "OUTPUT" (OUT $9C + PUT $B3, two reserved words) and
; the random-access PUT statement (write a record). (MSX2 TH Table 2.20)
PUT_TOKEN       equ     $B3     ; PUT — OUTPUT's 2nd half + random-access PUT statement
; Random-access record verbs. FIELD partitions a channel's record buffer into named
; slices; LSET/RSET write a string left/right-justified into a slice; GET/PUT
; read/write record N (byte offset (N-1)*256) of the file into/from that buffer.
; "AS" is kept verbatim ASCII. Handlers live in basic/field.asm.
FIELD_TOKEN     equ     $B1     ; FIELD #f, w AS v$[,...] — define record fields (stmt)
GET_TOKEN       equ     $B2     ; GET [#f][,rec] — read a record into the buffer (slice 2)
LSET_TOKEN      equ     $B8     ; LSET v$ = s$ — left-justify s$ into fielded v$ (stmt)
RSET_TOKEN      equ     $B9     ; RSET v$ = s$ — right-justify s$ into fielded v$ (stmt)
; File-info FUNCTIONS: $FF-prefixed function tokens (selector byte after PEEK_PREFIX).
; Evaluated in basic/expr.asm ev_f_ff. (VG-8020 crunch; MSX2 TH Table 2.20)
EOF_TOKEN       equ     $AB     ; EOF(#n)  -> -1 at end of the input file, else 0
LOF_TOKEN       equ     $AD     ; LOF(#n)  -> length of the open file in bytes
LOC_TOKEN       equ     $AC     ; LOC(#n)  -> record number of the last GET/PUT on a
                                ; RANDOM channel; the file size on a sequential
                                ; one. $FF $AC.
DSKF_TOKEN      equ     $A6     ; DSKF(d)  -> free clusters on the drive (=free KB)
; Random-access conversion functions ($FF-prefixed). MKI$(n) packs a 16-bit int into
; a 2-byte little-endian string; CVI(s$) is the inverse. MKI$ is evaluated in
; basic/strvar.asm (string result); CVI in basic/expr.asm ev_f_ff (numeric result,
; string argument). (VG-8020 crunch; MSX2 TH Table 2.20)
MKI_TOKEN       equ     $AE     ; MKI$(n)  -> 2-byte LE string of integer n
CVI_TOKEN       equ     $A8     ; CVI(s$)  -> integer from the first 2 bytes of s$
; The float siblings (docs/spec-basic-mksd.md), also $FF-prefixed.
MKS_TOKEN       equ     $AF     ; MKS$(n)  -> 4-byte string: the SINGLE-precision bytes
MKD_TOKEN       equ     $B0     ; MKD$(n)  -> 8-byte string: the DOUBLE-precision bytes
CVS_TOKEN       equ     $A9     ; CVS(s$)  -> single from the first 4 bytes of s$
CVD_TOKEN       equ     $AA     ; CVD(s$)  -> double from the first 8 bytes of s$
; File/directory management. The handlers live in basic/files.asm. (VG-8020 crunch; MSX2 TH Table 2.20)
KILL_TOKEN      equ     $D4     ; KILL "name" — delete a file (statement)
; MAXFILES is crunched as two reserved words, MAX ($CD) + FILES ($B7), like
; OUTPUT = OUT+PUT. The statement is dispatched on $CD, which then requires $B7.
MAX_TOKEN       equ     $CD     ; MAX — 1st half of MAXFILES (statement: MAX FILES = n)
; NAME has the same value as BASIC_ID ($D3) but a different namespace: this is a
; keyword token in the crunch stream, BASIC_ID a cassette file-format byte.
NAME_TOKEN      equ     $D3     ; NAME "old" AS "new" — rename a file (statement)
; --- D-DONOTHING3: SET / IPL / CMD (2026-09-08) ------------------------------
; Three statement words the reference tokenises and then refuses on sight: `SET`,
; `IPL` and `CMD` all raise ERR 5 (Illegal function call), and so do `SET ZZZ QQQ` /
; `IPL ZZZ QQQ`, so the tail is never parsed and there is no verb. The cost is three
; stmt_table rows. They are reserved in plain MSX BASIC too (the diskless VG-8020
; answers ERR 5 to all three and to `SET=1`).
; Evidence: scratchpad/donothing_probe.py.
SET_TOKEN       equ     $D2     ; SET — tokenised, then ERR 5 (no verb)
IPL_TOKEN       equ     $D5     ; IPL — tokenised, then ERR 5 (no verb)
CMD_TOKEN       equ     $D7     ; CMD — tokenised, then ERR 5 (no verb)
; --- D-ATTRFN: ATTR$ (2026-09-08) -------------------------------------------
; The fourth do-nothing word, a function rather than a statement, so it is an arm in
; `ev_f` (basic/expr.asm). `PRINT ATTR$`, `A$=ATTR$` and `A$=ATTR$(0)` raise ERR 5;
; `ATTR$="Z"` raises ERR 2 (a token is not an l-value), because the assignment
; reaches exec_stmt with a leading token that is in no stmt_table row. (measured on both references)
; Evidence: scratchpad/attr_probe.py.
ATTR_TOKEN      equ     $E9     ; ATTR$ — tokenised, then ERR 5 (no function)
DSKI_TOKEN      equ     $EA     ; DSKI$(d,s): read sector s into the buffer at (DSKBUF_PTR);
                                ; the VALUE is the empty string
DSKO_TOKEN      equ     $D1     ; DSKO$ d,s: write that buffer to sector s (statement only)
COPY_TOKEN      equ     $D6     ; COPY "src" TO "dst"
REM_TOKEN       equ     $8F     ; spec-tokens-statements.md; swallows rest of line
POKE_TOKEN      equ     $98     ; spec-tokens-statements.md
; PEEK is a *function* token: a $FF prefix followed by a second byte.
PEEK_PREFIX     equ     $FF     ; spec-tokens-statements.md (function-token prefix)
PEEK_TOKEN      equ     $97     ; spec-tokens-statements.md
; LEN is a $FF-prefixed function token too (used here only as the OPEN..AS #n LEN=
; record-size clause keyword, not the string LEN() function). Its suffix sits 5 slots
; before PEEK ($97) in the function table (...STR$ $93, LEN $92, VAL $94...); the
; LEN= gate (test_open_len / diskbasic-acceptance) types a real LEN= line, so a wrong
; suffix fails the parse.
LEN_TOKEN       equ     $92     ; LEN function-token suffix (after PEEK_PREFIX)
; String-engine function tokens: $FF-prefixed suffixes from the same contiguous
; function table as LEN/STR$/VAL above (e.g. `a$=left$("hi",1)` -> ...EF FF 81 28...).
; The `$` in a keyword is part of the name (like MKI$); the equate drops it (...D).
; These crunch entries land in kwtable. (docs/spec-basic-string-engine.md; VG-8020 crunch; MSX2 TH Table 2.20)
LEFTD_TOKEN     equ     $81     ; LEFT$(a$,n)  -> $FF $81
RIGHTD_TOKEN    equ     $82     ; RIGHT$(a$,n) -> $FF $82
MIDD_TOKEN      equ     $83     ; MID$(a$,p,n) -> $FF $83
STRD_TOKEN      equ     $93     ; STR$(n)      -> $FF $93
VAL_TOKEN       equ     $94     ; VAL(a$)      -> $FF $94
ASC_TOKEN       equ     $95     ; ASC(a$)      -> $FF $95
CHRD_TOKEN      equ     $96     ; CHR$(n)      -> $FF $96
; HEX$/OCT$/SPACE$ are $FF-prefixed function tokens (same table as above);
; STRING$/INSTR are single-byte reserved-word tokens (not $FF-prefixed), like VARPTR/
; BASE. (docs/spec-basic-string-functions.md; VG-8020 crunch; MSX2 TH Table 2.20)
HEXD_TOKEN      equ     $9B     ; HEX$(n)      -> $FF $9B
OCTD_TOKEN      equ     $9A     ; OCT$(n)      -> $FF $9A
BIND_TOKEN      equ     $9D     ; BIN$(n)      -> $FF $9D
FRE_TOKEN       equ     $8F     ; FRE(n)/FRE(s$) -> $FF $8F
SPACED_TOKEN    equ     $99     ; SPACE$(n)    -> $FF $99
STRING_TOKEN    equ     $E3     ; STRING$(n,c) -> $E3   (single-byte, reserved word)
INSTR_TOKEN     equ     $E5     ; INSTR([p,]a$,b$) -> $E5 (single-byte, reserved word)
INKEY_TOKEN     equ     $EC     ; INKEY$ -> $EC (single-byte reserved word; '$' part of
                                ; the keyword)
; Single/double float-literal tokens (MSX2 TH Table 2.20 lists $1D/$1F alongside the
; $11-$1C int forms; e.g. `a=1.5` -> 1D 41 15.., `a=1#` -> 1F 41 10..).
; Evidence: docs/spec-basic-float-core.md; VG-8020 crunch.
SNG_TOKEN       equ     $1D     ; single-precision float literal: token + 4 value bytes
DBL_TOKEN       equ     $1F     ; double-precision float literal: token + 8 value bytes
; Math functions (docs/spec-basic-math-pack.md): ABS/SGN/INT/FIX/CINT/CSNG/CDBL are
; $FF-prefixed function tokens from the same table as LEN/VAL/HEX$ above.
; Evidence: docs/spec-basic-math-pack.md §9.3; VG-8020 crunch; MSX2 TH Table 2.20.
; Evidence: probes/basic/basic_probe_math_conv.py.
ABS_TOKEN       equ     $86     ; ABS(x)  -> $FF $86
SGN_TOKEN       equ     $84     ; SGN(x)  -> $FF $84
INT_TOKEN       equ     $85     ; INT(x)  -> $FF $85
FIX_TOKEN       equ     $A1     ; FIX(x)  -> $FF $A1
CINT_TOKEN      equ     $9E     ; CINT(x) -> $FF $9E
CSNG_TOKEN      equ     $9F     ; CSNG(x) -> $FF $9F
CDBL_TOKEN      equ     $A0     ; CDBL(x) -> $FF $A0
; SQR/ATN/EXP/LOG/SIN/COS/TAN/RND: the same $FF-prefixed function-token table.
; The selectors interleave: RND $88 . SIN $89 . LOG $8A . EXP $8B . COS $8C .
; TAN $8D . ATN $8E.
; Evidence: docs/spec-basic-math-pack.md §10.1
;           docs/spec-basic-mathpack-slice2.md §11.1, §12.2, §14.1/§14.4, §15.4; VG-8020 crunch; MSX2 TH Table 2.20.
SQR_TOKEN       equ     $87     ; SQR(x) -> $FF $87
ATN_TOKEN       equ     $8E     ; ATN(x) -> $FF $8E
EXP_TOKEN       equ     $8B     ; EXP(x) -> $FF $8B
LOG_TOKEN       equ     $8A     ; LOG(x) -> $FF $8A
SIN_TOKEN       equ     $89     ; SIN(x) -> $FF $89
COS_TOKEN       equ     $8C     ; COS(x) -> $FF $8C
TAN_TOKEN       equ     $8D     ; TAN(x) -> $FF $8D
RND_TOKEN       equ     $88     ; RND(x) -> $FF $88
; DIM is a single-byte STATEMENT token (not $FF-prefixed; "DIM A(5)" -> 86 20 41 28
; 16 29 00). Its value equals ABS_TOKEN ($86, a $FF-prefixed function token): a bare
; exec_stmt dispatch byte is never confused with a $FF-prefixed selector, as with
; SAVE_TOKEN/BINARY_ID and NAME_TOKEN/BASIC_ID above.
; Evidence: docs/spec-basic-arrays.md §5; docs/spec-basic-arrays-slice2-erase.md §2 (ERASE)
;           VG-8020 crunch; MSX2 TH Table 2.20.
DIM_TOKEN       equ     $86     ; DIM A(n)[,B(n1,n2)...] (statement)
ERASE_TOKEN     equ     $A5     ; ERASE <name>[,<name>...] (statement)
; Memory / I-O access tokens (PROVENANCE.md). VPOKE / OUT are one-byte statement
; tokens; VPEEK / INP are $FF-prefixed two-byte function tokens (like PEEK); VARPTR /
; BASE are single-byte function tokens (no $FF prefix).
VPOKE_TOKEN     equ     $C6     ; VPOKE addr,value (statement)
WAIT_TOKEN      equ     $96     ; WAIT port,mask[,xor]  (statement). The reference crunches
                                ; `wait 0,0` to 96 20 11 2C 11 00: a BARE $96, not
                                ; $FF $96. CHRD_TOKEN is also $96 and does not collide:
                                ; it is a two-byte function token, always preceded by
                                ; PEEK_PREFIX.
OUT_TOKEN       equ     $9C     ; OUT port,value   (statement)
VPEEK_TOKEN     equ     $98     ; VPEEK(addr) -> $FF $98 (function)
INP_TOKEN       equ     $90     ; INP(port)   -> $FF $90 (function)
VARPTR_TOKEN    equ     $E7     ; VARPTR(var) (single-byte function token)
BASE_TOKEN      equ     $C9     ; BASE(n)     (single-byte function token)
; Audio (docs/spec-basic-audio-play.md): SOUND and PLAY are single-byte statement
; tokens ("sound 1,255" -> C4 20 12 2C 0F FF 00). (VG-8020 crunch; MSX2 TH Table 2.20)
SOUND_TOKEN     equ     $C4     ; SOUND reg,value (statement)
PLAY_TOKEN      equ     $C1     ; PLAY "mml"[,..] (statement; play.asm)
BEEP_TOKEN      equ     $C0     ; BEEP (statement, no args; sound.asm).
                                ; "beep" -> C0 00; "beep:beep" -> C0 3A C0 00.
                                ; See spec-basic-audio-beep.md.
; Graphics (docs/spec-basic-graphics-g2.md): single-byte tokens ("PSET(0,0)" -> C2 28
; 11 2C 11 29 00; "PRESET(0,0)" -> C3 ...; "X=POINT(0,0)" -> 58 EF ED ...). POINT=$ED
; is a FUNCTION token (dispatched in expr.asm like BASE/VARPTR). (VG-8020 stored-line crunch)
PSET_TOKEN      equ     $C2     ; PSET (x,y)[,c]      (statement, basic/graphics.asm)
PRESET_TOKEN    equ     $C3     ; PRESET (x,y)[,c]    (statement)
POINT_TOKEN     equ     $ED     ; POINT(x,y)          (function -> pixel colour / -1)
; CIRCLE is a single-byte STATEMENT token ("CIRCLE(30,30),10" -> BC 28 ... 29 ... 00).
; Evidence: docs/spec-basic-graphics-g4.md §7/§11.1.
CIRCLE_TOKEN    equ     $BC     ; CIRCLE (x,y),r[,c[,start[,end[,aspect]]]] (statement)
; PAINT is a single-byte STATEMENT token. (docs/spec-basic-graphics-g5.md §7; black-box crunch)
; Evidence: scratchpad/g5_paint_notes.md.
PAINT_TOKEN     equ     $BF     ; PAINT [STEP](x,y)[,[c][,[b]]] (statement)
; G6_RESIDENT gates DRAW's resident half (ex_draw + the pre-pass, with the kwtable row
; and the interp dispatch arm). The tenant half (sub/graphics.asm GFX_OP=6) is
; unconditional. See docs/spec-basic-graphics-g6.md §8.
G6_RESIDENT     equ     1
; SPRITE is a single-byte reserved word ($C7) shared by the whole sprite surface:
; `SPRITE$(n)` (the `$` is plain ASCII after the token), `PUT SPRITE` (PUT $B3 +
; SPRITE) and the trap-arming `SPRITE ON|OFF|STOP`. G7_RESIDENT gates the resident
; half the way G6_RESIDENT gates DRAW's (docs/spec-basic-graphics-g7.md). (black-box crunch-pinned)
; Evidence: scratchpad/g7_sprite_notes.md.
G7_RESIDENT     equ     1
; The keyboard-click switch, SCREEN's third argument (published work-area cell, measured on both references). It
; is stored RAW: `SCREEN ,,0` leaves 0, `,,1` leaves 1 and `,,2` leaves 2, so the
; handler writes it through without normalising. (MSX2 TH work-area table)
; Evidence: scratchpad/clicksw_probe.py.
CLIKSW          equ     $F3DB   ; keyboard click: 0 = off, nonzero = on (1)
; The cursor-display switch, LOCATE's third argument (published work-area cell, measured on both references). It is
; NORMALISED, unlike CLIKSW: `LOCATE ,,0` -> 0, `,,1` -> 1, `,,2` -> 1.
; Evidence: scratchpad/csrsw_probe.py.
CSRSW           equ     $FCA9   ; cursor display: 0 = off, 1 = on
; --- D-CLP: the CLEAR string-pool partition (docs/spec-basic-clearpool.md) ---
; What the flag gates, main-ROM side:
;     basic/clear.asm   the CLEAR <n> domain check + the POOLSIZE store
;     basic/interp.asm  the cold-boot default of 200, and err_msgtab entry 14
;     basic/str-engine.asm  the ERR 14 message string + str_heap_oom_error's code
; The pool floor is derived sub-side as min(HIMEM,TXTMAX) - POOLSIZE, so the low
; region spends nothing on it and `CLEAR ,himem` keeps its size for free.
CLEARPOOL       equ     1
; The APPEND op for the 2nd and later `+` of one chain: the tenant's sh_append minus
; the in-place extension (sub/strheap.asm, op 22). The references allocate every later
; step's whole body while the previous one is live (`T$=T$+L$+" "` needs 199 free).
; Op 22 sits in the CLEARPOOL rows, so a CLEARPOOL=0 build keeps op 2.
; Evidence: scratchpad/concat3_measure.out.
    IF CLEARPOOL
SH_OP_APPEND2   equ     22
    ELSE
SH_OP_APPEND2   equ     2
    ENDIF
; FPERR code a string-heap allocation failure defers through (basic/str-engine.asm,
; all reached from SH_ERR=1). With the partition on, a heap failure means the pool
; `CLEAR n` sized ran out: `Out of string space` (ERR 14), not `Out of memory`
; (ERR 7). Array allocation failures keep FPERR=6 / ERR 7: an array that will not fit
; ran out of VARIABLE space. A string array STORE on a full pool is a body that will
; not fit, so it raises ARY_ERR=5, which ary_errmap maps to this symbol. The split is
; by the site that failed, never by the array's type: `CLEAR 100:DIM A$(20000)` is
; `Out of memory` (docs/aryoos-msx1-characterization.md).
    IF CLEARPOOL
FPERR_STROOM    equ     11      ; -> ERR 14 "out of string space"
FPERR_MISSOP    equ     12      ; -> ERR 24 "Missing operand" (D-MISSOP)
    ELSE
FPERR_STROOM    equ     6       ; -> ERR 7 "Out of memory" (pre-partition)
FPERR_MISSOP    equ     11      ; -> ERR 24 "Missing operand" (D-MISSOP)
    ENDIF
; FPERR_MISSOP is the code ev_f_err defers when a factor was required and the
; statement ended instead (docs/spec-basic-missop.md). It is equated inside the IF
; because fperr_to_err is a DENSE table indexed by the code: the entry FPERR_STROOM
; occupies exists only when CLEARPOOL does, so the next free index is not a constant.
; A wrong value is silent: it reads a neighbouring table byte and reports another error.
; A concatenation whose combined length exceeds STRMAX raises ERR 15
; (docs/spec-basic-strlong.md). It is FPERR_MISSOP+1 rather than a literal because the
; table is dense and every code above it moves with the CLEARPOOL switch.
FPERR_STRLONG   equ     FPERR_MISSOP + 1    ; -> ERR 15 "String too long"
; The pending-error code a deferred TYPE MISMATCH records, written by
; basic/str-engine.asm type_mismatch_set and basic/expr.asm ev_f_tmm; fperr_to_err
; entry 10 maps it to ERR 13, the same entry type_mismatch_error raises directly. (docs/spec-basic-penderr.md §4)
FPERR_TYPEMM    equ     10      ; -> ERR 13 "Type mismatch"
FPERR_OOM       equ     6       ; -> ERR 7 "Out of memory" -- the SAME code on both
                                ; CLEARPOOL arms (fperr_to_err[6]); the evaluator's
                                ; stack guard defers it (basic/expr.asm stk_guard)
; VDP(n) and BASE(n) are single-byte FUNCTION tokens (docs/spec-basic-graphics-g8.md),
; and their assignment form has no statement token of its own: a statement whose
; first token is $C8/$C9 IS the assignment. G8_RESIDENT gates the resident half; the
; reads are resident either way (plain work-area fetches). `IF !G8_RESIDENT` selects
; the descoped ev_f_base stub instead.
; Evidence: scratchpad/g8_vdp_notes.md.
G8_RESIDENT     equ     1
; --- TRAPS_T3: the KEY-trap build gate (docs/spec-traps-t3-key.md §7.2) ------
; A gate rather than a bare `equ`: the parse surface (ex_on_key/ex_key_stmt, in
; sub2/trapstmt.asm) exists only in the repack build, while its two call sites (ex_on's
; peek in program.asm, ex_key's peek in sub/scrstmt.asm scr_key) are always-assembled
; page-1 code, so a bare `IF TRAPS_T3` there would reference symbols the disabled
; build never assembles. The flag gates that peek and main's ex_on_key stub
; (program.asm).
TRAPS_T3        equ     1

; --- TRAPS_T4: the SPRITE-trap build gate (docs/spec-traps-t4-sprite.md §7) --
; Gated for TRAPS_T3's reason: the poll stanza is repack-only while its call sites
; (ex_on's sibling peek, ex_sprite in graphics.asm) are always-assembled page-1 code.
TRAPS_T4        equ     1

; --- TRAPS_T5: the INTERVAL-trap build gate (docs/spec-traps-t5-interval.md) --
; INTERVAL is a reserved-word compound (INT + "ER" + VAL), so it needs no keyword-table
; entry of its own. Gated for TRAPS_T3's reason: the call sites (ex_on's peek,
; ex_ff_stmt's) are always-assembled page-1 code.
TRAPS_T5        equ     1

; Input devices (docs/spec-basic-input-devices.md §3): STICK/STRIG are $FF-prefixed
; FUNCTION tokens (selector byte after PEEK_PREFIX), dispatched through expr.asm's
; ev_f_ff, so they need no statement token. I1_RESIDENT gates them. PDL ($A4) and PAD
; ($A5) ride the same repack-only gate as I2_RESIDENT: thin wrappers over the
; zerobas-tape GTPDL/GTPAD BIOS completions.
I1_RESIDENT     equ     1
I2_RESIDENT     equ     1
STICK_TOKEN     equ     $A2     ; STICK(n) -> 0..8 direction (0 = centred)
STRIG_TOKEN     equ     $A3     ; STRIG(n) -> 0 / -1 trigger state
PDL_TOKEN       equ     $A4     ; PDL(n)   -> 0..255 paddle dial (input devices, I2)
PAD_TOKEN       equ     $A5     ; PAD(n)   -> touch-panel read (input devices, I2)
VDP_TOKEN       equ     $C8     ; VDP(n)      (single-byte function token)
SPRITE_TOKEN    equ     $C7     ; SPRITE (statement + string function + PUT SPRITE)
DRAW_TOKEN      equ     $BE     ; DRAW <string> (statement; graphics G6) -- crunch of
                                ; `DRAW"u10"` on the reference is BE 22 75 31 30 22
; ASCII bytes the tokeniser / evaluator treat specially (all public ASCII).
; Evidence: scratchpad/g6_draw_notes.md.
COLON           equ     $3A     ; ':' statement separator
QUOTE_REM       equ     $27     ; "'" — apostrophe comment, treated as REM
APOS_MARK       equ     $E6     ; "remark-quote" marker emitted after `'`'s REM token

; BASICINT_PINS: the fixed-address entries games call ($3297, $6CF3, $73AC, $73E5)
; exist only in the SHIPPING configuration: every switch `make switch-build-check`
; flips must be at its shipped value. A switch turned off removes code ahead of a pin,
; its `ds` pad grows by exactly that much, and a `jr` spanning the pin overflows. A
; switch-off build is a scaffold with no game addresses to keep, so it assembles the
; code without the pins.
BASICINT_PINS   equ     G6_RESIDENT & G7_RESIDENT & G8_RESIDENT & I1_RESIDENT & TRAPS_T3 & TRAPS_T4 & CLEARPOOL

; STARTUP_SCREEN: the routine BASIC's start-up screen comes from, a locale choice.
; MSX1 disk ROMs read the word at main ROM $7D2F from their H.RUNC handler and CALSLT
; it; on the reference it re-initialises the start-up screen: text with LINLEN 37 on
; the European / Korean machines (VG-8020, FC-200), SCREEN 1 with LINLEN 29 on the
; Japanese ones (CF-2700 / CF-3000 / CF-3300) (docs/concepts/disk-rom-host.md item 4).
; zerobas's own start-up screen is INITXT with LINL40 = 37 (boot_wa, then show_title's
; INITXT), so this EU build pins INITXT; a JP variant would pin INIT32 ($006F).
; Evidence: scratchpad/AE_dosref_msx1.out.
STARTUP_SCREEN  equ     INITXT

; --- Step A: byte-identical constant + operator tokens --------------------
; Captured byte-exact from the reference (spec-tokens-statements.md §3/§4). The
; tokeniser emits these exact tokens so a crunched line matches a real ROM's KBUF.
INT_DIGIT_BASE  equ     $11     ; digits 0..9 -> $11+n (one byte, no value byte)
INT1_TOKEN      equ     $0F     ; one-byte int 10..255: $0F, <value>
INT2_TOKEN      equ     $1C     ; two-byte int 256..32767: $1C, <value LE>
HEX_TOKEN       equ     $0C     ; &H constant: $0C, <value16 LE>  (full 0..FFFF)
EQ_TOKEN        equ     $EF     ; '='
PLUS_TOKEN      equ     $F1     ; '+'
MINUS_TOKEN     equ     $F2     ; '-'
STAR_TOKEN      equ     $F3     ; '*'

; --- RAM scratch (page-3 RAM; NOT part of the ROM image) -------------------
; zerobas's own choice of free RAM (see PROVENANCE.md).
; Graphics marshalling block (main -> page-0 graphics tenant, selected by GFX_OP).
; It MUST NOT alias the audio/disk param cells (DISKOP_OP/AUDIO_VMASK $E9FB):
; graphics runs concurrently with a live PLAY drain, so a shared cell would race the
; ISR. For the statements that move the work area (PSET/PRESET, LINE, PAINT: GFX_OP
; 1/3/5) coordinates travel through the published GXPOS/GYPOS, so the marshal and the
; contract are one write. POINT (GFX_OP=2) is a read-only function that leaves the
; work area untouched in both references, so it passes its target in registers E / D
; instead. Before reusing a pinned cell as a parameter, ask whether THIS op writes it
; as part of its contract, not whether the block does. All cells are dead outside a
; GFX call. GFX_OP=0 is the floor self-test.
GFX_OP          equ     $F6F2   ; main->tenant op: 0=selftest(G1) 1=plot(PSET/PRESET) 2=point (1)
GFX_C           equ     $F6F3   ; main->tenant: resolved plot colour 0..15 (PSET/PRESET) (1)
GFX_RES         equ     $F6F4   ; tenant->main: POINT result colour 0..15 (1)
GFX_REL         equ     $F6F5   ; parse_coord: 1 = STEP (relative) coordinate, 0 = absolute (1)
; LINE marshalling + Bresenham state. It needs ~40 B that persist for the WHOLE draw
; (the tenant loops while EI), and the main interpreter is frozen mid-`LINE`, not dead:
; CURLINE / the FOR/GOSUB stacks / GOTOTGT must be preserved across the subrom_call,
; so the $E034+ gap is not usable. The window is $E100..$E157, below the PLAY ISR
; region ($F959+) so a live PLAY drain can't race it. All dead outside a GFX_OP=3 call.
; GFX_OP/GFX_C are shared with G1/G2.
;
; The box / CIRCLE / PAINT draw-phase cells overlay BUF (= LINEBUF / STRSCR) at
; $F5A0-$F5E7: LINE / CIRCLE / PAINT take no string argument, every STRSCR value is
; consumed before the tenant runs, and nothing the evaluator can reach (POINT,
; SPRITE$) touches them. The Bresenham cells are not there: DRAW reads an INPUT$
; argument IN PLACE in STRSCR. So "BUF is dead during the statement" is load-bearing
; for the BUF-overlaid cells; the guards at the end of this file pin the layout half.
LINEBUF         equ     $F55E   ; repack: ASCII input line = the reference's BUF (LINEMAX B) (1 B)
BUFTX           equ     LINEBUF + 9         ; NOT-A-CELL: $F567, the statement-exclusive host (57 B)
WSTX            equ     LINEBUF + 256   ; NOT-A-CELL: $F65E, the statement-exclusive slot (2 B)
GFX_X1          equ     $F70A   ; LINE endpoint 1 X (int16 LE) -- resident marshals, tenant reads
GFX_Y1          equ     $F70C   ; LINE endpoint 1 Y (int16 LE)
GFX_X2          equ     $F70E   ; LINE endpoint 2 X (int16 LE)
GFX_Y2          equ     $F710   ; LINE endpoint 2 Y (int16 LE)
GFX_MODE        equ     BUFTX + 10   ; GFX_OP=3 sub-mode: 0=segment 1=box outline 2=box fill (1)
                                ; in BUFTX: LINE / CIRCLE hold it across their own evaluation; DRAW never reads it
GFX_CX          equ     $F796   ; Bresenham: current pixel X (int16, may be off-screen) (2)
GFX_CY          equ     $F798   ; Bresenham: current pixel Y (int16) (2)
GFX_ERR         equ     $F79A   ; Bresenham: error accumulator, in [0,DMAJ) (2)
GFX_DMAJ        equ     $F79C   ; Bresenham: major-axis delta (2)
GFX_DMIN        equ     $F79E   ; Bresenham: minor-axis delta (2)
GFX_CNT         equ     $F7A0   ; Bresenham: major steps still to take (2)
GFX_STEEP       equ     $F7A2   ; Bresenham: 0 = x-major, 1 = y-major (1)
GFX_SMIN        equ     $F7A3   ; Bresenham: minor-axis step, $0001 (+1) or $FFFF (-1) (2)
GFX_SDX         equ     $F7A5   ; init scratch: sign of (x2-x1), $01/$FF (1)
GFX_SDY         equ     $F7A6   ; init scratch: sign of (y2-y1), $01/$FF (1)
GFX_TX1         equ     $F5B8   ; box: stashed corner 1 X (2)
GFX_TY1         equ     $F5BA   ; box: stashed corner 1 Y (2)
GFX_TX2         equ     $F5BC   ; box: stashed corner 2 X (2)
GFX_TY2         equ     $F5BE   ; box: stashed corner 2 Y (2)
GFX_FILLCNT     equ     $F5C0   ; box fill: scanlines remaining (2)
GFX_YSTEP       equ     $F5C2   ; box fill: row step, $0001/$FFFF (2)
; CIRCLE (docs/spec-basic-graphics-g4.md §6). The same discipline: dead during any
; graphics statement, below the PLAY ISR region. GFX_OP=4 selects the tenant arm;
; GFX_OP/GFX_C are shared with the other graphics ops. Spoke lines are marshalled
; through the existing GFX_X1/Y1/X2/Y2/GFX_MODE cells with GFX_OP=3.
GFX_CXC         equ     $F748   ; centre X (int16 LE) (2)
GFX_CYC         equ     $F74A   ; centre Y (int16 LE) (2)
GFX_R           equ     $F66E   ; radius (int16, >=0 -- resident guards G4-rneg) (2)
GFX_ASPMAJ      equ     BUFTX + 11   ; 0 = x-major (aspect<=1), 1 = y-major (aspect>1) (1)
                                ; in BUFTX (CIRCLE)
GFX_ASPS        equ     $F670   ; 8.8 minor scale S, round(minor_ratio*256); 256=no scale (2)
GFX_ARCF        equ     BUFTX + 12   ; 0 = full circle (ignore S/E), 1 = arc (apply the mask) (1)
                                ; in BUFTX (CIRCLE)
GFX_SVX         equ     $F5C4   ; start boundary vector X, screen-offset scaled ints (2)
GFX_SVY         equ     $F5C6   ; start boundary vector Y (2)
GFX_EVX         equ     $F5C8   ; end boundary vector X (2)
GFX_EVY         equ     $F5CA   ; end boundary vector Y (2)
GFX_FULLW       equ     $F5CC   ; full-wrap flag (0/1): the two boundaries land in the
                                ; SAME (octant,pos) cell but their RAW (oct,u14) records
                                ; differ -- a near-2*pi sweep, keep everything. (1)
GFX_QX          equ     $F5CD   ; midpoint-circle octant state: x (2)
GFX_QY          equ     $F5CF   ; midpoint-circle octant state: y (2)
GFX_QD          equ     $F5D1   ; midpoint-circle octant state: d (signed) (2)
GFX_PX          equ     $F5D3   ; tenant scratch: current (mirrored+scaled) offset X,
                                ; used as the arc cross-product test point P (2)
GFX_PY          equ     $F5D5   ; tenant scratch: current offset Y (2)
GFX_CS_AX       equ     $F5D7   ; circleparse scratch: cpt_angle_from_arga's neg-flag
                                ; cell address stash (2)
GFX_CS_AY       equ     $F5D9   ; circleparse scratch: cpt_angle_from_arga /
                                ; cpt_boundary_prep's dest-record-base stash (2)
GFX_M           equ     $F5DB   ; M = floor(r/sqrt(2)), the octant's top step index;
                                ; gfx_circ_wedge_prep, once per CIRCLE (2)
GFX_WS_P        equ     $F5DD   ; wedge START boundary: in-octant position, 0..M-1 (2)
GFX_WS_O        equ     $F5DF   ; wedge START boundary: octant 0..7 (1)
; --- D-ARCMASK (2026-08-17, docs/arcmask-msx1-characterization.md §5.5): the arc
; boundary records are (oct_raw, u14) pairs: the angle's octant count and its 14-bit
; fraction into the octant, both trunc'd, from a single-precision-rounded angle. The
; boundary is the octant loop's step index distributed linearly over the in-octant
; angle. Each record is 4 bytes per boundary.
GFX_SOCT        equ     $F740   ; start: trunc(|a0|*4/pi), RAW/unmasked int16 (the
                                ; full word feeds the full-wrap detector; only the
                                ; low 3 bits are the octant) (2)
GFX_SU14        equ     $F742   ; start: trunc(frac * 16384), 0..16383 (2)
GFX_EOCT        equ     $F744   ; end: trunc(|a1|*4/pi), RAW/unmasked (2)
GFX_EU14        equ     $F746   ; end: trunc(frac * 16384) (2)
GFX_SNEG        equ     BUFTX + 13   ; resident: start angle was negative -> spoke pending (1)
                                ; in BUFTX (CIRCLE)
GFX_ENEG        equ     BUFTX + 14   ; resident: end angle was negative -> spoke pending (1)
                                ; in BUFTX (CIRCLE)
GFX_WE_P        equ     $F5E0   ; wedge END boundary: in-octant position, 0..M-1 (2)
GFX_WE_O        equ     $F5E2   ; wedge END boundary: octant 0..7 (1)
GFX_WRAPF       equ     $F5E3   ; wedge wraps 0: pair S > pair E lexicographically (1)
; PAINT (docs/spec-basic-graphics-g5.md §6): the resident-marshalled border colour
; (the raw comparison value). GFX_OP=5 selects the tenant arm. The span stack and its
; working scratch live in a separate repack-only RAM window (GFX_PSTK).
CSAVEA          equ     $F942   ; published: SCANR's run start, the CLOC of its first pixel (2 B)
CSAVEM          equ     $F944   ; published: SCANR's run start, its CMASK (1 B)
GFX_B           equ     $FCB2   ; PAINT's border colour (the reference's BRDATR), range-checked against the mode's
                                ; domain before it is stored: 0..255 in SCREEN 2,
                                ; 0..15 in MULTICOLOUR, else ERR 5. 1 B, the LOW byte:
                                ; a value with a non-zero HIGH byte never reaches the
                                ; store. (1)
; POINT's own marshal cells would be BASIC-visible if it used GXPOS/GYPOS: both
; references leave GXPOS/GYPOS untouched by a POINT, on-screen or off. POINT's target
; (GFX_PTX / GFX_PTY) travels in registers E / D, as the reference's POINT passes it;
; the resident only gets there after gfx_in_range passed, so both coordinates are
; 0..255.
GFX_CPHASE      equ     $F3F5   ; CIRCLE-parse co-routine phase (sub/circleparse.asm):
                                ; which arg the tenant last requested, so it resumes at
                                ; the right point after each resident eval-bounce
                                ; (0=centre 1=r 2=c 3=start 4=end 5=aspect). (1)
; G7 sprites (docs/spec-basic-graphics-g7.md §8). Table bases + the VDP register
; mirror the sprite size lives in; the parameter block itself is in the repack-only
; window next to GFX_VBUF.
GFX_SPAT_BASE   equ     $3800   ; SCREEN 1/2 sprite PATTERN generator table base
GFX_SATR_BASE   equ     $1B00   ; SCREEN 1/2 sprite ATTRIBUTE table base (4 B per plane)
PATBAS          equ     $F926   ; the sprite pattern table's VRAM address (2)
ATRBAS          equ     $F928   ; the sprite attribute table's VRAM address (2)
RG1SAV          equ     $F3E0   ; VDP register 1 mirror; bits 1..0 = SCREEN's sprite-size
                                ; argument (bit1 = 16x16, bit0 = magnify), which
                                ; PERSISTS across later SCREEN statements
; VDP(n) / BASE(n) (docs/spec-basic-graphics-g8.md). The TMS9918's registers are
; write-only, so every MSX reads them back through RAM mirrors: RG0SAV..RG7SAV are
; what `VDP(0..7)` returns, and STATFL (the frame ISR's status copy) is what `VDP(8)`
; returns, not a live port read. BASETAB is the 20-word per-mode table-base map
; `BASE(n)` reads and `BASE(n)=` writes; the C-BIOS runtime maintains it as the
; reference does in every mode.
RG0SAV          equ     $F3DF   ; VDP register 0..7 mirrors ($F3DF..$F3E6); RG1SAV = +1
STATFL          equ     $F3E7   ; VDP status-register copy kept by the frame ISR
BASETAB         equ     $F3B3   ; BASE(0..19): 20 LE words, 4 groups of 5 (name, colour,
                                ; pattern generator, sprite attribute, sprite pattern),
                                ; group g describing SCREEN g

; BLOAD/BSAVE's six-byte header block lives in the published SWPTMP ($F7BC, 8 B:
; SWAP's scratch, never live during a load), not in our workspace: a tape binary
; loaded over the workspace would rewrite the loop's own end address mid-load.
CURPTR          equ     $F7BC   ; current load pointer (2 bytes) -- SWPTMP+0
ENDPTR          equ     $F7BE   ; final load address  (2 bytes) -- SWPTMP+2
EXECPTR         equ     $F7C0   ; execution address   (2 bytes) -- SWPTMP+4
ERRMARK         equ     $FCAD   ; error landmark marker byte (1 B)
                                ; in KANAMD, a kana-keyboard cell idle on C-BIOS
; --- Phase 2: MAXFILES multi-channel control (free $E011.. gap below CURPTR) ---
; FCH_CEIL channels can be open at once. The ceiling is RAM-bounded (each channel is
; a 50-byte state save + a 512-byte data buffer); real MSX MAXFILES is RAM-bounded
; too, to a larger value (documented divergence). See basic/files.asm §channel
; manager + PROVENANCE.md §MAXFILES.
; MAXF is MAXFIL, the published work-area cell: the VG-8020 keeps MAXFILES there
; (1 at boot, 3 after MAXFILES=3).
; Evidence: scratchpad/officialcell_probe.out.
MAXF            equ     $F85F   ; = MAXFIL: current MAXFILES ceiling (0..FCH_CEIL); default 1 (1)
FCH_ACTIVE      equ     $F733   ; channel live in the engine globals, 0 = none (1)
                                ; The cross-ROM name of the live channel: disk.rom's
                                ; hooks find its FCB row through it (dout_live); 0
                                ; tells SAVE ,A / BSAVE's stream from an OPEN's PRINT#.
; FCH_MODES: per-channel mode array [0..FCH_CEIL]; [0] unused, [ch] = 0 closed /
; 1 INPUT / 2 OUTPUT / 5-6 LPT-CRT / 7-8 CAS (FCH_CEIL+1 bytes).
FCH_MODES       equ     $F71C   ; 16 B ($F71C..$F72B)
; The tokeniser's LINE-NUMBER MODE (docs/spec-basic-lnlist.md). A branch keyword
; (GOTO/GOSUB/THEN/RESTORE/RUN/RESUME) arms it and it runs to the end of the
; STATEMENT, turning every digit run that would begin a numeric constant into a
; $0E,<line> reference instead: `GOTO 1+5` is TWO line-number references on both
; references. Cleared by anything ALPHABETIC (a reserved word or a variable name),
; by '?'/'_' (symbols that expand to word tokens), and by ':'.
; Same aliasing argument as TKNAME/TKRADIX/TKRTOK: a line's whole tokenise pass
; completes BEFORE any of its tokens execute, so this is dead for the entire
; duration of any statement's execution.
TKLNUM          equ     $F7B6   ; tokeniser: 1 = line-number mode is armed (1)
MRG_PTR         equ     $F7B4   ; MERGE: write cursor into LINEBUF for the current line (2)
; Random-access (FIELD/LSET/RSET) transient parse/store scratch, dead outside a
; single FIELD or LSET/RSET statement. See basic/field.asm + PROVENANCE.md §random-access
; records.
FLD_CUROFF      equ     $EFCF   ; DISK-ONLY: FIELD: the next field's first byte, in the channel's record at block+9 (2)
                                ; An ADDRESS, which FIELD writes into each variable's
                                ; descriptor. FIELD bounds the list by FLD_END.
LRSET_JUST      equ     $EFD1   ; DISK-ONLY: LSET/RSET: the verb's token, bit 0 = right-justify (1)
LRSET_W         equ     $EFD2   ; DISK-ONLY: LSET/RSET: destination field width (1)
LRSET_DEST      equ     $EFD3   ; DISK-ONLY: LSET/RSET: destination ADDRESS of the store (2). (2 B)
                                ; An address, not a record offset: a non-FIELDed LSET
                                ; writes into the target variable's own heap body,
                                ; which no offset into a record buffer names. Both
                                ; callers compute it; sub/lrsetst.asm just loads it.
RUNFLAG         equ     $FCBE   ; 1 = ,R handoff requested (set while parsing) (1) -- the published RUNBNF
CLPTR           equ     $F6ED   ; CLOAD/LOAD: store cursor into the program area (2)
CLINK           equ     $F6EF   ; CLOAD/LOAD: saved link word of the current line
                                ; (= the saving machine's absolute start address of
                                ; the line; used to derive each line's body length
                                ; from consecutive link-word differences) (2)
TKNAME          equ     $F6EA   ; tokeniser: 1 = previous char was part of a name
                                ; (so a following digit stays verbatim, not crunched)
TKRADIX         equ     $F6EB   ; tokeniser: &H/&O accumulator radix (16 or 8)
TKRTOK          equ     $F6EC   ; tokeniser: &H/&O constant token to emit, $0C/$0B (1 B)
; Integers are formatted where the reference formats them: FOUTBUF (FBUFFR+1), the
; float formatter's own output. NUMBUF (defined after FOUTBUF, below; a forward `equ`
; here breaks the layout, since pasmo resolves an IF / ds on it before FOUTBUF exists)
; must not sit on ASPCT1 / ASPCT2, which GTASPC returns and which hold $100 from the
; prompt on. Every NUMBUF user formats a 16-bit integer and consumes it at once
; (printed, copied to a heap string or to LINEBUF); none runs while a float's FOUTBUF
; text or the SQRT_R / HORNER_* scratch on FOUTBUF is live.
ASPCT1          equ     $F40B   ; published: the aspect ratio's 1st word -- $100 at the prompt (2)
ASPCT2          equ     $F40D   ; published: the aspect ratio's 2nd word -- $100 at the prompt (2)
; MID$-statement: the destination variable's descriptor address, stashed for one
; MID$(A$,n,m)=B$ so the token cursor can stay in HL through the argument parse. It
; must survive the RHS evaluation, so it does not alias NUMBUF (HEX$/OCT$ digit
; building uses NUMBUF).
MIDS_DEST       equ     WSTX    ; MID$ statement: the target descriptor's address (2 B)
                                ; held across MID$'s / LSET's RHS: WSTX, which no expression reaches
; Console INPUT (repack build only): the LINEBUF read cursor for linebuf_getbyte (2 B)
; (basic/input.asm). A 16-bit POINTER: LINEBUF ($F55E) crosses $F600, so a single low
; byte under `ld h,high LINEBUF` would not reach it.
INP_CURSOR      equ     $F956    ; console INPUT LINEBUF read pointer (2 B)
; --- The line buffers (D-LINEMAX, docs/spec-basic-linemax.md) ---------------
; LINEBUF is the reference's own BUF ($F55E, 258 B), where a typed line is read: up to 254 characters plus the 0 end
; at $F65C. A longer line has its tail dropped and is stored, with no error (as the VG-8020). The readers compare
; only the low byte of the cap, for equality, and console INPUT's cursor is a 16-bit pointer, so no page alignment
; is needed. (docs/linemax-vg8020-characterization.md §1)
; WSTX is BUF's last two bytes ($F65E-$F65F): a cell held across ONE statement's own evaluation lives here (MID$'s /
; LSET's target, COLOR's pair, LOCATE's, LET's LHS type, OPEN's device type). No expression reaches them: STRSCR
; staging ends at $F65D and the render window (DB_WINSZ 94) ends there too; fname_expr's `"` terminator can land
; on $F65E, but only inside a file statement. Statements never run inside one another, so they share the slot.
; NOT-A-CELL: the slot's base; its tenants are the aliases.
; Evidence: scratchpad/refwork_probe.out.
LINEMAX         equ     255     ; 254 chars + the 0 terminator (the reference's ceiling)
; The largest storable line number; a larger one is refused at line entry with `Syntax error` (ERR 2) on both the
; VG-8020 and the CF-3300 (65529 stores; 65530 and 99999 store nothing). A ceiling, not a mask.
; Evidence: docs/lnblank-msx1-characterization.md §4.
LINENO_CEIL     equ     65529
; The same ceiling bounds a line-number reference inside a statement, with a different response: a leading number
; past it is refused, a reference past it is split (the digit that would overflow starts a fresh $0E). bl_acc tests
; the accumulator before taking a digit, so the bound is the largest value that may still take one:
;   v*10 + d > LINENO_CEIL  <=>  v >= (LINENO_CEIL/10)+1   for d <= 9
; = 6553. `GOTO 65529` is one reference; `GOTO 65530` is 6553 then 0.
; Evidence: docs/spec-basic-lnref.md §2; docs/lnref-msx1-characterization.md §2 (measured on both references).
LINENO_ACC_STOP equ     (LINENO_CEIL/10)+1
; TOKBUF is the crunch destination: the reference's own KBUF ($F41F, 318 long). Crunching expands (`0#` is two source
; characters and nine bytes) and tk_end tests the overflow at one site, so the buffer only has to absorb the worst
; single pass: the accepted body (TOKMAX_BODY, 314) plus one step plus the terminator, at most 572 in all. No second
; bound is needed, because of the layout:
;   * KBUF (318) + BUFMIN (1) + BUF (258) are contiguous, 577 in all, so an overshoot past KBUF runs into BUF;
;   * BUF is LINEBUF, the crunch's source, 319 above TOKBUF: a write at TOKBUF+d lands on LINEBUF+(d-319) while
;     the read cursor is LINEBUF+s. Write minus read stays below 319, so an overshoot only overwrites source
;     already read, of a line that is refused anyway (ERR 25, nothing stored, nothing executed).
; The two IF checks below assert that gap and the end of BUF.
; Evidence: scratchpad/tokovf_probe.out.
TOKBUF          equ     $F41F   ; crunch buffer = the reference's KBUF (318 B)
TOKBUFSZ        equ     576     ; the reach of one over-long pass (into BUFMIN/BUF, above)
    IF LINEBUF - TOKBUF != 319
                db      TOKBUF_LINEBUF_GAP_NOT_319__THE_NO_SECOND_BOUND_PROOF_IS_VOID
    ENDIF
    IF TOKBUF + TOKBUFSZ > LINEBUF + 258
                db      TOKBUF_OVERSHOOT_PASSES_THE_END_OF_BUF
    ENDIF
; Boot-only scratch in TOKBUF, idle until the first typed line: the slot and TEXT word of a BASIC-program
; cartridge, found by the slot scan and used once by brom_run (basic/basicrom.asm) before anything is crunched.
BROM_TEXT       equ     TOKBUF          ; 2 B: the cartridge's TEXT word (high 0 = none)
BROM_SLOT       equ     TOKBUF+2        ; 1 B: its slot id
TOKMAX_BODY     equ     314     ; logical ceiling: a longer body is refused (ERR 25)
; --- the $E1C0..$E240 window: HISTORY, and what actually lives there --------
; The fixed variable table that was here is gone: numeric scalars live in the contiguous chain (program text ->
; scalars -> arrays -> free -> string heap) in the [PRGEND+2, FRETOP) region. The cells once homed in this window
; are at their published addresses, given on each cell below. (docs/sysvar-rehoming-decisions.md)
;
; The published chain TXTTAB <= VARTAB <= ARYTAB <= STREND is honoured as a whole, because a consumer computes
; array space as STREND-ARYTAB. VARTAB == (PRGEND)+2; ARYTAB is the end of the scalar region and the base of the
; array region; STREND == ARYEND, the $0000 terminator's own address (matches the VG-8020 in every swept state).
; ARYTAB is an equate; VARTAB is stored by vars_reset (at every path that moves PRGEND: RUN, NEW, CLEAR, MAXFILES,
; a program edit) and STREND by strheap_ctllim.
; Evidence: probes/basic/basic_probe_sysvarsweep.py, scratchpad/ptrchain_probe.py.
VARTAB          equ     $F6C2   ; published: variable-table base = (PRGEND)+2 (2 B)
ARYTAB          equ     $F6C4   ; published: scalar-region end == array base (2 B)
STREND          equ     $F6C6   ; published: array-region end = ARYEND (2 B)
DIRECTF         equ     $F73C   ; 1 = executing a direct-mode line, 0 = running a (1 B)
                                ; stored program. Read by fre_abort_low for the run-mode " in <line>" suffix; written (run_prog/ex_cont 0,
                                ; dispatch_line 1) before any statement runs, so it needs no cold-boot init.
; every `ld (SAVSTK),sp` (rp_lp, direct mode) is at its routine's entry depth; its other
; writes (ctl_reloc, the DEF FN frame copy) move it with the block it points into;
; Evidence: docs/sysvar-rehoming-decisions.md §3; docs/spec-basic-error-handling-s2b-packet.md §3.
; every reset through it abandons the running statement (unwind)
; z80flow: stack-anchor unwind
SAVSTK          equ     $F6B1   ; 2 B: SP anchor for the trap unwind (the reference's SAVSTK)
                                ; Written by run_prog / dispatch_line's direct-exec path before any statement runs; raise_error's trap
                                ; branch does `ld sp,(SAVSTK)` to drop to a clean run-loop depth before jumping to the handler line, since the
                                ; trap fires from arbitrary call depth. No cold init: written before read.
; --- ✅ RE-HOMING DECISION (D-REHOME, docs/sysvar-rehoming-decisions.md) -----
; ERRFLG / ERRLIN are the published ERR / ERL variables, at their published addresses. `ERR` reads $F414, so
; POKE &HF414 is visible to it: the cell must be the published one, not a mirror.
; Evidence: docs/spec-basic-error-handling.md §5.5.
ERRFLG          equ     $F414   ; 1 B: last error's MSX ERR code (0 = none yet).
                                ; Set by raise_error; read by the ERR function.
ERRLIN          equ     $F6B3   ; 2 B: last error's line number, or 65535 if it
                                ; happened in direct mode. Set by record_errline; read by the ERL function.
; --- ✅ D-DOTLINE: `.`, the current-line pseudo-line-number ------------------
; The line `.` names in LIST / DELETE (and AUTO / RENUM / EDIT). `.` is not crunched: it reaches every statement as
; the literal $2E, so it is resolved sub-side in ldr_num, where le_delrange and le_lstrange both read a line number.
; PEEK shows its cold value and NEW's non-reset; `LIST .` cannot (the program is empty).
; Evidence: docs/spec-basic-dotline.md; docs/dotline-msx1-characterization.md.
;
; Four writers:
;   (a) storing a line (insert, replace, bare-number delete) records the number typed, even when the line is removed;
;   (b) the LIST walk records the last line it printed, and a walk that prints nothing writes nothing. The walk is
;       shared, so an ASCII SAVE writes it too and a tokenised SAVE does not;
;   (c) an error in a stored line records that line (record_errline's run-mode arm only). A direct-mode error
;       writes nothing, unlike ERRLIN's 65535 sentinel, so the write may not move to a shared tail;
;   (d) RESUME, any form, records the line it is in.
; Not writers: RUN, STOP/break, CONT, CLEAR, NEW, the DELETE verb, a direct-mode statement, GOTO, GOSUB, ON ERROR
; GOTO, a direct-mode error, a tokenised SAVE. NEW does not reset it: do not add a zero to new_prog.
DOT             equ     $F6B5   ; 2 B: the line `.` names. Cold value 0 (init).
                                ; Published address and name.
; ONELIN moves when a handler is armed (not only when one fires), unlike ONEFLG / ERRFLG / ERRLIN.
; Evidence: docs/spec-basic-oneflg-reset-scope.md.
ONELIN          equ     $F6B9   ; 2 B: ON ERROR handler line's LINK address (the
                                ; find_line_bc / GOTOTGT-shaped value, not the token body); 0 = no handler armed. Written by ex_on_error;
                                ; read by raise_error's trap decision.
                                ; A handler is disarmed exactly when the variable table is cleared: RUN, NEW, CLEAR (direct-mode and in-run, so
                                ; MAXFILES too) and every program edit. The zero is in vars_reset (basic/arrays.asm), which all of those funnel
                                ; through, plus init for cold boot; not clear_vars, which a program edit never reaches.
; ONEFLG stores $FF (the reference's value, not 1) inside a handler; its readers test it with `or a`.
ONEFLG          equ     $F6BB   ; 1 B: $FF = currently inside a handler (no RESUME
                                ; yet) -- a second error while set is a forced abort with the inner message (real-MSX nested-error semantics,
                                ; via raise_error_forced / rerr_report).
                                ; Unlike ONELIN's re-entry hooks, it is also cleared on the way out:
                                ;   * any abort, run-mode and direct-mode, even while a run is only suspended (fre_abort_low, basic/arrays.asm);
                                ;   * any run termination: END (ex_end) and running off the end of the program.
                                ; It is kept across a STOP/Ctrl-STOP suspension, so CONT can resume inside the handler and its RESUME still works;
                                ; clearing it anywhere that also catches a STOP breaks that.
                                ; Evidence: probes/basic/basic_probe_error_trap.py.
ERRRESUME       equ     $F73E   ; 2 B: the erroring statement's CURLINE (link address), captured at trap time
                                ; Read by the RESUME family. No cold init: the trap writes it before RESUME can read it (ONEFLG=0 guards a
                                ; premature read via "RESUME without error", ERR 22).
ERRRESUME_TXT   equ     $F6B7   ; 2 B: the erroring statement's text pointer (from SAVTXT);
                                ; the reference's ERRTXT, the same job (RESUME's text pointer).
SAVTXT          equ     $F6AF   ; 2 B: the current statement's text pointer (the reference's SAVTXT),
                                ; refreshed at every exec_stmt entry (line start and after every ':' via ex_sep), as MSX's SAVTXT/NEWSTT. The
                                ; only source for the erroring statement's start address (raise_error fires from arbitrary call depth). No cold
                                ; init: written before any raise_error can read it via the ERRRESUME capture.
; The event-trap table ZTRAP and its bookkeeping (the INTERVAL pair, the three gates, STOPHOLD) live in the published
; TRPTBL span ($FC4C-$FC99, 78 B; C-BIOS writes none of it), one contiguous block because trap_init zero-fills it.
; The interrupt service reads it every frame, so it must be zeroed at cold boot (garbage RAM would be phantom armed
; traps); RUN re-arms via the same reset. Behaviour-faithful, layout own-design (PROVENANCE.md). Repack build only.
; Evidence: docs/spec-basic-interrupt-traps.md §3; docs/spec-traps-t3-key.md §1.3
;           docs/spec-traps-t2-strig.md §3.
; Evidence: scratchpad/trapcells_probe.out.
ZTRAP           equ     $FC4C   ; 18 entries * 3 B = 54 B ($FC4C..$FC81). Each entry =
                                ; [state:1][handler_line_link:2]. State bits 1-0 = 00 OFF / 01 ON / 10 STOP (user) / 11 SERVICING (auto-suspend
                                ; in handler); bit 2 = PENDING (event latched, awaiting dispatch). handler_line_link = the find_line_bc/GOTOTGT-shaped
                                ; LINK address (0 = no handler armed). Entry order is the reference's TRPTBL (the BIOS scan sets the event bit for
                                ; KEY):
                                ;   0..9   KEY 1..10   10     STOP       11     SPRITE
                                ;   12..16 STRIG 0..4  17     INTERVAL
ZTRAP_ENTSZ     equ     3       ; bytes per entry
ZTI_KEY1        equ     0       ; entry index: KEY n -> n-1, n=1..10 (the reference's order;
                                ; ct_find scans DESCENDING, so KEY 3 -> 2 -> 1 in one frame)
ZTI_STOP        equ     10      ; entry index: STOP
ZTI_SPRITE      equ     11      ; entry index: SPRITE
ZTI_STRIG0      equ     12      ; entry index: STRIG 0 (STRIG n -> 12+n, n=0..4)
ZTI_INTERVAL    equ     17      ; entry index: INTERVAL
ZTRAP_NENT      equ     18      ; total entries
; trap state field bit values
ZTS_OFF         equ     0       ; disabled (OFF clears PENDING too)
ZTS_ON          equ     1       ; enabled — the only state the dispatcher fires
ZTS_STOP        equ     2       ; user-suspended (event latches, does not fire)
ZTS_SERVICING   equ     3       ; auto-suspended while its handler runs
ZTS_STATE_MASK  equ     3       ; bits 1-0 = tri/quad-state
ZTS_PENDING     equ     $04     ; bit 2 = an event occurred, awaiting dispatch (the reference's
                                ; TRPTBL bit; the BIOS scan sets it for KEY)
ZTS_SHADOW      equ     $40     ; bit 6 = the device edge shadow:
                                ; "this entry's device read PRESSED at the last sample". event_poll fires only on its 0->1 transition and samples
                                ; an entry only while its state is exactly ON. The arming statement sets it on an OFF/STOP->ON transition ("assume
                                ; pressed"), so a trigger already held when the trap is enabled cannot make a spurious edge. It lives in the entry
                                ; byte rather than a separate bitmap so every access is a 2-byte bit op on the pointer the poll already holds.
                                ; check_traps must preserve it across the ON->SERVICING write, or a trigger still held when the handler RETURNs
                                ; would re-fire; trap_return_check's SERVICING->ON already does.
ZINTVAL         equ     $FC82   ; 2 B: INTERVAL reload period in frames (0 = disarmed)
ZINTCNT         equ     $FC84   ; 2 B: INTERVAL live down-counter (frames to next fire)
TRAPENA         equ     $FC86   ; 1 B: count of traps currently in state ON. Gates the
                                ; H.TIMI event_poll (fast-out when 0). Bumped by set_state on OFF/STOP->ON, dropped on ON->anything (incl. the
                                ; auto ON->SERVICING).
TRAPPEND        equ     $FBD8   ; 1 B = ONGSBF, the published "a trap is pending" cell (the BIOS scan sets it for a KEY event): 1 =
                                ; event_poll has latched a PENDING on some ON trap since the last dispatch. Gates the run-loop check_traps
                                ; subrom_call; set (resident) by event_poll, cleared by the dispatch tenant once it drains the pending set.
FNKFLG          equ     $FBCE   ; 10 B, published: FNKFLG(n) = 1 while KEY(n) is ON, else 0 (OFF and
                                ; STOP). The BIOS scan diverts F-key n while it is non-zero and a program runs; cleared with ONGSBF at RUN.
TRAPSVC         equ     $FC87   ; 1 B: count of live SERVICING entries == depth of the
                                ; service stack. Gates ex_return's re-enable hook (0 = no added cost on a normal RETURN).
; The service record lives in the control pool (TSP), pushed before its GOSUB frame so it sits under it and stays out of
; the [CSP,FSP) run a NEXT walks. TRAPSVC is only the count, because ex_return gates on it with one RAM load per
; RETURN. A RETURN is the trap's own when TSP == GSP + GOSUB_FRAME; there is no stored key.
; Do not add a timing grace for the STOP trap: the entry's edge shadow (ZTS_SHADOW) does that job.
; --- BLOAD tenant marshalling (docs/spec-traps-t3-key.md §7.6) ---------------
; The BLOAD verb body is a sub-ROM page-1 tenant (sub/bload.asm). subrom_call clobbers every register and forces
; CF=0 on return, so the one input and the one output ride through RAM, in their own cells (not aliases of
; DISKOP_HL/DISKOP_STATUS): the tenant holds its status across the whole load, while the fatprim cells are live on
; every getbyte. For a disk name the tenant answers BL_STAT = FOPEN_SEL_BLOAD and main crosses H_FOPEN, whose answer
; (DISKOP_STATUS) is decoded in BL_STAT's code.
BL_PTR          equ     $F6A7   ; 2 B: main -> tenant, the token cursor after BLOAD (the reference's TEMP)
BL_STAT         equ     $F69D   ; 1 B: tenant -> main (the reference's TEMP3). 0 = loaded, 1 = `load
                                ; error` printed, and any other value is the MSX ERR code the resident stub raises: 53 `File not found`, 61
                                ; `Bad file mode` (both disk.rom's), 19, 56, 62; or FOPEN_SEL_BLOAD ($5A) = "a disk file, main loads it through
                                ; disk.rom". Carrying the code rather than a fourth index makes a new BLOAD error cheap. 1 is taken, so BLOAD can
                                ; never raise ERR 1 through this cell.
; --- SAVE-family tenant marshalling (docs/decision-fund-time-and-t5.md) ------
; BLOAD's mirror: the sub-ROM page-1 tenant (sub/save.asm) runs the two tape write engines (BSAVE to tape,
; SAVE"CAS:" / CSAVE); the disk engines are disk.rom's, reached through H_FOPEN (FOPEN_SEL_BSAVE / FOPEN_SEL_SAVE).
; The parse stays resident (it calls `eval`, which is main page 1 and switched out while a page-1 tenant runs), so
; the tenant needs no cursor: every argument is already in its RAM home (DISK_FCB_NAME / TSV_NAME / CURPTR / DSV_END
; / TSV_END / EXECPTR / VRAM_FLAG). Only the op selector and the status ride, in their own cells (not DISKOP_OP /
; DISKOP_STATUS), because the status is held across the whole write while the fatprim cells are live on every putbyte.
; BLOAD's `,offset`: parsed by main before the tenant runs, added by the tenant to the header's start / end / exec.
; An alias of SWAP's operand scratch, which only ex_swap touches, never live across a BLOAD.
BL_OFS          equ     $F69F   ; 2 B: main -> tenant, BLOAD's offset (0 = none) -- the reference's TEMP8
SV_OP           equ     $F7A7   ; 1 B: main -> tenant, SV_OP_* engine selector
SV_STAT         equ     $F7A8   ; 1 B: tenant -> main, 0 = written, 1 = load_error
; Selector values 0 and 2 are unused: disk.rom writes both disk files.
SV_OP_BSV_CAS   equ     1       ; BSAVE to tape   (bsv_cas_open .. bsv_cas_fin)
SV_OP_SAV_CAS   equ     3       ; SAVE"CAS:" / CSAVE, tokenised (tape_save_basic ..)
; --- TRON/TROFF (docs/spec-basic-missing-class.md §3.4) ---------------------
; Nonzero = decorate each stored line with `[<lineno>]` before it runs. RUN does not reset it, END does not clear it,
; a line carrying TROFF is itself traced, and a TRON typed at the prompt does trace a subsequent RUN. Only NEW
; clears it, so new_prog is the single writer besides the two statements. It is TRCFLG, the published cell, with
; its value: 175 under TRON (in every context), 0 under TROFF.
TRACEFLAG       equ     $F7C4   ; = TRCFLG: TRON state, 175 = TRON / 0 = TROFF (1 B)
; --- CON_LASTROW: the console's last usable text row (LOCATE's row clamp) ----
; A named constant because what it names is not obvious: LOCATE's row does not error out of range, it clamps to the
; console's own bottom row, which is not a language constant. On the reference that row moves with `KEY`: 22 with
; the function-key row painted (KEY ON, the boot default), 23 with it off. `CRTCNT` ($F3B1) is the sysvar that looks
; like the answer and is not: it reads 24 on both machines, under every WIDTH and both KEY states.
; If a function-key row is ever added to this console, this is the definition that has to move with it.
CON_LASTROW     equ     23      ; 0-based; CSRY is 1-based, so CSRY max = 24
; The row above moves with KEY, and the flag it moves with is a documented MSX cell: CNSDFG, the function-key
; display flag, which the reference sets $FF under `KEY ON` and 0 under `KEY OFF`. C-BIOS does not maintain it (0 in
; both states), so KEY ON / KEY OFF write it (sck_on / sck_off, sub/scrstmt.asm) rather than read it; a program
; PEEKing $F3DE sees the MSX-correct value. It is a reserved work-area cell, not a new RAM byte.
; Evidence: scratchpad/cnsdfg_probe.py.
CNSDFG          equ     $F3DE   ; function-key display flag: $FF = shown, 0 = hidden
TTYPOS          equ     $F661   ; BASIC's 0-based print column (1)
FNKSWI          equ     $FBCD   ; function-key set shown: 1 = F1..F5 (1)
; The two bounds the clamp picks between: 22 with the function-key line painted, 23 without. `LOCATE 0,23` then
; `CSRLIN` reads 22 under `KEY ON` and 23 under `KEY OFF`; it clamps rather than raising, the column survives the
; clamp, and scrolling honours the same bound. `CON_LASTROW - 1` is the KEY ON value, written out rather than named
; so the pair cannot drift apart.
KEYOP_FNKPAINT  equ     254     ; keystr_tenant: draw the function-key line
KEYOP_FNKBLANK  equ     253     ; keystr_tenant: erase it
; How the row is reserved: `CRTCNT` is the console scroll bound on both machines, and the reference subtracts one
; more under `KEY ON` inside its BIOS CHPUT while CRTCNT itself still reads 24. C-BIOS has no such adjustment but
; does honour CRTCNT, and screen output goes through CHPUT (pchar's PRDEST dispatch), so KEY ON decrements CRTCNT and
; KEY OFF gives it back. Scrolling and LOCATE then both stop at 22 under KEY ON, and every other consumer of CRTCNT
; (the screen editor in sub/readline.asm, basic/repl.asm) inherits the bound. The price: PEEK(&HF3B1) reads 23 under
; KEY ON where the reference reads 24.
; The adjustment is idempotent, gated on CNSDFG (`KEY ON:KEY ON` reserves one row; `KEY OFF` at boot gives back
; none), and written absolutely, not inc/dec'd: `WIDTH 40:CLS:KEY OFF` resets CRTCNT to 24 while CNSDFG still says
; the row is reserved, and a decrement-and-give-back pair would reach 25 and let `LOCATE 5,23` set a cursor row that
; does not exist. Every MSX1 text mode has 24 rows, so the two states are constants.
CON_ROWS        equ     24      ; text rows in every MSX1 text mode
CON_ROWS_KEYON  equ     CON_ROWS - 1        ; `KEY ON` keeps the bottom one
; --- $E227..$E228 (2 B): FN_RESUME. The cell `LOC_RET` freed -----------------
; A filename argument is a string expression, so the statement cursor does not sit inside the name: fname_expr
; (basic/files.asm) stages the evaluated name in STRSCR and parks the cursor that follows the expression here, for
; OPEN / KILL / NAME to resume from. One writer, read once per filename operand. It is not a saved return address:
; nothing `ret`s through it and no stack depth depends on it.
FN_RESUME       equ     $F6BC   ; cursor past a filename expr (2 B) -- the reference's TEMP2
; LOCATE parses all three arguments and applies them only when all three are valid. Both cells are seeded from the
; live cursor, so an omitted axis is re-applied unchanged and needs no present-flag of its own.
LOC_COL         equ     WSTX   ; 1 B: LOCATE's parsed column, pre-clamp (WSTX)
LOC_ROW         equ     WSTX + 1   ; 1 B: LOCATE's parsed row, pre-clamp (WSTX+1)
; --- SWAP_RESIDENT: the SWAP build gate -------------------------------------
; 1 = SWAP is built. The flag guards three places that must move together: this file's SW_* cells, the
; `kwtable.inc` crunch row, and the code in `basic/missing.asm`.
SWAP_RESIDENT   equ     1

; --- SWAP (basic/missing.asm ex_swap) ---------------------------------------
; SWAP writes two lvalues, so it holds the first operand's resolved address and type across the parse of the
; second, which runs a nested eval() for any subscript list; nothing in a register survives that. The SW_* cells
; overlay the reference's SWPTMP (SWAP's scratch; BLOAD's CURPTR.. share it, never live in one statement).
SW_ADDR         equ     $F7BC   ; 2 B: the operand just resolved
SW_TYPE         equ     $F7BE   ; 1 B: its type (1 = string, 2/4/8 numeric)
SW_ADDR1        equ     $F7BF   ; 2 B: operand 1, held across operand 2's parse
SW_TYPE1        equ     $F7C1   ; 1 B: operand 1's type
SW_MODE         equ     $F7C2   ; 1 B: 0 = this operand may be created, 1 = must exist
SVT_SP          equ     $F7C2 ; 2 B: the sub-ROM SAVE tenant's SP at dispatch, so its
                                ; sv_load_error aborts. Aliases SW_MODE (SWPTMP+6), outside CURPTR..EXECPTR, which BSAVE uses while the SAVE
                                ; tenant runs. Borrowed: SWAP is a statement and never runs inside a BSAVE/SAVE/CSAVE.
; --- D-CLP: the CLEAR string-pool partition RAM (docs/spec-basic-clearpool.md)
; The CLEAR string-pool partition. The reference has two pools split by a boundary that CLEAR moves (CLEAR 200
; gives FRE(0)=28815, CLEAR 4000 gives 25015, exactly 3800 apart), so the pool is carved from the same RAM: a moving
; boundary, not a second allocator. The pool floor is min(HIMEM, TXTCEIL) - POOLSIZE; POOLSIZE and TXTCEIL occupy
; the MSX2-only RS2IQ bytes $FAF9-$FAFC (CHRCNT / ROMA / MODE on an MSX2; constant 0 on the VG-8020).
; Evidence: scratchpad/AE_bootcells3_hosts.out, scratchpad/pubfree_map.py, scratchpad/wszero_s5_q2_bisect.out.
POOLSIZE        equ     $FAF9   ; 2 B: the size CLEAR recorded. Written only by
                                ; `CLEAR <n>`; initialised to 200 at cold boot and not reset by NEW / RUN / bare CLEAR / `CLEAR ,himem`: all
                                ; four keep the current size.
; There is no POOLBASE cell: the boundary is derived sub-side (see heap_reset in basic/str-engine.asm), because
; the low region is the scarce ROM and the sub-ROM is not.
; --- D-EVLNO: the line-number scanner's tenant result pair --------------------
; parse_lineno (basic/program.asm) is a sub-ROM page-1 tenant. Its two results cannot ride back in registers (CALSLT
; owns everything on the way out), so the tenant writes them here and the resident stub reads them straight back.
PLN_NUM         equ     $F7B0   ; 2 B: the parsed line number (BC), $FFFF if the
                                ; BC*10+digit chain carried (pl_sat's saturation --
                                ; dl_store's ceiling check rejects it)
PLN_PTR         equ     $F7B2   ; 2 B: LINEBUF pointer at the body (HL)
; CURLINE == dir_line is the sole definition of direct mode: the virtual line header a typed line executes under
; Evidence: docs/spec-basic-direct-ctrl.md §3.
; (`dir_line`, program.asm) is a ROM constant, the one value CURLINE takes that is not an address in the program text.

; --- Phase 1: minimal string-variable store (own-design; see PROVENANCE.md) --
; String variables are keyed by the same 2-character name as numeric ones and live in the unified scalar chain
; [PRGEND+2, ARYTAB) beside the numeric scalars (basic/vars.asm str_get_key/str_set_key over sub/arrays.asm
; scv_find/scv_alloc). STRMAX is a repack-wide knob, consulted by string-heap body allocation.
; Evidence: docs/spec-basic-arrays-slice4c-string-scalar-unification.md §5.
STRMAX          equ     255     ; repack build: string heap

; There is no stored expression value-type cell: the reference's VALTYP ($F663) reads a constant $03 at every point a
; PEEK can run, and USR passes its integer argument in HL and leaves DAC/VALTYP untouched (the reference passes it
; in DAC+2..3 with VALTYP=$02), a deliberate divergence (basic/usr.asm).
; Evidence: measured on both references; docs/sysvar-rehoming-decisions.md §3; docs/valtyp-coldram-notes.md.
STRPTR          equ     $FD0E   ; pointer to the [len][bytes] descriptor (2 bytes)
                                ; Lives in SLTWRK, our own slot 0's page-2 entry (the reference never writes $FCC9-$FFFE). The references point
                                ; at the current string result's descriptor from DAC+2, inside the numeric accumulator, not in the VG-8020's PAINT
                                ; scratch ($F94A-$F955); zerobas's FAC is DAC with a different STRPTR lifetime, so that is not adopted.
; PRINT output destination: 0 = screen (CHPUT), 1 = the open file channel (fat_io_putbyte). The print primitives emit
; through `pchar`, which consults it. Zeroed at cold start (init_filechan) and re-cleared at every statement
; boundary / the REPL prompt / stmt_error, so only PRINT#'s own item loop ever sees 1.
; Evidence: scratchpad/REFWRITES_union.out, scratchpad/STRPTR_run1.out.
PRDEST          equ     $F864   ; PRINT destination: 0=screen, 1=file channel (1)
                                ; PTRFIL's low byte, the reference's own "output goes to a file" cell (C-BIOS's ISFLIO tests it); the high
                                ; byte is never written.
; When PRDEST=1, PRDEV selects which sink pchar uses: 0 = disk file (fat_io_putbyte), 1 = LPT printer (LPTOUT),
; 2 = CRT screen (CHPUT). Set by PRINT#'s channel classify; read only while PRDEST=1, so its staleness between
; statements is harmless. A device channel (LPT:/CRT:) stores FCH_MODES[ch]=LPT_MODE/CRT_MODE and owns no fat.asm
; context. OO_DEVTYPE is the transient device type stashed across the OPEN parse.
PRDEV           equ     $F5FD   ; PRINT# device sink selector (1)
                                ; BUF, between TSV_CNT and DB_WIN; not PTRFIL+1, where it would stay 1/2/4 after an LPRINT or a device
                                ; PRINT # and PEEK(&HF865) would read it.
OO_DEVTYPE      equ     WSTX + 1   ; OPEN device-channel type being parsed (transient, 1 B)
                                ; WSTX+1, past fname_expr's terminator at $F65E
; ascii_read_lines' byte-source vector (the read-side mirror of PRDEST/PRDEV): the address of the routine
; arl_getbyte (files.asm) jumps into for the next file byte: A=byte/CF clear, or CF set = no more data, the
; contract fat_io_getbyte has. Defaults to fat_io_getbyte (init_filechan); cload.asm's cas_ascii_load re-points it
; at cal_getbyte (a TAPIN wrapper) for a cassette ASCII load and restores the default before returning.
ARL_GETBYTE     equ     $F72E   ; ascii_read_lines byte-source vector (2)
; A disk file open FOR OUTPUT is mode 3: its channel is an MSX-DOS FCB in disk.rom (the row of DSK_ENGTAB, record =
; the block's +9), and its bytes cross at H_CHOUT. APPEND is stored as 2 and stays on main's engine.
DOUT_MODE       equ     3       ; FCH_MODES value: disk OUTPUT through disk.rom's FCB
DOUT_BLK        equ     37      ; its row: +0..36 the FCB, +37..38 the channel's
DOUT_FLG        equ     39      ; 265 B block, +39 flags (DOUT_RFULL / DOUT_DEAD)
DOUT_RFULL      equ     0       ; bit: the record is full and not yet written
DOUT_DEAD       equ     1       ; bit: a CLOSE failed; the next CLOSE frees it
LPT_MODE        equ     5       ; FCH_MODES value: channel open to the LPT: printer device
CRT_MODE        equ     6       ; FCH_MODES value: channel open to the CRT: screen device
; Cassette sequential channels (OPEN"CAS:name" FOR OUTPUT|INPUT) own no fat.asm context (never fch_select'd):
; PRINT#/INPUT#/CLOSE classify them straight from FCH_MODES. Their byte layer is the cassette-ASCII block buffer at
; $E600 (CAL_BUF/CAS_WBUF), so a cassette channel and a disk file channel must not be interleaved (they share it).
; The values are > CRT_MODE so the ">= LPT_MODE = device channel" tests still hold.
CAS_OUT_MODE    equ     7       ; FCH_MODES value: OPEN"CAS:" FOR OUTPUT (PRINT# -> tape sink)
CAS_IN_MODE     equ     8       ; FCH_MODES value: OPEN"CAS:" FOR INPUT (INPUT# <- tape source)
GRP_MODE        equ     9       ; FCH_MODES value: OPEN"GRP:" (PRINT# -> the graphics screen)
; --- repack build: string HEAP RAM (arrays slice-4a, spec-basic-arrays- -----
; The string heap occupies [FRETOP,C) and grows down from the ceiling C. FRETOP is its own literal cell and the
; published FRETOP: an allocation pointer, which falls by the string's length on both references and zerobas (their
; absolute values differ because their string spaces begin in different places). The equ chain below is the
; authority for addresses. (docs/sysvar-rehoming-decisions.md §3)
; Evidence: tools/ws_shift.py.
FRETOP          equ     $F69B               ; heap low boundary; heap occupies (2 B)
                                            ; [FRETOP,C), grows DOWN as strings alloc. Reset to the ceiling C at cold start / NEW / RUN / CLEAR (heap_reset,
                                            ; str-engine.asm), called from clear_vars and from vars_reset (basic/arrays.asm), so it also runs on a bare relink
                                            ; (store_line edit / CLOAD without a full clear_vars): the scalar descriptors are wiped by the same call, so nothing
                                            ; valid can still reference the heap after it runs, and reclaiming it there is correct.
RVDESC          equ     $F698               ; [len:1][ptr:2] scratch descriptor (3 B)
                                            ; the reference's DSCTMP; TEMPBASE is the temp pool's exclusive top, never a slot. For a value whose body is not
                                            ; in the heap (a token-stream literal / STRSCR): excluded from GC roots by construction (ptr never lands in
                                            ; [FRETOP,C)); reused by str_eval_lit/str_mki/str_inputd/the INPUT#/LINE INPUT#/MERGE STRSCR-store sites. Safe as a
                                            ; single shared cell because each producer's content is consumed (copied into a heap temp or a variable's heap
                                            ; body) before the next string sub-expression can reuse it.
; STRSCR is the reference's BUF: staging for INPUT / LINE INPUT / INPUT$, READ, file names and KEY (the string
; engine itself builds in the heap). Console INPUT's source is the typed line in BUF, so it reads its answer one byte
; up (inp_readline, basic/input.asm): the splitter's [len] byte has BUF[0] and every kept byte lands at or behind
; the one just read.
; Evidence: scratchpad/strscr_census.out, scratchpad/strscr_probe.out.
STRSCR          equ     LINEBUF             ; = BUF ($F55E): [len][bytes:STRMAX] staging (256 B)
; BUFTX, BUF $F567-$F59F (57 B): cells a statement holds across its own evaluation (FOR / NEXT's working frame, PRINT
; USING's format copy and field state, DRAW's command copy and X-frame stack). No expression writes BUF past
; STRSCR+8 (MKI$/MKS$/MKD$ write STRSCR+0..8, DSKI$ STRSCR+0; the render window and WSTX are above), with one
; exception: fname_expr stages a file name's whole string at STRSCR+1, up to 255 B, for every file statement, so a
; cell a file statement holds while its staged name is still read must not live here. BUFTX (defined above the
; graphics cells, which live in it) is not a heap root: fixed RAM outside [FRETOP,C), like a literal.
; Temp-descriptor stack: [len:1][ptr:2] entries. The cursor is the published TEMPPT and the pool grows up, as the
; reference's: TEMPPT points at the next free slot (TEMPPOOL when empty); a push takes the slot at TEMPPT and
; advances it by 3; the newest entry is TEMPPT-3; the GC walks [TEMPPOOL, TEMPPT). Reset at every statement
; boundary (exec_stmt) and at cold start.
TEMPPT          equ     $F678               ; published cursor: next free slot (2 B)
; The pool is the published TEMPST: 10 descriptors of 3 B at $F67A..$F697, the same [len][ptr] entry format. The
; VG-8020 takes 10 pending temporaries and raises `String formula too complex` at the 11th (nested
; `MID$(A$,1)+(...)`), with no limit on flat chains, LEN sums, PRINT items or comparisons; zerobas releases consumed
; temporaries at every consumer to match.
; Evidence: scratchpad/tempst_probe.py.
TEMPD           equ     10                  ; temp-descriptor stack depth (TEMPST's)
TEMPPOOL        equ     $F67A               ; TEMPST: low (deepest-push) address
TEMPBASE        equ     TEMPPOOL + TEMPD*3  ; $F698: high boundary (the pool's exclusive top)
; INSTR (ev_f_instr/instr_search, str-engine.asm) resolves both operands' heap-body base addresses once up front (the
; descriptors are not inline-bodied, so IX/IY cannot index bytes off them) and holds them in these two cells across the
; search loop. Absolute, not chained off TEMPBASE, so they stay off the published DSCTMP ($F698) and FRETOP ($F69B).
ISRCH_A         equ     $F83B               ; resolved A-operand body base (2 B)
ISRCH_B         equ     ISRCH_A + 2         ; $F83D: resolved B-operand body base (2 B)
STRENG_SPARE    equ     $ECFC               ; NOT-A-CELL: $ECFC: 1 B free
; Basic-core RAM (this window, DB_WIN, the graphics union, DRAW's state and the persistent cells) sits above
; disk.rom's cell block; its ceiling is basic's own FAT block, FAT_SECPERCLUS (below in this file).
BASIC_WS_CEIL   equ     $EDFD  ; NOT-A-CELL: basic-core RAM stays below basic's FAT block
; --- G5 PAINT (docs/spec-basic-graphics-g5.md §4/D3): the scanline span-fill
; stack home.
; PAINT's working cells. The span stack itself is not here: it grows down from
; SP - GFX_PAINT_MARGIN toward ARYEND+2 (the free gap the string GC's sort buffer
; also uses), so a fill runs out only when memory does. A span entry is
; [y][xL][xR]; no parent-direction byte is kept, because the border test also
; stops at "already == C", which makes re-scanning a filled span a safe no-op.
GFX_POVF        equ     $F5A0   ; 1 = the stack overflowed; resident raises ERR 7 (1)
GFX_PTESTX      equ     $F5A1   ; gfx_paint_inside/gfx_paint_plot: pixel-under-test X (1)
GFX_PTESTY      equ     $F5A2   ; ...Y (1)
GFX_PFY         equ     $F5A3   ; gfx_paint_flood/_process: current span's row (1)
GFX_PXL         equ     $F5A4   ; ...current span's left column (1)
GFX_PXR         equ     $F5A5   ; ...current span's right column (1)
GFX_PSCX        equ     $F5A6   ; gfx_paint_process/_scan_row: scan cursor column (1)
GFX_PSCY        equ     $F5A7   ; gfx_paint_scan_row: the neighbour row being scanned (1)
GFX_PSPA        equ     $F5A8   ; gfx_paint_scan_row: pending sub-span's start column (1)
GFX_PSTK        equ     $F5A9   ; $F5A9: the PAINT/arc union's base ($F5A9..$F5B6): CS_M1/M2 +0..+7, PSP/PBASE/PFLOOR +8..+13
; The 44 B window is time-shared by the arc mask GFX_CS_M1/M2 (+0..+7), sprite
; staging GFX_VBUF (+0..+31) with the sprite parameter block (+32..+43), and
; PAINT's three 16-bit cursors (+8..+13); one graphics statement is in flight at
; a time. DRAW's own state follows it (GFX_DPTR = GFX_SFLAGS + 1). The cursors sit
; at +8/+10/+12 because no other alias of the window declares those offsets (a
; shared offset reads as a DISPUTED width in `ram-map-check`).
GFX_PSP         equ     GFX_PSTK + 8    ; the span stack's top (lowest used byte) (2)
GFX_PBASE       equ     GFX_PSTK + 10   ; its empty position = SP - GFX_PAINT_MARGIN (2)
GFX_PFLOOR      equ     GFX_PSTK + 12   ; the lowest byte it may use = ARYEND + 2 (2)

; How far below the SP at gfx_pstk_reset the entries start. Not the general
; CTL_STACK_MARGIN (256, the pool's reserve for any statement; the edges use
; STK_EDGE_RESERVE), which made a simple fill with little memory free raise ERR 7
; where the VG-8020 completes. The fill's deepest call sits 10 B below the reset
; SP, the deepest interrupt entry 18 B below; the IM1 handler then saves every
; register (20 B, the alternate set included) and calls the timer hook. 128 B
; covers that twice over.
; Evidence: scratchpad/paintsp_run.out.
GFX_PAINT_MARGIN equ    128

; --- G6 DRAW (docs/spec-basic-graphics-g6.md §7, D-G6-1b) -----------------
; DRAW's parse state aliases the PAINT window above (one graphics tenant is in
; flight at a time, as the disk/line-editor status cells already do).
;
; Co-routine split: the tenant parses; when it meets `=expr;` or `X expr$;` it
; cannot resolve it itself (a page-0 tenant has the float pack switched out), so it
; copies the text to GFX_DEXP, sets GFX_DREQ, rewinds to the command start and
; returns. The resident resolves that one substitution into GFX_DVAL/GFX_DVLEN and
; re-enters with GFX_DRESUME=1; the tenant banks the value in the next GFX_DSUB
; slot and re-parses the same command, now finding the value ready. Re-parsing has
; no side effects: nothing is drawn before a command's arguments are complete.
;
; CIRCLE's arc cross-product magnitudes are 32-bit (sub/graphics.asm
; gfx_cross_ge0 / gfx_mul16u32) and alias the same window: PAINT's stack and
; DRAW's parse state are both dead for the whole of a CIRCLE. They are live only
; inside gfx_cross_ge0, in the octant loop, long after CIRCLE's parse co-routine
; is done. That co-routine borrows GFX_DPTR, which basic/graphics.asm reads again
; after the draw, so GFX_DPTR must stay clear of these 8 bytes.
GFX_CS_M1       equ     GFX_PSTK        ; $F5A9: 2*M*M during the M
                                        ; floor-correction (4)
GFX_CS_M2       equ     GFX_CS_M1 + 4   ; $F5AD: r*r for the same compare (4)
                                        ; Contiguous with M1: gcx_zlp tests both as one
                                        ; 8-byte run.
GFX_DPTR        equ     $F712           ; $F712: parse cursor in the current frame (2)
GFX_DEND        equ     $F714           ; $F714: one past the current frame's last byte (2)
GFX_DFTOP       equ     BUFTX + 24           ; $F57F: X-frame stack depth, in BUFTX (statement-exclusive) (1)
GFX_DFCAP       equ     8               ; max X nesting
GFX_DFSTK       equ     GFX_DFTOP + 1   ; $F580: saved [ptr][end] per outer frame --
                                ; 32 B total, 4 B each * GFX_DFCAP. The total must
                                ; come first: ram_map takes the first width it finds.
GFX_DCMD        equ     $F716                     ; $F716: current command's start cursor,
                                        ; the rewind point for a substitution (2)
GFX_DSUBN       equ     $F718           ; $F718: substitutions RESOLVED for this command (1)
GFX_DSUBI       equ     $F719           ; $F719: substitutions SEEN so far this re-parse (1)
GFX_DSUB        equ     $F703           ; $F703: the resolved values, 2 slots (M takes two) (4)
GFX_DSUBLEN     equ     $F6E8           ; $F6E8: slot 0's string length (X only) (1)
GFX_DREQ        equ     $F6E9           ; $F6E9: tenant->resident: 0 = done, 1 = resolve an
                                        ; int, 2 = resolve a string (1)
GFX_DRESUME     equ     $F6A5           ; $F6A5: resident->tenant: 1 = resuming (1)
GFX_DVAL        equ     $FC99           ; $FC99: the resolved int16, or a string body ptr (2)
GFX_DVLEN       equ     $F734           ; $F734: that string's length (1)
GFX_DEXP        equ     BUFTX           ; $F567: NUL-terminated copy of the text between
                                        ; `=`/`X` and its `;`, so the resident's eval runs
                                        ; on a BOUNDED buffer and can never walk off the
                                        ; end of a string body into the heap (24 B)
GFX_DEXP_CAP    equ     24
GFX_DFB         equ     $FCBB   ; $FCBB: 1 = B (blank move) prefix pending; the reference's DRWFLG (1)
GFX_DFN         equ     $F735     ; $F735: 1 = N (no-update) prefix pending (1)
GFX_DARG        equ     $F72C           ; $F72C: last parsed argument (int16 LE) (2)
GFX_DDX         equ     $F66C           ; $F66C: this command's dx (int16) (2)
GFX_DDY         equ     $F7BA           ; $F7BA: ...dy (2)
GFX_DTX         equ     $F410           ; $F410: move target X (2)
GFX_DTY         equ     $F412           ; $F412: ...Y (2)
GFX_DTMP        equ     $F7A9           ; $F7A9: mul/sign scratch (2)
GFX_DSP         equ     $F7AC           ; $F7AC: tenant entry SP -- an error deep in the (2 B)
                                        ; parse restores it and exits, so every helper can
                                        ; just jump to the error tail instead of threading
                                        ; a CF through the whole call chain (2)
GFX_DESC        equ     $01             ; (unused; kept out of the buffer grammar)
; G7 sprites: the <=32 byte staging buffer for the tenant's VRAM block ops, and
; the 4-byte attribute entry the resident read-modify-writes through them. It
; aliases the PAINT window (one graphics statement in flight at a time). 32 = the
; 16x16 pattern entry.
GFX_VBUF        equ     $F82A           ; $F82A: sprite pattern/attribute staging (32 B)
; The sprite parameter block. The resident evaluates (`eval`, the string heap and
; the token cursor are all page-1 resident); the tenant decides: entry size and
; address, the domain checks, the early-clock rule, the x4 pattern scaling and the
; merge with the bytes already in the entry.
GFX_SN          equ     $F3EC           ; $F3EC: SPRITE$ entry index / PUT SPRITE plane (2)
GFX_VLEN        equ     $F41B           ; $F41B: the entry size the tenant read back (1)
GFX_SDESC       equ     $F3EE           ; $F3EE: SPRITE$(n)= RHS string descriptor
                                        ; ([len][ptr]); the tenant dereferences it (2)
GFX_SC          equ     $F3F0           ; $F3F0: PUT SPRITE colour (2). x/y need no cells -- (2 B)
                                        ; they ride the arc's pinned GXPOS/GYPOS pair, which
                                        ; PUT SPRITE writes anyway (the work area keeps the
                                        ; raw, unwrapped coordinate)
GFX_SPATN       equ     $FC18           ; PUT SPRITE's pattern number (2)
                                        ; It sits in LINWRK ($FC18, 40 B), which the
                                        ; VG-8020's PUT SPRITE also uses as scratch. C-BIOS
                                        ; uses LINWRK only inside CHPUT (ESC L / M, a glyph
                                        ; copy), which does not run between the parse and
                                        ; the tenant.
GFX_SSIZE       equ     $F669           ; $F669: SCREEN's sprite-size argument while a mode
                                        ; set is in flight (RG1SAV bits 1..0 hold it after) (1)
GFX_SARGN       equ     $F662           ; $F662: how many extra SCREEN arguments have been
                                        ; seen -- only the FIRST is the sprite size (1)
GFX_SFLAGS      equ     $F958           ; $F958: which arguments were GIVEN -- (1 B)
                                        ; bit0 = coordinates, bit1 = colour, bit2 = pattern;
                                        ; an omitted one keeps the entry's own byte (1)
;
; The persistent pair GFX_DSCALE / GFX_DANGLE (below): S and A survive RUN, NEW,
; CLEAR, CLS, COLOR and SCREEN; only a power-on resets them. They therefore cannot
; live in the LINEBUF region G3/G4/G5 use for marshalling (the keyboard line
; editor overwrites it between statements) nor in any aliased window, and nothing
; else may write them, including disk.rom's FAT cells. Cold-boot init only
; (interp.asm `init`).
; --- DEFtype tenant ABI (SUBROM_IDX_DEFTYPE, docs/spec-eviction-g6-space.md) --
; The token cursor travels through RAM because CALSLT clobbers the registers.
; DEFT_PTR aliases the graphics window: a DEFtype statement and a graphics
; statement are never in flight at once, the same one-tenant-at-a-time aliasing
; LE_*/CM_* use against DISKOP_*. Defined here rather than beside
; SUBROM_IDX_DEFTYPE because that block sits inside `IFNDEF
; SUBROM_ENTRY_BASE_P0`, which the sub-ROM build skips, and the tenant needs these
; addresses.
; Evidence: scratchpad/diskalias_probe.out.
DEFT_PTR        equ     $F776           ; $F776: token cursor in AND out (2)
DISKOP_STATUS   equ     $FCAE   ; tenant -> main: the disposition (1 B)
                                ; 0 = ok (Cy=0 / Z set); nonzero = error (Cy=1)
                                ; or no-match (NZ), per primitive
DEFT_STATUS     equ     DISKOP_STATUS   ; tenant -> main: 0 ok / 1 = stmt_error
; --- READ/DATA tenant ABI (SUBROM_IDX_READVAL, docs/spec-eviction-g7-space.md) -
; read_one_value's (A, DE) contract cannot ride back through subrom_call, so the
; tenant lands it here and basic/program.asm's stub rebuilds it. Same window and
; the same one-statement-at-a-time aliasing as DEFT_PTR (a READ and a graphics
; statement are never in flight together), and clear of the persistent
; GFX_DSCALE/GFX_DANGLE pair below.
RDV_VAL         equ     DEFT_PTR + 2    ; $F778: the value read (int16 LE) (2)
RDV_ST          equ     RDV_VAL + 2     ; $F77A: tenant -> main STATUS (1): (1 B)
                                        ;   0 = out of data      (ERR 4)
                                        ;   1 = an item was read (RDV_VAL / STRSCR)
                                        ;   2 = the item is not a NUMBER (ERR 2) --
                                        ;       c.strnum, numeric mode only
RDV_LINE        equ     DEFT_PTR        ; $F776: the link field of the line
                                        ; holding the item just read (2). Aliases
                                        ; DEFT_PTR: a READ and a DEF-type statement
                                        ; are never in flight together, and READ
                                        ; never touches DEFT_PTR.
RDV_MODE        equ     $F6A9           ; $F6A9: main -> tenant MODE (1 B):
                                        ;   0 = numeric, data_parse_int -> RDV_VAL
                                        ;   1 = string, the item's RAW ASCII span ->
                                        ;       STRSCR ([len][bytes]); RDV_VAL undefined
                                        ; A page-0 tenant cannot wrap it: strscr_desc is
                                        ; in the main low region, switched out while the
                                        ; sub-ROM's page 0 is in. The tenant fills
                                        ; STRSCR; ex_read wraps + stores main-side, as
                                        ; ex_input does.
; --- D-ARYLV: the resolved lvalue TARGET of a READ / INPUT / LINE INPUT -------
; docs/spec-basic-arylv.md §4.3. tgt_parse (basic/vars.asm) writes it; the two
; tgt_store_* helpers read it to pick their destination:
;   0        -> a SCALAR: store through the key in BC (var_store_fac/str_set_key)
;   nonzero  -> an ARRAY ELEMENT at that address (ary_store_write / ARY_OP=3)
; A resolved element address is never 0, so the cell needs no separate flag byte.
; Same window and aliasing as the RDV_* cells -- a READ/INPUT and a DRAW are never
; in flight together. ARY_ADDR is deliberately not reused: a stale address would
; turn a scalar store into silent memory corruption, guarded only by a property
; nothing enforces.
TGT_ADDR        equ     $F667           ; $F667: element address, or 0 = scalar (2)
; All four DEFtype verbs reach one handler (basic/usr.asm `ex_deftype`) and one
; tenant (sub/deftype.asm `deftype_tenant`), with no extra ABI cell to say which.
; The tenant reads the byte one below the handed-over DEFT_PTR cursor: that byte is
; the statement token, because `ex_deftype` only does `inc hl` past it.
; DEFSTR/DEFINT/DEFSNG/DEFDBL are $AB..$AE and contiguous by construction (see the
; token equates), so `sub DEFSTR_TOKEN` is a 0..3 index into the tenant's 4-byte
; type-code table. No range check is needed: `deftype_tenant` has one caller,
; reached only from those four token rows. A preset flag byte instead was rejected
; as too expensive (~9 B of main-ROM code and a cold-boot reset).
;
GFX_DSCALE      equ     $FCBC    ; $FCBC: persistent scale, quarter units; the reference's DRWSCL
                                        ; 0 = NEVER SET: a distinct
                                        ; state from S4, in which no scaling runs
                                        ; at all. `gdo_s` maps S0 to 4, so no
                                        ; explicit S can write the sentinel. (1)
GFX_DANGLE      equ     $FCBD  ; $FCBD: persistent angle 0..3; the reference's DRWANG (1)
                                        ; Boot 0 and an explicit `A0` are the SAME
                                        ; state: no sentinel here.
; G8 marshalling (docs/spec-basic-graphics-g8.md §5): the index and the value of a
; `VDP(n)=v` / `BASE(n)=v` write, handed to the tenant, which owns the domain checks
; and the register programming. Dead outside such a statement.
GFX_G8N         equ     $F419  ; $F419: written index n (int16 LE) (2)
GFX_G8V         equ     $F665           ; $F665: written value (int16 LE) (2)
; --- D-PAINTMC: PAINT's COORDINATE PITCH, 1 (SCREEN 2) or 4 (MULTICOLOUR) -----
; sub/graphics.asm gfx_paint_op writes it once per statement; the flood's seven
; step sites read it. A 1-byte cell of its own, live only inside one PAINT (one
; CALSLT call), so it needs no aliasing argument beyond the one-statement rule.
; It is a cache of the pitch: calling a helper that asked SCRMOD at each of the
; seven sites cost 35% more Z80 steps on every SCREEN-2 PAINT, and one byte turns
; those calls into `ld hl,nn`.
; Evidence: tests/test_graphics.py.
GFX_PPITCH      equ     $F5B7           ; $F5B7: 1 or 4, live only inside a PAINT (1)
; (The host-fit guards are at the end of this file.)

; --- Step B: stored-program text area (numbered lines) ---------------------
; Numbered lines are stored in the real MSX line-link format at the real text
; base, so a stored program's bytes match a reference ROM's: each line is
; [link:2 LE][lineno:2 LE][tokens...][00], and the program ends with a link word
; of $0000.
; Source: TXTTAB sysvar $F676 and its post-boot value $8001 are oracle-confirmed
; (basic/docs/spec-bload-r.md §4); the line-link layout is MSX2 Technical
; Handbook / MSX Assembly Page (allowed), the same provenance as the BIOS and
; token constants used elsewhere here.
TXTTAB          equ     $F676   ; sysvar: pointer to the BASIC text base
TXTBASE         equ     $8001   ; text base (oracle: TXTTAB value after boot)
; --- The page-2 buffer window, $B700..$BFFF (D-LINEMAX §3) ------------------
; No buffers live here any more: TOKBUF and LINEBUF moved to page 3 and DETOKBUF
; was dropped, so TXTMAX is far above.
; TXTMAX, the program-text ceiling (OUT OF MEMORY threshold) on the disk build: the
; start of drive A's FAT image (FAT_IMG, disk/equates.inc). The disk ROM trusts
; that image across statements, so a CLEAR that raised HIMEM above it, or a LOAD
; bounded by TXTMAX + 1 (hdl_direct), would overwrite the FAT the next write-back
; puts on disk. TXTMAX is emitted as an immediate (`ld de,TXTMAX` in program.asm /
; cload.asm), hence per-build. The MSX-DOS area ($C000 up) is free for BASIC
; because BASIC and DOS never co-exist: a DOS boot replaces BASIC wholesale, and
; a program that BLOADs high must CLEAR/HIMEM down first.
TXTMAX          equ     $E595   ; NOT-A-CELL: the text ceiling (= the workspace floor)
; The ceiling is chosen at boot: TXTMAX is the disk build's (the disk ROM keeps
; using the constant), TXTMAX_NODISK the diskless one, TXTCEIL what boot picked
; (interp.asm, beside the HIMEM store: a disk ROM that lowered HIMEM means the disk
; ceiling). Every main/sub reader loads TXTCEIL.
; The diskless ceiling is the reference's, $F380 (C-BIOS's HIMEM, which boot
; keeps). What still sits between TXTMAX and it is disk-only or boot-only and is
; never written on a diskless machine after boot.
; Evidence: probes/basic/basic_probe_floorcensus.py, probes/basic/basic_probe_wszero.py.
TXTMAX_NODISK   equ     $F380  ; NOT-A-CELL: the diskless build's text ceiling
TXTCEIL         equ     $FAFB   ; the text ceiling boot chose: TXTMAX or TXTMAX_NODISK (2 B)
; The cassette buffer is the CHANNEL's own record buffer (block + FCH_HDRSZ), as
; on the VG-8020: #0's for SAVE / LOAD / MERGE / the file search, #n's for OPEN
; "CAS:" AS #n. Set by cas_bufp_set (basic/cload.asm) when a tape transfer starts.
; Evidence: scratchpad/casbuf_probe.out.
CAS_BUFP        equ     $F730   ; base of the tape buffer in use (2 B)
; The renderers write a one-page window instead of a full buffer. The sub-side
; pchar (sub/detok.asm) discards the first DB_SKIP rendered bytes, stores what
; fits, and sets DB_MORE for anything past the window; the resident detok_emit
; (basic/list.asm) re-runs a re-runnable renderer (LIST, KEY LIST) with DB_SKIP
; advanced until DB_MORE stays clear. An ordinary line renders once. The DB_* and
; DT_* cells live in BUF and are valid only within one statement.
DB_WIN          equ     $F600   ; the render window, one page (94 B)
DB_WINSZ        equ     94      ; window size; one byte is kept for the terminator
DB_SKIP         equ     $F5E8   ; rendered bytes still to discard (2 B)
DB_MORE         equ     $F5F6   ; 1 = the render ran past the window (1 B)
; Resumption: LIST resumes at a token rather than re-rendering the whole line per
; window (too slow for a 250 x `?` line). detok's main loop marks each token start
; (DT_TOK) and counts that token's output (DT_TOKN); pchar, when the window fills
; during a resumable render, records the resume point and ABORTS the render (SP
; back to DB_SP); the next window starts at that token, skipping only its
; already-drained bytes. Linear.
DB_RESSKIP      equ     $F5EA   ; resume: bytes of the resume token already drained (2 B)
DB_RESUME       equ     $F5F7   ; 1 = this render may abort + resume (detok only) (1 B)
DB_SP           equ     $F5EC   ; the render's SP to abort to (2 B)
DT_TOK          equ     $F5EE   ; detok: the current token's start in the line (2 B)
DT_TOKN         equ     $F5F0   ; detok: bytes the current token has emitted (2 B)
DB_RESPTR       equ     $F5F2   ; resume: the token to restart at (2 B)
    IF (DB_WIN / 256) != ((DB_WIN + DB_WINSZ - 1) / 256)
                db      DB_WIN_MUST_SIT_IN_ONE_PAGE__PCHAR_COMPARES_THE_LOW_BYTE
    ENDIF
; PRGEND sits in TRPTBL's reserved tail (constant 0 on the VG-8020), past the
; control pool.
PRGEND          equ     $FC96   ; addr of the $0000 end-of-program marker (2 bytes)

; --- Arrays slice-1, SPLIT design (repack build only, docs/spec-basic- ------
; arrays.md §10). The array area is the low free region: it begins right after the
; program's $0000 terminator (PRGEND) and grows up toward the allocator ceiling
; (min(HIMEM,TXTMAX)). Descriptor: [name0][name1][type][ndim][stride:2]
; [bound0:2]...[boundK:2][element data...], packed back-to-back and terminated by
; a 2-byte $0000 sentinel. There is no stored ARYEND: the sentinel is the end of
; the area (sub/arrays.asm ary_find/ary_alloc; ary_reset in basic/arrays.asm
; rewrites it whenever the program area rebases). ARYBASE is the stored cell
; `ARYTAB`; the numeric-scalar region between the program text and the array area
; is derived as (PRGEND)+2. (docs/spec-basic-arrays-slice4b-scalar-reloc.md §2)
;
; The engine (ary_find/ary_alloc/ary_resolve) is a sub-ROM page-0 tenant
; (SUBROM_IDX_ARY, sub/equates.inc). Main and the tenant marshal through this RAM
; param block instead of registers (subrom_call/CALSLT clobbers everything): main
; fills ARY_OP..ARY_IDXP, `subrom_call`s, then reads ARY_ADDR/ARY_ERR. The block
; aliases the tokeniser scratch (TKNAME/TKRADIX/TKRTOK: a line's whole tokenise
; pass completes before any of its tokens execute), the CLOAD/BLOAD scratch
; (CLPTR/CLINK/RUNFLAG: CLOAD's filename is verbatim ASCII, never an expression,
; so it can never evaluate an array subscript while these are live) and the
; store_line scratch (SL_NUM/SL_SLOT/SL_SIZE/SL_TOK: store_line only stores a
; numbered line, never executes one). None of the three can be active while
; array-subscript parsing is (one statement executes at a time).
;
; There is no cap on the subscript count, as the reference (ERR=0 at 120
; subscripts). ary_parse_subs collects every subscript on the hardware stack (X(X(0))
; needs a per-nesting-level region) and hands the tenant a POINTER instead of a
; buffer, so the limit is the input line length against the stack headroom.
; Evidence: docs/spec-basic-arrdim-c.md; docs/arrdim-c-vg8020-characterization.md §1.
ARY_OP          equ     $F6EA   ; 0=RESOLVE (read/write element, auto-dim on
                                ; read) / 1=DIM (explicit declare) / 2=ERASE
                                ; (free) / 3=COPY_STR / 4=SCALAR_FIND /
                                ; 5=SCALAR_ALLOC (numeric scalar find /
                                ; find-or-insert-and-shift; ARY_KEY/ARY_TYPE in,
                                ; ARY_ADDR/ARY_ERR out, the same shape as
                                ; RESOLVE) (1)
ARY_KEY         equ     $F6EB   ; name0/name1 key (BC round-trip: written via
                                ; `ld (ARY_KEY),bc`, read via `ld bc,(ARY_KEY)`
                                ; on both sides -- byte order unobserved) (2)
ARY_TYPE        equ     $F6ED   ; 2/4/8 (int/single/double) (1)
ARY_NIDX        equ     $F6EE   ; parsed subscript/bound count for the CURRENT
                                ; reference (1)
ARY_IDXP        equ     $F6EF   ; POINTER to the parsed subscripts
                                ; (RESOLVE) or bounds (DIM) -- int16 LE, ndim of
                                ; them, living in the CALLER's own hardware-stack
                                ; block, not here (2). It addresses subscript
                                ; **0**, THE HIGH END, and every tenant walk runs
                                ; DOWNWARD from it: ary_parse_subs pushes subscript
                                ; 0 FIRST, so it lands at the highest address, and
                                ; that keeps all four tenant walks visiting
                                ; k = 0..ndim-1 in order. Turning the pointer round
                                ; without turning the walks round is SILENT MEMORY
                                ; CORRUPTION (the resolve still succeeds, on the
                                ; wrong element), invisible on equal bounds;
                                ; tests/test_arrays.py case 2b is the asymmetric
                                ; witness.
; ARY_CUR must not share a byte with GFX_OP: a graphics statement keeps GFX_OP live
; while it evaluates (DRAW's co-routine sets it once and re-enters after every
; `=...;` / `X...;`; VDP(n)= / BASE(n)= park it before parsing n and v), and an
; array element there parks the text cursor in ARY_CUR, so an overlap makes the
; tenant loop forever (`DRAW "R=B(1);"`).
; Evidence: scratchpad/drawarr_mark.out.
ARY_CUR         equ     $F708   ; the text cursor, parked across the engine call:
                                ; subrom_call/CALSLT clobbers HL,
                                ; and the fused ary_parse_call has no caller left
                                ; to hold a [CURSOR] push for it. Safe against
                                ; re-entrancy: written at the close paren AFTER every
                                ; eval has returned and consumed by the engine call
                                ; immediately after, so no nested parse can
                                ; interleave with it. (2)
ARY_ADDR        equ     $F6F7   ; [tenant return, RESOLVE] element address (2)
                                ; -- also SCALAR_FIND/SCALAR_ALLOC's own
                                ; return: the scalar entry address, or
                                ; 0 for SCALAR_FIND's "not found" (0 is never
                                ; a valid entry address -- program text
                                ; starts at $8001)
ARY_ERR         equ     $F6F9   ; [tenant return] 0 ok; 1 Subscript-oor; (1 B)
                                ; 2 Illegal-fn (negative); 3 Redimensioned;
                                ; 4 Out of memory -- an allocation that will
                                ; not fit VARIABLE space (DIM, auto-dim, and
                                ; SCALAR_ALLOC's insert; SCALAR_FIND is always
                                ; 0, a miss is not an error); 5 Out of string
                                ; space -- COPY_STR's heap_alloc could not get
                                ; a BODY out of the `CLEAR n` pool. ary_errmap
                                ; maps 4 -> FPERR=6 -> ERR 7, where both
                                ; references answer ERR 14 for a store.

; --- Phase 1: CLEAR memory-top sysvar --------------------------------------
; HIMEM is where CLEAR [<strings>][,<himem>] stores "the highest RAM address BASIC
; may use".
; Source: C-BIOS system variables (BSD 2-clause; address $FC4A), cross-checked
; against the MSX2 Technical Handbook work-area appendix / MSX Assembly Page.
HIMEM           equ     $FC4A   ; highest RAM address BASIC may use (2 bytes)
; --- D-HIMRANGE: CLEAR memory-ceiling range-check bounds --------------------
; The <memory-top> argument's accepted band, measured identical on the VG-8020 and
; the CF-3300 (docs/spec-basic-himdom.md §5/§6). value > CLR_HIMEM_TOP or < $8000
; -> ERR 5; $8000 <= value < PRGEND+POOLSIZE+CLR_HIMEM_MARGIN -> ERR 7 (Out of
; memory); else accepted and HIMEM moves. Used by clr_himem (basic/clear.asm).
; CLR_HIMEM_TOP is a CONSTANT on both machines despite their boot HIMEMs differing
; (62336 vs 56951): CLEAR reads a fixed top, NOT live HIMEM, so the ceiling can be
; raised back up to $F380 after lowering it. $F380 is the documented top of
; BASIC-usable RAM (below the BIOS work area).
; Evidence: scratchpad/himdom_probe.py.
CLR_HIMEM_TOP    equ    $F380   ; 62336: highest address CLEAR accepts
; The reserve (interpreter stack + overhead) that must remain between the top of
; the program text and the string space below the new ceiling. Derived: the
; measured floor for the 5-line n=200 probe program is in (33700,33750] and that
; program's PRGEND is 32843, so MARGIN = floor - PRGEND - POOLSIZE is in
; (657,707]; 680 sits at the centre. The floor tracks program TEXT (PRGEND) and
; string space (POOLSIZE) as the reference does; variables do NOT count (CLEAR
; wipes them).
CLR_HIMEM_MARGIN equ    680
; USRTAB: the 10 DEF USR vectors (USR0..USR9), 2 bytes each, $F39A..$F3AD.
; Source: C-BIOS system variables (BSD 2-clause). On C-BIOS (no BASIC) this is
; unused work-area RAM, so DEF USR writing it is safe and observable.
USRTAB          equ     $F39A   ; 20 B total, 10 USR jump vectors of 2 B each.
                                ; The total leads: ram_map reads the first width it
                                ; finds, and "2 bytes each" first would print 2.
SL_NUM          equ     $F6F2   ; store_line: target line number (2)
SL_SLOT         equ     $F6F4   ; store_line: insertion slot address (2)
SL_SIZE         equ     $F6F6   ; store_line: new line size in bytes (2)
SL_TOK          equ     $F6F8   ; store_line: saved token-body pointer (2)

; --- Step B control flow: keyword tokens + line-number references ----------
; Keyword tokens from MSX2 Technical Handbook Table 2.20; the line-number
; identification codes from Figure 2.12. See basic-spec/docs/spec-controlflow.md.
; Every value that overlaps an existing oracle token (POKE/BLOAD/PEEK/REM/= + - *)
; matches it.
GOTO_TOKEN      equ     $89
GOSUB_TOKEN     equ     $8D
RETURN_TOKEN    equ     $8E
IF_TOKEN        equ     $8B
THEN_TOKEN      equ     $DA
ELSE_TOKEN      equ     $A1     ; in the stream ELSE is COLON,$A1 (like REM = $3A $8F)
FOR_TOKEN       equ     $82
TO_TOKEN        equ     $D9
STEP_TOKEN      equ     $DC
; PRINT USING formatted output. USING is a reserved word ($E4; as the VG-8020
; crunch: `print using"###";5` -> 91 20 E4 22 23 23 23 22 3B 16, and `a$=using` ->
; ... EF E4). The format string is kept verbatim ASCII in its quotes. Handled in
; basic/printusing.asm (reached from ex_print on the USING token).
USING_TOKEN     equ     $E4     ; USING (PRINT USING "fmt"; values)
; CALL: extended-statement dispatch (CALL <name> or the '_' abbreviation). CALL is
; a reserved word ($CA; `call format` -> CA 20 46 4F 52 4D 41 54, the name kept
; verbatim ASCII; `_format` -> 5F 46 ... i.e. '_' is a literal, not a token).
; CALL FORMAT is handled in basic/format.asm; any other name goes to H_SYST (the disk ROM's
; CALL SYSTEM) and errors if nothing claims it.
CALL_TOKEN      equ     $CA     ; CALL <name>  (extended statement)
NEXT_TOKEN      equ     $83
DATA_TOKEN      equ     $84
READ_TOKEN      equ     $87
RESTORE_TOKEN   equ     $8C
RUN_TOKEN       equ     $8A
NEW_TOKEN       equ     $94
END_TOKEN       equ     $81
STOP_TOKEN      equ     $90
ON_TOKEN        equ     $95
; Tokens pinned on the VG-8020 (probes/basic/basic_probe_pin_errtokens.py):
; `ERROR` -> $A6 statement token; `a=err` -> ...EF E2, `a=erl` -> ...EF E1 -- both
; single-byte value tokens (expr.asm). (docs/spec-basic-error-handling-s2a-packet.md §1; MSX2 TH Table 2.20)
ERROR_TOKEN     equ     $A6     ; ERROR n  (also ON ERROR GOTO)
ERR_TOKEN       equ     $E2     ; ERR function (last error's MSX code)
ERL_TOKEN       equ     $E1     ; ERL function (last error's line, 65535=direct)
TIME_TOKEN      equ     $CB     ; TIME -- the software-clock pseudo-variable, a single-byte
                                ; reserved word that is BOTH a factor and an lvalue
                                ; (docs/spec-basic-time.md §1.1, pinned on the
                                ; VG-8020). It shares no prefix with another entry,
                                ; so its kwtable position is free.
; --- the MISSING class (docs/spec-basic-missing-class.md §3.1) ---------------
; All five are single-byte statement tokens, as the VG-8020 tokeniser emits them
; (`10 LOCATE 5,3` -> d8 20 16 2c 14 00, `10 TRON` -> a2 00). MOTOR ON/OFF crunch
; to the existing ON_TOKEN ($95) / OFF_TOKEN ($EB).
;
; $A2/$A3/$A4 are also STICK/STRIG/PDL, which are $FF-prefixed FUNCTION tokens
; (same byte value, different namespace, as ASC_TOKEN $95 / ON_TOKEN $95). The
; tokeniser is safe (match_kw is full-keyword); the detokeniser must keep the two
; apart in both directions.
LOCATE_TOKEN    equ     $D8     ; LOCATE [col][,[row][,cursor]]
SWAP_TOKEN      equ     $A4     ; SWAP a,b   (== PDL_TOKEN's byte, other namespace)
TRON_TOKEN      equ     $A2     ; TRON       (== STICK_TOKEN's byte, other namespace)
TROFF_TOKEN     equ     $A3     ; TROFF      (== STRIG_TOKEN's byte, other namespace)
MOTOR_TOKEN     equ     $CE     ; MOTOR | MOTOR ON | MOTOR OFF
STMOTR          equ     $00F3   ; BIOS: cassette motor. A=0 stop, $FF toggle,
                                ; else start (tape/tape.asm implements it).
; RESUME (docs/spec-basic-error-handling-s2b-packet.md §2): `resume next` -> A7 20 83,
; `resume 0` -> A7 20 0E 00 00.
RESUME_TOKEN    equ     $A7     ; RESUME / RESUME 0 / RESUME NEXT / RESUME <line>
CONT_TOKEN      equ     $99     ; CONT (resume a STOPped/broken program)
PRINT_TOKEN     equ     $91
LET_TOKEN       equ     $88
CLEAR_TOKEN     equ     $92     ; Table 2.20 (cross-checks MSX Assembly Page token table)
; Phase 1 statement / function tokens (MSX2 Technical Handbook Table 2.20).
DEF_TOKEN       equ     $97     ; DEF (statement; PEEK's $97 is the 2nd byte after $FF)
USR_TOKEN       equ     $DD     ; USR (function token, single byte; DEF USR target)
; FN is one token, the byte after USR's; the NAME is plain ASCII after it
; (`FNA` -> $DE 'A'), arbitrary length, read at run time like any identifier.
; Evidence: measured on both references; docs/deffn-scout-2026-08-22.md §2.
; There is no definition table in the crunch.
FN_TOKEN        equ     $DE     ; FN (function token, single byte; DEF FN target)
; DEFINT has its own single-byte statement token (`20 DEFINT 10` -> <AC> <0F><0A>,
; docs/lnref-msx1-characterization.md §4), not DEF_TOKEN + "INT".
DEFINT_TOKEN    equ     $AC     ; DEFINT (statement, single byte -- NOT DEF_TOKEN+"INT")
; DEFINT's siblings. sub/deftype.asm's type-code lookup indexes off their being
; contiguous with DEFINT_TOKEN ($AB..$AE -> 0..3): do not reorder or space them.
DEFSTR_TOKEN    equ     $AB     ; DEFSTR  (= DEFINT_TOKEN-1; keep adjacent)
DEFSNG_TOKEN    equ     $AD     ; DEFSNG  (= DEFINT_TOKEN+1; keep adjacent)
DEFDBL_TOKEN    equ     $AE     ; DEFDBL  (= DEFINT_TOKEN+2; keep adjacent)
LIST_TOKEN      equ     $93     ; LIST
; The four editor verbs (docs/spec-basic-kwgap4.md §2). All four arm line-number
; mode, so branch_lineno needs a test for each; without it `DELETE 10` crunches to
; `<A8> <0F><0A>`. All are dispatched (stmt_table rows; ex_llist shares ex_list's
; body; the statement halves of DELETE/AUTO/RENUM live in sub/pgmedit.asm).
; Evidence: docs/spec-basic-delete.md, docs/spec-basic-editverb.md.
; None of these bytes is equated in either namespace, so there is no
; same-value-different-alphabet hazard here (unlike TRON/STICK).
LLIST_TOKEN     equ     $9E     ; LLIST                 (arms line-number mode)
DELETE_TOKEN    equ     $A8     ; DELETE <line>[-<line>] (arms)
AUTO_TOKEN      equ     $A9     ; AUTO [<start>][,<inc>] (arms -- and the INCREMENT
                                ; is stored as $0E too, so it is a MODE, not a
                                ; typed argument)
RENUM_TOKEN     equ     $AA     ; RENUM [<new>][,[<old>][,<inc>]] (arms)
; The rest of the printer surface (docs/lnref-msx1-characterization.md §4). None
; of the three arms line-number mode.
;
; Both new tokens collide by value with an equate in the other alphabet; safe
; only because the two namespaces are dispatched by different tables:
;   LPRINT $9D  (statement)  vs  BIND_TOKEN $9D  = BIN$, an $FF-prefixed FUNCTION
;   LPOS $FF,$9C (function)  vs  OUT_TOKEN  $9C  = OUT, a bare STATEMENT
; LPOS joins the `ev_ff_argtab` / `ev_f_ff` chain in basic/expr.asm; LPRINT the
; `stmt_table` in basic/interp.asm.
LPRINT_TOKEN    equ     $9D     ; LPRINT [<items>]      (statement; PRINT to LPT)
LFILES_TOKEN    equ     $BB     ; LFILES ["<filespec>"] (statement; Disk BASIC)
CLS_TOKEN       equ     $9F     ; CLS
SCREEN_TOKEN    equ     $C5     ; SCREEN
COLOR_TOKEN     equ     $BD     ; COLOR
WIDTH_TOKEN     equ     $A0     ; WIDTH
KEY_TOKEN       equ     $CC     ; KEY
OFF_TOKEN       equ     $EB     ; OFF (KEY OFF)
LINENO_TOKEN    equ     $0E     ; line number reference (before RUN): $0E,<lineno LE>
LINEADDR_TOKEN  equ     $0D     ; line number reference (after RUN): $0D,<addr LE>
OCT_TOKEN       equ     $0B     ; &O constant: $0B,<value16 LE>
; Relational operators. '=' is EQ_TOKEN ($EF) above; compound forms (<=, >=, <>)
; are two consecutive operator tokens, combined by the evaluator.
GT_TOKEN        equ     $EE     ; '>'
LT_TOKEN        equ     $F0     ; '<'
; Division + logical/bitwise operators (MSX2 TH Table 2.20).
DIV_TOKEN       equ     $F4     ; '/'  (real division; zerobas approximates with int divide)
IDIV_TOKEN      equ     $FC     ; '\'  integer division
; `^` (POW): single-byte operator token, same family as STAR_TOKEN/IDIV_TOKEN.
; Evidence: docs/spec-basic-mathpack-slice2.md §13.1/§13.3; VG-8020 crunch; MSX2 TH Table 2.20.
POW_TOKEN       equ     $F5     ; '^'  power (binds above * / and unary minus)
MOD_TOKEN       equ     $FB     ; MOD  remainder
AND_TOKEN       equ     $F6     ; AND  (bitwise)
OR_TOKEN        equ     $F7     ; OR   (bitwise)
XOR_TOKEN       equ     $F8     ; XOR  (bitwise)
; EQV/IMP fill the $F9/$FA hole between XOR and MOD. (VG-8020 crunch emission, docs/kwsweep-msx1-coverage.md)
EQV_TOKEN       equ     $F9     ; EQV  (bitwise equivalence, = NOT (a XOR b))
IMP_TOKEN       equ     $FA     ; IMP  (bitwise implication, = (NOT a) OR b)
NOT_TOKEN       equ     $E0     ; NOT  (bitwise complement, unary)
; Cursor / PRINT-positioning cluster. TAB( and SPC( include the '(' in the
; keyword, which keeps a variable named TAB a variable. (VG-8020 crunch emission, docs/kwsweep-msx1-coverage.md)
CSRLIN_TOKEN    equ     $E8     ; CSRLIN — bare pseudo-variable, 0-based cursor ROW
POS_TOKEN       equ     $91     ; POS(n) — $FF-prefixed; 0-based COLUMN, arg discarded
; LPOS(n) is POS(n)'s printer twin: same $FF alphabet, dummy argument and required
; parentheses, but it reads the printer column LPTPOS, not the screen's CSRX. (docs/lptverb-msx1-characterization.md)
; $9C is also OUT_TOKEN in the STATEMENT alphabet (see LPRINT_TOKEN).
LPOS_TOKEN      equ     $9C     ; LPOS(n) — $FF-prefixed; 0-based PRINTER column
TAB_TOKEN       equ     $DB     ; TAB(n) — PRINT item, ABSOLUTE column
SPC_TOKEN       equ     $DF     ; SPC(n) — PRINT item, RELATIVE n spaces
; Runtime control-flow state (page $E0).
CURLINE         equ     $F6FA   ; link-field addr of the line being executed (2)
GOTOTGT         equ     $F6FC   ; pending branch-target line addr (2)
GOTOFLAG        equ     $F6FE   ; 1 = a branch (GOTO) is pending (1 B)
ENDFLAG         equ     $F6FF   ; 1 = END/STOP reached, stop the run (1 B)
; GOTO branches to a line start, but RETURN and NEXT resume at an exact token
; position. While RESUMEFLAG is set the RUN loop runs from RESUMEPTR instead of
; recomputing the body from CURLINE; the resuming statement sets CURLINE to the
; line that holds RESUMEPTR so the post-statement "advance to next line" works.
RESUMEPTR       equ     $F700   ; mid-line resume token pointer (2)
RESUMEFLAG      equ     $F702   ; 1 = resume at RESUMEPTR (set by RETURN / NEXT) (1 B)
; CONT / Ctrl-STOP break-resume state. A program broken by STOP or Ctrl-STOP (own-design; PROVENANCE.md)
; (BREAKX) records where to resume: CONTLINE = link-field address of the
; interrupted line (same meaning as CURLINE), CONTPTR = the token position to
; continue at (the statement after STOP, or the start of the next line for a
; Ctrl-STOP between lines). CONTVALID = 1 means a CONT resume point is live;
; editing the program (store_line / NEW) clears it so CONT errors "Can't CONTINUE".
CONTLINE        equ     $F6BE   ; saved CURLINE for CONT (2)
                                ; the reference's OLDLIN (holds the line's link address here, not its number)
CONTPTR         equ     $F6C0   ; saved resume token pointer for CONT (2)
                                ; the reference's OLDTXT
CONTVALID       equ     $F736   ; 1 = a CONT resume point is valid (1)
; Extension-ROM INIT scan scratch (initext.asm). Used once at INIT, under `di`,
; dead afterwards. RDSLT clobbers AF/BC/DE, so the slot id and INIT address are
; held here across reads rather than in registers.
; Evidence: scratchpad/copyslow_buffers_plan.md.
SCAN_PRIM       equ     $EF95   ; BOOT-ONLY: primary slot currently being scanned (1)
SCAN_SLOT       equ     $EF96   ; BOOT-ONLY: candidate slot id for RDSLT/CALSLT (1)
SCAN_INIT       equ     $EF97   ; BOOT-ONLY: candidate ROM's INIT entry address (2)
SCAN_IY         equ     $EF99   ; BOOT-ONLY: CALSLT slot word: high byte = slot (IYh) (2)
; Disk filename scratch, built by parse_disk_fcb. The FAT12 engine (basic/fat.asm)
; takes the 11-byte 8.3 NAME field directly (8 name + 3 ext, space-padded, upper
; case); the +0 drive code is filled by the parser but ignored (single drive A).
; Evidence: basic/PROVENANCE.md §disk-BLOAD scratch FCB.
DISK_FCB        equ     $EF9B   ; DISK-ONLY: scratch name block (12 bytes)
DISK_FCB_DRV    equ     DISK_FCB        ; +0: drive code (0=default,1=A,2=B); read only by the FCB header stamp
DISK_FCB_NAME   equ     DISK_FCB + 1    ; DISK-ONLY: +1..+11: 8.3 name field (11 bytes)
; Disk-ROM slot id recorded by the INIT scan (initext.asm) when it inits an external
; "AB" ROM, so the disk verbs can CALSLT the disk ROM's standard DSKIO ($4010)
; across slots (basic/fat.asm dskio_calslt). Unambiguous because the machine has
; exactly one external AB ROM. DISKSLOT_OK nonzero = a slot was recorded. (PROVENANCE.md §disk-ROM slot capture)
DISKSLOT        equ     $FB22   ; disk ROM slot id for CALSLT (1)
                                ; the reference's DRVINF+1 (the interface's slot)
DISKSLOT_OK     equ     $FB21   ; nonzero = DISKSLOT valid (1 B; the disk ROM's drive count once INIT ran)
                                ; the reference's DRVINF (drive count; every reader tests nonzero)
; BSAVE/BLOAD ",S" VRAM select; dead outside a BSAVE/BLOAD. 1 = ",S" was given: the
; data bytes stream to/from VRAM (RDVRM/WRTVRM) instead of RAM, and the $FE header
; start/end/exec are VRAM addresses. Cleared at the top of every BSAVE/BLOAD parse.
; The cassette ASCII load cells below overlay it (never live at the same time).
VRAM_FLAG       equ     $F664   ; 1 = ",S" VRAM save/load (1) -- published DORES, idle
; Cassette ASCII load is double-buffered (CAL_BUF / CAL_BUF2, 256 bytes each):
; block N+1's TAPION must fire early enough that the tape has not moved past its
; leader while block N is still being tokenised. cas_ascii_setup primes blocks 1
; and 2 back to back; draining the served buffer swaps to the other (already
; fetched) and refills the just-freed one. cal_refill (cal-refill-body.inc) fills
; whichever buffer is not being served; csd_ascii (sub/casmatch.asm) wants a single
; fixed buffer and gets it by pointing the served-buffer high byte at CAL_BUF2
; once before its loop. The served-buffer pointer (CAL_CURHI) has no cell of its
; own; CAS_BUFP is the one buffer's base. (docs/spec-cas-ascii-saveload.md)
; Read position within the current 256-byte tape block, 0..255. Wrapping 255->0
; means the buffer is empty -> swap to the pre-fetched one. Dead outside a cassette
; ASCII LOAD/CLOAD, so it shares the gap with the BSAVE/BLOAD ",S" flag.
CAL_CNT         equ     $F737   ; cassette ASCII load: read position in the
                                ; current 256-byte tape block, 0..255 (1)
CAL_NEEDFILL    equ     $F738   ; cassette ASCII load: whether the buffer not being served (1 B)
                                ; holds a live pre-fetched block.
                                ; 0 = it does (steady state: swap to it freely on drain).
                                ; 1 = a read-ahead found no further block (checked only
                                ; at a drain, before swapping).
                                ; 2 = TERMINAL: the drain just done was the last byte on
                                ; the tape; the byte itself is still returned, the NEXT
                                ; cal_getbyte call reports CF with no further buffer
                                ; access (1)
; cal_getbyte parks the block's last byte here while cal_refill's 256-TAPIN slurp
; overwrites the other buffer; it cannot ride the stack across TAPIN. Overlays
; CAS_WCNT (the cassette SAVE block counter, dead during a LOAD).
CAL_SAVE        equ     $F739   ; cassette ASCII load: parked byte across a prefetch (1)
; Cassette ASCII SAVE (save.asm cas_wbyte) block-fill counter, 0..255. Bytes are
; buffered in CAS_WBUF and a full 256-byte block is flushed (cas_flush_block) in one tight
; TAPOUT*256 loop, because per-byte TAPOUT interleaved with list_walk's detokenise
; work would insert non-uniform gaps that desync TAPIN on reload. Wrapping to 0
; triggers the flush, and the same counter then drives the flush loop. Dead outside
; a cassette ASCII SAVE, so it shares the gap with VRAM_FLAG and CAL_CNT.
CAS_WCNT        equ     $F739   ; cassette ASCII save: bytes buffered in the
                                ; current 256-byte tape data block, 0..255 (1)
; SAVE / BSAVE program-image source-walk pointers; dead outside a SAVE/BSAVE. They
; drive do_save's source walk and disk_putword's word-emit.
DSV_PTR         equ     $EFE6   ; DISK-ONLY: SAVE: current source byte pointer (2)
DSV_END         equ     $EFE8   ; DISK-ONLY: SAVE/BSAVE: last source byte addr, inclusive (2)
; Tape CSAVE/BSAVE write scratch; dead outside a tape CSAVE/BSAVE. All state is in
; RAM because TAPOUT clobbers every register.
TSV_PTR         equ     $F5FA   ; tape save: current source-byte pointer (2)
                                ; in BUF, below DB_WIN (an ASCII SAVE to tape runs both)
TSV_END         equ     $F87D   ; tape save: last source-byte address, inclusive (2)
                                ; the reference's SAVEND
TSV_CNT         equ     $F5FC   ; tape save: loop counter (1)
                                ; in BUF
CAS_WANT        equ     $F866   ; requested 6-char tape name, space-padded (6) -- FILNAM+0
SCAN_K          equ     CAS_WANT+1 ; SCANR's last SCREEN 2 run (2), FILNAM+1 $F867 as the VG-8020 keeps it
TSV_NAME        equ     CAS_WANT ; tape save: 6-char filename buffer (space-padded), FILNAM $F866..$F86B
                                ; Not in BUFTX: fname_expr stages the whole name string at
                                ; STRSCR+1 ($F55F..) and BUFTX = STRSCR+9, so for
                                ; SAVE"CAS:" / BSAVE"CAS:" with a name of 4+ characters
                                ; tape_parse_name's first store would overwrite the staged
                                ; closing quote and the copy would read its own output.
                                ; FILNAM is where the reference keeps a file's name; a tape
                                ; SAVE never uses the read side's request (CAS_WANT, the
                                ; same 6 B), so OPEN FOR OUTPUT's CAS_WANT -> TSV_NAME copy
                                ; is a copy onto itself.
                                ; (declared (1 B) in the old map; tape_parse_name writes all 6)
; CALL FORMAT sub-ROM tenant result (docs/spec-evict-call-format.md §3/§4).
; Aliased over the tape CSAVE/BSAVE write scratch: CALL FORMAT and a tape
; CSAVE/BSAVE are distinct top-level statements that never run at the same instant.
; RAM, so visible from main (page-1 resident stub) and the sub-ROM page-1 tenant.
; Evidence: probes/basic/basic_probe_cassave.py.
FMT_RESULT      equ     $EFEA ; DISK-ONLY: tenant -> main: 0 = ok, 1 = DSKIO write error (1)
; scan_stmt_end (SUBROM_IDX_SCANSTMT, sub/errtrap.asm) result, for RESUME NEXT
; (docs/spec-basic-error-handling-s2b-packet.md §5.5). Aliased over the same tape
; CSAVE/BSAVE scratch as FMT_RESULT (RESUME NEXT, a tape CSAVE/BSAVE and CALL FORMAT
; never run at the same instant). No input cell: the tenant reads ERRRESUME+2
; directly. $0000 doubles as the failure sentinel (a real statement/line pointer
; is never $0000). RAM, so visible from main and the sub-ROM page-1 tenant.
SSE_OUT         equ     TSV_PTR ; tenant -> main: next statement's start, or
                                ; $0000 if the erroring line's own link was
                                ; $0000 (degenerate -- nothing to resume to) (2)
; Disk BASIC FILES scratch; dead outside a FILES listing. The dir-walk position
; lives in fat.asm's FAT_DIRSEC/FAT_DIRREM; only the per-sector entry index needs
; a home that survives the CHPUT register clobber.
FILES_ENTIDX    equ     $EFEB   ; DISK-ONLY: FILES: dir entry index 0..15 within a sector (1)
; Sequential file-channel state: a single open channel (one global FREAD_*/FWR_*
; state). FCH_NUM/FCH_MODE persist across statements (OPEN ... : LINE INPUT ... :
; CLOSE); FCH_RDMODE + IN_RDLEN are transient within one read statement.
FCH_NUM         equ     $F73A   ; open channel's file number, 0 = none open (1)
FCH_MODE        equ     $F73B   ; open mode: 0=none, 1=INPUT, 2=OUTPUT (1)
                                ; OPEN's provisional mode only: written at oo_setmode
                                ; before every read; no mirror, no clears (files.asm oo_setmode)
FCH_RDMODE      equ     $F6A6   ; current read: 0=INPUT# (stop at ','/CR), 1=LINE (1)
                                ; FLKINP, the reference's "a READ or INPUT statement is being executed"
; The read-length counter overlays FILES_ENTIDX: FILES and a file read never run at
; the same instant, and the entry index is dead outside do_files.
IN_RDLEN        equ     WSTX + 1   ; INPUT#/LINE INPUT#: bytes stored so far (1)
                                ; INPUT # / LINE INPUT # stage at most STRSCR+255 = $F65D
; Disk BSAVE on-disk binary-file header (MSX-BASIC file formats): 7 bytes, then raw
; data: [$FE][start:2 LE][end:2 LE][exec:2 LE]. Different from the cassette header
; (10x $D0 + 6-char name + addresses); the filename lives in the directory entry.
; Data bytes run start..end inclusive.
BSAVE_DISK_ID   equ     $FE     ; on-disk BSAVE binary-file marker
; On-disk TOKENISED-BASIC marker: a program SAVEd in the default (tokenised,
; non-",A") form is a single leading $FF followed by the in-memory program image
; (the line-link chain do_tape_prog reads: [link:2 LE][lineno:2 LE][tokens...][00]
; per line, ending in a $0000 link word). Distinct from BSAVE's $FE. LOAD"filename"
; verifies it (mismatch -> load_error). (basic/PROVENANCE.md §disk LOAD)
BASIC_DISK_ID   equ     $FF     ; on-disk tokenised-BASIC program marker

; --- Phase 1.5: loader-side FAT12 engine over the STANDARD DSKIO ($4010) ----
; basic/fat.asm runs the FAT12 read+write engine host-side, driving the in-slot
; disk ROM's standard physical-sector entry DSKIO at $4010 across slots (CALSLT),
; so any standard MSX1 disk ROM (our own or a foreign one, e.g. the National
; CF-3300) services the loader unchanged. See basic/fat.asm. (basic/PROVENANCE.md §disk DSKIO host engine)
;
; DSKIO_ENTRY: the disk-ROM interface table's DSKIO offset. The standard MSX disk
; ROM header is 16 bytes, so the six fixed JP entries start at base+$10 (DSKIO),
; +$13 (DSKCHG), +$16 (GETDPB)... -- MSX2 Technical Handbook §5, disk-ROM interface
; (black-box CF-3300 cross-check, disk/docs/expansion-protocol.md §3). Base $4000 for a page-1 disk ROM, so DSKIO
; sits at $4010. The loader needs only DSKIO + the on-disk BPB (no GETDPB).
DSKIO_ENTRY     equ     $4010   ; standard DSKIO entry (ROM base $4000 + $10)
; BPB field offsets within the boot sector (Microsoft FAT spec §3.1).
BPB_BYTSPERSEC  equ     11      ; bytes per sector (word LE)
BPB_SECPERCLUS  equ     13      ; sectors per cluster (byte)
BPB_RSVDSECCNT  equ     14      ; reserved sectors incl. boot (word LE)
BPB_NUMFATS     equ     16      ; number of FAT copies (byte)
BPB_ROOTENTCNT  equ     17      ; max root-directory entries (word LE)
BPB_FATSZ16     equ     22      ; sectors per FAT copy (word LE)
; FAT directory-entry field offsets + the end-of-chain marker (Microsoft FAT spec
; §3.2/§3.4).
DIRENT_FIRSTCLUS equ    26      ; first-cluster word (LE) within a dir entry
DIRENT_FILESIZE equ     28      ; file-size dword (LE) within a dir entry
EOC             equ     $0FFF   ; end-of-chain marker we write (Microsoft FAT §3.2)
;
; Scratch RAM (page-3 RAM, not part of the ROM image). The host buffers below sit
; at the diskless floor, $E36A..$E769: between TXTMAX (the disk build's text
; ceiling) and TXTMAX_NODISK, which is program RAM on a diskless machine. So they
; carry DISK-ONLY and `make ram-map-check` refuses any untagged cell there.
; disk.rom's own cell block sits on the floor directly above them, and basic-core
; RAM above that, capped at BASIC_WS_CEIL.
;
; CROSS-COMPONENT SHARING INVARIANT (read before moving any address here).
; zerobas-disk's SECTOR_BUF and WBUF are these two buffers: disk/disk.asm asserts
; SECTOR_BUF = FSECTOR_BUF and WBUF = FWBUF at build time. That is safe because
; every BASIC verb that crosses into disk.rom goes through `chan_gate`
; (basic/files.asm), which saves the live channel before the crossing and
; re-stages its sector and engine state after it; LSET/RSET take `chan_gate_bare`
; because they write the record on purpose and do no sector I/O. No channel's
; record is held in FSECTOR_BUF (RANDOM's lives at its block's +9, like every other
; mode's). A new crossing that can reach a buffer must take the full gate. BDOS
; ($F37D) and PHYDIO called from a user's machine code while a file is open are
; not bracketed and are outside the contract.
; disk.rom's own cells stay out of both buffers, directly above them on the
; diskless floor ($E76A.., under TXTMAX_NODISK); disk.asm asserts both edges.
; A foreign disk ROM's DSKIO scratch is outside our control and could in principle
; collide with this region; the CF-3300 keeps its work area in the $F2xx-$F3xx (MSX2 TH work area)
; sysvar block, clear of it, but that is an observed property of that ROM, not a
; guarantee.
;
; Two independent 512-byte sector buffers: FSECTOR_BUF holds the file's in-flight
; READ sector OR the data being accumulated for a WRITE; FWBUF is used by the
; FAT/dir metadata helpers (alloc / link / dir create/update) so a cluster scan or
; dir stamp never disturbs FSECTOR_BUF's in-flight data (as disk.asm's
; SECTOR_BUF/WBUF split).
; Evidence: scratchpad/bufaudit.py.
FSECTOR_BUF     equ     $ED95   ; DISK-ONLY: file data / read sector buffer ($ED95..$EF94; the CF-3300's)
; The word a program reads to find DSKI$'s sector: the MSX idiom
; PEEK(&HF351)+256*PEEK(&HF352). It names FWBUF and is written once by the disk
; ROM's install_basic_hooks (disk/kernel.asm), so a diskless build never touches
; it. It must not name FSECTOR_BUF, which is the open channel's staged data sector:
; a raw-sector verb and an open file would share one buffer (`DSKO$ 0,0` with a file
; open would write the file's records over sector 0). The reference's $EB95 is its
; directory/raw buffer, disjoint from its file-data buffer at $ED95, as here.
; $F34D..$F358 is idle on the machine and lies below the sysvar sweep's $F380 floor. (docs/spec-basic-dskio.md)
DSKBUF_PTR      equ     $F351   ; DISK-ONLY: word -> the DSKI$/DSKO$ sector buffer (2)
FWBUF           equ     $EB95   ; DISK-ONLY: FAT/dir metadata sector buffer ($EB95..$ED94; the CF-3300's)

; The shared FAT body (basic/fat-prim-body.inc) is assembled into sub.rom AND
; disk.rom and must not spell either ROM's private names, so it says FAT_DBUF /
; FAT_MBUF and each ROM binds them. Zero bytes (EQU).
FAT_DBUF        equ     FSECTOR_BUF     ; the body's data/sector buffer
FAT_MBUF        equ     FWBUF           ; the body's FAT/dir metadata buffer
; disk.rom keeps "the FAT image is dirty" in IMG_ST bit 7, inside its FAT image span.
DSK_STAMP       equ     $F31B   ; DISK-ONLY: JIFFY at the last sector command (fdc_prep; DSKCHG's clock) (2)
; FAT12 geometry, filled by fat_mount from the on-disk BPB.
; FAT12 working scratch (transient within a single call).
; Read and write byte-stream state (fat_io_*): nothing in main or sub uses the read
; side; BLOAD's disk load and INPUT channels are disk.rom's own.
; DISKOP marshalling block: the FAT12 primitive/sector layer's resident<->tenant
; ABI (docs/spec-evict-diskfile-cluster.md §11). It claims the last 5 free bytes
; below FCH_CTX ($E9FB..$E9FF, between FWR_DIROFF+2 and the $EA00 channel-context
; table). It is not an alias of live scratch: a FATPRIM shim is reachable from
; inside do_save's DSV_PTR/DSV_END walk and field.asm's GP_* random-access loop
; state, so aliasing onto either would let a primitive call clobber the caller's
; live loop variables. RAM, so visible from main (page-1 resident shims) and the
; sub-ROM page-1 tenant (sub/fatprim.asm).
DISKOP_OP       equ     $FCAC   ; main -> tenant: DISKOP_SEL_* primitive selector (1)
                                ; KANAST, a kana-keyboard cell idle on C-BIOS (an armed selector: not a register)
; DISKOP_A / DISKOP_HL / DISKOP_ERR are not DISK-ONLY: the FAT tenant's shared entry
; clears DISKOP_ERR and its shared exit (fp_stash_ok) stores DISKOP_A / DISKOP_HL
; for every op, including the device-channel ones (t_fch_hdr, t_fch_load / save on
; OPEN"CRT:" / "GRP:" / "CAS:"), and the BLOAD / SAVE tenants clear DISKOP_ERR on
; the tape path. The 4 bytes are program RAM on a diskless machine, so they take
; idle published cells (idle on zerobas and on C-BIOS, zeroed at boot).
; Evidence: scratchpad/floorcensus_s15_fail.out, scratchpad/wszero_s14g_pubidle.py.
DISKOP_A        equ     $FC17   ; tenant -> main: the primitive's real A output (LIMPNT, idle),
                                ; if it has one (read_sector/write_sector's DSKIO
                                ; error code); reloaded uniformly even where no
                                ; caller currently reads it (1)
DISKOP_HL       equ     $FB36   ; tenant -> main: the primitive's real HL output (SAVSP, idle)
                                ; (fat_alloc_cluster's allocated cluster number);
                                ; reloaded uniformly for every primitive (2)
; fat_count_free's DE output (free cluster count) has no DISKOP_DE cell (the 5-byte gap above is full); it rides
; back over FAT_WRTMP2 (fat_count_free's own scratch, RAM-visible both sides): the
; tenant wrapper (sub/fatprim.asm t_fat_count_free) copies DE into FAT_WRTMP2
; unconditionally before returning (corrective on the fcf_zero/mount-failure path,
; which sets DE=0 directly). No external code reads FAT_WRTMP2.
; DISKOP_OP selector values, one per marshalled FAT12 primitive, in basic/fat.asm's
; original routine order. Never renumber (basic/fat.asm's shims and
; sub/fatprim.asm's dispatch table key off these numerically). 0..14 and 18 are
; retired: no shim in main and no sender anywhere; their rows are `jp fp_stash_ok`.
DISKOP_SEL_READ_SECTOR          equ 0
DISKOP_SEL_WRITE_SECTOR         equ 1
DISKOP_SEL_FAT_MOUNT            equ 2
DISKOP_SEL_FAT_FIND             equ 3
DISKOP_SEL_NAME_CMP             equ 4
DISKOP_SEL_FAT_OPEN             equ 5
DISKOP_SEL_FAT_READ_FAT_SECTOR  equ 6
DISKOP_SEL_FAT_READ_FILE_SECTOR equ 7
DISKOP_SEL_FAT_ALLOC_CLUSTER    equ 8
DISKOP_SEL_FAT_WRITE_FAT_ENTRY  equ 9
DISKOP_SEL_FAT_COUNT_FREE       equ 10
DISKOP_SEL_FAT_FLUSH_DATA_SECTOR equ 11
DISKOP_SEL_FAT_DIR_CREATE       equ 12
DISKOP_SEL_FAT_DIR_UPDATE       equ 13
DISKOP_SEL_FAT_DELETE           equ 14
; 15 / 16 / 17 were DISKOP_SEL_RAND_OPEN / GET / PUT (the fat_rand_* random-record
; engine); retired, rows are `jp fp_stash_ok`. The numbers are not reused: the
; table is append-only.
; DISKOP_SEL_FIA_WALKED: fat_io_append's "chain already walked" tail.
DISKOP_SEL_FIA_WALKED           equ 18  ; RETIRED: no sender
; DISKOP_SEL_FCH_RESTAGE: re-read into FSECTOR_BUF whatever the just-loaded channel
; had staged there.
DISKOP_SEL_FCH_RESTAGE          equ 19  ; RETIRED: no sender, row is `jp fp_stash_ok`
DISKOP_SEL_FCH_DETACH           equ 20  ; RETIRED (it never had a sender): flush the
                                        ; dirty partial sector in place before handing
                                        ; the shared buffer to another channel
; Channel context save/load. HL = the context block (fch_ctx_addr).
DISKOP_SEL_FCH_SAVE             equ 21  ; RETIRED: nothing to save, row is `jp fp_stash_ok`
DISKOP_SEL_FCH_LOAD             equ 22  ; RETIRED: no sender, row is `jp fp_stash_ok`
; DISKOP_SEL_FAT_IO_CREATE / _CLOSE: the sequential WRITE cursor's open and close
; (basic/fatiocreate-body.inc, basic/fatiow-body.inc) as fatprim rows. The bodies
; assemble only under SUB_BUILD / DISK_BUILD. Never renumber.
DISKOP_SEL_FCH_HDR              equ 23  ; stamp a channel's FCB header
DISKOP_SEL_FAT_IO_CLOSE         equ 24  ; flush partial sector + dir update
; DISKOP_OP selector values for the dirverb tenant (SUBROM_IDX_DIRVERB): a separate
; value namespace on the same DISKOP_OP cell. fatprim (index 12) and dirverb
; (index 13) are never in flight at once (one subrom_call reaches exactly one
; tenant), so 0/1 here are dirverb-local and do not alias fatprim's
; READ_SECTOR/WRITE_SECTOR.
DISKOP_SEL_KILL                 equ 0   ; dirverb: KILL's fat_delete loop
DISKOP_SEL_NAME_STAMP           equ 1   ; dirverb: NAME's read+overwrite+write
; The directory LISTING (docs/spec-basic-lfiles.md §2/§3). These two are not only a
; selector: the same cell picks the tenant's SINK (CHPUT vs LPTOUT, df_out) and its
; LAYOUT (packed rows vs one entry per line, df_emit/df_end), so nothing may write
; DISKOP_OP between the head's store and the tenant's return.
DISKOP_SEL_FILES                equ 2   ; dirverb: FILES  -> screen, packed rows
DISKOP_SEL_LFILES               equ 3   ; dirverb: LFILES -> printer, one per line
DISKOP_SEL_DSKO                 equ 4   ; dirverb: DSKO$ -- (DSKBUF_PTR) -> sector FWR_DIRSEC
DISKOP_SEL_DSKI                 equ 5   ; dirverb: DSKI$ -- sector FWR_DIRSEC -> (DSKBUF_PTR)
DISKOP_SEL_COPYSTASH            equ 6   ; dirverb: COPY's first half -- DISK_FCB_NAME -> COPY_SRC
DISKOP_SEL_COPY                 equ 7   ; dirverb: COPY's body -- COPY_SRC -> DISK_FCB_NAME, sector by sector

; --- Line-editor tenant ABI (SUBROM_IDX_LINEEDIT, docs/spec-eviction-g4-
; space.md §4, carve #2): reuses the SAME DISKOP_OP/DISKOP_STATUS RAM cells,
; ANOTHER separate value namespace (fatprim/dirverb/audio/lineedit are never
; in flight at once -- one subrom_call reaches exactly one tenant), aliased
; under line-editor-local names for readability at the call sites.
; LE_OP (the LE_OP_* selector) rides in register C: le_call_op / relink load it,
; the tenant's le_dispatch reads it.
; LE_STATUS: tenant -> main. An ERR CODE; the ops read it differently because 1
; was never a BASIC error number: (docs/spec-basic-delete.md §4)
;   LE_OP_STORE    0 = ok, 1 = out of memory -> the resident head's own `ld a,7`
;   LE_OP_DELRANGE 0 = ok, else the ERR CODE ITSELF (2 = R-D6 trailing junk,
;                  5 = R-D2/R-D4 illegal function call) -> `jp raise_error`
;   LE_OP_LSTRANGE 0 = ok, else the ERR CODE ITSELF -- only ever 2 (R-LS6). LIST
;                  has no range error: a high end naming no stored line, a reversed
;                  range and a range past the program all list nothing
;                  (docs/listrange-msx1-characterization.md §5.1), where DELETE
;                  raises 5.
; The delrange head can therefore raise without a second table or compare.
; LE_OP_RELINK never fails and does not touch the cell.
LE_STATUS       equ     DISKOP_STATUS
LE_OP_STORE             equ 0   ; lineedit: process SL_NUM/SL_TOK (store or delete)
LE_OP_RELINK            equ 1   ; lineedit: relink-only (cload.asm's own call sites)
LE_OP_DELRANGE          equ 2   ; lineedit: DELETE <lo>-<hi> -- parse SL_TOK, then
                                ; unlink every line in [SL_DELLO, SL_DELHI]
LE_OP_LSTRANGE          equ 3   ; lineedit: LIST <lo>-<hi> -- parse only.
                                ; Fills LST_LO/LST_HI from LST_PTR and returns; the
                                ; walk stays resident, because it prints through
                                ; main page-1 pchar and CALSLTs the page-0
                                ; detokeniser, neither reachable from a page-1
                                ; tenant (spec-basic-listrange.md §3.1).
                                ; Status: 0 = ok, 2 = R-LS6 trailing junk.
; --- D-EDITVERB (docs/spec-basic-editverb.md) -------------------------------
; LLIST shares LIST's parse: all twenty range shapes answer identically under
; LLIST (R-LL2/R-LL3), so op 4 routes to the same tenant body; it exists only so
; the resident head knows which verb it ran and can choose the sink (the head
; pushes the verb across the call, so the sink costs no cells).
LE_OP_LLSTRANGE         equ 4   ; lineedit: LLIST <lo>-<hi> -- le_lstrange verbatim
; RENUM. Op 5 parses, validates and runs the reference pass; it returns
; LE_STATUS = 1 with RN_TGT/RN_LINE set for each dangling reference (R-RN9: one
; message per reference, and `1 ON 1 GOTO 77,88` emits two from one line), because
; the message must be printed by the head: `Undefined line` renders through main
; page-1 print_msg/list_num, which a page-1 tenant cannot reach.
; Op 6 resumes that walk at RN_PTR. Status: 0 = done, 1 = report and re-enter,
; else the ERR CODE ITSELF (2 = R-RN14/R-RN15, 5 = R-RN11/R-RN12/R-RN13).
LE_OP_RENUM             equ 5   ; lineedit: RENUM [<new>][,[<old>][,<inc>]]
LE_OP_RENUM_NEXT        equ 6   ; lineedit: resume the reference pass at RN_PTR
; AUTO parses its argument here and runs its modal loop in main (the mirror of
; LIST's split): the loop drives read_line/dispatch_line/CHPUT, all main page 1.
LE_OP_AUTO              equ 7   ; lineedit: AUTO [<start>][,<inc>] -- PARSE ONLY
; DELETE's two range ends and its statement cursor ride the same three cells
; store_line marshals: a second value namespace on them, like LE_OP on DISKOP_OP.
; They do not overlap: every reader of SL_NUM / SL_SIZE / SL_TOK is on the
; LE_OP_STORE path (le_store itself, prog_find_del (SL_NUM) and open_gap
; (SL_SIZE)); delete_at reads only SL_SLOT + PRGEND; relink_body reads neither.
; One subrom_call reaches exactly one LE_OP, so a store and a delrange are never
; in flight together. SL_SLOT is not aliased: le_delrange's walk hands it to
; delete_at for its real store_line meaning.
SL_DELLO        equ     SL_NUM          ; DELETE: low end of the range (2)
SL_DELHI        equ     SL_SIZE         ; DELETE: high end of the range (2)
SL_DELPTR       equ     SL_TOK          ; DELETE: the statement cursor, on the token

; LIST <range> is a third namespace on the same three cells. DELETE's range dies
; inside one subrom_call; LIST's must survive the whole list_walk, which CALSLTs
; the page-0 detokeniser per line and, reached from ascii_save / cas_ascii_save,
; runs the FAT12 disk writer or the cassette block writer. So the question is
; whether anything on any of those paths touches these cells:
;
;   grep -rn 'SL_NUM\|SL_SIZE\|SL_TOK\|SL_SLOT\|SL_DEL' basic/*.asm sub/*.asm
;
; finds readers only in basic/program.asm (store_line, ex_delete), sub/lineedit.asm
; (le_store, le_delrange, prog_find_del, delete_at, open_gap) and sub/pgmedit.asm
; (pe_delete writes SL_DELPTR). No detok, save, FAT or cassette path appears, and
; one subrom_call reaches exactly one LE_OP, so a store, a delrange and a listrange
; are never in flight together.
LST_LO          equ     SL_NUM          ; LIST: low end of the range (2)
LST_HI          equ     SL_SIZE         ; LIST: high end of the range (2)
LST_PTR         equ     SL_TOK          ; LIST: the statement cursor, on the token

; --- D-EDITVERB: RENUM's namespace ------------------------------------------
; The two report cells are a fourth value namespace on SL_NUM/SL_SIZE, on the same
; argument as DELETE and LIST above.
RN_TGT          equ     SL_NUM          ; RENUM: the UNDEFINED target being reported (2)
RN_LINE         equ     SL_SIZE         ; RENUM: the OLD number of the line it is in --
                                        ; the message says `in 1`, not `in 10` (2)
; The other four may not be aliases: they are live across the report/re-enter round
; trip (LE_OP_RENUM -> the head prints `Undefined line N in M` -> LE_OP_RENUM_NEXT),
; and the head runs print_msg + list_num in between (list_num formats into NUMBUF
; via ln_div_entry; print_msg walks the message pool). The DELETE and LIST heads
; make no such call, because those verbs report nothing and re-enter nothing.
; They are homed in the $EA30 window documented as free, not in the $E00x gap
; below CURPTR: $E000 is the demo blob's "JONG" marker / POKE test target, and a
; 2-byte cell at $E00F would run over ERRMARK at $E010.
RN_PTR          equ     $F5E4           ; RENUM: the reference-pass cursor (2)
RN_NEW          equ     $F6AB           ; RENUM: first new line number (2)
                                  ; the reference's AUTLIN (shared with AUTO's AU_NUM)
RN_OLD          equ     $F5E6           ; RENUM: old line to start renumbering at (2)
RN_INC          equ     $F6AD           ; RENUM: increment (2)
                                  ; the reference's AUTINC (shared with AUTO's AU_INC)
; AUTO's two values, a fifth namespace on RENUM's own cells: an AUTO session and a
; RENUM cannot be in flight together (each ends the line and the program on its
; way out).
AU_NUM          equ     RN_NEW          ; AUTO: the line number being prompted (2)
AU_INC          equ     RN_INC          ; AUTO: the increment (2)
; A sixth tenant of these cells: the one-shot USR result cache. A USR met by a
; STRING probe runs its routine there (str_usr); a NUMBER result is parked for the
; numeric re-parse of the same cursor, which must not run the routine again. Idle
; between a decline and that re-parse: RENUM reads numbers with ldr_num, never
; eval, and AUTO / RENUM both write their defaults on entry. Key = the cursor AT
; the USR token; its HIGH byte is kept < $80 while idle (no text cursor is that
; low): `repl` and raise_error clear it, and so does every hit.
USRC_KEY        equ     RN_NEW          ; USR cache: cursor at the token (2)
USRC_AFTER      equ     RN_INC          ; USR cache: cursor after `USR(...)` (2)
TKDCOUNT        equ     $F7FF   ; classification digit count = D, saturating (1)
USRC_TYPE       equ     TKDCOUNT        ; USR cache: the result's type 2/4/8 (1)
; read_line's mode flag. 0 = block in CHGET (the REPL); 1 = poll CHSNS and BREAKX
; (an AUTO session), because Ctrl-STOP is not a character and can never arrive
; through CHGET. Cleared at the top of `repl`, so a line that ERRORS out of an AUTO
; session cannot leave the prompt polling.
RL_AUTO         equ     $F732           ; read_line: 1 = AUTO's polling mode (1)

; --- D-LPTVERB: the printer column ------------------------------------------
; LPOS(n)'s source, and LPRINT's flush condition. 0-based: 0 = the printer head
; is at the start of a line.
;
; Maintained in the sink (pch_lpt), not the statement: `LPRINT TAB(10);` leaves LPOS
; reading 10, and that padding is emitted through pchar by the PRINT item loop, so
; a counter incremented in the statement head would read 0 there. It is not CSRX:
; on a fresh machine the screen column and the printer column are both 0.
;
; Zeroed on CR ($0D). A lone LF is unmeasured: LF is simply not counted as an
; advance here (zero-on-CR-only and zero-on-CR-or-LF agree after CR/LF).
; LPTPOS is the reference's cell (C-BIOS's LPTOUT zeroes it on an abort, as the reference).
LPTPOS          equ     $F415           ; printer head column, 0-based (1)
PRTFLG          equ     $F416           ; the published "output to the printer" flag: OUTDO
                                        ; reads it; zerobas's own LPRINT uses
                                        ; PRDEST / PRDEV and leaves it 0

; --- Cassette name-match/skip tenant ABI (SUBROM_IDX_CASMATCH, docs/spec-
; eviction-g5-space.md): reuses the SAME DISKOP_STATUS RAM cell, ANOTHER
; separate value namespace (fatprim/dirverb/audio/lineedit/casmatch are never
; in flight at once -- one subrom_call reaches exactly one tenant). No selector
; cell: casmatch_tenant has exactly one entry point (cas_open_match).
CM_STATUS       equ     DISKOP_STATUS   ; tenant -> main: 0 = matched (-> CF
                                        ; clear) / 1 = not found or tape error
                                        ; (-> CF set); converted back to CF by
                                        ; the resident cas_open_match shim.

; --- 8.3-FCB-name builder tenant ABI (SUBROM_IDX_FCBNAME, docs/spec-basic-
; interrupt-traps.md §10.4): the build_83_name tenant (sub/fcbname.asm).
; build_83_name takes HL in and returns HL (advanced) + CF; subrom_call clobbers
; every register and forces CF=0 on return, so both outputs ride through RAM.
; BN_PTR carries the source pointer to the tenant AND the advanced pointer back;
; BN_STAT carries the reject flag back (0 = ok / 1 = reject, `rra`'d to CF by the
; resident shim). Both alias the fatprim DISKOP_HL/DISKOP_STATUS cells: the
; FCB-name build runs entirely in the disk-verb PARSE phase, strictly before any
; fat_io_* primitive, so those cells are dead here.
BN_PTR          equ     DISKOP_HL       ; main <-> tenant: filename ptr (in) /
                                        ; advanced ptr = closing '"' (out) (2)
BN_STAT         equ     DISKOP_STATUS   ; tenant -> main: 0 ok / 1 reject (-> CF) (1)

; --- Audio: PLAY work area + queue packet format (audio Slice 2a) -----------
; docs/spec-basic-audio-play-slice2a.md. The program-visible cells are the
; standard MSX music work area at their MSX2-Technical-Handbook addresses (a
; published-contract layout, also reserved by C-BIOS, which inits QUETAB at boot
; but never drains it). A program that PEEKs MUSICF / QUETAB / a VCB sees
; reference-compatible values. The queue packet bytes are own-design.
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
VCB_STRIDE      equ     VCBB - VCBA         ; $25 = 37 B between voice blocks
; QUETAB per-voice ring descriptor field offsets (base = QUETAB + 6*voice):
QD_PUT          equ     0       ; put (write) position within the buffer
QD_GET          equ     1       ; get (read) position
QD_PUTBAK       equ     2       ; 1 = the voice is WAITING at an end
                                ; marker for the other voices (PLAY(n) reads 0)
QD_SIZE         equ     3       ; buffer size (128)
QD_ADDR         equ     4       ; buffer base address (VOICxQ), 2 B
QD_STRIDE       equ     6       ; bytes per descriptor
; VCB field offsets (MSX2-TH layout; base = VCBA/VCBB/VCBC): the parse state
; (persisted across PLAY statements) + the packet-source fields:
VCX_VCXLEN      equ     2       ; MCLLEN for this voice (marshalled string length)
VCX_VCXPTR      equ     3       ; MCLPTR for this voice (marshalled string ptr, 2 B)
VCX_ENVPER      equ     13      ; ENVPRX: envelope period (M command), 2 B
VCX_OCTAVE      equ     15      ; OCTAVX: current octave 1..8
VCX_NOTEL       equ     16      ; NOTELX: default note length 1..64
VCX_TEMPO       equ     17      ; TEMPOX: tempo 32..255
VCX_VOLUME      equ     18      ; VOLUMX: volume 0..15
VCX_ENVSH       equ     19      ; ENVLPX: envelope shape 0..15 ($10 bit = env mode on)
; Bytes 20-21 are unused: the player counts in the block's first word (offset 0),
; as the VG-8020 does (the word STRTMS sets to 1 counts down each frame).
; Own-design fields in the VCB's unused tail (37 B a voice, the reference's size).
; The parse is windowed: when a voice's ring is full the tenant stops, main waits a
; frame, and the next call re-parses the string from its start with the state
; restored from VCX_SNAP, skipping the VCX_DONE bytes already queued (X substrings
; nest on the stack, so a parse cannot be suspended in the middle; re-parsing is
; deterministic).
; Evidence: probes/bios/play_trace.py.
VCX_ENVDIRTY    equ     22      ; bit 0: an S or M since the last note; bit 1: an M
VCX_DONE        equ     23      ; bytes of this PLAY's string already queued, 2 B
VCX_SNAP        equ     25      ; +13..+19 and +22 at the PLAY's start, 8 B
VCX_WPUT        equ     33      ; the window's write position (published to QD_PUT)
VCX_CNT         equ     34      ; bytes this pass has generated so far, 2 B
VCX_ROOM        equ     36      ; free ring bytes left in this window
; H.TIMI ($FD9F) timer-interrupt hook: the seam play_service installs at boot (a
; JP; the hook is C9-free on our target so no chain). It is our entry into C-BIOS's
; $0038 ISR; play_service is main-ROM page-1 resident (reached by a near JP, mapped
; whenever the ISR fires -- page-1 tenants run DI, §4a) and does the MUSICF==0 fast-out.
; The two prompt hooks, as the VG-8020 calls them: H.READ once the prompt is
; printed, H.MAIN before every line is read. openMSX's tape autorun waits on both.
; Unclaimed (a bare RET) on all four machines.
; Evidence: scratchpad/autorun_cell_probe.out, scratchpad/autorun_order_probe.out.
H_READ          equ     $FF07   ; prompt printed ("Ok" / ZB)
H_STKE          equ     $FEDA   ; BASIC reset its stack (MSX2 TH hook list)
MEMSIZ          equ     $F672   ; MS-BASIC: top of string space = HIMEM - ((MAXF+1)*267 + 2), kept live (heap_cells) (2)
STKTOP          equ     $F674   ; MS-BASIC: top of BASIC's stack = MEMSIZ - POOLSIZE = the varceil, kept live (sh_ctl_reset) (2)
FILTAB          equ     $F860   ; MS-BASIC: file-table pointer = MEMSIZ + 2; its next word (NULBUF) FILTAB + 2*(MAXF+1) + 9, kept live (heap_cells) (4)
H_RUNC          equ     $FECB   ; BASIC clears its program state: NEW / a typed line / RUN / the cold start
H_MAIN          equ     $FF0C   ; about to read a line at command level
H_TIMI          equ     $FD9F   ; timer-interrupt hook, 5-byte inter-slot call area
; --- BASIC-extension hooks the DISK ROM claims (D-MKHOOK) -------------------
; docs/spec-basic-nodisk.md. On real MSX the main ROM owns the disk keywords' table
; and the disk ROM supplies their implementation through these, which is why a
; diskless machine tokenises `MKI$` and then answers Illegal function call.
; Unclaimed, the slot is C-BIOS's `ret` (its hook-area init $C9-fills
; $FD9A..$FFE7) and leaves CF as the caller set it, so "CF=0 -> no disk ROM" is a
; sound test.
H_DSKF          equ     $FE12   ; DSKF handler
H_MKI           equ     $FE30   ; MKI$ handler (disk/kernel-date.asm hk_mki)
H_MKS           equ     $FE35   ; MKS$ handler
H_MKD           equ     $FE3A   ; MKD$ handler
H_CVI           equ     $FE3F   ; CVI handler
H_CVS           equ     $FE44   ; CVS handler
H_CVD           equ     $FE49   ; CVD handler
H_NAME          equ     $FDF9   ; NAME handler
H_KILL          equ     $FDFE   ; KILL handler
; field.asm's three verbs; addresses measured on the CF-3300 by un-claiming each
; cell and seeing which verb starts answering ERR 5 (consecutive, 5 apart).
; Evidence: scratchpad/hookid_probe.py.
H_LSET          equ     $FE21   ; LSET handler
H_RSET          equ     $FE26   ; RSET handler
H_FIELD         equ     $FE2B   ; FIELD handler
H_FILE          equ     $FE7B
; GET / PUT's record I/O. $FE80 is the cell the CF-3300's disk ROM claims and its
; main ROM enters once per GET / PUT, after its own "File not OPEN" check. Our
; contract: A = 0 GET / 1 PUT, C = the channel, FN_RESUME = the cursor past `#n`;
; the handler (disk/kernel-chanrand.asm hk_dget) parses `,r` itself, as there.
; Evidence: scratchpad/getputhook_run.out.
H_DGET          equ     $FE80   ; GET / PUT handler
; CALL FORMAT's cell (H.FORM in the MSX2 TH hook table; one of the 35 cells the
; CF-3300's disk ROM claims, docs/spec-basic-nodisk.md §5.2). Main's do_format
; gates on DISKSLOT_OK, then crosses here through chan_gate_bare; disk/kernel-
; basent.asm's hk_format runs the geometry menu and the sub-ROM dispatch.
H_FORM          equ     $FFAC   ; CALL FORMAT handler
H_SYST          equ     $FDF4   ; CALL SYSTEM handler: see disk/equates.inc

; --- H_FOPEN / FOPEN_SEL: see disk/equates.inc for the full rationale --------
; The hook is the cell the reference uses, and $FE5D is the one every file-opening
; verb arrives at (OPEN, MERGE, LOAD). Main's side of the contract: write
; FOPEN_SEL, call the cell through chan_probe, dispatch on A. CF=0 back means no
; disk ROM claimed it.
H_FOPEN         equ     $FE5D
FOPEN_SEL       equ     DISKOP_OP   ; aliased; mutual exclusion argued in
                                    ; disk/equates.inc's block
; The FOPEN_SEL values are outside every DISKOP_SEL_* range (fatprim 0..24), so an
; idle cell can never read as one of these requests. This block is duplicated in
; disk/equates.inc and the two must agree; they are values, not addresses, so
; nothing generated keeps them in step.
FOPEN_SEL_SAVE  equ     $53         ; tokenised SAVE
FOPEN_SEL_AOPEN equ     $41         ; open an ASCII program file -- MERGE and ASCII
                                    ; LOAD alike
FOPEN_SEL_GETB  equ     $47         ; hand back ONE byte of it
FOPEN_SEL_LOAD  equ     $4C         ; NOT 0: 0 is a live DISKOP_OP value and
                                    ; $FE5D is reached on paths that are not
                                    ; ours -- see disk/equates.inc
FOPEN_SEL_OCHK  equ     $4F         ; is DISK_FCB_NAME already open on
                                    ; a channel? (OPEN's 54)
FOPEN_SEL_MAKE  equ     $4D         ; OPEN FOR OUTPUT -- create DISK_FCB_NAME
                                    ; as the live channel's FCB (disk.rom hk_fmake)
                                    ; -- or, with NO channel live, SAVE"name",A's
                                    ; file (hk_asav)
FOPEN_SEL_APND  equ     $50         ; OPEN FOR APPEND (hk_fapp)
FOPEN_SEL_RAND  equ     $52         ; OPEN ... AS #n with no FOR -- RANDOM
                                    ; (disk.rom hk_frnd)
FOPEN_SEL_INP   equ     $49         ; OPEN FOR INPUT (disk.rom hk_finp) --
                                    ; the file must exist: 53 after the crossing,
                                    ; as the CF-3300 raises it after $FE5D
FOPEN_SEL_AUTO  equ     $58         ; AUTOEXEC.BAS's cold-start probe
                                    ; (disk.rom hk_auto); status 0 = load and RUN it
FOPEN_SEL_BSAVE equ     $42         ; BSAVE to disk (disk.rom hk_dpbsave) -- the
                                    ; header + data
FOPEN_SEL_BLOAD equ     $5A         ; BLOAD from disk (disk.rom hk_dpbload) --
                                    ; header, offset, data / `,S`. ALSO a BL_STAT
                                    ; value: the sub-ROM tenant's "a disk file,
                                    ; DISK_FCB_NAME is built" (basic/bload.asm);
                                    ; 90 is no MSX error code, so the tenant
                                    ; never files it
; The INPUT side's byte cell. The CF-3300's main ROM enters $FE8A once per byte an
; INPUT# / LINE INPUT# / INPUT$ reads, and EOF / the numeric item / INPUT$ each add
; a cell of their own there ($FEA3 / $FEAD / $FE8F). Ours is one cell with the
; operation in A -- 0 a byte (FCH_RDMODE 2 = INPUT$, raw), 2 EOF()'s test, 4 one
; numeric INPUT # item into STRSCR -- so that one crossing helper (input.asm
; din_call) serves all three. Ops 6 LOF / 8 LOC serve a disk channel in any mode
; (out DE:HL = the FCB's value; the CF-3300's $FE9E / $FE99). Out: A = the byte,
; CF = the end. Claimed only by disk.rom; a diskless machine cannot open a disk
; file, so it never enters it.
; Evidence: scratchpad/s10c_hook_run.out.
H_CHIN          equ     $FE8A   ; an INPUT channel's byte / EOF / numeric item; LOF / LOC (disk.rom hk_chin)
; The per-byte and per-CLOSE channel cells (the CF-3300 enters $FE85 once a byte
; for PRINT#, $FE62 once for CLOSE). Our contract: A = the byte, the live channel
; is FCH_ACTIVE; claimed only by disk.rom, so a diskless machine never calls them.
H_CHOUT         equ     $FE85
H_CHCLOSE       equ     $FE62   ; CLOSE of an OUTPUT channel / SAVE ,A's end (disk.rom hk_chclose)
H_DSKO          equ     $FDEF   ; DSKO$ handler -- the CF-3300 claims $FDEF and does
                                ; NOT claim $FDF4 (un-claiming $FDEF on it flips
                                ; `DSKO$ 0,0` from ERR 70 to ERR 5; un-claiming
                                ; $FDF4 changes nothing; disk/docs/expansion-protocol.md
                                ; section 2). Our disk ROM claims whatever this equate
                                ; says, so a wrong address would read `ok` on every
                                ; nodisk side yet leave a foreign disk ROM's DSKO$
                                ; consulting an unclaimed cell.
                                ; The other six verb hooks were verified the same way:
                                ; FILE $FE7B, KILL $FDFE, NAME $FDF9, COPY $FE08,
                                ; DSKI $FE17, DSKF $FE12.
H_DSKI          equ     $FE17   ; DSKI$ handler
H_COPY          equ     $FE08   ; COPY handler (the standard slot)
; H_ERRP: the errmsg tenant offers a code it does not host to this cell with A = ERR;
; the disk ROM claims it and prints the disk codes (68..70) it hosts, CF=1 when it did.
H_ERRP          equ     $FEFD   ; error-print hook
H_ERRO          equ     $FFB1   ; PUBLISHED error hook: called on EVERY
                                ; error, before ERR is stored, with E = the code; the code
                                ; is RE-READ from E afterwards, so a hook may rewrite it.
                                ; RET by default.
; --- the KEY-trap fn-key hook (interrupt-traps T3, docs/spec-traps-t3-key.md §4) ---
; Not a standard MSX hook: it is added by our C-BIOS patch
; (cbios-repack/key-trap-hook.patch) because no published hook can see the current
; frame's KEYBUF insertion -- both H.KEYI and H.TIMI run before the keyboard scan,
; and no post-scan seam exists with a program running (spec §4.1).
; $FFCF sits just past H.BEXT ($FFCA..$FFCE), the highest hook C-BIOS defines, and
; inside the span C-BIOS $C9-fills at boot ($FD9A..$FFE7). So the slot needs no
; initialisation of ours and defaults to `ret` with CF undisturbed; an unpatched or
; non-BASIC boot is unaffected. The span has no standard hook meaning and nothing
; else in zerobas claims it.
; NEWKEY ($FBE5): the published MSX key-matrix work area, 11 rows, ACTIVE LOW
; (0 = pressed; C-BIOS seeds it $FF at boot). zkey_hook reads row 6 bit 0 = SHIFT
; to fold F1-F5 into F6-F10; C-BIOS does not fold it itself.
; Evidence: scratchpad/herro2_run.out.
NEWKEY          equ     $FBE5   ; key matrix snapshot, 11 B (row 6 bit 0 = SHIFT)
; INTFLG / BASROM -- published work-area cells ISCNTC reads.
; INTFLG is a latch the keyboard interrupt sets, on both machines: 4 = STOP, 3 =
; CTRL-STOP, still set ten frames after the release.
; Evidence: scratchpad/intflg_isr_run6.out.
INTFLG          equ     $FC9B   ; STOP / CTRL-STOP latch (1)
OLDKEY          equ     $FBDA   ; the key matrix as of the last scan, 11 B, active low (1)
PUTPNT          equ     $F3F8   ; the key buffer's put pointer (2)
GETPNT          equ     $F3FA   ; the key buffer's get pointer (2)
; CBIOS_BREAKX / CBIOS_CLS / CBIOS_GICINI / CBIOS_TUPC / CBIOS_TDOWNC / CBIOS_NSETCX: the C-BIOS bodies BASIC calls,
; GENERATED from the repacked C-BIOS's symbol table (tools/gen_cbios_abi.py, `make cbios-abi-check`)
                include "basic/cbios-abi.inc"
BASROM          equ     $FBB1   ; != 0: a protected ROM BASIC, not breakable (1)
; PLAY parse defaults (cold-boot seed; TEMPOX==0 is the "not seeded" sentinel,
; reliable because C-BIOS zeroes $F380.. at boot):
PLAY_DEF_OCTAVE equ     4
PLAY_DEF_NOTEL  equ     4
PLAY_DEF_TEMPO  equ     120
PLAY_DEF_VOLUME equ     8
; Marshalling: audio and disk are never in flight together (a PLAY does no disk
; I/O, one subrom_call reaches one tenant), so audio reuses the DISKOP cells --
; the same "separate namespace, same cell" as fatprim vs dirverb above.
AUDIO_VMASK     equ     $FB35       ; $FB35 main->tenant: voices-present bitmask
                                ; PRSCNT, the reference's PLAY parse status -- the same statement's job
AUDIO_STATUS    equ     DISKOP_STATUS   ; $FCAE tenant->main: 0 ok / nonzero ERR code
; play_parse_tenant parse scratch -- transient, dead outside a PLAY parse. Reuses
; the DISKOP result cells ($E9FD-FF, audio/disk never concurrent) + the unused
; QUEBAK putback area ($F971-F974) in the music work area. The persistent per-voice
; state (octave/length/tempo/...) lives in the VCBs; the source cursor rides HL and
; the byte count B during a voice parse.
PLY_NUMOVF      equ     $F82C        ; $F82C (1): pt_number 16-bit overflow latch
                                ; a literal, not an alias of the DISK-ONLY DISKOP_A, which
                                ; would hide this diskless user from A17
; A wrapped number literal must reject, not alias into range.
PLY_LASTDUR     equ     $F971           ; QUEBAK+0 (2): saved write pointer across pt_length
PLY_PKMODE      equ     $F973           ; QUEBAK+2 (1): pt_put writes (1) or skips (0) the
                                        ; current packet -- the windowed parse
; Queue packets: the VG-8020's format, so a program that PUTQs the reference's
; packets and calls STRTMS plays (read from the VG-8020's rings after a PLAY; work-area RAM, black-box). The
; voice queue is a 128-byte RING (QUETAB put/get, QD_SIZE 127 as on the VG-8020).
; Durations are interrupt ticks.
;   NOTE  [n << 5 | dur 12..8] [dur 7..0] [vol] ([M hi] [M lo]) [tone hi] [tone lo]
;         n = 3, or 5 with M; vol = $80 | $40 (the M bytes follow) | $10 (envelope
;         mode, the low nibble the shape) | else the volume. M is sent on the first
;         note after its VALUE changed.
;   REST  [$20 | dur 12..8] [dur 7..0] [$80]
;   END   [$FF]  -- one per PLAY per voice, where the voices sync
; The servicer writes R13 = the whole vol byte on every envelope note (the envelope
; restarts), before R11 / R12.
; Evidence: scratchpad/psgenv_run.out.
PK_REST         equ     $20             ; byte 0 of a rest (n = 1)
PK_NOTE3        equ     $60             ; byte 0 of a note without M (n = 3)
PK_END          equ     $FF
PLAY_MORE       equ     $FE     ; AUDIO_STATUS: a voice's ring is full -- main waits a
                                ; frame and calls the tenant again (the next window)

; --- Phase 2: MAXFILES per-channel context blocks --------------------------
; A channel's disk-engine state lives in disk.rom's DSK_ENGTAB row (below); no
; channel's state lives in the FCH_STATE0..(+FCH_STATESZ) span any more. OUTPUT /
; APPEND, RANDOM and INPUT each keep an MSX-DOS FCB in the channel's DSK_ENGTAB row,
; owned by disk.rom, and LOF / LOC ask disk.rom. FCH_STATESZ survives as the row's
; size, the stride every ROM derives the row from. The span ($E9C9..$E9FA) holds
; main's own FAT scratch (shared, not per channel); no code in main or sub names a
; cell of it. The mount geometry proper (FAT_SECPERCLUS..FAT_FIRSTDATA at
; $E9C0..$E9C8) sits below it and is shared (correct for a single drive: every
; fat_mount re-derives it identically).
; A context block is just the 9-byte FCB header and the record, no data-buffer
; save copy: the reference charges 267 B per channel (less than one sector), so it
; treats the shared sector buffer as a cache (docs/chancost-cf3300-characterization.md).
;
; The file table is MS-BASIC's file area: FILTAB = MEMSIZ + 2 =
; min(HIMEM,TXTCEIL) - (MAXF+1)*267, above the string pool (sub/strheap.asm
; strheap_memsiz). It is derived, never stored: the arithmetic lives sub-side
; (sub/strheap.asm strheap_varceil / op 18), so `CLEAR n`, `CLEAR ,himem` and
; `MAXFILES=n` are all picked up by the next derivation.
FCH_CEIL        equ     15      ; the reference's MEASURED ceiling (exactly 15)
; The record must travel with the channel: basic/field.asm relies on a field's
; bytes living in the channel's context. fat_restage_channel handles mode 1 (INPUT)
; and 2 (OUTPUT) and returns for everything else, and fat_detach_channel flushes
; only mode 2, so a RANDOM channel is outside both; without the record in the block,
; `F$` on #1 returned #2's record and `LSET F$` + `PUT #1` wrote #2's bytes into
; #1's FILE.
; The cost is the reference's own: both references charge exactly -267 B per
; channel at every MAXFILES step (the VG-8020 even when diskless), reserved up
; front and not sized by LEN=. OPEN adds only 11 B. 267 = 256 + 11.
FCH_RECMAX      equ     256     ; the largest record (the OPEN LEN= domain is 1..256)
; The block is the reference's shape: a 9-byte header and the 256-byte record, 265 B (docs/spec-fcbshape.md §7)
; (the `VARPTR(#n+1) - VARPTR(#n)` stride both references measure); MAXFILES
; charges 267 a channel (the 2 extra bytes are the FILTAB word the references keep
; per channel; zerobas reserves them above the blocks, contents not yet kept).
FCH_HDRSZ       equ     9       ; the FCB header: mode +0, device +4, position +6
FCH_BLKSZ       equ     FCH_HDRSZ + FCH_RECMAX      ; 265: the block, and the stride
FCH_CTXSZ       equ     FCH_BLKSZ + 2               ; 267: what MAXFILES charges
; DSK_ENGTAB -- a DISK channel's engine state (the FCH_STATE0 span), one row per
; channel number, row 0 unused: a fixed table in the disk work area, the reference's
; shape. A diskless machine never touches it: no disk channel can exist there. The
; disk ROM sets HIMEM to the CF-3300's $DE77 (DISK_HIMEM, disk/equates.inc), below
; the table, which stays reserved; the RAM between is reserved too, as the
; reference's work area.
; --- Phase 2c slice 1: random-access FIELD table + fielded-read scratch -----
; A FIELDed string variable's own [len][ptr] descriptor points into the channel's record
; buffer (block+9+offset): FIELD writes the descriptor, a read is an ordinary variable
; read, and LSET / RSET write through it in place. No side table or read scratch is
; needed; only FLD_END remains. (PROVENANCE.md §random-access records)
; Evidence: scratchpad/clearmax_run.out, scratchpad/fieldram_run.out.
FLD_END         equ     $F019   ; DISK-ONLY: FIELD: the end of the channel's record, block+9+reclen -- ERR 50's bound (2)
; --- Phase 2c slice 2: GET/PUT random-record I/O scratch -------------------
; Transient scratch for one GET/PUT statement (one runs at a time, so it is not
; per-channel). The disk-position walk keeps its loop state here because
; read_sector/CALSLT clobber every register. Only disk.rom's record engine (hk_dget)
; uses these, through the generated disk/basic-resident-abi.inc; they are declared here
; so the RAM map has one owner.
GP_SEC          equ     $F07B   ; DISK-ONLY: file logical-sector index of the record (2)
GP_WITHIN       equ     $F07D   ; DISK-ONLY: byte offset of the record within its sector (0/256, 2) (2 B)
GP_CLUS         equ     $F07F   ; DISK-ONLY: current cluster during the chain walk (2)
GP_CLIDX        equ     $F081   ; DISK-ONLY: cluster steps still to walk (2)
GP_SECINCL      equ     $F083   ; DISK-ONLY: sector index within the final cluster (1)
GP_PHYS         equ     $F084   ; DISK-ONLY: resolved absolute physical sector (2)
GP_FLAGS        equ     $F088   ; DISK-ONLY: bit0 = extend (PUT allocates; GET does not) (1)
; --- PRINT USING formatted-output scratch (Phase 2) ------------------------
; Transient (dead outside one PRINT USING statement). The PU_* cells in BUFTX are
; statement-exclusive scratch.
; The format string is read in place, not copied. PU_FMTD names its [len][ptr]
; descriptor and is re-read at every use, because the GC moves heap bodies while the
; values are evaluated: it is either PU_FDESC (a copy, when the body lies below the
; heap -- a program literal -- and cannot move) or an owned temp-stack entry that the GC
; keeps current and only the next statement pops. Set by basic/printusing.asm pu_hold_fmt.
; Evidence: scratchpad/pulong_probe.out.
PU_FMTD         equ     $F66A   ; -> the format's [len][ptr] descriptor (2)
PU_FDESC        equ     BUFTX   ; [len][ptr] copy for a format that cannot move (3)
; FREE-RAM $F023..$F03C  PU_FMT's tail, given up by D-PULONG (2026-10-14)
PU_FMTLEN       equ     BUFTX + 5   ; live format length (1)
PU_POS          equ     BUFTX + 6   ; current scan index into the format (1)
PU_W            equ     BUFTX + 7   ; current field width (1)
PU_TYPE         equ     BUFTX + 8   ; field type: 0 num #, 1 str &, 2 str !, 3 str \..\ (1)
                                ; bit2 = the floating `$`, a modifier on the numeric type rather than a
                                ; type of its own. It lives here because PU_FLAGS is full (bit0
                                ; trailing separator, bit1 wrapped, bit2 `**`, bits3-5 the sign
                                ; specifier, bit6 `.`, bit7 `,` and the exponent form) while the four
                                ; type values need only bits 0-1. Every reader must therefore mask:
                                ; `and $03` for the type, `and $04` for the flag.
PU_FLAGS        equ     BUFTX + 9   ; bit0 = trailing separator (suppress NL); bit1 = wrapped (1)
PU_WP           equ     BUFTX + 3   ; pu_fmt_int scratch write pointer (2) -- ALIASED by
                                ; PU_COMMAS / PU_DEC below
; PU_COMMAS and PU_DEC alias PU_WP, which is safe because pu_fmt_int runs only when
; PU_FLAGS bits 6/7 are both clear, while these two cells are written only by the
; scanner branches that set those bits. A field is scanned and then rendered before
; the next one is scanned, so a later plain `#` field cannot reach back into an earlier
; `##.##` field's count.
; PRINT USING renders into its own buffers, not NUMBUF: NUMBUF is only eight bytes and
; shared with print.asm / list.asm / str-engine.asm, while a rendered number with commas
; or an exponent runs to thirteen with its terminator and would reach PRDEST and PRDEV,
; which are live across the render (PRINT# USING reads PRDEST to choose its sink).
; PU_NUM and PU_DIG are live at the same time, and while the field is built in the
; render window (DB_WIN). (docs/spec-basic-pufloat.md §14)
PU_NUM          equ     $F756   ; PRINT USING numeric render buffer, 0-terminated (32 B)
PU_DIG          equ     $F776   ; flt_fmt's significant digits, point removed (32 B)
PU_COMMAS       equ     BUFTX + 3   ; PRINT USING `,`: commas to insert (D-PUCOMMA) (1)
PU_DEC          equ     BUFTX + 4   ; PRINT USING `.`: decimal places requested (D-PUDOT) (1)
; --- Phase 2c: random-record LEN= (OPEN..AS #n LEN=r) ----------------------
; The random record length, per channel. FCH_RECLENS is a per-channel word array
; [0..FCH_CEIL] (a channel opened without LEN= defaults to 256); GP_RECLEN is the active
; channel's value, loaded from FCH_RECLENS[FCH_ACTIVE] at the start of each GET/PUT
; record calc. The length is parsed and validated at OPEN (basic/files.asm).
FCH_RECLENS     equ     $EFA7   ; DISK-ONLY: 32 B ($EFA7..$EFC6)
GP_RECNO        equ     $EFCB   ; DISK-ONLY: 4 B ($EFCB..$EFCE): GET / PUT's record number,
                                ; 1-based, 32 bits (the CF-3300's record is 1 .. 2^32-1).
                                ; Written by disk.rom's rnd_parse / hk_dget, read nowhere else.
GP_RECLEN       equ     $F09A   ; DISK-ONLY: active channel's record length (word), loaded per calc
OO_RECLEN_CHAN  equ     WSTX   ; OPEN scratch: channel # stashed across the LEN= eval (1)
                                ; set after the name's terminator, held across LEN=
FILES_HASPAT    equ     $F09D   ; DISK-ONLY: FILES: 1 = a filespec pattern is in DISK_FCB_NAME (1)
; --- Tier-3 cassette name-matching (CLOAD"name" / LOAD"CAS:name" / RUN"CAS:" /
; MERGE"CAS:"): tape/docs/spec-cas-tier3-cload.md Item A.
; Live only during a cassette program open (cas_open_match): the requested name, the
; name read from each candidate header, and the matched file-type id for the caller's
; dispatch. The compare is byte-exact and case-sensitive, as on the National_CF-3300
; (CLOAD"ABC" does not match a tape file "abc"). The names live in the published
; FILNAM / FILNM2 ($F866 / $F871, 11 B each), as on the VG-8020.
; Evidence: scratchpad/refwork_bload_probe.out.
CAS_WANT_ON     equ     $F86C   ; FILNAM+6; bit 0: 1 = match CAS_WANT, 0 = next file (bare form); bit 7: CLOAD = want $D3; bit 6: BLOAD = $D0; neither = $EA (1)
CAS_HDRNAME     equ     $F871   ; 6-char name read from the current tape header (6) -- FILNM2+0
CAS_HDRID       equ     $F877   ; file-type id byte read from the current header (1) -- FILNM2+6
; --- Tier-3 CLOAD? verify (Item B): compare a tokenised tape program against the
; in-memory program without mutating it; "Verify error" on any difference. With
; CAS_VERIFY=1 the tokenised reader compares each byte it would store against the
; in-memory program at CLPTR (which walks TXTBASE.. in lock-step, so it is the
; comparand cursor), setting the sticky CAS_VMIS on a difference. Tokenised ($D3)
; programs only.
CAS_VERIFY      equ     $F878   ; 1 = CLOAD? compare-mode (no store) (1) -- FILNM2+7
CAS_VMIS        equ     $F879   ; sticky: 1 = a verify mismatch was seen (1) -- FILNM2+8
; --- Cassette ASCII load 256-byte block buffer (cload.asm cal_getbyte) -------
; (The cassette ASCII block buffers are gone: tape I/O goes through the channel's own
; buffer, CAS_BUFP.) (docs/spec-cas-ascii-saveload.md §4)
; The control stack is one descending pool; frames are GOSUB_FRAME and FOR_FRAME bytes.
; The pool runs DOWN from CTLTOP -- strheap_varceil(), the same address the reference
; publishes as STKTOP -- and collides with the variable/array region at ARYEND+2, so the
; reachable depth responds to CLEAR and to HIMEM. (docs/spec-basic-trapsvc.md §11-§16)
;
;   [PRGEND+2 .. ARYEND+2)  variables + arrays, growing UP
;        [ the free gap ]
;                            control frames, growing DOWN   <- CSP
;   CTLTOP = strheap_varceil()
;   [varceil .. floor)      the MAXFILES channel table
;   [floor .. C)            the string pool          C = min(HIMEM,TXTMAX)
;
; FSP is the FOR run's floor, not an index. The FOR frames a `NEXT` may match are
; exactly [CSP, FSP) -- everything pushed since the last non-FOR frame. Both references
; refuse to match a `FOR` frame lying below a live GOSUB frame, and this reproduces that
; with no per-frame type tag and no walk. (docs/spec-basic-forvar.md §4.1/§4.6)
GSP             equ     $FC92   ; newest GOSUB frame's address; == CTLTOP if none (2)
FSP             equ     $FC94   ; the FOR run's FLOOR: FOR frames are [CSP,FSP) (2)
; A FOR frame is 25 B (the reference's size, docs/reference-stack-frames.md §2; docs/spec-basic-forfloat.md), laid out
;   [name1][name0][type] [limit: type + 8] [step: type + 8] [CURLINE:2] [body:2]
; A SLOT is what a factor leaves: FACTYP, then the int16 (type 2, 2 B used) or
; FAC's 8 bytes -- so NEXT runs `var + step` and `var : limit` through the
; evaluator's own combine_add / combine_cmp, int16 fast path and BCD alike.
FOR_FRAME       equ     25      ; FOR frame size, in bytes
SEQ_EOF         equ     $F707   ; seqio tenant -> main: 1 = the TAPE channel is at its end (1 B)
FOR_CUR         equ     BUFTX   ; scratch: a working copy of one FOR frame, and
                                ; also the key a NEXT parses into before it matches
                                ; (nx_have only writes it after the match, so the two uses cannot
                                ; collide). In BUFTX, statement-exclusive (FOR / NEXT);
                                ; FOR_LIM..FOR_SIGN follow. (25)
FOR_LIM         equ     FOR_CUR + 3     ; the limit slot [type][8] (9)
FOR_STEP        equ     FOR_CUR + 12    ; the step slot [type][8] (9)
FOR_LINE        equ     FOR_CUR + 21    ; CURLINE of the FOR (2)
FOR_BODY        equ     FOR_CUR + 23    ; the loop body's text pointer (2)
FOR_SIGN        equ     FOR_CUR + 25    ; NEXT's scratch: the step's sign byte (1)
CSP             equ     $FC8A   ; the pool's allocation frontier, descending (2)
; --- CTL_STACK_MARGIN: what the pool leaves for the MACHINE STACK ------------
; SP descends from the pool's frontier, so the frontier cannot be allowed down to CTLLIM:
; the next expression the evaluator parses would run below it and into the arrays.
; A language-visible constant: it is the difference between the GOSUB depth this reports
; and the depth the references report (4051 on the VG-8020, 3282 on the CF-3300, against
; ~26-32 KB of gap), so it costs about 130 frames out of several thousand. Sized against the
; deepest expression the battery drives -- `parennest` at 32 nested parentheses and
; 16 nested string functions -- with room to spare, because too small a reserve fails as
; silent memory corruption, not an error.
; STK_EVAL_RESERVE is the evaluator's reserve (basic/expr.asm stk_guard), a different
; quantity: it only has to hold what runs below a factor that already passed the guard
; (the deepest leaf and an interrupt), not a whole statement's stack under a frame push.
; Its safety floor is the deepest write below any passing test (76 B, in the string GC)
; plus 8. It is set to the VG-8020's absolute edge: right after an edge DIM, shapes such as
; `A%(X)=12345` and `PRINT"[";"OK";"]"` fit exactly where the VG-8020 fits them (never
; refuse what the VG-8020 completes), and a PRINT of numeric items is the residual slope.
; Gated to the byte by dimedge-acceptance rows eval-p4-* / eval-p5-*. (docs/spec-basic-deepexpr-guard.md §4)
; Evidence: scratchpad/deepctl_edge_probe.py, scratchpad/flatedge_probe.py, scratchpad/guardattr_probe.py,
;   scratchpad/stackcorrupt_run.out.
STK_EVAL_RESERVE equ   113    ; see stk_guard; checked by stackcorrupt's leaf rows
; CTL_FRAME_MARGIN: what a FRAME push (ctl_alloc, DEF FN's fn_frame) keeps free, a whole
; page so ctl_alloc's one-byte `cp high` is the whole test (sub/deffn.asm has a copy). It
; is above STK_EDGE_RESERVE for the statement stack under a frame; the evaluator's own
; guard covers expressions. On a trapped GOSUB / FOR overflow the pool is emptied, as on
; the VG-8020 (a RETURN in the handler is `RETURN without GOSUB`), so no frames stand
; while the handler evaluates.
; Evidence: scratchpad/leafdepth_run.out, scratchpad/poolexh_run.out.
CTL_FRAME_MARGIN equ   256
    IF low CTL_FRAME_MARGIN
                db      CTL_FRAME_MARGIN_MUST_BE_WHOLE_PAGES
    ENDIF
CTL_STACK_MARGIN equ    256    ; ctllim-acceptance is green at this size; a larger one costs GOSUB depth for nothing.
                               ; Its one user is the GC's sort-buffer headroom
                               ; (sub/strheap.asm); the three edges below use
                               ; STK_EDGE_RESERVE.
; --- STK_EDGE_RESERVE: what DIM, a new scalar and the line store leave ---------
; The variable region and the program text may grow to within this many bytes of the
; pool's top; the machine stack lives in what is left. It only has to hold what runs
; without a passing stk_guard (an expression's factors are covered by the guard), so at
; the edge a statement whose guard sits deep refuses with Out of memory instead of
; writing into the arrays.
; Deepest path no guard covers, measured with PLAY running: the line editor in direct
; mode, 92 B below the pool top (KEY LIST 84, LIST and FILES 82, CLS 62, NEXT 61, a trap
; dispatch 60). The value puts a DIM's edge on the VG-8020's at both parities of FRE(0),
; which the reference reads against the live SP; it keeps a margin over the editor's 92.
; Evidence: scratchpad/dimedge_scan.py, scratchpad/freabs_run.out, scratchpad/lowpoint_probe.py.
STK_EDGE_RESERVE equ    129
; --- STK_ALLOC_RESERVE: an allocation's own stack, under the LIVE SP (D-DEEPEXPR)
; STK_EDGE_RESERVE is right at statement level, where SP is within it of the pool top;
; MID-EXPRESSION SP can be hundreds of bytes lower, and a first-touch `Z#(1,1)` auto-DIMs
; 968 B. So both variable ceilings (sub/arrays.asm scv_ceil_try, aal_ceil_try) are also
; capped at SP - STK_ALLOC_RESERVE (sp_ceil). It only has to cover the arrays tenant's own
; stack below that test, to the end of the allocation (a few bytes, by reading), and need
; not cover the rest of the expression: the next factor's stk_guard runs against the new
; CTLLIM. At statement level the static ceiling still binds
; (dimedge-acceptance's 108 refused / 109 fitted is the guard).
; Measured to the reference's auto-DIM edge, which is bounded by the live stack at every
; depth: K = 1106 + 6 B per nested paren (P = 0 / 5 / 15 / 30: 1106 / 1136 / 1196 /
; 1286). Tuned to that absolute edge, so it moves with the machine stack's depth under
; the arrays tenant (STKTOP, CALSLT's frame in an expanded slot). (docs/spec-basic-deepexpr-guard.md §4.5)
; Evidence: scratchpad/AE_dim_bisect.out, scratchpad/autodim_edge_probe.py, scratchpad/deepexpr_run.out.
STK_ALLOC_RESERVE equ   82
; --- STK_STORE_RESERVE: what the LINE STORE leaves (D-DIMRESERVE S3) ----------
; Measured to the reference's own edge, which is safe because it is above
; STK_EDGE_RESERVE: after lnblank's crf shrink (`CLEAR 300,TXTTAB+1000`, then
; `99 REM Z`) the VG-8020 stores `20 REM` + 13 B and refuses + 14. SL_CEIL is STKTOP
; (= CTLTOP) less this reserve.
; Evidence: scratchpad/storeedge_after.out, scratchpad/storeedge_probe.py.
STK_STORE_RESERVE equ   135
CTLTOP          equ     $FC8C   ; the pool's TOP = strheap_varceil(), cached (2)
TSP             equ     $FC8E   ; newest trap SERVICE record; valid iff TRAPSVC != 0 (2)
CTLLIM          equ     $FC90   ; the pool's collision FLOOR = ARYEND+2 (2). Written (2 B)
                                ; sub-side by strheap_ctllim at the two allocator
                                ; success paths and at reset; read by the main ROM's
                                ; ctl_alloc on every push. A stored derivation (ARYEND
                                ; needs an array-chain walk, which a push cannot afford),
                                ; so a staleness hazard; docs/spec-basic-trapsvc.md §17
                                ; is its gate.
; CTLTOP is the one other stored derivation, bounded on purpose. Its inputs (POOLSIZE,
; HIMEM, MAXF) change only at `CLEAR` and `MAXFILES`, and `clear_vars` -- the hook at cold
; boot, RUN, NEW and CLEAR -- rewrites it there. The collision floor, which moves on every
; variable allocation, stays derived sub-side. The reference's stack top moves with
; `MAXFILES` too, but a `MAXFILES` with frames already live is a staleness window this
; cell does not close.
; Evidence: docs/spec-basic-forret.md §4.
GOSUB_FRAME     equ     7       ; [CURLINE:2][resume:2][prevFSP:2][gdelta:1].
                                ; prevFSP: restoring it discards every FOR opened since the
                                ; GOSUB. The previous GOSUB frame (the chain -- FOR frames
                                ; interleave) is prevFSP + gdelta: FSP <= GSP always, and the
                                ; only thing that can sit between them is ONE trap service
                                ; record (3 B), because a trap pushes its record right under its
                                ; own GOSUB frame and moves FSP to it (basic/traps.asm), so
                                ; gdelta is 0 or 3. 7 B is the reference's GOSUB frame size
                                ; (docs/reference-stack-frames.md).
TRAP_FRAME      equ     3       ; [prevTSP:2][idx:1]
SL_CEIL         equ     $F71A   ; store_line: the ceiling a store stays below (2 B)
; $F71C..$F73F is the persistent diskless set -- FCH_MODES, CSR_*, ARL_GETBYTE, CAS_BUFP,
; RL_AUTO, FCH_ACTIVE, CONTVALID, CAL_*, FCH_NUM / FCH_MODE, DIRECTF, PRMWANT, ERRRESUME:
; the cells a loader's NEXT statements read after a load over $ECF8..$F37F. Rule: only
; state zerobas keeps between statements goes here.
; The line editor's block cursor (sub/cursor.asm). The record is live at the prompt
; (CSR_ON 1), so it sits in MSX2-only bytes of the MSX1 RS2IQ block (DPPAGE / ACPAGE /
; AVCSAV / NORUSE on an MSX2; constant 0 on the VG-8020); EXBRSA stays 0.
; Evidence: scratchpad/ramfree_e058.py.
CSR_ADDR        equ     $FAF5   ; VRAM address of the cell the cursor covers (2 B)
CSR_CHAR        equ     $FAF7   ; the character it covers, put back on removal (1 B)
CSR_ON          equ     $FAFD   ; 1 while the cursor is shown, else 0 (1 B)
; COPY "src" TO "dst" keeps the SOURCE name and what fat_find said about it across the
; destination's delete/create, which reuse DISK_FCB_NAME and clobber
; FAT_FIRSTCLUS/FAT_FILESIZE.
COPY_SRC        equ     $EFD5   ; DISK-ONLY: the source's 11-byte 8.3 name field
COPY_CLUS       equ     $EFE0   ; DISK-ONLY: the source's first cluster (word)
COPY_LEFT       equ     $EFE2   ; DISK-ONLY: bytes still to copy (4-byte LE)
; read_line's marshalling to the readline tenant. RL_HL / RL_ROW0 / RL_COL0 hold the
; editor's state at the prompt, so they sit in MSX2-only bytes of the MSX1 RS2IQ block
; (XSAVE / YSAVE on an MSX2; constant 0 on the VG-8020) rather than in the DEF FN
; parameter areas. RL_STAT, RL_LAST and RL_KEY are read or written only within one tenant
; activation. (docs/spec-basic-screditor.md)
RL_HL           equ     $FAFE   ; main -> tenant: the write cursor (LINEBUF, or AUTO's preset) (2)
RL_STAT         equ     $F7AB   ; tenant -> main: 0 = Enter, $FF = Ctrl-STOP / Ctrl-C (1)
RL_ROW0         equ     $FB00   ; the row where input began (1-based; 0 once scrolled off) (1)
RL_COL0         equ     $FB01   ; the column where input began, after any prompt (1)
AUTFLG          equ     $F6AA   ; the standard AUTO-mode flag: with it set INLIN reads the line from column 1 (zerobas's BASIC never sets it) (1)
RL_LAST         equ     $F7AE   ; the logical line's last row at Enter (1)
RL_KEY          equ     $F7AF   ; main -> tenant: the key CHGET returned (main waits in CHGET, as before) (1)
; The MSX ERR code of the LAST DSKIO failure, mapped by dskio_calslt (2 not ready -> 70,
; 0 write protected -> 68, else 69), cleared by every successful DSKIO and at every disk
; tenant's entry; disk_error raises it. (docs/spec-basic-diskerr.md)
DISKOP_ERR      equ     $FC9A   ; tenant -> main: ERR code of the last DSKIO failure, 0 = none (1)
; DEF FN frames come from the control pool, not from below `SP`, so a nested call's saved
; formals are addressable and the GC can walk them. Frame layout, at the address (docs/spec-basic-fnpool.md)
; ctl_alloc's arithmetic returns:
;     [prevFNSP:2][size:1][the saved FN_BASE prefix: size]
; so one past the frame is the CSP the call started with: the restore needs no second
; cell, and the abort unwind walks the chain to the outermost.
; FNSP is read by the error trap (to unwind FN frames) and by the string GC (which walks
; the chain it heads), so it must survive a program load: it sits in the reference's own
; PRMSTK cell (the previous definition block of a nested FN call), and FN_FST in PRMLEN.
; Evidence: scratchpad/wszero_s7_abort_bisect.out.
FNSP            equ     $F6E4   ; newest FN frame's address, 0 = no FN call live (2)
FN_FST          equ     $F6E6   ; tenant -> main: 0 = frame saved, 1 = pool full -> ERR 7 (1)
; --- D-STRADDLE: the random-record PASS cursor (2026-09-06) -----------------
; A record whose span crosses a 512-byte sector boundary is written in TWO passes, and
; these two words are the state that has to survive `frnd_locate`, `read_sector` and
; `write_sector`, which clobber every register. `make ramfree-acceptance` watches them.
GP_SRC          equ     $EFC7   ; DISK-ONLY: pass cursor into FSECTOR_BUF (2)
GP_LEFT         equ     $EFC9   ; DISK-ONLY: record bytes still to move (2 B)
; --- D-PARTIAL: COLOR's shadow colour pair (2026-09-08) ----------------------
; `COLOR 7,99` must leave the foreground UNCHANGED: both references reject the statement
; atomically. COLOR writes the fg/bg here and its commit copies them out
; (sub/scrstmt.asm scr_color / scc_apply), so nothing reaches the real sysvars until the
; statement has committed, which makes every failure path atomic.
; FORCLR ($F3E9) and BAKCLR ($F3EA) are adjacent, so both ride one 16-bit load. BDRCLR is
; not shadowed: the border is stored last and nothing between that store and the commit
; can fail.
CLR_SAVE        equ     WSTX   ; fg+bg, in flight across a COLOR statement (2)
                                ; WSTX, held across COLOR's arguments
FOR_STK_END     equ     $F74C   ; retired as a stack; kept only as FN_BASE's anchor below, which must not move.
; --- DEF FN: the parameter (shadow) area -----------------------------------
; Design: docs/deffn-design-2026-08-22.md §2, docs/deffn-ramhunt-2026-08-22.md.
; The formal parameters of the FN call in progress live here, NOT in the variable table:
; `X=5 : P=VARPTR(X) : DEF FNA(X)=PEEK(P)` reads 5 on both references, so the real cell
; is never written -- the formal is a SHADOW CELL only the defining function's own body
; sees.
;
; The ceiling is a division, not a rule. The reference's shadow sits 3 bytes into a
; 100-byte block and 100/11 = 9, the measured 9-formal ceiling (10 formals is ERR 5 at
; the call). So the AREA is sized from the window and FN_MAXP falls out of the same
; division. A slot is shaped exactly like a scalar chain entry -- [name0][name1][type]
; [value:2/4/8] -- which lets sub/arrays.asm's scv_find hand one back to var_load_fac /
; var_store_fac / str_get_key / str_set_key unchanged.
;
; The window is $F74C..$F7BA, 110 B, claimed by no other name (tools/ram_map.py).
; It is page 3, always mapped, so a sub-ROM CALSLT can read it: the shadow lookup lives
; in the ARY tenant and costs the main ROM nothing.
; The three cells come first. A nested call saves only the LIVE prefix of the frame (11
; bytes at top level, not the whole area) with ONE `ldir` from FN_BASE, so the cells and
; the live prefix have to be contiguous from a fixed base. With the cells above the area
; the copy would take the first bytes of SLOT 0 instead of them, and FN_FEND/FN_SLOTP/
; FN_RTYPE would never be restored.
; The tenant ABI cells are part of the frame too: a CALSLT is not resumable, so the
; phase, both cursors and the pending formal live in RAM, and
; `DEF FNB(X)=FNA(X+1)+X` evaluates FNA's actual in the middle of FNB's own parse. They
; sit at the BOTTOM, inside FN_CELLS, so the one `ldir` carries them. The price is 8 more
; bytes of Z80 stack per nested call.
; Evidence: scratchpad/ramfree_probe.py.
FN_BASE         equ     FOR_STK_END     ; $F74C: base of the whole DEF FN frame
FN_PTR          equ     FN_BASE         ; 2 B: the call cursor, main <-> tenant
FN_DPTR         equ     FN_BASE + 2     ; 2 B: the definition cursor, tenant-only
; There is no `FN_REQ` cell: the request/answer byte travels in L through CALSLT
; (basic/deffn.asm fn_lp). The servicer is ordinary main-ROM code holding a register
; across a `call`, and an inner fn_call runs entirely inside the outer one's `call eval`.
FN_KEY          equ     FN_BASE + 4     ; 2 B: the formal (or the $FFFF body/result phase
                                        ; mark) -- and, from a park to the next formal,
                                        ; main's stack address of the last parked
                                        ; actual (basic/deffn.asm fn_st)
FN_TYP          equ     FN_BASE + 6     ; 1 B: its type -- and the ERR code on req 0
FN_FEND         equ     FN_BASE + 7     ; 1 B: low byte of one-past the live frame.
                                        ; == low FN_PAREA means "no FN call in
                                        ; progress" -- the fast miss every ordinary
                                        ; variable reference takes.
FN_SLOTP        equ     FN_BASE + 8     ; 1 B: low FN_PAREA + 11 x the formals parked so
                                        ; far (the ceiling count, and the
                                        ; parked entries' size; dfn_body opens slots)
FN_RTYPE        equ     FN_BASE + 9     ; 1 B: the FN's own resolved type (its result type)
FN_CELLS        equ     10              ; ...the ten above, saved with the live prefix
FN_PAREA        equ     FN_BASE + FN_CELLS  ; the shadow-parameter slots themselves
FN_SLOTSZ       equ     11              ; [name0][name1][type][value:8] -- a scalar entry
FN_PAREA_CEIL   equ     $F7BA           ; NOT-A-CELL: the parameter area's fixed top
FN_AREA         equ     ((FN_PAREA_CEIL - FN_PAREA)/FN_SLOTSZ)*FN_SLOTSZ
FN_MAXP         equ     FN_AREA/FN_SLOTSZ   ; the ceiling is this division (9)
FN_PAREA_END    equ     FN_PAREA + FN_AREA
FN_BLK          equ     FN_CELLS + FN_AREA  ; the whole frame, cells first
; --- FN_STK_FLOOR: the Z80-stack floor a nested FN call refuses to cross -----
; `DEF FNA(X)=FNA(X)` is ERR 7 Out of memory on both references (b.recurse), and a
; recursion that saves an outer frame on the Z80 stack needs SOME floor or the answer is
; a wrecked machine. Compared on the HIGH BYTE only: page granularity is all this needs.
; $F200 is clear of every private sysvar (the highest is the SQRT block around $F194) and
; leaves ~384 B below the $F380 stack base that tests/msxtest.py and the runaway sweep
; both measure. (HIMEM $F380 = the no-disk baseline, disk/docs/provider-oracle-scope.md §8.20)
; Both references answer a nesting chain of depth 11, 12 and 30 correctly (not measured
; above 30); this floor stops zerobas at depth 10 (depth 11 is `Out of memory in 30`).
; Moving $F200 cannot close the gap: the save is the whole live parameter prefix, so the
; stack cost is O(n^2) in depth. What is pinned from below is b.nest10.
; Evidence: scratchpad/fnnest4_probe.py.
FN_STK_FLOOR    equ     $F200   ; NOT-A-CELL
; The asserts ship with the allocation: the parameter area must not overrun its ceiling,
; and must not cross a page (the 8-bit slot walk would carry).
    IF FN_BASE + FN_BLK > FN_PAREA_CEIL
                db      FN_PARAM_AREA_OVERRAN_ITS_CEILING
    ENDIF
    IF (high FN_BASE) != (high (FN_BASE + FN_BLK - 1))
                db      FN_PAREA_CROSSES_A_PAGE__8BIT_SLOT_WALK_WOULD_CARRY
    ENDIF
; FN_BASE is pinned at $F74C, in the reference's own FN parameter area (PRMPRV / PRMLN2 /
; PARM2 / PRMFLG / ARYTA2 / NOFUNS $F74C-$F7B8, 109 B, one page; idle on zerobas and
; C-BIOS), and this assert says so out loud.
    IF FN_BASE != $F74C
                db      FN_PAREA_MOVED__FN_BASE_IS_PINNED_AT_F74C
    ENDIF
    IF FN_MAXP < 9
                db      FN_PARAM_CEILING_BELOW_THE_MEASURED_NINE
    ENDIF
; DATA / READ / RESTORE state. The reference stores DATA items as verbatim ASCII text
; (`data 5,6` -> $84 $20 '5' ',' '6'), so READ parses ASCII from the stored program at
; run time and a DATA cursor walks the $84-tagged statements.
; These cells must survive a program load (a loader READs after its load), so they sit in
; the reference's own scratch, idle on zerobas and C-BIOS: DATAPTR is the reference's
; DATPTR, the same job; DATALINE sits in DATLIN (the reference keeps the line NUMBER
; there, this the line's link field); RESTORE_LINE and DATASTATE sit in ENDFOR / SUBFLG,
; the reference's transient FOR and subscript scratch.
; Evidence: scratchpad/wszero_s7_rich_bisect.out.
DATASTATE       equ     $FC98   ; 0 = unpositioned (RESTORE), 1 = ready, 2 = exhausted (1 B)
DATAPTR         equ     $F6C8   ; next unread DATA item (ASCII) in the program (2)
DATALINE        equ     $F6A3   ; link-field of the line holding DATAPTR (2)
RESTORE_LINE    equ     $F6A1   ; link-field a READ seeks DATA from when unpositioned (2)

; --- Math float pack, slice F1 RAM (repack build only) ----------------------
; Own-choice RAM for the float pack: transient scratch, dead between uses.
FACTYP          equ     $F663   ; 2=int / 4=single / 8=double (1)
                                  ; the reference's VALTYP (the same 2/4/8 code; = VALTYP_PUB)
; TKOVF: the tokeniser's crunch-time reject -- 0 = ok, else the ERR CODE (6 a float
; literal, 25 body too long). dl_overflow stores it into ERRFLG unconditionally. The
; width stays on the equ line: spread over a continuation, the width reader took a
; number from the middle of the prose.
TKOVF           equ     $F7C5   ; tokeniser reject code, 0 = ok (1 B)
; FAC is the published DAC: the 8 bytes are the same MSX BCD layout as the tokenised
; literal and as DAC. Every FAC user is offset-internal (FAC+0..+6) and FACTYP is
; addressed on its own (push_lhs_frame, widen_fac_to), so nothing depends on FAC
; sitting after FACTYP/TKOVF.
FAC             equ     $F7F6   ; float accumulator = DAC: value bytes as tokenised (8)
; The published accumulator and type byte, as USR machine code sees them
; (probes/basic/basic_probe_usr.py): an integer argument at DAC+2..3 with VALTYP 2, a
; float as the whole DAC with VALTYP 4/8, HL = DAC and A = VALTYP on entry; the RESULT is
; read back from DAC per VALTYP. zerobas's own private `VALTYP` ($E0C8) is a different
; variable (numeric vs string), hence the _PUB name.
; Evidence: scratchpad/usrdac_probe.py.
DAC             equ     FAC     ; published decimal accumulator (FAC lives there)
VALTYP_PUB      equ     $F663   ; published value type: 2 int / 4 single / 8 double (1)
; The formatter's output lives in the published FBUFFR, one byte in: the VG-8020 keeps a
; 00 at FBUFFR+0 and the text from FBUFFR+1, so FOUTBUF = FBUFFR+1 puts a formatted
; float's digits exactly where the reference's are.
; Still different, each a write rather than this equate: zerobas appends PRINT's trailing
; space even for STR$ (the reference's STR$ does not); it formats INTEGERS here too
; (NUMBUF = FOUTBUF); FBUFFR+0 is not written.
; The math aliases on FOUTBUF (SQRT_R, HORNER_CNT, HORNER_PTR) move with it -- the
; reference also uses FBUFFR as scratch during SIN. (docs/spec-basic-addr29.md)
; Evidence: scratchpad/fbuffr_probe.py, scratchpad/fbuffr_run.out.
FBUFFR          equ     $F7C5   ; published: number-conversion buffer (43 B)
; PLAY X (docs/spec-basic-audio-play.md §7.12): the MML tenant's SP at the voice-parse
; call, so an error exit from any X nesting depth drops the saved source cursors in one
; `ld sp,(nn)`, and depth 0 is "SP is back here".
PLY_XSP         equ     $F82A   ; PLAY X: saved SP at pt_voice's call (2)
; Does a prompt follow this typed line? The reference prints `Ok` after a direct command
; and after an error, and NOTHING after a stored/deleted line or an empty Enter.
; Protocol (PRMWANT):
;   * `repl` writes 2 (read_line's Enter A: bit 1 alone);
;   * dispatch_line's DIRECT-COMMAND path (dl_cmd) overwrites it with the line's
;     first character -- printable, so bit 5 or 6 is always set;
;   * its two SILENT exits (dl_quiet) `res 1`: the top-level 2 becomes 0 (no
;     prompt), while a character keeps a high bit (prompt) -- so the stores a
;     direct command makes itself (AUTO, ASCII LOAD/MERGE call dispatch_line per
;     line) can never silence that command's own prompt;
;   * an error, by whatever path it unwinds, touches nothing.
; Neither the Z flag (a runtime error's unwind returns with incidental flags) nor a plain
; CLEAR in the silent exit works: AUTO's and cassette LOAD/MERGE's nested stores cleared it.
; Evidence: scratchpad/okstore_probe.py.
H_CHRG          equ     $FF48   ; published hook CHRGTR calls first (MSX2 TH hook table)
H_OUTD          equ     $FEE4   ; published hook OUTDO calls first (MSX2 TH hook table)
PRMWANT         equ     $F73D   ; nonzero = print the prompt (1)
STOPHOLD        equ     $FC89   ; frames Ctrl-STOP has been held (1)
STOPREP_FIRST   equ     39      ; frames held before the first re-fire, as counted here
FOUTBUF         equ     FBUFFR+1 ; flt_out formatter output scratch (24)
NUMBUF          equ     FOUTBUF ; PRINT / STR$ / LIST / HEX$: integer-format scratch (8 of its 24 B, 0-term)
TKDIG           equ     $F82A   ; tokeniser/formatter: significant-digit array, $F82A..$F841
                                ; one decimal digit value (0-9) per byte (24)
; tk_float single-literal scan state; transient, dead between literals. See
; sub/tkfloat.asm tk_float for field semantics.
TKPOS           equ     $F842   ; running digit-position counter (1)
TKINTLEN        equ     $F843   ; integer-part digit count = P (1)
TKHAVESIG       equ     $F844   ; 1 once the first nonzero digit is seen (1)
TKNZPOS         equ     $F7FE   ; position of the first nonzero digit = f (1)
TKSTORED        equ     $F800   ; digits actually written to TKDIG, capped 24 (1)
TKFLAGS         equ     $F801   ; bit0=dot bit1=exp bit2=expD bit3=! bit4=# bit5=% (1)
TKEXP           equ     $F845   ; signed explicit exponent, saturated +-9999 (2)
TKEXPD          equ     $F847   ; 1 = the exponent marker being parsed is D/d (1)
TKEXPSIGN       equ     $F848   ; 1 = the exponent being parsed is negative (1)
TKPC            equ     $F802   ; target precision digit count: 6 / 14 (1)
TKDEXP          equ     $F849   ; signed dec_exp, pre-/post-round (2)
TKLEAD          equ     $F803   ; computed lead byte (sign+excess-64 exponent) (1)
; flt_out formatter scratch; transient, dead between PRINT items. flt_fmt widens FAC into
; ARGA with widen_fac_to and formats from that FPNUM record, so of the cells below only
; FOSIGCOUNT is still written.
; flt_out never runs concurrently with tk_float, because neither can reach the other
; (do not assume tokenising finishes before statements run: `VAL` calls tk_float at
; statement time, from inside an expression a PRINT may be formatting):
;   * tk_float calls only its own tkf_* helpers plus the sub-local `upcase` /
;     `cmp16_bits` clones. It never reaches the evaluator or PRINT, so no flt_out
;     can start inside a scan.
;   * flt_out/flt_fmt calls only flo_* plus widen_fac_to/zero_fill,
;     cmp16_bits and print_string. It never reaches VAL, so no scan can start
;     inside a format.
; So every use is a completed call, and the cells are dead across the boundary in both
; directions. str_fn_str calling flt_fmt directly is still strictly sequential: VAL
; finishes, then the formatter runs.
; The VAL-mode SOURCE BOUND for tk_float is aliased onto the formatter's FOSIGCOUNT,
; which is written only by flt_out and does not appear in `sub/tkfloat.asm`, so it is dead
; for the whole of a tk_float scan. 0 = no bound (ordinary tokenising); otherwise the
; first address PAST the source. `tokenise` clears it on entry, so only VAL can set it.
TKVALEND        equ     $F804   ; VAL-mode source bound, 0 = unbounded (2)
FOSIGCOUNT      equ     $F804   ; significant digit count = s, trailing zeros
                                ; stripped (1)

; tk_float's own final-encode helpers (tkf_int_value/tkf_calc_and_round/
; tkf_emit_mantissa) all use HL as scratch to walk TKDIG -- but HL is also
; tk_float's LIVE SOURCE CURSOR, which tk_loop needs back, unclobbered, the
; moment control returns to it. TKSRCSAVE parks the post-scan source cursor
; across those calls (simpler and less error-prone than juggling stack push/pop
; order against the also-stacked TOKBUF dest cursor). See tkf_classify / the
; tkf_go_int / tkf_single / tkf_double tails.
TKSRCSAVE       equ     $F84B   ; (2)

; --- Math float pack, slice F2 RAM (repack build only) ----------------------
; docs/spec-basic-float-core.md §10. F2's BCD arithmetic core works over UNPACKED digit
; arrays (one decimal digit value 0-9 per byte, not the packed-BCD FAC/TKDIG convention),
; deliberately separate scratch from TKDIG/FOUTBUF (tokeniser/formatter).
;
; FPNUM record layout (18 bytes), shared by ARGA/ARGB: a sign-magnitude double float held
; as [sign:1][dexp:2 signed][dig:15] where dig[0..13] are the 14 significant BCD digit
; VALUES (0-9, MSD first) and dig[14] is a guard digit used mid-computation for half-up
; rounding (spec §10.2). Unpacked so add/sub/mul/div are ordinary byte arithmetic (no
; nibble packing), with Z80 LDIR/LDDR doing the alignment/normalisation shifts.
FPNUM_SIGN      equ     0       ; field offset: 0/$80 (1)
FPNUM_DEXP      equ     1       ; field offset: signed dec_exp (2)
FPNUM_DIG       equ     3       ; field offset: digit array, 14 sig + 1 guard (15)
FPNUM_SIZE      equ     18

; FPERR is read at EVERY statement boundary (a pending code is raised there), so it must
; survive a program load. (docs/spec-basic-math-pack.md §10.4/§10.5; docs/spec-basic-empty-expr-syntax-error.md)
FPERR           equ     $F7B9   ; runtime numeric-error flag: 0 none / 1 overflow / (1 B)
                                ; 2 division by zero / 3 illegal function call
                                ; (SQR(x<0)) / 4 syntax error (empty parenthesised
                                ; or argument expression) (1)
; ARGA doubles as the WORKING/RESULT record: fp_add/fp_sub/fp_mul/fp_div all produce
; their answer back into ARGA in place (its operand digits are dead once the op's
; algorithm has consumed them), so no separate result record is needed.
; round_and_finalize (float-arith.asm) always reads/writes ARGA.
ARGA            equ     $F806   ; operand A / working result, FPNUM record (18)
ARGB            equ     $F818   ; operand B, FPNUM record (18)
MULPROD         equ     $F82A   ; fp_mul: 28-digit product (14x14), MSD first (28)
DIVPAD          equ     $F83E   ; fp_div: the divisor, packed BCD at nibbles 1..14 (8)
                                ; (the old 15-byte block keeps its overlay guests, below)
DIVREM          equ     $F7DE   ; fp_div: the running remainder, packed BCD (8)
                                ; (the old 15-byte block also hosts FPD_*)
FPD_PB          equ     DIVREM+8 ; fp_div: address of the packed divisor's last nonzero byte (2)
FPD_SH          equ     DIVREM+10 ; fp_div: low byte of the remainder's last byte that can be nonzero (1)
FPD_SLOT        equ     DIVREM+11 ; fp_div: low byte of the next quotient digit's ARGA slot (1)
CVT             equ     ARGB   ; fac_to_int_strict/addr + flt_to_int16 (float.asm)
                                ; ARGB is dead at every domain_convert_core
                                ; shared unpack scratch, FPNUM-shaped (18)
LHS_FACTYP      equ     $F7F5   ; ev_e/ev_t binary-op sites: the LHS operand's FACTYP,
                                ; popped off the machine-stack frame into RAM so the
                                ; widening loaders can address it (1)
LHS_FAC         equ     $F7ED   ; ...and the LHS operand's raw FAC bytes (8)
; Small general scratch cells, grouped so each use is documented once (float-arith.asm
; headers name which routine owns which cell).
FP_SHIFTAMT     equ     $F831   ; dig15_shr/dig15_shl: shift-amount parameter (1)
FP_LHSVAL       equ     $F84F   ; combine_*: the LHS operand's plain int16 value,
                                ; stashed off the machine stack (2)
FP_TMP_B        equ     $F851   ; combine_*: the RHS operand's plain int16 value,
                                ; stashed so it survives a widen_* call (2)
FP_RSIGN        equ     $F853   ; signed_div_de_bc/signed_mod_de_bc: result sign (1)
KEYARG          equ     $F856   ; main -> keystr_tenant op/slot (0 =
                                ; defaults, 1..10 = store, 255 = LIST) (1)
WIDIG           equ     $F832   ; widen_int_to: binary->BCD digit scratch, up to
                                ; 5 decimal digits (32768 max magnitude) (5)
MUL_I           equ     $F846   ; fp_mul: outer-loop digit index i, 13 downto 0;
                                ; widen_int_to: digit count N, 0..5 (shared, dead
                                ; between uses) (1)
MUL_ADIG        equ     $F854   ; fp_mul: A[i], the current outer-loop digit (1)
MUL_CARRY       equ     $F855   ; fp_mul: running carry within one outer pass (1)
MUL_PP          equ     $F847   ; fp_mul: MULPROD write-cursor for the inner loop (2)
MULCAND         equ     $F82A   ; mul16x16_32: multiplicand operand (2)
MULTPLR         equ     $F82C   ; mul16x16_32: multiplier operand, shifted in place (2)
MUL32           equ     $F82E   ; mul16x16_32: 32-bit unsigned product, LE
                                ; (low16 then high16) (4)
WSRC            equ     $F84D   ; widen_fac_to/widen_lhsframe_to (shared unpack
                                ; body): address of the source's lead+mantissa
                                ; bytes, FAC or LHS_FAC (2)
FP_OPMODE       equ     $F84C   ; combine_add/combine_sub shared body: 0=add,
                                ; 1=sub (1)
CVT_MODE        equ     $F7FE   ; domain_convert_core: 0 = the strict signed domain,
                                ; 1=address domain; aliases tk_float's TKNZPOS
                                ; (tk_float calls nothing) (1)
PLF_RA          equ     $F837   ; pop_lhs_and_probe: scratch home for its own
                                ; "call"-pushed return address (2)
PLF_RA2         equ     $F839   ; ...and for its DIRECT caller's (combine_add/ (2 B)
                                ; sub/mul/cmp/div_float's own) "call"-pushed return
                                ; address, which also sits on top of the persistent
                                ; lhs frame (every combine_* is reached by a plain
                                ; "call" after push_lhs_frame ran). Neither is held
                                ; in a register: DE (and BC) stay live across the
                                ; call for the combine_* callers (2)
; --- sub-ROM dispatch (subrom S2b, docs/spec-basic-subrom.md §3c/§3g) ---------
; Recorded by init_ext_roms' page-0 CD scan; read by subrom_call at dispatch, on every
; tenant call, so they must survive a program load.
; SUB_PING ($F105, sub/equates.inc) is the injection-gate cell and is not referenced by
; main-ROM code; SUBSLOT/SUBSLOT_OK are the private dispatch path (decoupled from EXBRSA
; $FAF8, which a stray program could clobber).
; They are outside SLTWRK ($FD09..), whose first entries the MSX standard hands to
; whatever ROM owns that (slot, page): SUBSLOT is in an MSX2-only cell of the MSX1 RS2IQ
; (LOGOPR), SUBSLOT_OK in TRPTBL's reserved tail, past the 18 entries MSX1 BASIC defines
; (trap_init's fill stops below it). Both are constant 0 on the VG-8020.
SUBSLOT         equ     $FB02   ; slot id of zerobas-sub (bit7 exp | 3-2 | 3), 1 (1 B)
SUBSLOT_OK      equ     $FC88   ; 1 = a CD sub-ROM was found and recorded, else 0 (1 B)
DB_CUR          equ     $F5F4   ; detok: the DETOKBUF write cursor, held across (2 B)
                                ; the whole sub-side walk (the core clobbers DE/HL, so
                                ; the cursor cannot live in a register); lives in BUF, so
                                ; idle outside a LIST/ASCII-SAVE. (2)
; --- interrupt trampoline (subrom trampoline slice, docs/spec-basic-subrom-trampoline.md) ----
; The sub ROM's $0038 interrupt vector goes through CLPRIM (sub/sub.asm sub_isr); no RAM stub is involved.
; Evidence: scratchpad/wszero_s7_rich_bisect3.out.
ZB_HOST         equ     $FD09   ; (2 B) ZB_HOST_SIG while zerobas BASIC hosts the disk ROM: slot 0's own SLTWRK
                                ; page-0 entry (MSX2 TH ch.5 sec.7: a ROM's own work cell), written by boot_wa before the cartridge scan
ZB_HOST_SIG     equ     $425A   ; NOT-A-CELL: "ZB", little-endian
SUBSLOT2        equ     $FD0B   ; unused: formerly the retired second sub ROM's slot id; no code reads or writes it (1 B)
GRPHED          equ     $FCA6   ; published: 1 = the previous character was a graphic header (1 B)
GRP_HDR         equ     GRPHED  ; 1 = a CHR$(1) header is pending on the GRP: channel (the next byte draws
                                ; glyph byte-64), or held back by OUTDLP for a non-MSX printer. Cleared by OPEN
                                ; "GRP:"; sub/grpprt.asm and bios_outdlp keep it. One flag, shared with CHPUT's
                                ; CNVCHR, as on the VG-8020 and CF-3300 (1 B)
                                ; Evidence: scratchpad/GRPHDR_run1.out.
CGPNT           equ     $F91F   ; published: the font's slot (1 B) then address (2 B)
CLPRIM          equ     $F38C   ; MSX work area: the BIOS's RAM inter-slot call primitive, copied there at boot;
                                ; page-0 call-backs from the sub ROM into main go through it (14)
SUB_INT_DELTA   equ     $FD0D   ; self-test tenant result: JIFFY ticks observed under EI (1)
                                ; Own cell in slot 0's SLTWRK beside SUB_PING ($FD0C); the reference never writes
                                ; $FCC9-$FFFE
; --- Math pack slice 2e RND_SEED (repack build only, docs/spec-basic- -------
; mathpack-slice2.md §15.3. The RND generator's persistent 14-digit LCG state, packed BCD (2 digits/byte,
; MSD-first, the nibble convention of arga_pack_fac's FAC-mantissa packing), 7 bytes. It must survive
; arbitrary statements between calls, so it cannot reuse transient math scratch. It is the published RNDX+1
; (below). Reset to packed(S0) by clear_vars (basic/vars.asm): NEW / CLEAR / RUN and cold boot.
; Evidence: scratchpad/rndx_probe.py.
RNDX            equ     $F857   ; published 8 B seed; byte 0 reads 00 (1)
RND_SEED        equ     RNDX+1  ; packed BCD, MSD-first, 7 bytes ($F858..$F85E)
; --- Math float pack, slice F3 S3a RAM (repack build only) ------------------
; docs/spec-basic-float-core.md §11.
VARTYPE         equ     $F87C   ; var_name_key: the resolved type (2/4/8) of the just-parsed name's suffix
                                ; (unsuffixed -> the per-letter default type, DEFTBL). Read by ev_f_var/
                                ; ev_f_varptr/ex_let right after var_name_key. Over NLONLY (idle on zerobas and
                                ; C-BIOS), not the DAC tail: READ resolves its target (this cell) before
                                ; tk_float parses the DATA item over TKDCOUNT (1)
VS_TARGET_TYPE  equ     $F800   ; var_store_fac/var_alloc_or_find (vars.asm): the target type parameter,
                                ; stashed across the coercion calls that clobber A. DAC tail, over TKSTORED (1)
VS_INT_VAL      equ     $F801   ; var_store_fac (vars.asm): the coerced int16 value (fac_to_int_strict's DE),
                                ; stashed across the var_alloc_or_find call that clobbers DE, so the int
                                ; write-back sees the value and not leftover VAREND. DAC tail, over
                                ; TKFLAGS / TKPC (2)
; --- Math float pack, slice F3 S3b RAM (repack build only) ------------------
; docs/spec-basic-float-core.md §11.1. The per-letter DEFTBL: a 26-byte map (index name0-'A', A..Z)
; holding the default type of an unsuffixed name starting with that letter: 2 int / 4 single / 8 double /
; 3 string (DEFTBL_STR). Written by DEFINT/DEFSNG/DEFDBL/DEFSTR ranges (ex_deftype, usr.asm); read by
; var_name_key (numeric default type) and var_str_type (string vs numeric). Reset to all-8 (double) by
; clear_vars at INIT/RUN.
; It sits at the published address and uses the references' encoding (a float type code), so
; PEEK($F6CA + letter) reads a variable's default type. (docs/spec-basic-deftbl-strcode.md)
DEFTBL          equ     $F6CA   ; per-letter default-type map, A..Z (26) --
                                ; the published address ($F6CA..$F6E3)
; --- DEFTBL_STR: the DEFtbl's STRING code (namespace P) ----------------------
; Two namespaces share these numbers:
;   P (published, here)  the DEFTBL's float type code: 2 int / 3 string /
;                        4 single / 8 double -- what PEEK($F6CA+letter) reads.
;   C (chain, own)       the variable-chain entry's `type` byte, alias ARY_TYPE:
;                        2/4/8 numeric and 1 string, with sub/arrays.asm's
;                        elsize_from_type mapping 1 -> 3 (the [len][ptr] width).
; On the references the two are one namespace (3 is both the code and the descriptor
; width), so no map exists there. A P code must never reach the chain as a type or as an
; `ldir` count: DEFSTR I:FOR I=1 TO 3 would write a byte of FAC over a string entry's
; descriptor. Every P -> C crossing is checked:
;   ev_f_var   -> check_vartype_num (basic/arrays.asm; covers ev_f_arr too)
;   FOR/NEXT   -> ex_for's `cp DEFTBL_STR` (basic/program.asm), at parse time as the
;                 references do (`DEFSTR A` / `FOR AB=1 TO 3` is ERR 13)
;   var_name_key's vnk_dollar writes DEFTBL_STR for an explicit `$` suffix, so
;                 `B=1+A$` is Type mismatch as on the references.
; var_str_type (basic/vars.asm) reads this code raw and must keep doing so: it is used
; symmetrically by sub/deftype.asm's write.
DEFTBL_STR      equ     3       ; an unsuffixed name of this letter is a string
                                ; var. A namespace-P code: never hand it to the chain (ARY_TYPE) or to a `ldir` count.
; --- Math pack slice 1a RAM (repack build only) ------------------------------
; docs/spec-basic-math-pack.md §9.2.
MC_TYPE         equ     $F803   ; evmc_sub1 (expr.asm): the operand's FACTYP (4/8), stashed across fp_sub's
                                ; forced-double round_and_finalize so INT's post-truncate -1 adjustment (negative
                                ; operand, spec §9.2) can re-round the exact result back to single when the original
                                ; argument was single. DAC tail, over TKLEAD (1)
; --- Math pack slice 1b RAM (repack build only) ------------------------------
; docs/spec-basic-math-pack.md §10.4. fp_sqrt (sub/sub.asm, a sub-ROM page-1 tenant; this RAM stays
; resident, mapped from either page) needs two persistent FPNUM-shaped operands across its Heron loop: the
; iterate (y) and the efficiency-normalized argument (x') must survive many fp_add/fp_div calls that clobber
; ARGA/ARGB. Both are kept canonical (guard digit dig[14] always 0), because fp_add's dig15_shr/
; dig15_add_inplace read the full 15-byte digit array including the guard, so a leftover guard digit would
; corrupt the next alignment/round.
; The math tenants' 39 B of scratch lives at the head of the DEF FN shadow slots and is saved on the Z80
; stack around every math tenant (sub/mathwrap.asm): live FN formals or PRINT USING renders come back
; untouched. NOT-A-CELL: the host's base and size.
MW_HOST         equ     FN_PAREA        ; NOT-A-CELL: $F756, the saved host
MW_N            equ     39              ; NOT-A-CELL: SQRT_X 18 + SQRT_Y 18 + K / ITER / POW10
SQRT_X          equ     MW_HOST   ; the efficiency-normalized argument x' (constant across the whole
                                ; iterate loop), FPNUM record (18)
SQRT_Y          equ     MW_HOST + 18   ; the current iterate y (updated once per loop pass, canonical per the note
                                ; above), FPNUM record (18). Reused after the loop as the final Newton
                                ; correction's canonical-y scratch.
SQRT_K          equ     MW_HOST + 36   ; signed net count of the x'/y <-> x/y rescale under 100^k: +1 per /100
                                ; step, -1 per *100 step applied to reach x' in [1,100); the result is rescaled
                                ; by 10^SQRT_K at the end (dexp += SQRT_K -- exact, since the FPNUM digit array
                                ; is magnitude-independent) (1)
SQRT_ITER       equ     MW_HOST + 37   ; Heron loop iteration counter, 1-based (the stop rule suppresses its
                                ; check on iteration 1) (1); reused after the loop as the final decision
                                ; loop's pass counter.
SQRT_R          equ     FOUTBUF ; final-correction high-precision residual scratch, FPNUM record
                                ; (18). Aliases FOUTBUF (flt_out's PRINT-formatter scratch, 24 B): flt_out only runs
                                ; after a PRINT argument's expression has fully evaluated, so FOUTBUF is dead for
                                ; fp_sqrt's whole duration (a nested STR$(SQR(x)) finishes SQR first).
SQRT_POW10      equ     MW_HOST + 38   ; final decision loop: 1 = SQRT_Y is exactly a power of 10 (its
                                ; "step down" needs the next decade's finer ulp, see fsqn_down_check), 0
                                ; otherwise. The last byte of the math host block (1)
; --- Math pack slice 2a RAM (repack build only) ------------------------------
; docs/spec-basic-mathpack-slice2.md §11.6. fp_atan (sub/fp_atan.asm) claims no RAM of its own: it reuses the SQR
; scratch cells as generic math scratch (SQR and ATN never run concurrently). Pure aliases, renamed for
; the generic role.
MATH_SIGN       equ     SQRT_K  ; fp_atan's saved input sign s (0/$80; atan is odd, applied to the final
                                ; magnitude); alias of SQR's rescale counter (1)
MATH_RECIP      equ     SQRT_ITER   ; fp_atan's reduction-1 flag (1 = "a:=1/a" was applied, so the
                                ; reconstruction needs PI_2-r); alias of SQR's iteration counter (1)
MATH_BREAK      equ     SQRT_POW10  ; fp_atan's reduction-2 flag (1 = the a>BREAK substitution was applied,
                                ; so the reconstruction needs r+PI_6); alias of SQR's power-of-10 flag (1)
MATH_A          equ     SQRT_Y  ; fp_atan's persistent reduced argument "a", set by the sign-fold/reduction
                                ; steps and held canonical through the fp_poly_horner call (which never touches
                                ; it); consumed by the core "r := a*P" product (1)
MATH_T          equ     SQRT_X  ; fp_atan's reduction-stage scratch (the reduction-2 numerator/denominator
                                ; algebra), retired before the core stage, then reused as HORNER_G (1)
HORNER_G        equ     SQRT_X  ; fp_poly_horner's "g" input cell (an alias of MATH_T, free by the time
                                ; fp_atan computes g:=a*a and calls the Horner evaluator) (1)
MATH_R          equ     SQRT_R  ; fp_atan's own "r" (post-core, pre-reconstruction result) scratch; an alias
                                ; of SQRT_R, dead for the same reason. Reused as fp_poly_horner's accumulator
                                ; (HORNER_ACC) during the core stage, then re-populated with r after the
                                ; Horner call returns (1)
HORNER_ACC      equ     SQRT_R  ; fp_poly_horner's running Horner accumulator (an alias of MATH_R) (1)
HORNER_CNT      equ     FOUTBUF+18  ; fp_poly_horner's remaining-term loop counter, 1 byte (B is clobbered by
                                ; the fp_mul/fp_add calls in the loop). SQRT_R/MATH_R/HORNER_ACC claim only the
                                ; first 18 bytes of FOUTBUF's 24-byte region (one FPNUM); this is one of the 6
                                ; dead trailing bytes (1)
HORNER_PTR      equ     FOUTBUF+19  ; fp_poly_horner's advancing coeff-table read pointer
                                ; (ends at FOUTBUF+20, inside the same region; HL is clobbered by the same calls) (2)
; --- Math pack slice 2b RAM (repack build only, docs/spec-basic-mathpack- --
; slice2.md §12.6. fp_exp/fp_log's n8/e' (16-bit signed int) and m/j (1 byte) scratch: two more aliases over
; the SQR cells (SQR/ATN/EXP/LOG never run concurrently).
MATH_N          equ     SQRT_K  ; fp_exp's n8/n or fp_log's e' (whole routine) -- signed int16,
                                ; 2 bytes spanning SQRT_K+SQRT_ITER ($F192-$F193), i.e. fp_atan's
                                ; MATH_SIGN+MATH_RECIP taken together as one word (2)
MATH_J          equ     SQRT_POW10  ; fp_exp's m (0..7) or fp_log's j (0..8), 1 byte; alias of fp_atan's
                                ; MATH_BREAK ($F194) (1)
; --- Math pack slice 2e RAM (repack build only, docs/spec-basic-mathpack- ---
; slice2.md §15.2/§15.4. fp_rnd's own transient working cells, aliases over dead scratch. SQR/ATN/EXP/LOG/
; POW/SIN/COS/TAN/RND never run concurrently, and fp_rnd calls none of fp_add/fp_sub/fp_mul/fp_div/
; fp_poly_horner, so no callee clobbers these cells either.
RND_STATE       equ     MATH_A  ; the 14-digit decimal state, unpacked digit array (values 0-9,
                                ; MSD-first, d[0] = the 10^13 place, as ARGA_DIG), first 14 of MATH_A's
                                ; (=SQRT_Y) 18-byte cell. Holds S before the advance (RND_SEED unpacked, or
                                ; ARGA+FPNUM_DIG for a reseed) and the new state after; also the value
                                ; fp_rnd normalises to FAC (14)
RND_LE          equ     MATH_T  ; S's digits, byte-reversed to little-endian (index 0 = units/LSD) for the
                                ; multiply-add core (rnd_advance_bcd_le mirrors tools/sim_math_chain.py's
                                ; rnd_advance_bcd); first 14 of MATH_T's (=SQRT_X/HORNER_G) 18-byte cell (14)
RND_ACCLE       equ     MULPROD ; the multiply-add's running accumulator, little-endian, 14-digit window
                                ; (values mod 1e14; overflow past digit 13 is dropped); first 14 of MULPROD's
                                ; 28-byte cell (dead outside fp_mul, which fp_rnd never calls) (14)
RND_I           equ     MULPROD+14  ; multiply-add loop: S/acc digit index i (0..13), the spare second
                                ; half of the same MULPROD cell (1)
RND_J           equ     MULPROD+15  ; multiply-add loop: A's digit index j (0..13) (1)
RND_IJ          equ     MULPROD+16  ; multiply-add loop: i+j, the target accumulator index for the
                                ; current (i,j) pair (1)
RND_AJ          equ     MULPROD+17  ; multiply-add loop: A_LE[j], stashed across the inner i-loop (1)
RND_CARRY       equ     MULPROD+18  ; multiply-add loop: running BCD carry, shared by the multiply phase
                                ; (per outer j pass) and the final +C ripple-add phase (reset to 0 at the
                                ; start of each) (1)
RND_K           equ     MULPROD+19  ; output normalisation: count of leading zero digits in the
                                ; post-advance state (0..14; 14 means S=0, the all-zero guard) (1)
JIFFY           equ     $FC9E   ; MSX software clock, bumped by the timer ISR (MSX2 TH work area)
; Sub-ROM dispatch ABI. The three FRAME ops ride in the DEF FN tenant (sub/deffn.asm, page 0), dispatched
; on L: they touch nothing but page-3 RAM. They are op codes a tenant reads, so every build needs them.
FNF_SAVE        equ $F0     ; L: allocate a pool frame, copy the FN_BASE prefix into it
FNF_RESTORE     equ $F1     ; L: copy the newest frame back, pop the chain, restore CSP
FNF_UNWIND      equ $F2     ; L: an abort left frames standing -- reclaim them all

; IX = SUBROM_ENTRY_BASE_P0 + 3*index selects a tenant; never renumber an index. This file holds the one
; definition of the sub-ROM ABI; both builds include it.
SUBROM_ENTRY_BASE_P0 equ $0040  ; sub-ROM page-0 jp-table base, above the fixed $0038 IM1 vector
                                ; (the one definition; sub/equates.inc uses it)
SUBROM_IDX_TOKENISE  equ 1      ; the whole tokeniser tenant (sub/tokenise.inc + sub/tkfloat.asm)
SUBROM_IDX_DETOK     equ 2      ; the detokeniser core (sub/detok.asm); main-ROM stub basic/list.asm `detok`
SUBROM_IDX_INTTEST   equ 3      ; the interrupt self-test tenant (sub/sub.asm sub_int_selftest): runs EI, spins
                                ; > 1 frame, returns the JIFFY delta in SUB_INT_DELTA (a gate asserts it is >= 1)
SUBROM_IDX_ARY       equ 4      ; the numeric-array engine (sub/arrays.asm ary_engine), a pure-RAM leaf;
                                ; main-ROM stub basic/arrays.asm `ary_engine_call`
SUBROM_IDX_STRHEAP   equ 5      ; the string-heap engine (sub/strheap.asm strheap_engine), a pure-RAM leaf.
                                ; Main-ROM stubs: basic/str-engine.asm `call_strheap` + one SH_* wrapper per op.
                                ; Op 0 (ALLOC) is not issued by main.
SUBROM_IDX_PU_TOFIELD equ 6     ; PRINT USING format scanner: emits leading literals and identifies the next
                                ; field (sub/printusing.asm pu_tofield_tenant), a pure PU_*-RAM leaf; main-ROM stub
                                ; basic/printusing.asm `pu_to_field`
SUBROM_IDX_PU_TAIL   equ 7      ; PRINT USING trailing-literal emitter (sub/printusing.asm pu_tail_tenant);
                                ; main-ROM stub `pu_emit_tail`
SUBROM_IDX_GRAPHICS  equ 8      ; the SCREEN-2 geometry engine (sub/graphics.asm graphics_tenant), dispatched on
                                ; GFX_OP (0 = floor self-test, 1 = PSET/PRESET plot, 2 = POINT read). Main-ROM stubs:
                                ; basic/graphics.asm ex_pset/ex_preset/ev_f_point; IX = SUBROM_ENTRY_BASE_P0 + 3*8 = $0028
; Page-1 dispatch. Index 0 (not listed here) is the page-1 ping (sub/sub.asm sub_p1_ping).
; Evidence: docs/spec-basic-subrom-mathpack.md §2.
SUBROM_ENTRY_BASE_P1 equ $4010  ; sub-ROM page-1 jp-table base (the disk $4010 DSKIO convention)
SUBROM_IDX_SQR       equ 1      ; fp_sqrt tenant (sub/sub.asm); main-ROM stub basic/expr.asm `evmc_sqr`
SUBROM_IDX_ATN       equ 2      ; fp_atan tenant (sub/fp_atan.asm); main-ROM stub basic/expr.asm `evmc_atn`
SUBROM_IDX_EXP       equ 3      ; fp_exp tenant (sub/fp_exp.asm); main-ROM stub basic/expr.asm `evmc_exp`
SUBROM_IDX_LOG       equ 4      ; fp_log tenant (sub/fp_log.asm); main-ROM stub basic/expr.asm `evmc_log`
SUBROM_IDX_POW       equ 5      ; fp_pow tenant (sub/fp_pow.asm): the `^` operator's int-path
                                ; square-and-multiply / frac-path EXP(y*LOG(x)) body. Main-ROM stub is basic/
                                ; float-arith.asm `combine_pow`.
SUBROM_IDX_SIN       equ 6      ; fp_sin tenant (sub/fp_sin.asm): the shared sn_kernel + SIN's own
                                ; quadrant select. Main-ROM stub basic/expr.asm `evmc_sin`
SUBROM_IDX_COS       equ 7      ; fp_cos tenant (sub/fp_sin.asm, same sn_kernel); main-ROM stub
                                ; basic/expr.asm `evmc_cos`
SUBROM_IDX_TAN       equ 8      ; fp_tan tenant (sub/fp_sin.asm): SIN(x)/COS(x) over the same sn_kernel;
                                ; main-ROM stub basic/expr.asm `evmc_tan`
SUBROM_IDX_RND       equ 9      ; fp_rnd tenant (sub/fp_rnd.asm): the 14-digit BCD LCG advance;
                                ; main-ROM stub basic/expr.asm `evmc_rnd`
SUBROM_IDX_FORMAT    equ 10     ; format_tenant (sub/format.asm): CALL FORMAT's sector-build/write bulk
                                ; (shared basic/format-body.inc), reached via its own sub-local CALSLT write path
                                ; (main's write_sector/dskio_calslt are page-1 main-resident, invisible to a
                                ; page-1 tenant). Main-ROM stub: basic/format.asm `do_format`'s fmt_dispatch;
                                ; the interactive 360k/720k menu stays main-side (console I/O).
SUBROM_IDX_SCANSTMT  equ 11     ; scan_stmt_end tenant (sub/errtrap.asm): RESUME NEXT's statement advance; a
                                ; pure leaf that walks tokenised program RAM text and calls nothing in main.
                                ; Main-ROM stub: basic/interp.asm `ex_resume`'s res_next arm.
SUBROM_IDX_FATPRIM   equ 12     ; fatprim_tenant (sub/fatprim.asm), selector-dispatched on DISKOP_OP, a pure
                                ; RAM+BIOS(CALSLT) leaf. One live row, 23 (OPEN's FCB header stamp, via
                                ; fatprim_bounce); the primitive rows are retired and no resident shims remain.
SUBROM_IDX_DIRVERB   equ 13     ; dirverb_tenant (sub/dirverb.asm): the directory-verb I/O bodies,
                                ; selector-dispatched (DISKOP_OP picks KILL's delete loop vs NAME's dir-entry
                                ; stamp); calls the fatprim primitives (fat_delete / read_sector /
                                ; fatprim_write_sector) sub-locally; a pure RAM+BIOS(CALSLT) leaf. Main-ROM
                                ; heads: the repack `ELSE` branches of do_kill/do_name (basic/files.asm).
SUBROM_IDX_PLAY_PARSE equ 14    ; play_parse_tenant (sub/playparse.asm): the PLAY MML parser, a pure RAM
                                ; leaf: reads the per-voice (ptr,len) from the VCBs + AUDIO_VMASK, parses each
                                ; MML string into its VOICxQ ring buffer, sets MUSICF last. Only ex_play
                                ; (basic/play.asm) computes IX = SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_PLAY_PARSE.
SUBROM_IDX_KEYSTR    equ 18     ; keystr_tenant (sub/keystr.asm): KEY n,"str", KEY LIST, and the ten
                                ; function-key defaults at cold boot. page 0: RAM in, RAM out; its only calls,
                                ; pchar and print_crlf, are main page 1. Op in KEYARG.
SUBROM_IDX_FILESTMT  equ 19     ; file_tenant (sub/filestmt.asm): OPEN / CLOSE / MERGE / MAXFILES, C = the
                                ; token, HL = the cursor; DE / HL out = the main continuation (main's ex_file).
                                ; page 0, calling main back through the sub ROM's own p0cb.
SUBROM_IDX_LOFU32    equ 13     ; lofu32_tenant (sub/lofu32.asm): LOF's / LOC's 32-bit DE:HL -> ARGA as
                                ; an unpacked FPNUM, for ev_ff_lof to pack as a double. page 1 index 13:
                                ; registers in, RAM out.
SUBROM_IDX_PUEMIT    equ 16     ; pu_emit_tenant (sub/printusing.asm): PRINT USING's numeric PAD + EMIT,
                                ; built into DETOKBUF for the resident stub to drain (it cannot call pchar
                                ; itself, hence the buffer, as pu_to_field does). page-0 index space.
SUBROM_IDX_PUSIGN    equ 15     ; pu_sign_tenant (sub/printusing.asm): PRINT USING's `+` / `-` sign
                                ; placement. page-0 index space; pure RAM work over NUMBUF + PU_FLAGS, no
                                ; main-ROM call, so it satisfies the page-0 closure rule.
SUBROM_IDX_LINEEDIT  equ 15     ; lineedit_tenant (sub/lineedit.asm): the numbered-line editor's TXTTAB
                                ; memmove engine: store_line's insert/delete body (prog_find_del/delete_at/
                                ; open_gap/copy) + the relink loop, dispatched on LE_OP (0 = process
                                ; store/delete via SL_NUM/SL_TOK, 1 = relink only, for cload.asm's `call relink`
                                ; sites). Calls vars_reset directly (page-0 low-region resident, in the
                                ; resident-ABI import list). Main-ROM stubs: basic/program.asm
                                ; `store_line`/`relink`.
SUBROM_IDX_READVAL   equ 10     ; readdata_tenant (sub/readdata.asm): the READ/DATA value engine. page-0
                                ; index 10 (the page-1 table's own index 10 is FORMAT; the two spaces are
                                ; separate). Result rides back in RDV_ST/RDV_VAL. Page-0 indexes 11 and 12
                                ; are retired and unused.
SUBROM_IDX_LRSETST   equ 13     ; lrset_store_tenant (sub/lrsetst.asm): the LSET/RSET record-field STORE
                                ; (space-fill the field, then copy min(srclen,width) bytes left- or
                                ; right-aligned). page-0 index 13 -- IX = SUBROM_ENTRY_BASE_P0 +
                                ; 3*SUBROM_IDX_LRSETST. Nothing marshals: every input is already a RAM
                                ; cell (LRSET_DEST/W/JUST, STRPTR) and there is no return value.
SUBROM_IDX_DEFFN     equ 14     ; deffn_tenant (sub/deffn.asm): DEF FN's parse -- name resolve, the two
                                ; lists walked together, the shadow slots and their ceiling. Page 0 because it
                                ; calls no eval: every step is a token walk over page-3 RAM.
SUBROM_IDX_DEFTYPE   equ 10     ; deftype_tenant (sub/deftype.asm): DEFINT/DEFSNG/DEFDBL/DEFSTR. page-1
                                ; table index 10 (the P0 and P1 tables number independently) -- IX =
                                ; SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_DEFTYPE.
SUBROM_IDX_CASMATCH  equ 16     ; casmatch_tenant (sub/casmatch.asm): the cassette name-match/data-skip
                                ; engine (cas_open_match + cas_skip_data, basic/cload.asm). A pure RAM+BIOS leaf
                                ; (TAPION/TAPIN + CAS_WANT*/CAS_HDRNAME/CAS_HDRID/CAL_BUF/CAL_CNT): no register
                                ; marshalling, only the CM_STATUS byte (CF cannot ride back through
                                ; subrom_call). Only basic/cload.asm `cas_open_match` computes IX =
                                ; SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_CASMATCH.
SUBROM_IDX_TITLE     equ 17     ; title_tenant (sub/title.asm): the startup header (show_title + banner_text,
                                ; basic/title.asm). page 1, because its only edges are INITXT/CHPUT, which are
                                ; page-0 BIOS and so invisible to a page-0 tenant. No arguments, no result, no
                                ; RAM state. Only basic/title.asm `show_title` computes IX =
                                ; SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_TITLE, and it needs no absent-sub-ROM
                                ; error path: printing no header is a fine degradation.
SUBROM_IDX_FCBNAME   equ 18     ; fcbname_tenant (sub/fcbname.asm): the disk 8.3-FCB-name builder
                                ; build_83_name. page 1 (the page-0 table is full to the $0038 vector); a pure RAM
                                ; leaf with an inlined upcase clone. Marshals HL/CF via BN_PTR/BN_STAT. Only
                                ; basic/bload.asm `build_83_name` (repack branch) computes IX =
                                ; SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_FCBNAME.
SUBROM_IDX_CIRCLEPARSE equ 19  ; circleparse_tenant (sub/circleparse.asm): CIRCLE's whole grammar walk +
                                ; angle/aspect float math, as an eval-bounce co-routine. page 1 (reaches the
                                ; low-region float pack, the fp_sqrt pattern); bounces eval/parse_coord back to
                                ; the resident ex_circle servicer via GFX_DREQ/GFX_DPTR. IX =
                                ; SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_CIRCLEPARSE.
SUBROM_IDX_BLOAD     equ 20     ; bload_tenant (sub/bload.asm): the BLOAD verb body -- device dispatch, the
                                ; cassette load loop and a disk file's 8.3 name. page 1. The disk load itself is
                                ; disk.rom's (hk_dpbload, FOPEN_SEL_BLOAD). Input BL_PTR, output BL_STAT; IX =
                                ; SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_BLOAD. The ,R handoff stays resident
                                ; (basic/bload.asm load_handoff).
SUBROM_IDX_SAVE      equ 21     ; save_tenant (sub/save.asm): the two tape write engines only
                                ; (SV_OP_BSV_CAS / SV_OP_SAV_CAS); BSAVE / SAVE to disk are disk.rom's. page 1.
                                ; The parse stays resident (it calls `eval`), so nothing but SV_OP/SV_STAT rides;
                                ; IX = SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_SAVE.
SUBROM_IDX_ERRMSG    equ 22     ; errmsg_tenant (sub/errmsg.asm): the fourteen ERR codes zerobas never raises
                                ; but must still print. page 1: its only outward edge is CHPUT, page-0 BIOS,
                                ; invisible to a page-0 tenant, and main's own printer (print_string / print_msg,
                                ; main page 1) is unreachable from a page-1 CALSLT. Nothing marshals: the sole
                                ; input is ERRFLG. Reached from print_msg_stopcr's MSGESC_SUB arm (basic/
                                ; program.asm `pm_sub`), the only site that computes IX =
                                ; SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_ERRMSG.
SUBROM_IDX_PUNUM     equ 24     ; pu_num_tenant (sub/punum.asm): PRINT USING's numeric renderer. page 1,
                                ; because it calls flt_fmt in the main low region.
SUBROM_IDX_SEQIO     equ 28     ; seqio_tenant (sub/bload.asm): EOF() on a TAPE channel, H = its mode,
                                ; the answer in SEQ_EOF. page 1: it calls cal_refill.
SUBROM_IDX_CASGET    equ 27     ; casget_tenant (sub/casmatch.asm): the cassette ASCII byte source,
                                ; L = 0 serve / 1 prime. page 1: it calls TAPION/TAPIN, beside casmatch's cal_refill.
SUBROM_IDX_CURSOR    equ 26     ; cursor_tenant (sub/cursor.asm): the line editor's block cursor,
                                ; E=1 show / E=0 remove. page 1: it calls RDVRM/WRTVRM.
SUBROM_IDX_READLINE  equ 25     ; readline_tenant (sub/readline.asm): the screen editor's line reader;
                                ; main's read_line/rl_loop are a stub for it.
SUBROM_IDX_PARSELN   equ 23     ; parseln_tenant (sub/lineno.asm): the ASCII line-number scanner `dl_store`
                                ; runs once per typed/loaded numbered line. page 1: the body calls nothing at
                                ; all, so it needs neither island's privilege, and the page-0 table is full to
                                ; the $0038 vector (sub/sub.asm). Marshals BC/HL back through PLN_NUM/PLN_PTR;
                                ; HL rides in through subrom_call. Sole caller basic/program.asm `parse_lineno`.
SUBROM_IDX_GRPPRT    equ 29     ; grpprt_tenant (sub/grpprt.asm): one byte of PRINT # to OPEN "GRP:",
                                ; E = the byte. page 1: it CALSLTs the graphics tenant's plot on this ROM's
                                ; page 0 (BIOS is page 0).
SUBROM_IDX_EDCTRL    equ 30     ; edctrl_tenant (sub/edctrl.asm): the editor's CTRL-B/E/F/N/U, key in
                                ; RL_KEY, A = 0 handled. page 1: RDVRM/WRTVRM through main-low rl_vpeek / rl_vpoke.
SUBROM_IDX_FRELIVE   equ 31     ; frelive_tenant (sub/frelive.asm): FRE(n)'s live-stack depth, HL = the
                                ; result word's address, DE = the mark.
SUBROM_IDX_LOADSAVE  equ 32     ; ls_tenant (sub/loadsave.asm + sub/tapeprog.asm): SAVE / CSAVE / BSAVE /
                                ; LOAD / CLOAD / BLOAD / RUN <name>, C = the token, HL = the cursor; DE / HL out
                                ; = the main continuation (main's ex_ls). page 1, calling main back through
                                ; p1cb (sub/sub.asm).
SUBROM_IDX_SCRSTMT   equ 33     ; scr_tenant (sub/scrstmt.asm + sub/pgmedit.asm): SCREEN / COLOR / WIDTH / KEY
                                ; and DELETE / AUTO / RENUM, C = the token, HL = the cursor; DE / HL out = the
                                ; main continuation (main's ex_scr). page 1, calling main back through p1cb.
SUBROM_IDX_BEEP      equ 34     ; beep_tenant (sub/beep.asm): BEEP's body, direct PSG I/O and a counted
                                ; delay; nothing in, nothing out (main's ex_beep, basic/sound.asm). page 1.
SUBROM_IDX_PAINT     equ 35     ; paint_tenant (sub/paintbios.asm): the BIOS's PNTINI / SCANR / SCANL, C = the
                                ; op (0 / 1 / 2), from the page-0 stub bios_scanr (basic/biosfnk.asm). page 1.
SUBROM_IDX_LOADWALK  equ 36     ; lw_tenant (sub/loadwalk.asm): LOAD's line walk over a file disk.rom read in
                                ; place, from main's dpl_walk (basic/cload.asm). page 1.
; EXBRSA ($FAF8): the published MSX2 work-area cell for the MSX2 SUB-ROM slot id. Not written: it belongs to the
; real MSX2 SUB-ROM, ours is its own (marker "ZB"), and both MSX1 references leave it 0. Our dispatch reads
; SUBSLOT. Kept as a documented address (MSX2 TH work-area map).
; Evidence: scratchpad/subsig_probe.out.
EXBRSA          equ     $FAF8

; --- D-MSGENC: error-message phrase escapes -- RETIRED BY DT-6 ----------------
; The error-message phrase escapes no longer exist: every message is plain text, and only MSGESC_SUB (below)
; is a special byte.

; --- D-MSGSUB: the SUB-ROM-HOSTED marker (docs/spec-basic-msgsub.md §3.1) -----
; A message body that is just this byte means "the text lives in the sub-ROM page-1 tenant SUBROM_IDX_ERRMSG,
; keyed on ERRFLG"; print_msg_stopcr's pm_sub arm dispatches and the tenant emits through BIOS CHPUT. Main keeps
; the CRLF and the run-mode " in <line>" suffix.
; It is the only byte below $20 a message body may contain (tests/test_msgenc.py refuses any other control
; byte); the decoder tests it and pchars everything else.
MSGESC_SUB      equ     6       ; body = this byte alone -> the sub-ROM tenant

; --- D-WSZERO S11 (2026-10-15): the host-fit guards ---------------------------
; Transient cells moved into idle published bytes. Each guest's last byte must stay below its host's next
; neighbour; a widening that runs into the reference's next cell fails the build here.
; Evidence: scratchpad/s11_plan.md.
    IF GFX_DVAL + 2 > $FC9B
                db      S11_DRAW_CELLS_OVERRAN_TRPTBLS_TAIL
    ENDIF
    IF GFX_DTY + 2 > ERRFLG
                db      S11_DRAW_TARGET_OVERRAN_INTO_ERRFLG
    ENDIF
    IF RL_COL0 + 1 > SUBSLOT
                db      BOOTCELLS_READLINE_CELLS_OVERRAN_INTO_SUBSLOT
    ENDIF
; SUBSLOT_OK must sit past trap_init's fill (ZTRAP..TRAPSVC), which runs at every clear_vars, and SUBSLOT
; inside the MSX2-only bytes $FAF5-$FB02 (at $FB03 the RS-232C work area starts).
    IF SUBSLOT_OK <= TRAPSVC
                db      BOOTCELLS_SUBSLOT_OK_INSIDE_TRAP_INITS_FILL
    ENDIF
    IF SUBSLOT > $FB02
                db      BOOTCELLS_SUBSLOT_PAST_THE_MSX2_ONLY_BYTES
    ENDIF
; ...and the control pool's six pointers inside TRPTBL's reserved tail, below GFX_DVAL.
    IF CSP <= SUBSLOT_OK || FSP + 2 > GFX_DVAL
                db      BOOTCELLS_CONTROL_POOL_LEFT_THE_TRPTBL_TAIL
    ENDIF
; ...PRGEND and DATASTATE after it, still below GFX_DVAL.
    IF PRGEND < FSP + 2 || DATASTATE < PRGEND + 2 || DATASTATE + 1 > GFX_DVAL
                db      BOOTCELLS_PRGEND_DATASTATE_LEFT_THE_TRPTBL_TAIL
    ENDIF
    IF GFX_Y2 + 2 > GFX_DPTR
                db      S11_LINE_ENDPOINTS_OVERRAN_INTO_GFX_DPTR
    ENDIF
    IF GFX_CYC + 2 > FN_BASE
                db      S11_CIRCLE_CELLS_OVERRAN_INTO_THE_FN_FRAME
    ENDIF
    IF GFX_ASPS + 2 > $F672
                db      S11_CIRCLE_ASPECT_OVERRAN_INTO_MEMSIZ
    ENDIF
    IF GFX_SC + 2 > ATRBYT
                db      S11_SPRITE_CELLS_OVERRAN_INTO_ATRBYT
    ENDIF
    IF GFX_VLEN + 1 > $F41C
                db      S11_SPRITE_LENGTH_OVERRAN_INTO_CURLIN
    ENDIF
    IF GFX_SSIZE + 1 > PU_FMTD
                db      S11_SPRITE_SIZE_OVERRAN_INTO_PU_FMTD
    ENDIF
    IF GFX_SFLAGS + 1 > $F959
                db      S11_SPRITE_FLAGS_OVERRAN_INTO_QUETAB
    ENDIF
    IF KEYARG + 1 > RNDX
                db      S11_KEYARG_OVERRAN_INTO_RNDX
    ENDIF
    IF TKVALEND + 2 > ARGA
                db      S11_TOKENISER_CELLS_OVERRAN_INTO_ARGA
    ENDIF
    IF GFX_DDY + 2 > SW_ADDR
                db      S11_DRAW_DELTA_OVERRAN_INTO_SWAPS_CELLS
    ENDIF

; --- D-WSZERO S12: the overlay-fit guards --------------------------------------
; Transient cells overlay four hosts whose own users provably never run while they are live: BUF (the graphics
; draw-phase cells DRAW never touches, + RENUM), the DEF FN shadow slots (statement-only cells with no
; expression evaluation in their live range), MULPROD+DIVPAD (the scratch of leaf routines that never nest),
; and FBUFFR's idle bytes. Each guard pins a layout fact one of those proofs relies on.
; Evidence: scratchpad/s12_plan.md.
    IF GFX_POVF < LINEBUF
                db      S12_BUF_GUESTS_BELOW_BUF
    ENDIF
    IF RN_OLD + 2 > LINEBUF + 258
                db      S12_BUF_GUESTS_OVERRAN_BUF
    ENDIF
    IF GFX_PFLOOR + 2 > GFX_PPITCH
                db      S12_PAINT_UNION_OVERRAN_INTO_PPITCH
    ENDIF
    IF PU_NUM < FN_PAREA
                db      S12_FN_GUESTS_BELOW_THE_SHADOW_SLOTS
    ENDIF
    IF TKLNUM + 1 > FN_PAREA_END
                db      S12_FN_GUESTS_OVERRAN_INTO_FPERR
    ENDIF
    IF GFX_DTMP < $F7A9
                db      S12_FN_SLOT_GUESTS_INSIDE_DISKROM_BDOS_CONSOLE_SCRATCH
    ENDIF
    IF TKDIG < MULPROD
                db      S12_LEAF_GUESTS_BELOW_MULPROD
    ENDIF
    IF TKSRCSAVE + 2 > DIVPAD + 15
                db      S12_TK_CELLS_OVERRAN_INTO_WSRC
    ENDIF
    IF GFX_VBUF + 32 > DIVPAD + 15
                db      S12_SPRITE_STAGING_OVERRAN_INTO_WSRC
    ENDIF
    IF FP_OPMODE + 1 > DIVPAD + 15
                db      S12_OPMODE_OVERRAN_INTO_WSRC
    ENDIF
    IF (high TKDIG) != (high (TKDIG + 23))
                db      S12_TKDIG_CROSSES_A_PAGE__DETOK_CP_LOW_TKDIG
    ENDIF
; co-live pairs (one routine holds both): they may NOT share a byte
    IF MUL_I < MULPROD + 28
                db      S12_MUL_I_INSIDE_FP_MULS_OWN_PRODUCT
    ENDIF
    IF MUL_PP < MUL_I + 1
                db      S12_MUL_PP_ON_MUL_I
    ENDIF
    IF WIDIG + 5 > MUL_I
                db      S12_WIDIG_ON_MUL_I__WIDEN_UINT_TO_HOLDS_BOTH
    ENDIF
    IF FP_SHIFTAMT + 1 > DIVPAD
                db      S12_SHIFTAMT_INSIDE_FP_DIVS_DIVPAD
    ENDIF
    IF WIDIG + 5 > PLF_RA
                db      S12_WIDIG_ON_PLF__CADDSUB_HOLDS_FP_OPMODE_ACROSS_BOTH
    ENDIF
    IF MUL_PP + 2 > FP_OPMODE
                db      S12_MUL_PP_ON_FP_OPMODE
    ENDIF
    IF FP_OPMODE < PLF_RA2 + 2
                db      S12_FP_OPMODE_ON_PLF
    ENDIF
    IF DIVREM < FOUTBUF + 24
                db      S12_DIVREM_INSIDE_FOUTBUF
    ENDIF
    IF DIVREM + 15 > LHS_FAC
                db      S12_DIVREM_ON_LHS_FAC
    ENDIF
    IF FPD_PB < DIVREM + 8 || FPD_SLOT + 1 > DIVREM + 15
                db      DIVPACK_FPD_CELLS_OUTSIDE_DIVREMS_SPARE_BYTES
    ENDIF
    IF LHS_FAC + 8 > LHS_FACTYP
                db      S12_LHS_FAC_ON_LHS_FACTYP
    ENDIF
    IF LHS_FACTYP + 1 > DAC
                db      S12_LHS_FRAME_OVERRAN_INTO_DAC
    ENDIF
    IF TKOVF != FBUFFR
                db      S12_TKOVF_LEFT_FBUFFR_0
    ENDIF

; --- D-WSZERO S14a (2026-10-16): the overlay-fit guards ------------------------
    IF CVT != ARGB || FPNUM_SIZE != 18
                db      S14A_CVT_MUST_BE_EXACTLY_ARGB
    ENDIF
    IF MC_TYPE + 1 > TKVALEND
                db      S14A_DAC_TAIL_GUESTS_OVERRAN_INTO_TKVALEND
    ENDIF
    IF CVT_MODE != TKNZPOS || VS_TARGET_TYPE != TKSTORED || VS_TARGET_TYPE + 1 != VS_INT_VAL || VS_INT_VAL + 2 != MC_TYPE
                db      S14A_DAC_TAIL_GUESTS_MUST_NOT_SHARE_A_BYTE
    ENDIF
    IF RVDESC != TEMPBASE || TEMPBASE + 3 != FRETOP
                db      S14A_RVDESC_MUST_BE_DSCTMP_AT_THE_TEMP_POOLS_TOP
    ENDIF


; --- D-WSZERO S14b (2026-10-16): the render window in BUF -----------------------
    IF DB_WIN + DB_WINSZ > LINEBUF + 256
                db      S14B_RENDER_WINDOW_OVERRAN_BUFS_FIRST_256_BYTES
    ENDIF
    IF GFX_BAD + 1 > DB_WIN || DB_SKIP < RN_OLD + 2
                db      S14B_DETOK_CELLS_OVERLAP_THE_WINDOW_OR_S12S_BUF_GUESTS
    ENDIF

; --- D-WSZERO S14c (2026-10-16): the WSTX guards ---------------------------------
    IF LINEBUF + 1 + STRMAX != WSTX || DB_WIN + DB_WINSZ != WSTX
                db      S14C_SOMETHING_AN_EXPRESSION_RUNS_NOW_REACHES_WSTX
    ENDIF
    IF TSV_CNT + 1 > DB_WIN || TSV_PTR < DB_RESUME + 1
                db      S14C_TAPE_SAVE_CELLS_OVERLAP_THE_RENDER_WINDOW
    ENDIF

; --- D-WSZERO S14d (2026-10-16): the BUFTX guards --------------------------------
    IF BUFTX < STRSCR + 9 || GFX_DFSTK + 4*GFX_DFCAP > GFX_POVF
                db      S14D_BUFTX_GUESTS_OUTSIDE_THEIR_57_BYTES
    ENDIF
    IF FOR_SIGN + 1 > GFX_POVF || PU_DEC + 1 > GFX_POVF || GFX_DEXP + GFX_DEXP_CAP > GFX_DFTOP
                db      S14D_BUFTX_GUEST_OVERRAN
    ENDIF

; --- D-WSZERO S14e (2026-10-16): the math host guard ------------------------------
    IF SQRT_POW10 + 1 != MW_HOST + MW_N || MW_HOST + MW_N > FN_PAREA_END
                db      S14E_MATH_BLOCK_OUTSIDE_ITS_SAVED_HOST
    ENDIF

; --- D-WSZERO S14g-a (2026-10-16): the CIRCLE / LINE cells inside BUFTX ----------
    IF GFX_ENEG + 1 > BUFTX + 57 || GFX_MODE < BUFTX + 10
                db      S14GA_CIRCLE_CELLS_OUTSIDE_BUFTX
    ENDIF
; --- D-WSZERO S14g-c (2026-10-16): PRDEV inside BUF's gap ---------------------
    IF PRDEV < TSV_CNT + 1 || PRDEV + 1 > DB_WIN
                db      S14GC_PRDEV_OUTSIDE_THE_BUF_GAP
    ENDIF
