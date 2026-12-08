# Disk ROM budget (2026-12-03)

Joost: *"won't it be more useful to first catalog what all needs to be fitted in in the disk rom 16k and perhaps also
what can go instead of carving each time?"* This page is that catalog: what the 16 KB holds now, what still has to go
in, and the decision it leads to. Measured on our own ROM only (build/disk.rom at 5e90ba4b + CHRGTR's commit).

Tools: `scratchpad/disk_sizemap.py` (bytes per source file), `scratchpad/disk_reach.py <pasmo -d listing>`
(reachability from each root; `--per-hook` for each BASIC hook's exclusive bytes). Outputs:
`scratchpad/AE_disk_sizemap.out`, `AE_disk_reach.out`, `AE_disk_perhook.out`.

## 1. What the 16 KB holds

Bytes by who reaches them (control flow from each root; data reached by `ld rr,nnnn`):

| reached from | bytes | what that is |
|---|---:|---|
| BASIC hooks only | 6063 | zerobas Disk BASIC: the hook handlers and everything only they use (incl. CALL SYSTEM's hand-off to MSX-DOS) |
| DOS (BDOS) only | 3181 | the MSX-DOS kernel's FCB functions |
| BASIC + DOS | 2416 | shared file engine (FAT, directory, sequential / random I/O) |
| every root | 2022 | the driver core, FAT mount, DSKIO |
| BASIC + BIOS + DOS | 644 | |
| BASIC + INIT / INIT / BASIC + DOS + INIT | 943 | boot, layout, hook install |
| BIOS only / BASIC + BIOS | 234 | DSKFMT, CHOICE, DSKCHG / GETDPB bits |
| unreached by this walk | 670 | code entered through RAM vectors the walk cannot follow (e.g. fopen_fill_body via the kernel's $F37D table, CONIN/CONOUT bodies, RAM templates) -- not dead code |
| zero runs | 188 | pads in front of pins: 65 of them the $7FC0 FDC window; the rest single bytes |

Each BASIC hook's EXCLUSIVE bytes (reached by that handler and by nothing else -- what dropping it frees, or what a
rewrite of it can change):

| hook | handler | exclusive B |
|---|---|---:|
| H.DGET (GET / PUT) | hk_dget | 783 |
| H.RUNC (phase 2, the DOS boot) | hrunc_h | 490 |
| H.COPY | hk_copy | 460 |
| H.INDS (INPUT #, EOF, LOC, LOF) | hk_chin | 311 |
| H.FILE (FILES / LFILES) | hk_files | 296 |
| H.NAME | hk_name | 151 |
| H.FIEL | hk_field | 144 |
| H.SYST (CALL SYSTEM) | hk_system | 140 |
| H.ERRP | hk_errp | 81 |
| H.NTFL (CLOSE) | hk_chclose_e | 77 |
| H.DSKF | hk_dskf | 69 |
| H.MKI$ | hk_mki | 65 |
| H.FORM (CALL FORMAT) | hk_format_gate | 57 |
| H.FILO (PRINT #) | hk_chout_e | 48 |
| H.KILL | hk_kill | 31 |
| others (MKS$/MKD$, CVx, LSET/RSET, DSKI$/DSKO$, H.NULO) | | 0..5 (shared bodies) |

Reading the numbers: nothing big is optional. The DOS kernel, the FAT engine and the driver are what a disk ROM is;
the BASIC side is the reference's Disk BASIC verb set. There is no feature beyond the CF-3300's to drop.

## 2. What still has to go in

| item | estimate | note |
|---|---:|---|
| D-FOREIGNBASIC: the name parser (8.3 + drive from a string, errors 56 / 62) | 80-100 | today zerobas's parse_disk_fcb does it, through calbak -- not there on an MS host |
| D-FOREIGNBASIC: the statement exit (SAVSTK, NEWSTT through RDPRIM) | ~14 | shared by every statement |
| D-FOREIGNBASIC: the statement / function hooks rewritten (KILL, NAME, FILES, COPY, DSKI$ / DSKO$, FIELD, LSET / RSET, MKx$ / CVx) | -100..+150 | each loses its calbak glue (fname_ev, FN_RESUME, chan_gate statuses) and gains FRMEVL / FRESTR / CHRGTR calls; net unknown, likely small per hook |
| D-FOREIGNBASIC: the texts of 60..65 (Bad FAT .. File already exists) | ~90 | today in zerobas's sub ROM only |
| D-FOREIGNBASIC: the FILE CHANNEL chain under MS-BASIC (H.PARD / H.NODE / H.NOFO / H.NULO / H.GETP / H.FILO / H.INDS / H.NTFL / H.EOF / H.LOC / H.LOF / H.BINS / H.BINL / H.BAKU: OPEN, PRINT #, INPUT #, LINE INPUT #, CLOSE, EOF / LOC / LOF, GET / PUT, LOAD / SAVE / MERGE / RUN "file", BLOAD / BSAVE) | 500-1500? | UNMEASURED past H.GETP; the existing channel code speaks zerobas's own hooks. The biggest unknown by far |
| open disk-ROM items waiting for room: D-PHYDIOGEOM, D-PHYDIOB0, D-DSKCHGTIME (failed-read part), D-WRZEREXT (gap clusters), D-FCBEXTENT (WRSEQ part), D-GETDPBMEDIA, the register items | ~100-200 | 5-40 B each, by their own notes |

Total: roughly 900-2000 B -- against single bytes free.

## 3. Where room can come from

1. **Carving**: today's two reviews found ~88 B + ~79 B of tail merges and veneers; each round finds less. A full
   pass might reach 200-300 B. It cannot reach 1-2 KB.
2. **Code that only zerobas's private hook convention needs, once both BASICs use MS-BASIC's**: zerobas's statuses
   and staging (DISKOP_STATUS decode, FN_RESUME, chan_gate's CF answer), the calbak glue into main for names and
   arguments. Freed as each hook is rewritten -- part of the -100..+150 above, not a separate reserve.
3. **Moving BASIC-only work back to zerobas's own ROMs** frees disk-ROM bytes but only for zerobas: on an MS host
   that feature would then be missing. It contradicts the goal unless the feature is one MS hosts may lack.
4. **A scope decision**: which Disk BASIC features must work on a FOREIGN BASIC. If the file-channel chain (the
   biggest unknown) is in scope, 16 KB likely does not hold the whole set; if foreign-BASIC support stops at the
   statement / function verbs (FILES, KILL, NAME, COPY, DSKF, DSKI$ / DSKO$, MKx$ / CVx, FORMAT, the error texts) and
   MSX-DOS, it plausibly fits with carving.

### The shared `.inc` bodies (Joost: "quite a bit of code in a .inc while afaik it is only used from one place")

Real `include` directives (comments excluded -- a first grep that counted them was wrong; `scratchpad/AE_inc_users.out`):

- **One includer only** -- a file boundary, no byte cost by itself: disk: fat-prim-body (890 B in the disk ROM),
  fatio-body, fat-delete-body, fatfits-body, sv-bsvdisk, sv-diskwr, sv-savdisk; sub: bload-body, casmatch-body,
  cal-refill-body, fcbname-body, readdata-body, sv-bsvcas, sv-tputw, sv-tsb, tokenise; main: sprtrap-body. Folding
  them in saves bytes only where a body still carries what multi-inclusion needed (extra entry labels, conditional
  arms, position-independence) -- to check per file.
- **Two ROMs include it** (the same code twice): fatiocreate-body and fatiow-body (main + disk), tokpay-body (disk +
  sub), cascap-body, cascut-body, sv-tne, tokskip-body (main + sub), pdfcb-body (main, and sub through bload-body).
  If the main / sub copy is no longer reached (the FAT engine moved into the disk ROM), it is dead weight in main page
  1 / the sub ROM -- room for zerobas's side of D-FOREIGNBASIC, not for the disk ROM (an MS host has no zerobas ROM to
  call). TO CHECK per body: is the non-disk copy reached?

### The channel layer (Joost: "some of the file channel code is also used for the likes of CRT and GRP")

In MS-BASIC the channel layer -- file numbers, file blocks, PRINT # formatting, INPUT # parsing, CLOSE -- is the BASIC
ROM's and generic over its devices; a disk ROM only answers for the disk device. zerobas's disk ROM holds generic
pieces too (hk_chin: one numeric INPUT # item, the CR-swallows-LF rule, next to the device's byte / EOF / LOF / LOC).
Moving the generic pieces back to zerobas BASIC frees disk-ROM bytes AND lowers D-FOREIGNCHAN's disk-side cost to
device primitives (MS-BASIC brings its own layer). D-FOREIGNCHAN classifies and prices it.

**Classified (2026-12-03, a read-only review of the channel hooks; G/D/Z split an estimate, ±15%):** about **1.2 KB**
of the disk ROM's channel code is GENERIC channel layer (G); the rest is disk-device work (D) or zerobas glue (Z).
Ranked moves (bytes freed in the disk ROM / estimated cost where it lands -- none assembled yet):

| move | frees (disk) | costs | note |
|---|---:|---:|---|
| 1. INPUT # item parsers (numeric item, string item, CR/LF + INPUT$ rules, ^Z soft end) into main's `read_into_strscr` (basic/files.asm), which CAS: already uses | ~240 | ~50-80 main | one parser for every device, as MS-BASIC; zerobas's separate CAS: rule may itself differ from the reference |
| 2. LSET / RSET and FIELD's parse back into main (lrset_finish is already there; FIELD shares gp_common's prologue) | ~210 | ~110 main | reverses D-LRSETMOVE / D-FIELDMOVE |
| 3. BSAVE / BLOAD bodies into the sub ROM beside the tape ones, over a byte source / sink | ~180 | ~40 sub | sub has 23 B; each byte a CALLF crossing (speed tier) |
| 4. the post-LOAD line walk + tok_payload into the sub ROM (tok_payload is already in both) | ~150 | ~20 sub | if the tape scan can run over an image in RAM -- unchecked |
| 5. GET / PUT's record-number parse into main's gp_common | ~120 | ~60 main + a 32-bit conversion | weakest |

**CORRECTED (Joost 2026-12-03, "Keep them in the disk ROM"):** moves 2, 3 and 5 are DISK BASIC by MS-BASIC's own split
(hooks H.LSET / H.RSET / H.FIEL / H.DGET / H.BINS / H.BINL) and stay; moves 1 and 4 (generic channel layer) go back.

Main page 1 has ~400 B in pads (make basic-reloc), the sub ROM 23 B: moves 1, 2, 5 fit main's room; 3 and 4 need sub
room first. Every move reverses part of D-ROMSIZE step (1) ("disk BASIC + FAT engine into the disk ROM", Joost
2026-10-14) -- Joost's call.

## 3b. Carve scout, 2026-12-08 (for D-FOREIGNCHAN's LOAD piece, ~+50 B net)

A read-only scout of the current build ([disk-carve-scout-2026-12-08.md](disk-carve-scout-2026-12-08.md): every
candidate with its callers, registers and region, plus the rejected ones and why). The cheap classes are used up:
no byte-identical span with a net gain (dupspan_disk), 2 of 206 `jp` convert to `jr` (both pinned stubs), no
`call X / ret` left, every `ld a,0` keeps its flags on purpose. What is left is ~28 B of helper extraction; the two
clean ones are 16 B (the FDC drain loops -> `call fdc_wr_loop`, 8 B; a `dir_index_fwr` fall-in, 8 B). Both
applied 2026-12-08: `make diskmap` 247 -> 262 B in pads (predicted +16, measured +15; the pads before $4C29 and
$7F7C now 20 and 23 B).
The rest of the room is 177 B of zero runs, but only 59 B sit in runs of 16 B or more; the other ~110 B are 3-10 B
holes in front of pins, usable only by moving small call-entered routines into them (the earlier defragment step).
A freed byte helps only code placed in the same region, before the same pin.

## 4. The question for Joost

Which Disk BASIC features must work on a foreign BASIC (a VG-8020 with this ROM as a cartridge)? Options:
(a) everything the CF-3300 does, file channels included -- needs ~1-2 KB the ROM does not have, and the channel chain
measured first; (b) the statement / function verbs + error texts + MSX-DOS, file channels zerobas-only for now;
(c) as (b) now, (a) later as its own item once the channel chain is measured and priced.
