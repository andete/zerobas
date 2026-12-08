; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm (build with `pasmo -I disk`).
; shared equates: work-area / scratch / constant addresses
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- System addresses (disk/PROVENANCE.md §INIT / §BDOS) -------------------
; Sources: MSX2 Technical Handbook, work area.
SYSTEM          equ     $F37D   ; SYSTEM sysvar: BDOS entry-point word
; RAMAD0-3: the RAM slot address for each of the four pages (the standard MSX
; work-area cells the disk ROM's INIT populates so MSX-DOS can re-page RAM into
; page 0). MSX2 TH work area; that INIT populates them is confirmed by a
; black-box differential (provider-oracle-scope.md §8.8/§8.16). EXPTBL flags which
; primary slots are expanded (also declared in basic/sysvars.inc, same address).
DOS_SIG         equ     'S'*256+'D' ; in BASENT_REQ, 'D','S' = MSX-DOS was booted (MSXDOS.SYS's $50A9 call sets it; the DOS -> BASIC restart keeps it); CALL SYSTEM refuses (5) without it
DOS_TRY         equ     'T'*256+'D' ; in BASENT_REQ, 'D','T' = a boot code is being run (dos_handoff), MSX-DOS not yet; a $4022 now is the boot loader's fallback, not A>BASIC
BASENT_REQ      equ     $F33D   ; 'B','A' while BASENT restarts BASIC from MSX-DOS, 'B','D' from a boot loader's fallback: disk INIT then keeps the DOS date and skips the DOS boot; 'BA' leaves DOS_SIG in it, 'BD' asks the date and leaves 0 (2 B; a signature, so power-on RAM cannot match)
DATE_DAYS       equ     $F33B   ; the DOS date: a day count since 1980-01-01, where the CF-3300 keeps it (1461 = 1984-01-01 from boot) (2 B)
DOS_F340        equ     $F340   ; disk work-area flag the kernel reads at init (§8.33); $00 = ok (1 B)
DOS_F346        equ     $F346   ; disk work area: MSX-DOS has been booted -- CALL SYSTEM's gate (1 B)
RAMAD0          equ     $F341   ; RAM-slot id per page ($F341-$F344), MSX2 TH work area
HOKVLD          equ     $FB20   ; bit 0: the EXTBIO hook ($FFCA) is valid, MSX2 TH work area (1 B)
EXPTBL          equ     $FCC1   ; expanded-slot flags, 1 byte/primary, bit 7 = expanded
JIFFY           equ     $FC9E   ; MSX software clock, bumped by the timer ISR (MSX2 TH work area)
; FILES/LFILES emit from this ROM, so it needs the list-device entry beside CHPUT
; ($00A2, disk/init.asm) and the two SCREEN cells the wrap decision reads. All three
; are published MSX constants, so re-declaring them here cannot drift.
; A BIOS entry is reachable by a plain `call` from a hook handler: page 0 holds
; the main ROM while BASIC runs (`calbak`'s `jp CALSLT` ($001C) relies on the same).
; Under MSX-DOS page 0 is RAM and lstout_body has to page the BIOS in (disk/kernel.asm).
LPTOUT          equ     $00A5   ; MSX BIOS: send the character in A to the list
                                ; device (MSX2 TH; same class as CHPUT $00A2)
RDVRM           equ     $004A   ; MSX BIOS: read VRAM at HL -> A -- BSAVE ,S streams
                                ; its data from VRAM through it (same address as
                                ; basic/sysvars.inc)
WRTVRM          equ     $004D   ; MSX BIOS: write A to VRAM at HL -- BLOAD ,S streams
                                ; its data INTO VRAM through it (hk_dpbload; same
                                ; address as basic/sysvars.inc)
CSRX           equ     $F3DD   ; cursor column, 1-based (MSX standard work area;
                                ; same address basic/sysvars.inc declares)
LINLEN          equ     $F3B0   ; current line length = the active width (ditto)
; --- D-DISKVERB: the call-back route out of this ROM into main PAGE 1 -------
; CALSLT is the BIOS's own inter-slot call (MSX2 TH). Page 0 is never swapped
; (spec-diskbasic-hook-rearchitecture.md §2), so it stays mapped while it
; switches page 1 from this ROM to main and back. Cost: 7 B per call site and
; 0.156 ms per call.
CALSLT          equ     $001C   ; inter-slot call: IX = target, IYh = slot id
; Protocol constants duplicated from basic/sysvars.inc; the two must agree:
; main's kill_status decodes the status this selector produces. Same hazard
; class as the H_* hook equates (`make hook-equate-check` polices those, nothing
; polices these).
DISKOP_SEL_KILL equ     0       ; dirverb: KILL's fat_delete loop (sysvars.inc)
DISKOP_SEL_NAME_STAMP equ 1     ; dirverb: NAME's read+overwrite+write (sysvars.inc)
DISKOP_SEL_COPYSTASH equ 6      ; dirverb: COPY's DISK_FCB_NAME -> COPY_SRC (sysvars.inc)
DISKOP_SEL_COPY equ     7       ; dirverb: COPY's body, sector by sector (sysvars.inc)
; TO_TOKEN is the crunched `TO`, which the VG-8020 produces inside a COPY line
; too. Read straight out of the program text here, as NAME reads `AS`.
TO_TOKEN        equ     $D9     ; basic/sysvars.inc
; FILES and LFILES share ONE hook cell, so the handler reads the verb's own
; token back out of the program text to tell them apart. Both are single-byte.
; basic/sysvars.inc; oracle-locked (basic/kwtable.inc).
FILES_TOKEN     equ     $B7
LFILES_TOKEN    equ     $BB
COLON           equ     $3A     ; ':' statement separator (basic/sysvars.inc)
DISKOP_SEL_FILES equ    2       ; dirverb: FILES  -> screen, packed rows (sysvars.inc)
DISKOP_SEL_LFILES equ   3       ; dirverb: LFILES -> printer, one per line (sysvars.inc)

; --- Standard hook + entry addresses (disk/PROVENANCE.md §INIT) -------------
; HPHYD is the standard PHYDIO hook a disk ROM installs so a host's physical disk
; I/O reaches the in-slot DSKIO. Source: public MSX hook table
; (fms.komkon.org/MSX/Docs/Hooks.txt) + disk/docs/expansion-protocol.md §2
; (CF-3300 black-box trace: after boot $FFA7 held an RST 30h / slot $87 / RET).
HPHYD           equ     $FFA7   ; PHYDIO hook (5 RAM bytes, default C9)
; DSKIO entry: this ROM base ($4000) + standard disk-ROM offset +$10 (MSX2 TH,
; disk ROM interface). The HPHYD CALLF targets it cross-slot.
DSKIO_ENTRY     equ     $4010   ; our DSKIO ($4000 + $10)

; --- BASIC-extension hooks (disk/docs/disk-code-home.md §2) ------------
; On real MSX the main ROM owns the disk keywords' table and the disk ROM supplies
; their implementation through these hooks, which is why a diskless machine
; tokenises `MKI$` and then answers `Illegal function call`. Every disk verb here is
; implemented BASIC-side, so the diskless build claims the same hooks to match.
; Addresses: the MSX2 Technical Handbook hook table (grade B, docs/allowed-sources.md),
; corroborated by a black-box diff of the hook region between the VG-8020 (no disk)
; and the CF-3300 (disk): 35 slots carry an `F7 87 <addr> C9` stub there.
; The seven this ROM claims below are all among those 35 slots.
; Evidence: probes/basic/basic_probe_nodisk.py, scratchpad/hookdiff_probe.py.
H_DSKF          equ     $FE12   ; DSKF
H_MKI           equ     $FE30   ; MKI$
H_MKS           equ     $FE35   ; MKS$
H_MKD           equ     $FE3A   ; MKD$
H_CVI           equ     $FE3F   ; CVI
H_CVS           equ     $FE44   ; CVS
H_CVD           equ     $FE49   ; CVD
H_NAME          equ     $FDF9   ; NAME    (channel verbs)
H_KILL          equ     $FDFE   ; KILL
H_DSKO          equ     $FDEF   ; DSKO$. Black-box on the CF-3300: un-claiming $FDEF
                                ; flips `DSKO$ 0,0` from ERR 70 to ERR 5, un-claiming $FDF4
                                ; changes nothing. Defined twice, here and in
                                ; basic/sysvars.inc, and the two must agree: the
                                ; BASIC side consults the cell and the disk side claims it,
                                ; so a split makes our own build refuse a verb it can do.
                                ; `tools/check_hook_equates.py` refuses a divergence.
H_DSKI          equ     $FE17   ; DSKI$
H_COPY          equ     $FE08   ; COPY
H_ERRP          equ     $FEFD   ; error-print hook: this ROM prints ERR 60..71
DISKVE          equ     $F323   ; word -> a cell holding the disk-error handler's address
KEY_GETPNT      equ     $F3FA   ; MSX work area GETPNT: the key buffer's get pointer (word); co_ctl reads the
                                ; pending key through it without taking it
PRN_ECHO        equ     $F23B   ; (1 B) the printer-echo flag: Ctrl-P 1, Ctrl-N 0
DSKBUF_PTR      equ     $F351   ; word -> the DSKI$/DSKO$ sector buffer; the disk ROM writes it
                                ; at init (basic/sysvars.inc has the same cell and the reading)
; FSECTOR_BUF is not mirrored here: it arrives through disk/basic-resident-abi.inc,
; generated per build from build/basic-reloc.sym and verified by
; `make diskrom-abi-check`, so there is one definition and no drift.
; `DSKBUF_PTR` above is a hand copy of basic/sysvars.inc's value and can drift.
; field.asm's three verbs. Addresses measured on the CF-3300 by un-claiming
; each cell and seeing which verb starts answering ERR 5; consecutive, 5 apart,
; the shape a hook table has.
; Evidence: scratchpad/hookid_probe.py.
H_LSET          equ     $FE21   ; LSET
H_RSET          equ     $FE26   ; RSET
H_FIELD         equ     $FE2B   ; FIELD
H_FILE          equ     $FE7B
H_FORM          equ     $FFAC   ; CALL FORMAT: H.FORM, MSX2 TH hook table;
                                ; in the 35-cell census (docs/archive/spec-basic-nodisk.md §5.2)
; --- H_SYST: CALL SYSTEM (D-CALLSYSTEM, 2026-10-09) ---------------------------
; main's ex_call calls it for every CALL name that is not FORMAT, the name's address
; in STRSCR+1; unclaimed (diskless) its RET keeps main's Syntax error. The reference
; finds CALL handlers through the ROM header, not a hook, so the cell is our own
; choice: H.SETS (MSX2 TH hook table, Disk BASIC 2's SET), which an MSX1 BASIC never
; calls and the CF-3300's disk ROM leaves unclaimed (docs/archive/spec-basic-nodisk.md
; §5.2.2). Not $FEB7: the reference claims that one and fires it at every OPEN.
H_SYST          equ     $FDF4
H_RUNC          equ     $FECB   ; BASIC clears its program state (NEW / a typed line / RUN / the cold start):
                                ; this ROM's phase 2 and DOS boot run from it (MSX2 TH hook table)
; --- H_FOPEN: the cell every file-OPENING verb arrives at (D-DPLMOVE) --------
; (disk/docs/disk-code-home.md §2) Every disk command sits
; behind the cell the reference actually uses, so where it routes several verbs
; through one cell, so do we.
;
; Named for its class, not a verb: black-box probing found exactly one cell that
; moves OPEN"NOSUCH" and MERGE"NOSUCH", and the same one moves LOAD.
;
; CLEAN-ROOM: the address is a hook cell's, read for slot and idiom only from
; the 35-cell census (expansion-protocol.md §2). What the reference's own handler
; does there was never read or called, and nothing below depends on it.
H_FOPEN         equ     $FE5D

; --- FOPEN_SEL: which verb is asking (main -> disk.rom) ----------------------
; It aliases DISKOP_OP, as sysvars.inc already binds DEFT_STATUS and LE_STATUS
; onto DISKOP_STATUS for mutually-exclusive consumers.
; Mutual exclusion: DISKOP_OP is main -> sub-ROM-tenant. Between main
; writing FOPEN_SEL and disk.rom reading it there is one inter-slot call and no
; tenant dispatch: the hook body needs no call-backs (disk/docs/disk-code-home.md §3) and disk.rom's
; FAT engine reaches the drive through DSKIO directly, never through a tenant.
; A future arm that does call back into main must re-assert the selector
; after it returns, or move to its own cell.
;
; The selector is not read from the program text, as hk_files does with its
; token: LOAD evaluates its filename in main, before the hook is reached, so by
; then FN_RESUME points past the expression and the byte in front of it is the
; closing quote, not the verb. The selector crosses in RAM instead (disk/docs/disk-code-home.md §2).
FOPEN_SEL       equ     DISKOP_OP
HIMEM           equ     $FC4A   ; the published BASIC ceiling (MSX2 Technical Handbook work area); lowered at init
PROCNM          equ     $FD89   ; PUBLISHED: a CALL statement's name, 0-terminated (expansion-ROM STATEMENT handler)
STREND          equ     $F6C6   ; PUBLISHED: the arrays' end -- CALL FORMAT's work area starts here
FRETOP          equ     $F69B   ; the string heap's low boundary -- the work area ends below it
; MS-BASIC's published layout cells, which a disk ROM rebuilds under each
; HIMEM it claims (docs/concepts/disk-rom-host.md item 2; MSX2 TH work-area map)
MEMSIZ          equ     $F672   ; PUBLISHED: top of string space
STKTOP          equ     $F674   ; PUBLISHED: top of BASIC's stack
CNSDFG          equ     $F3DE   ; PUBLISHED (MSX2 TH): the function-key row shown (non-zero)
CURLIN          equ     $F41C   ; PUBLISHED (MSX2 TH): the line being run, $FFFF in direct mode
CALBAS          equ     $0159   ; PUBLISHED BIOS (MSX2 TH): inter-slot call into the BASIC ROM, IX = the address
ENASLT          equ     $0024   ; PUBLISHED BIOS (MSX2 TH): A = the slot, H = an address in the page; all registers changed
HO_VERLINE      equ     $7D31   ; MEASURED, NOT PUBLISHED (one host-BASIC target): the host BASIC's version line
                                ; (+ "Bytes free" on MSX1), returns -- the same on the VG-8020, the CF-2000 and the
                                ; NMS 8250
HO_RUNBUF       equ     $4173   ; MEASURED, NOT PUBLISHED: the host BASIC runs the line after HL
                                ; (= BUF+9), reached by a JP with the stack empty
SAVSTK          equ     $F6B1   ; PUBLISHED: BASIC's saved stack pointer
FILTAB          equ     $F860   ; PUBLISHED: -> the file pointer table (its next word: NULBUF)
NULBUF          equ     $F862   ; PUBLISHED: -> file #0's buffer
SLTWRK          equ     $FD09   ; PUBLISHED: 2 B per slot x page, a ROM's work-area pointer (MSX2 TH work area)
; Our slot's page-1 entry holds the work-area base the references publish
; there: the CF-3300 $F1BF (3-1), the HBD-F1 $F1C0 (1-0), each = its INIT
; HIMEM + $2A, and N lower under a foreign claim of N (measured on both references).
; Evidence: scratchpad/AE_wasize_ref.out.
SLTWRK_BASE     equ     INIT_HIMEM + $2A   ; NOT-A-CELL: $F1BF, the CF-3300's value at N = 0
RDSLT           equ     $000C   ; MSX BIOS: A = the byte at HL in slot A (MSX2 TH)
STARTUP_WORD    equ     $7D2F   ; main ROM: the word naming the machine's start-up-screen routine
INIT_HIMEM      equ     $F195   ; INIT's (first) claim: the CF-3300's HIMEM at its H.RUNC entry,
                                ; = DRVA_DPB, our lowest cell above it
                                ; Evidence: scratchpad/AE_diskhost2_ref.out.
SUB_BUILD      equ     0       ; this is the DISK build, not the sub-ROM

FOPEN_SEL_AOPEN equ     $41     ; open an ASCII program
                                ; file and prime the sequential read -- `MERGE`
                                ; and ASCII `LOAD` alike, because on the
                                ; reference they are one mechanism (identical
                                ; 47-cell set, expansion-protocol.md §8.6a). The
                                ; selector names the operation, not the verb.
FOPEN_SEL_GETB  equ     $47     ; hand back ONE byte of the open ASCII
                                ; file. One crossing per byte is what the
                                ; reference does on these paths ($FE8A (H.INDS)
                                ; is entered once per byte and claimed on both
                                ; measured vendors). Costs
                                ; 0.156 ms/byte against the
                                ; reference's own 4.3 ms/byte
                                ; (docs/archive/spec-diskcode-eviction.md §6.2a).
                                ; Main re-asserts the selector before every
                                ; crossing, and must: it aliases DISKOP_OP and
                                ; main runs the tokeniser between byte reads.
FOPEN_SEL_SAVE  equ     $53     ; tokenised SAVE. Outside DISKOP_SEL_*'s
                                ; 0..7 range, so an idle cell can never read as
                                ; "SAVE is asking".
DISKOP_SEL_DSKO equ     4       ; mirror of basic/sysvars.inc's -- main
                                ; passes it in A on DSKO$'s second crossing of
                                ; H_DSKO / H_DSKI (DSKI$ passes DISKOP_SEL_DSKI, 5;
                                ; the gate crossing passes 0)
FOPEN_SEL_MAKE  equ     $4D     ; OPEN FOR OUTPUT -- create
                                ; DISK_FCB_NAME as the live channel's FCB (hk_fmake)
FOPEN_SEL_APND  equ     $50     ; OPEN FOR APPEND (hk_fapp)
FOPEN_SEL_RAND  equ     $52     ; OPEN ... AS #n, RANDOM (hk_frnd)
FOPEN_SEL_INP   equ     $49     ; OPEN FOR INPUT (hk_finp)
FOPEN_SEL_AUTO  equ     $58     ; AUTOEXEC.BAS's boot
                                ; probe (hk_auto) -- stage the name, mount, find,
                                ; test the size; main loads and RUNs on status 0
FOPEN_SEL_BSAVE equ     $42     ; BSAVE to disk
                                ; (hk_dpbsave) -- the 7-byte header + data. The
                                ; CF-3300's BSAVE enters $FE5D exactly once
                                ; Evidence: scratchpad/bsave_hook_run.out.
FOPEN_SEL_BLOAD equ     $5A     ; BLOAD from disk
                                ; (hk_dpbload) -- the $FE header, the offset, the
                                ; data into RAM or (`,S`) VRAM. The CF-3300's
                                ; BLOAD enters $FE5D once with DE = 1, HL = the
                                ; program-verb buffer, like LOAD / MERGE, never
                                ; $FE76, no claimed cell per byte
                                ; (disk/docs/disk-code-home.md §3; expansion-protocol.md §8.1-§8.2)
H_CHIN          equ     $FE8A   ; an INPUT channel's byte / EOF / numeric item; LOF / LOC
                                ; (hk_chin) -- A = 0 byte, 1 raw byte, 2 peek, 6 LOF,
                                ; 8 LOC; out A = the byte,
                                ; CF = the end. The CF-3300 enters $FE8A once per
                                ; byte read. A = 6 LOF / 8 LOC of any disk
                                ; channel, out DE:HL (din_lofloc)
                                ; Evidence: scratchpad/s10c_hook_run.out.
H_DGET          equ     $FE80   ; GET / PUT (hk_dget) -- A = 0 GET / 1 PUT,
                                ; C = the channel, FN_RESUME = the cursor past `#n`
H_CHOUT         equ     $FE85   ; one byte out of an OUTPUT channel (A)
H_CHCLOSE       equ     $FE62   ; CLOSE of an OUTPUT channel
FOPEN_SEL_OCHK  equ     $4F     ; OPEN's same-file check
                                ; -- is DISK_FCB_NAME open on a channel? The
                                ; CF-3300 answers `File already open` (54) to a
                                ; second OPEN of one file in every mode.
                                ; Outside every DISKOP_SEL_* range, like the rest.
                                ; Evidence: scratchpad/opensame_before.out.
FOPEN_SEL_LOAD  equ     $4C     ; Not 0: this
                                ; aliases DISKOP_OP, whose 0 is a live value --
                                ; `DISKOP_SEL_KILL equ 0` -- so a selector of 0
                                ; reads "LOAD is asking" whenever the cell is
                                ; merely idle. And $FE5D is reached on paths that
                                ; are not ours: claiming it with a 0 selector
                                ; starved the STOP-trap re-arm, because every
                                ; such call fell through into a full FAT mount
                                ; (disk/docs/disk-code-home.md §2). $4C is
                                ; outside DISKOP_SEL_*'s whole 0..7 range.
; The on-disk tokenised-BASIC marker, same value basic/sysvars.inc declares.
; A public format constant (basic/docs/spec-ascii-saveload.md), not an address,
; duplicated the way BPB_*/DIRENT_*/EOC already are in this file: it
; cannot drift with a repack the way TXTBASE/TXTMAX can (those go through the
; generated basic-resident-abi.inc instead).
BASIC_DISK_ID   equ     $FF
; The on-disk BSAVE marker, under the same rule (basic/sysvars.inc declares the
; same value): BSAVE's write engine (basic/sv-bsvdisk.inc) runs in this ROM.
BSAVE_DISK_ID   equ     $FE
; Selector values 1..3 are reserved for OPEN, MERGE and SAVE: they
; route to this same cell and add selector values rather than claiming cells of
; their own. An unrecognised selector returns CF=0 -- "not mine" -- and main
; carries on, which makes adding an arm a local change.

; --- Disk scratch RAM (disk/PROVENANCE.md §Scratch RAM) --------------------
; (GETDPB writes the 18-byte DPB into the CALLER's buffer per MSX2 TH, so the disk
; ROM reserves no local DPB area.)
;
; the $F37D door, the current drive and the FDC driver state, placed outside the CF-3300's buffer spans
F37D_DOOR       equ     $F331   ; the $F37D target, a 5-byte CALLF door -- the CF-3300's place (5 B)
DSK_CURDRV      equ     $F33F   ; the logical drive the one physical drive holds now -- 0 A:, 1 B: (1 B)
                                ; the CF-3300's own current-drive cell -- 00 -> 01 -> 00
                                ; with its A: / B: prompts
; The FDC block sits in $F313-$F31A -- 16 B the CF-3300 clears at INIT and never writes in any measured scenario,
; zero at every step (the CF's RET-stub table is $F24E-$F2B7, not here)
; Evidence: scratchpad/drvswap_probe.py.
DBUF_TAG        equ     $F23F   ; the logical sector SECTOR_BUF holds, set only by SEQREAD's
                                ; own load; $FFxx = nothing -- the CF-3300's data-buffer tag cell (2 B)
DSK_MEDIA       equ     $F313   ; the media ID DSKIO seats sectors by (bit 0 two sides, bit 1 8 a track) (1 B)
FDC_IFF         equ     $F314   ; saved caller IFF2 across a sector op (1 = was EI) (1 B)
FDC_CNT         equ     $F315   ; remaining sector count (1 B)
FDC_LSEC        equ     $F316   ; current logical sector (word)
FDC_DEST        equ     $F318   ; current transfer address (word)
FDC_TRY         equ     $F31A   ; read attempt counter (1 B)

; Sector buffer (512 bytes) — DSKIO reads land here for FAT12 parsing.
; This is main's FSECTOR_BUF, and WBUF below is main's FWBUF: one data buffer and
; one metadata buffer shared by both ROMs, as the reference does. It is safe because
; no channel's data is held in either buffer between crossings: each handler fills
; what it needs from the channel's FCB row (a random PUT's held sector is tagged by
; RND_HSEC and checked before every engine read).
; BDOS ($F37D) and PHYDIO called from a user's machine code while a BASIC file is
; open are not bracketed and are declared outside the contract. disk.asm asserts
; both equalities at build time.
; Placed at the CF-3300's file-data buffer (its DRVTBL +7).
; Evidence: scratchpad/bufaudit.py.
SECTOR_BUF      equ     $ED95   ; 512-byte sector buffer ($ED95..$EF94) = main FSECTOR_BUF

; --- FAT12 geometry + iterator state (disk/PROVENANCE.md §Scratch RAM) ------
; The 7 geometry cells are the engine's decoded copy, re-derived by fat_mount at
; the start of every file operation -- per-call cells, in the CF-3300's kernel
; working cells $F2B8-$F2C3 (MSXDOS.SYS writes only $F304-$F308 there, measured).
; Keep this order: fatfits' `ld hl, (FAT_SECPERCLUS)` reads two adjacent bytes.
; Filled by fat_mount from the on-disk BPB; the file iterator walks the cluster
; chain using them. Own-choice free page-3 RAM.
FAT_SECPERCLUS  equ     $F2B8   ; sectors per cluster (byte)
FAT_FATSTART    equ     $F2B9   ; first FAT sector (= reserved sectors) (word)
FAT_FIRSTROOT   equ     $F2BB   ; first root-directory sector (word)
FAT_TOTCLUS     equ     $F2BD   ; total clusters + 2, from fat_mount (word)
FAT_FIRSTDATA   equ     $F2BF   ; first data sector (word)
; FAT_CURCLUS / CLUSSEC sit in the CF-3300's kernel working cells $F300-$F302
; (free there: MSXDOS.SYS writes $F304-$F308); $F302 is the CF's candidate for
; its allocation hint.
FAT_CURCLUS     equ     $F300   ; current cluster in the open file's chain (word)
FAT_CLUSSEC     equ     $F302   ; sector index within current cluster (byte)
; FAT_FIRSTCLUS + FAT_FILESIZE (6 B, contiguous: asserted at fat_found's copy) live in
; the CF-3300's kernel working cells $F31D-$F322 -- measured 0 at every CF step,
; outside DSK_STAMP ($F31B) and the FDC cells ($F313-$F31A). Per call (every BDOS
; path reloads them from its FCB or the directory).
FAT_FIRSTCLUS   equ     $F31D   ; first cluster of the found file (word)
FAT_FILESIZE    equ     $F31F   ; file size in bytes (4-byte LE)
; numFATs / secPerFAT cached at mount so the write path can sync every FAT copy
; without re-reading the boot sector (which would clobber SECTOR_BUF mid-flush).
FAT_NUMFATS     equ     $F2C1   ; number of FAT copies (byte; from BPB +16) (1 B)
FAT_SECPERFAT   equ     $F2C2   ; sectors per FAT copy (word; from BPB +22)
; This ROM's own slot byte, captured from A at INIT entry (disk/PROVENANCE.md
; §INIT) and used to build the HPHYD CALLF operand, H.RUNC's and the $F37D
; bridge's inter-slot calls. It lies inside the RAM INIT claims ($F195 up,
; INIT_HIMEM), so a cartridge scanned after ours cannot write over it before H.RUNC.
; Both references use the whole of $F195-$F37F as the disk ROM's own work area
; (measured on the CF-3300 and HBD-F1), so the cell is ours to arrange.
; HOOK_SLOT, CLAIM_D and VERIFY_F stay clear of $F1C5-$F1C8, which a foreign
; claim of 440..473 B covers (the CF-3300 installs up to 473 and keeps nothing fixed
; below $F1C9). Two of them are copies of published DRVTBL cells.
; Evidence: scratchpad/AE_claim473_1.out, scratchpad/claimuse_probe.py.
HOOK_SLOT       equ     $F348   ; our slot byte = DRVTBL+0 itself (INIT copies it there) (1)
; CLAIM_D: a cartridge scanned before ours that claimed N bytes (HIMEM = $F380 - N
; at our INIT) moves every number the references publish by -N and leaves every
; cell where it is. init_gate stores the claim here as the value $4030 hands
; MSX-DOS, GETWRK_AREA - N (N = 0: $DD0E), so $4030 stays `ld hl,(CLAIM_D) / ret`;
; layout_rebuild's callers pass their HIMEM as an offset from GETWRK_AREA and it
; adds this cell. It is the published DRVTBL+3 ($F34B, the same value INIT puts
; there), inside the fixed area, which no claim takes from us.
; Evidence: scratchpad/AE_schemeD.md, scratchpad/AE_wasize.md.
CLAIM_D         equ     $F34B   ; $4030's work-area value, GETWRK_AREA - N = DRVTBL+3 itself (2 B)
VERIFY_F        equ     $F23C   ; (1 B) a fixed-area byte nothing else writes. BDOS VERIFY: 0 off, else on -- verify_body stores E, INIT clears it,
                                ; DSKIO's write reads each sector back while set; own cell
CLAIM_NMAX      equ     473     ; NOT-A-CELL: the largest foreign claim followed -- the CF-3300's
DPBLIST         equ     $F355   ; (2 B) the published DPB-pointer list's drive-A word (the CF-3300 has
                                ; its DPB's address there at every N)
; BDOS_SRCHIDX -- persistent root-directory search cursor for the runtime
; SFIRST ($11) / SNEXT ($12) dir-search entries. Absolute 0-based
; index of the NEXT root-dir entry to examine: SFIRST sets it to (first-match+1),
; each SNEXT resumes there and updates it to (its-match+1). SNEXT reconstructs the
; sector cursor from this index alone (>>4 = sector, &15 = entry-in-sector) so it
; never persists FAT_DIRSEC/FAT_DIRREM across calls (those alias the loader
; fat_find/fat_dir_create path). Word (rootEnts <= 254; a word keeps the >>4
; sector math clean).
; DOS-phase-only (dead during BASIC/loader); SFIRST always seeds it before any
; SNEXT reads it, so no init-time build is needed. See disk/PROVENANCE.md §BDOS.
; Placed where the CF-3300 keeps its working entry's root index ($F2FE-$F2FF).
; Evidence: scratchpad/AE_drvswap.out.
BDOS_SRCHIDX    equ     $F2FE   ; runtime dir-search cursor (word)
; The runtime DTA base (where SFIRST/SNEXT write the found 32-byte dir image) is
; the disk work-area's current-DTA cache at the fixed address $F23D. The stock
; SETDTA-time routine ($5058) writes the new DTA pointer there and stock's SFIRST
; reads it back; on ours the $5058 veneer (setdta_cache_body) caches DE there and
; SFIRST/SNEXT read it fresh each call. Black-box pinned (entry DE=DTA, write-target
; $F23D); no stock code decoded. See disk/kernel-console.asm setdta_cache_body /
; docs/tier2-m19-spec.md.
DOS_DTAPTR      equ     $F23D   ; disk work-area current-DTA cache (word, LE)
; FAT12 working scratch (transient within a single call)
FAT_PARITY      equ     $F2EC   ; nonzero = odd cluster, 0 = even (FAT12 nibble pack; fat_write_fat_entry's) (1 B)
; An FAT entry is addressed in the image, FAT_IMG + cluster * 3 / 2; $F2ED-$F2F0 are free.
; FAT_IMG -- the mounted disk's whole FAT (copy 0), read by fat_mount (img_load) at every mount: the CF-3300's
; drive-A image place, sized for its largest FAT, 3 sectors. A FAT over 3 sectors is refused
; at the mount (the CF never reads one). Every FAT read and patch is here. A patch marks drive A's image dirty
; (IMG_ST bit 7) and img_flush writes the whole image to every copy at the
; operation's end (the CF-3300's write-back); drive B's patch is still written through, its sector(s)
; at once. The image holds the MOUNTED disk's FAT whatever its drive letter
; (one physical drive, reloaded at every mount).
FAT_IMG         equ     $E595   ; drive A's FAT image ($E595..$EB94, 1536 B)
; IMG_ST -- the image's state, in the CF-3300's own cell just under A's
; image. Bit 0: FAT_IMG holds drive A's disk's FAT, loaded by a full mount (img_load) and not
; invalidated since. Set only by img_load with DSK_CURDRV = 0; cleared (img_inval, disk/kernel.asm) at INIT, at
; every swap prompt, at the start of every full mount, by FORMAT, WRABS, DSKO$, a write through the $4010 entry,
; and by any failed DSKIO in bdos_dskio. Read by fat_mount's skip (mnt_keep) and mnt_if.
; With CTRL held FCB slot 6 covers it, as it covers the image.
; Bit 7 = DIRTY -- the image holds FAT patches the disk does not (set by
; fat_write_fat_entry on drive A; cleared by img_flush once every copy is written and read back). img_inval writes
; a dirty image back before it clears the byte; mnt_keep's full mount and a failed transfer clear bit 0 only, so a
; dirty image is never read over and a failed write-back is tried again.
IMG_ST          equ     $E594   ; FAT image state: bit 0 = the current drive's image loaded and valid, bit 7 = dirty (1 B)
FAT_NAMEPTR     equ     $F2F1   ; -> 11-byte search name (word)
FAT_DIRSEC      equ     $F2F3   ; current root-dir sector being scanned (word)
FAT_DIRREM      equ     $F2F5   ; root-dir sectors remaining to scan (word)

; --- BDOS / FCB layer (disk/PROVENANCE.md §BDOS interface) ------------------
; CP/M-compatible FCB file access reached through the SYSTEM-sysvar vector
; INIT installed. Call number in C, FCB pointer in DE; result in A (MSX2 TH,
; MSX-DOS BDOS call conventions). Names in the FCB are an 11-byte 8.3 field at
; +1 (8 name + 3 ext, space-padded, upper-case) — exactly the layout fat_find
; consumes. The DTA defaults to $0080 (page 0) but is settable via BDOS $1A —
; BLOAD points it at a writable page-3 buffer (page 0 is BIOS ROM under Disk
; BASIC, so the $0080 default would silently fail there).
BDOS_F_STROUT   equ     $09     ; '$'-terminated string output (MSX2 TH, MSX-DOS BDOS table)
BDOS_F_OPEN     equ     $0F     ; FCB Open           (MSX2 TH, MSX-DOS BDOS table)
BDOS_F_SFIRST   equ     $11     ; FCB Search First   (MSX2 TH, MSX-DOS BDOS table)
BDOS_F_SNEXT    equ     $12     ; FCB Search Next    (MSX2 TH, MSX-DOS BDOS table)
BDOS_F_CLOSE    equ     $10     ; FCB Close          (MSX2 TH, MSX-DOS BDOS table)
BDOS_F_SEQRD    equ     $14     ; FCB Sequential Read(MSX2 TH, MSX-DOS BDOS table)
BDOS_F_SEQWR    equ     $15     ; FCB Sequential Write (MSX2 TH, MSX-DOS BDOS table)
BDOS_F_CREATE   equ     $16     ; FCB Create file    (MSX2 TH, MSX-DOS BDOS table)
BDOS_F_SETDTA   equ     $1A     ; Set DTA Address (DE=new DTA) (MSX2 TH, MSX-DOS BDOS table)
BDOS_F_RDBLK    equ     $27     ; Random Block Read (RDBLK) (MSX-DOS BDOS table; the
                                ; MSX-DOS-1 boot loads MSXDOS.SYS through this — a3 §8.9)
DTA_DEFAULT     equ     $0080   ; default Disk Transfer Area (MSX2 TH, BDOS conv.)
RECSIZE         equ     128     ; sequential-read record size (MSX2 TH, FCB seq I/O)
RECPERSEC       equ     4       ; 512 / 128 = records per 512-byte sector (own deriv.)
; BDOS sequential-read position (own choice; free page-3 RAM after FAT scratch).
; Records consumed from SECTOR_BUF so far; RECPERSEC means "buffer exhausted,
; refill on next read". File position otherwise lives in the FAT iterator.
; A CF-3300 kernel working cell; per call.
BDOS_RECIDX     equ     $F2FD   ; the next record within SECTOR_BUF, 0..4 (1 B)
; Settable DTA pointer (BDOS call $1A). Under MSX-DOS the default DTA is page-0
; RAM at $0080; under the combined Disk-BASIC machine page 0 is BIOS ROM, so a
; SeqRead to $0080 silently fails. BDOS $1A lets the caller (BLOAD) point the
; record transfer at a writable buffer it controls. Default preserves MSX-DOS
; compatibility. Own choice for the variable location: free page-3 RAM after the
; BDOS record index. See disk/PROVENANCE.md §BDOS interface.
BDOS_DTA        equ     $F2FB   ; current DTA pointer (word; default DTA_DEFAULT)
; Bytes of the open file still undelivered, seeded from FAT_FILESIZE by Open and
; decremented one record (up to RECSIZE) per Sequential Read. Bounds the partial
; final record and the EOF point by the true file size (own choice for the
; variable location: free page-3 RAM clear of basic-core's DISK_DTA buffer
; $E4C2..$E541 and of every other disk and basic region). 4-byte LE.
; See disk/PROVENANCE.md §BDOS interface + §Scratch RAM.
BDOS_BYTESLEFT  equ     $F309   ; bytes of the open file not yet delivered (4-byte LE) -- the CF-3300's
                                ; kernel working cells $F309-$F30C (MSXDOS.SYS writes $F304-$F308, not
                                ; these); per call

; --- D-FATENG: the FAT engine's BUFFER BASES, held in RAM ---------------------
; One FAT12 engine serves BDOS and Disk BASIC with different buffers (the owner's
; ruling (b), disk/docs/disk-code-home.md §4); the bases are bound per ROM by
; equate (FAT_DBUF / FAT_MBUF below), not held in a RAM pointer.

; --- BDOS / FAT12 WRITE-back scratch (disk/PROVENANCE.md §Scratch RAM) -------
; The write side mirrors the read side's "single open file" model: at most one
; file is open for write at a time, and its position lives in these vars. The
; FCB bookkeeping POSITION fields (+12 EX, +28/29 current cluster, +30 cluster
; index, +32 CR) are a maintained mirror (tier2-m33-m32-fcb-position-
; spec.md §0/§2): wrseq_body's read branch writes them back after every
; delivered RDSEQ record so the user FCB tracks true file position byte-for-
; byte (bar +25 dirloc, out of scope); the other FCB fields
; (+14/15/16/17/24/25/26/27/31) remain untouched.
; Own-choice free page-3 RAM, clear of SECTOR_BUF / FAT_* / every basic-core
; region. See disk/PROVENANCE.md §Scratch RAM.
; Every one of these is per call: each entry seeds them before it reads them, and
; SAVE ,A reloads its cursor from FCB #0 at every crossing. So they overlay the
; per-call RDBLK block $F2CD-$F2DB (disk/init.asm, reordered for it), the 11 B run kept
; contiguous for wr_reset. No call holds both live; DIRSEC / DIROFF
; lie over RDBLK_DONE / DST only (disk/disk.asm asserts).
; Evidence: scratchpad/copyslow_s6e_overlay.md.
BDOS_WRCLUS     equ     $F2CD   ; chain-tail cluster currently being filled (word)
BDOS_WRFIRST    equ     $F2CF   ; file's first cluster, 0 until first allocated (word)
BDOS_WRSECIDX   equ     $F2D1   ; sector index within the current cluster (byte)
BDOS_WRBUFLEN   equ     $F2D2   ; bytes of the current sector in SECTOR_BUF (word, 0..512); a SEQWRITE file's are on disk already
BDOS_WRBYTES    equ     $F2D4   ; total bytes written so far = final file size, $F2D4..$F2D7
BDOS_DIRSEC     equ     $F2D8   ; logical sector holding the open file's dir entry (word)
BDOS_DIROFF     equ     $F2DA   ; byte offset of that dir entry within its sector (word)

; --- the shared FAT body's names, bound to THIS ROM's cells -
; disk/docs/disk-code-home.md §4. basic/fat-prim-body.inc is assembled
; into BOTH sub.rom and disk.rom, one source, and it spells its buffers and
; write-state in neutral names. Each ROM binds them to its OWN cells with an
; EQU. Zero bytes: an EQU emits nothing, and each ROM assembles its own instance
; of the body, so there is exactly one engine per ROM.
; A runtime pointer becomes necessary only if disk.rom's engine serves both
; BDOS and Disk BASIC: two contexts inside one assembly, which an equate
; cannot express.
; The body must not spell basic-core's `FSECTOR_BUF`: disk/basic-resident-abi.inc
; already binds it to basic-core's file buffer, because hk_lrset walks BASIC's field
; buffer across the slot, so re-pointing it would break LSET/RSET (the assembler
; reports a redefinition). The body uses
; FAT_DBUF / FAT_MBUF, and each ROM binds those to its own cells.
FAT_DBUF        equ     SECTOR_BUF      ; the body's data/sector buffer
FAT_MBUF        equ     WBUF            ; the body's FAT/dir metadata buffer
FWR_CLUS        equ     BDOS_WRCLUS     ; chain-tail cluster being filled
FWR_FIRST       equ     BDOS_WRFIRST    ; file's first cluster
FWR_SECIDX      equ     BDOS_WRSECIDX   ; sector index within the cluster
FWR_BUFLEN      equ     BDOS_WRBUFLEN   ; bytes buffered
FWR_BYTES       equ     BDOS_WRBYTES    ; total bytes written
FWR_DIRSEC      equ     BDOS_DIRSEC     ; dir entry's sector
FWR_DIROFF      equ     BDOS_DIROFF     ; dir entry's offset within it

; A SECOND 512-byte sector buffer used by the WRITE-BACK FAT/dir helpers. The
; data being accumulated for a Sequential Write lives in SECTOR_BUF; allocating a
; cluster (FAT scan) or stamping the directory entry must read/write OTHER sectors
; without disturbing that in-flight data, so the write-back metadata path uses
; this independent buffer. Own-choice free page-3 RAM.
; It is main's FWBUF. This ROM's cells lie clear of both buffers (disk.asm asserts
; the block disjoint from them), because a buffer fill of our own would otherwise
; overwrite our own state.
; Placed at the CF-3300's directory / FAT sector buffer (its DRVTBL +9 publishes
; it; DSKBUF_PTR, which points here, reads the CF's own $EB95).
WBUF            equ     $EB95   ; write-back FAT/dir sector buffer ($EB95..$ED94) = main FWBUF
; RND_HSEC, DBUF_DIRTY and DSK_STAMP sit at $EFEC-$EFF1, between the BDOS file cells
; (ending at FILES_ENTIDX $EFEB) and P1_BLIT ($EFFE), in
; the CF-3300's media-check buffer span ($EF95..), where zerobas keeps no buffer and no
; zerobas scenario of the RAM atlas writes (docs/ram-atlas.md, $EFB6-$EFFD).
; RND_HSEC -- the data sector a
; random-file PUT left in FAT_MBUF UNWRITTEN, 0 = none (sector 0 is the boot sector,
; never a record's). read_sector serves a re-read of it from the buffer and writes it
; out before any other read; rh_flush writes it on demand. Zeroed by INIT.
; (docs/spec-diskwcache.md)
RND_HSEC        equ     $EFEC   ; (2) word
; "Not yet on disk" is IMG_ST bit 7 for the whole image, written back by img_flush at an
; operation's end; nothing defers or holds.
; DBUF_DIRTY -- the data sector a sequential write
; (BDOS WRSEQ) left in FAT_DBUF ($ED95) UNWRITTEN, 0 = none (a data sector is never sector 0). The CF-3300 keeps
; it there until a WRSEQ moves to another sector, any FCLOSE, DSKRST or WRBLK writes it; directory work and RDABS
; leave it. Zeroed by INIT (rh_init).
; Evidence: scratchpad/AE_wpfile_flushpts.out.
DBUF_DIRTY      equ     $EFEE   ; (2) word
; JIFFY at the last sector command (fdc_prep sets it every
; time); DSKCHG's clock -- "unchanged" only within ~2 s of it. It must not share
; RND_HSEC's cell: every sector command would write JIFFY into the held-sector tag.
; basic/sysvars.inc holds the same address under the same name.
DSK_STAMP       equ     $F31B   ; (2)

; Random-record ($21/$22) positioning scratch — transient within a single
; rrnd_position / rrnd_sector call (no cross-call lifetime, no init needed).
; MUST be RAM: these stash a value across a register-clobbering seek/multiply
; loop, and ROM `db` cells would silently drop their stores (writes to
; the read-only $4000-$7FFF ROM image), forcing record-in-sector to 0 -> wrong
; record. Own-choice free page-3 RAM (PROVENANCE §Scratch RAM).

; $26 WRBLK (tier2-m28-blockrandom-spec.md) 24-bit positioning scratch --
; transient within a single wrblk_body call (no cross-call lifetime, no init needed).
; CONIN's own buffer state is dead whenever a BDOS FCB call (WRBLK included) is
; running, the same lifetime-disjoint reuse as RRND_RECSEC/RRND_CLUSSEC above.
; The disk ROM's per-call cells (WRBLK_* / RDBLK_* here and in disk/init.asm, the FAT
; engine's transients, P1_DEST, BOOT_SV_*, BDOS_DTA) sit in
; the CF-3300's kernel working cells $F2C4-$F2FC; the COPY_STAMP / DPSAVE_SP aliases are kept.
; $F2C4-$F2EB is below INIT's SP ($F2EC): none of these is live during INIT.
; Evidence: scratchpad/copyslow_overlay_plan.md.
WRBLK_REC       equ     $F2C4   ; the 24-bit BYTE offset of the next write (3 bytes)
WRBLK_RECSEC    equ     $F2C7   ; wrblk_seek's sector-in-cluster (1 B)
COPY_STAMP      equ     WRBLK_REC ; $F2C4..$F2C7 (WRBLK_REC..WRBLK_RECSEC, asserted in disk.asm): Disk BASIC COPY's SOURCE time/date (+22..25), carried to the
                                  ; destination as the CF-3300 does. Borrowed: only DOS WRBLK uses
                                  ; these 4 bytes, and it never runs inside a BASIC COPY (4 B)
WRBLK_RS        equ     $F2C8   ; resolved record size (FCB+14..15, 0 -> 128) (word)
DPSAVE_SP       equ     WRBLK_RS ; hk_dpsave's SP, so sv_load_error ABORTS the SAVE.
                                 ; Borrowed like COPY_STAMP: only DOS WRBLK uses it, never inside
                                 ; a BASIC SAVE (word)
WRBLK_CNT       equ     $F2DE   ; BYTES still to write this call (word, counts down to 0)
WRBLK_REQ       equ     $F2DC   ; the ORIGINAL requested count (word; WRBLK returns HL = requested,
                                ; not actual)
WRBLK_PREVCLUS  equ     $F2E0   ; cluster before the current step's advance/allocate (word);
                                ; needed to link a freshly-allocated cluster onto the true
                                ; last-good cluster (fat_advance may leave FAT_CURCLUS on a
                                ; stale EOC/free value once the chain is exhausted)
WRBLK_KEEPCNT   equ     $F2E2   ; shrink path: clusters-to-keep walk countdown (word)
WRBLK_NEXTCLUS  equ     $F2E4   ; shrink path: next cluster to free, saved across the
                                ; fat_write_fat_entry call that frees the CURRENT one (word)
; Incremental position cursor (tier2-m29-wrblk-position-cursor-spec.md) --
; persists wrblk_position_ext's iterator ACROSS calls within one wrblk_body loop
; (WRBLK_REC is strictly non-decreasing, kernel-wrblk.asm `wrblk_loop`) so a same-sector or
; next-sector call can skip the from-head fat_open+re-walk. Cross-call lifetime
; WITHIN a single wrblk_body invocation only -- wrblk_body clears CURVALID once
; before wrblk_loop.
WRBLK_CURVALID  equ     $F2CA   ; byte: 0 = iterator not yet positioned this call (1 B)
WRBLK_CURSEC    equ     $F2CB   ; word: sector-in-file the iterator currently sits
                                ; on (meaningful only when CURVALID=1)
; FAT allocator: allocation starts from the caller's last cluster, as the CF-3300's,
; so there is no allocation-hint cell (fat_alloc_cluster is reached from
; WRBLK/WRSEQ/create-then-write).
; The one-shot RR*RS size multiply (wrblk_mul_rr_rs) runs AFTER fat_find's SECTOR_BUF
; scan and BEFORE fat_dir_update's own WBUF read/write -- no fat_alloc_cluster/
; fat_write_fat_entry call happens during the multiply itself, so WBUF's tail is safe,
; transient scratch for it (WBUF is a full 512-byte sector buffer with ample unused
; tail at any instant it is not mid-I/O).
WRBLK_MULACC    equ     WBUF + 500  ; 32-bit product accumulator (LE)

; FCB / directory-entry field offsets (Microsoft FAT spec §3.4; MSX2 TH FCB).
DIRENT_FIRSTCLUS equ    26      ; first-cluster word (LE) within a dir entry
DIRENT_FILESIZE equ     28      ; file-size dword (LE) within a dir entry
EOC             equ     $0FFF   ; end-of-chain marker we write (Microsoft FAT spec §3.2)

; --- BPB field offsets within the boot sector (Microsoft FAT spec §3.1) -----
BPB_BYTSPERSEC  equ     11      ; bytes per sector (word LE)
BPB_SECPERCLUS  equ     13      ; sectors per cluster (byte)
BPB_RSVDSECCNT  equ     14      ; reserved sectors incl. boot (word LE)
BPB_NUMFATS     equ     16      ; number of FAT copies (byte)
BPB_ROOTENTCNT  equ     17      ; max root-directory entries (word LE)
BPB_FATSZ16     equ     22      ; sectors per FAT copy (word LE)

; --- FDC: National-style memory-mapped WD2793 (disk/PROVENANCE.md §FDC) -----
; Register addresses + drive-latch bit map: openMSX src/fdc/NationalFDC.cc (GPL,
; allowed for hardware register maps). Status/command bits: WD2793 datasheet.
; The registers are memory-mapped into ROM page 1 at the canonical $7FB8 window;
; the driver runs here (slot 3-1, $4000-$7FFF) and addresses them directly.
; Window extent: the National decode is PARTIAL -- these 8
; registers are MIRRORED x8 across the whole $7F80-$7FBF range, so EVERY address in
; $7F80-$7FBF aliases a register, not just $7FB8-$7FBF. No ROM code/data may live in
; $7F80-$7FBF (enforced by the FDC-window guard in runtime.asm's tail).
FDC_STATUS      equ     $7FB8   ; read = status, write = command
FDC_TRACK       equ     $7FB9   ; track register: read by fdc_seek to skip a seek to the track it is on
FDC_SECTOR      equ     $7FBA   ; sector register
FDC_DATA        equ     $7FBB   ; data register
FDC_CTRL        equ     $7FBC   ; write = drive/side/motor latch; read = IRQ/!DRQ

; Control-latch write bits (NationalFDC.cc writeMem). Single-drive machine: only
; drive A is selected (drive B would be $02 — never used).
CTRL_DRIVE_A    equ     $01     ; select drive 0 (A)
CTRL_SIDE       equ     $04     ; side select (0 = side 0, 1 = side 1)
CTRL_MOTOR      equ     $08     ; motor on

; WD2793 status-register bits (WD2793 datasheet). BUSY (bit 0) and DRQ (bit 1)
; are polled with literal `bit 0,a` / `bit 1,a` in the transfer loops (a `bit`
; index cannot take a mask), so only the error-mask bits below need symbols.
ST_LOST         equ     $04     ; lost data (Type II)
; Type II attempts that may wait for their FIRST DRQ with interrupt
; windows (when the caller had interrupts on); the attempt after them waits masked.
; FDC_IFF counts them: 1 + 2 x windowed retries used.
FDC_WINMAX      equ     3
ST_CRC          equ     $08     ; CRC error
ST_RNF          equ     $10     ; record not found (Type II)
ST_WP           equ     $40     ; write protect / write fault
ST_NOTRDY       equ     $80     ; drive not ready

; WD2793 commands. Type I flags: head-load $08 + verify $04, step-rate 0 = 6 ms.
CMD_RESTORE     equ     $0C     ; restore to track 0  ($00 + headload + verify)
CMD_SEEK        equ     $1C     ; seek to (Data reg)  ($10 + headload + verify)
CMD_READ        equ     $80     ; read sector, single record
CMD_WRITE       equ     $A0     ; write sector, single record (Type II, $A0 base)
; ($D0 = force interrupt / abort — unused: no command is ever aborted mid-flight.)

; The disk machine's boot HIMEM -- the CF-3300's, measured.
; disk/kernel-rdblk.asm install_basic_hooks.
; Evidence: scratchpad/clearmax_run.out.
DISK_HIMEM      equ     $DE77
; The CF-3300's boot HIMEM with CTRL held -- one drive, a smaller disk work
; area (measured). disk/init.asm set_ramad.
; Evidence: scratchpad/bootkeys_run.out.
CTRL_HIMEM      equ     $E48D   ; NOT-A-CELL: a HIMEM value, stored at boot

; Disk file #6's FCB on a CTRL boot.
; The CF's slot 6 there ($E584-$E5A8) overlaps the FAT image ($E595); $F0A0-$F0C4 is never written by zerobas (the
; RAM atlas, every run) -- the CF's media-buffer span, which zerobas does not use.
SLOT6_CTRL      equ     $F0A0   ; CTRL boot: disk file #6's FCB, $F0A0..$F0C4
