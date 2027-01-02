<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
# Spec — zerobas BASIC drives disk files through MS-BASIC's channel chain

**Status: DESIGN (2026-12-09), building.** Items: D-FOREIGNCHAN (main's side), D-IFACEVALID phase B, D-MOTORTIMI's
main half. Joost 2026-12-09: "yes, start on main's side".

## Why

The disk ROM keeps one channel handler set, in MS-BASIC's hook convention, and no private crossing
(Joost 2026-12-08: "we cannot have private crossings"). A foreign MS-BASIC (the VG-8020) runs every disk statement
on it: `make foreignbasic-acceptance`, 43 rows, none open. zerobas's own BASIC still calls the private entries that
went away, so its disk OPEN, SAVE, LOAD, MERGE, BSAVE, BLOAD, AUTOEXEC.BAS and MKS$ / MKD$ fail (Illegal function
call). This spec makes main call the disk ROM exactly as MS-BASIC does: the same hooks, registers, stack frames, file
blocks and published entries. The hook contracts are measured in
[docs/archive/disk/disk-basic-hooks.md](disk/disk-basic-hooks.md); this spec only applies them.

## What main already has

An inventory of main's channel layer (2026-12-09, by reading) found most of MS-BASIC's layout in place:

- **The file area.** `file_tab` (basic/main.asm) keeps FILTAB ($F860) and NULBUF; `filtab_fill` / `ftf_a`
  (basic/float.asm) write one block pointer per file. The blocks are 265 B (a 9 B header and the 256 B buffer) and
  cost 267 B each with the pointer, as MS-BASIC's. File number n is block n; MAXF ($F85F) is MAXFIL; PRDEST ($F864)
  is PTRFIL's low byte.
- **The header.** OPEN stamps +0 (mode), +4 (device) and +6 (position) through the sub ROM's DISKOP_SEL_FCH_HDR
  (sub/fatprim.asm). +1..+3, +5, +7 and +8 are not written; the disk ROM's NULO writes them (disk-basic-hooks.md,
  "The file block").
- **Six published entries** at their addresses: ERROR $406F, READYR $409B, NEWSTT $4601, CHRGTR $4666, FRMEVL
  $4C64, FRESTR $67D0. KILL, NAME, COPY, FILES, DSKF, DSKI$ / DSKO$ already run on them under zerobas.
- **Missing:** GETBYT $521C (FIELD), FRMQNT $542F (BSAVE / BLOAD's addresses, OPEN's `LEN=`), PTRGET $5EA4
  (FIELD's `AS`, LSET / RSET's target) and FRCSNG $2FB2 (MKS$ / MKD$), all CALBAS targets of the disk ROM.

## The design

### 1. The four missing published entries

Each is a pinned label at its published address that does the MSX2 Technical Handbook's contract (App. 2) on
main's own routines. Measured on the VG-8020 before it is built: the registers in and out and the text pointer, as
the six existing entries were (evidence/AE_fbsavstk_vg.out is the pattern).

### 2. Calling a hook with MS-BASIC's frame

A disk channel handler leaves by dropping the words BASIC pushed and returning to the word under them
(disk-basic-hooks.md, "How a channel handler returns"). Main therefore pushes, before each hook call, a
continuation address and then the words in the order BASIC pushes them:

| hook | main pushes (first to last), then `call` the cell | back at the continuation with |
|---|---|---|
| GETP | cont, HL = the block | HL = the block, A = its mode, flags as after `and a` |
| NULO, NTFL | cont, the text, (any word) | HL = the text (the first word pushed after cont) |
| DGET | cont, the text, the text; HL = PTRFIL = the block; BC = $0091 GET / $0006 PUT | HL past the record number |
| INDS | cont, HL, DE, BC | BC, DE, HL as pushed; A = the byte; CF = the end |
| FILO | cont, HL, DE, BC, AF with the byte in A | BC, DE, HL as pushed |
| PARD, NODE, NOFO | (plain call) | as in the per-hook table |
| EOF, LOC, LOF | cont (the handler drops the call's own word) | the result in DAC / VALTYP |

Which pushed word each handler actually reads is checked against the handler before each family is built; a word
it ignores is pushed as 0. PTRFIL := the block before every hook that takes one, as BASIC does.

### 3. The statements, by family

Each family is one slice: built, its rows on both machines, one gate.

1. **Published entries** (above): FIELD, LSET / RSET, GET / PUT, MKS$ / MKD$ come back with them (their handlers
   are already on H.FIEL, H.LSET, H.RSET, H.DGET, H.MKS etc.; main's statements call those cells as KILL does).
   ✅ FIELD, LSET, RSET, GET, PUT built 2026-12-09 (basic/field.asm); main keeps SAVTXT as MS-BASIC does, which
   the disk ROM reads to find FIELD's text. GET / PUT enter H.DGET with BC = $0091 / $0006, as the VG-8020 does,
   and the disk ROM takes the verb from C (a THEN / ELSE clause too). The MSX2 and later have the same C for both; on every
   generation the word above the text on the stack is $80xx for PUT and $00xx for GET, here too ([`dgetverb_probe.out`](../../evidence/dgetverb_probe.out)).
2. **OPEN and CLOSE**: PARD, NODE, NOFO (OPEN without FOR), NULO with E = the mode and HL = the free block; CLOSE is
   GETP then NTFL. CLEAR, MAXFILES and RUN close through the same path.
   ✅ Built 2026-12-09 (basic/files.asm ms_open, fdcc_disk): NOFO, the statement's end, NULO; NTFL for every disk
   CLOSE. PARD and NODE are called before NOFO (item 4). Not yet: GETP (main finds the block as (FILTAB) + 2*n
   itself), SETF after OPEN's GETP and SAVD before EOF / LOC / LOF, which the reference fires
   ([AE_getpseq.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_getpseq.out)); they change the hook sequence D-IFACEVALID phase B diffs. Family 1's MKx$ / CVx also needed main's side of the
   function exit (basic/strvar.asm mkf_hook, basic/expr.asm ev_cv_hook), not only the four entries.
3. **PRINT # and INPUT #**: FILO per byte (pch_disk), INDS per byte (the disk arm of arl_getbyte), H.BAKU behind
   INDS as on MS-BASIC; EOF / LOC / LOF.
   ✅ Built 2026-12-09 (basic/print.asm pch_disk, basic/mschan-in.inc, basic/fileitem.asm). A byte too many
   goes back with BAKU (file_unget), whose exit skips 8 bytes past its return address (8 NOPs there). Page
   1 has 14 B at its end and 38 B of pads after it; the unpinned (G8-off) build is the tighter one. Family 6's
   removals come before family 4 adds.
4. **SAVE, LOAD, MERGE, RUN "file"**: PARD, NODE, SAVE / MERG (cells no disk ROM claims; main calls them as BASIC
   does), NULO with E = $80 / 2 / 1; BINS, BINL, or INDS for an ASCII file; then AUTOEXEC.BAS. The reference's
   hand-over writes `RUN"AUTOEXEC.BAS` into BASIC's line buffer, and main's own boot path is the zerobas-host
   branch of the same hand-over.
   ✅ LOAD, LOAD ,R, RUN "file", MERGE built 2026-12-09 (basic/cload.asm disk_prog_load, basic/mschan.inc
   ms_load_open): NULO E = 1 on file 0, BINL for a tokenised file, INDS then NTFL for an ASCII one. BINL leaves
   through NEWSTT, so main's NEWSTT adopts the loaded program and CURLIN's direct mode (newstt_go).
   ✅ AUTOEXEC.BAS built 2026-12-09 (disk/kernel-errtext.asm hrunc_tail, basic/cload.asm autoexec_run): the disk
   ROM writes `RUN"AUTOEXEC.BAS` at BUF+10 on both hosts, `RUN` when there is no such file; main runs the line
   through dispatch_line when the quote is there ([AE_autoexec_ref.out](../../evidence/AE_autoexec_ref.out)).
   ✅ SAVE, SAVE ,A built 2026-12-09 (basic/files.asm ms_save_tok, overflow/loadsave.asm): NULO E = $80 then BINS;
   NULO E = 2, the listing through FILO, NTFL.
   ✅ The name's hooks built 2026-12-09 (basic/files.asm ms_fname, ms_fname_merg, ms_fname_save): PARD, NODE
   (with no device in the name), then MERG for LOAD / RUN / MERGE, SAVE for SAVE, nothing more for OPEN, before
   NOFO / NULO, with the reference's registers ([AE_namehooks.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_namehooks.out)).
5. **BSAVE, BLOAD**: the H.PARD path the disk ROM answers (D-FOREIGNCHAN).
   ✅ Built 2026-12-09 (basic/files.asm ms_fname, basic/pubent-getbyt.inc ms_bsave / ms_bload): H.PARD in
   MS-BASIC's frame (slot 1 a return address for a drive prefix, slot 3 the parse's own return word), FILNAM and
   HL past the name when the disk ROM takes slot 3. Slot 3 is MS-BASIC's own BSAVE / BLOAD return word ($6E95 /
   $6EC9, main's ms_bsave_ret / ms_bload_ret are pinned there), which is how the disk ROM tells the two apart from
   every other PARD, in a THEN / ELSE clause as anywhere (D-FOREIGNCHAN).
6. **The private layer goes**: chan_gate, chan_gate_bare, the FOPEN_SEL selectors (all gone, with fopen_cross
   and the sub BLOAD tenant's disk branch), the H_CHIN /
   H_CHOUT / H_CHCLOSE names on MS-BASIC's cells, FCH_RECLENS, FCH_NUM (already dead), dsk_aopen / dsk_agetbyte. The
   cassette, CRT:, LPT: and GRP: devices keep main's own paths. Two host-specific paths are also private and go
   with them: main's CALSLT to the disk ROM's banner entry at $7F7C (basic/interp.asm), and the disk ROM's
   `zb_host_cmp` branches (the ZB_HOST signature main writes), which make the hand-over return to main where the
   reference jumps into BASIC's direct mode.
   ✅ **Main at $7D31 and $4173 (Joost 2026-12-09: "Yes").** The disk ROM's hand-over does on zerobas what it
   does on the reference: CALBAS $7D31 (main's init_ceil: the ceiling, heap, control pool, title, key row), its
   own banner, then JP $4173 (main's boot_run: H.STKE, a cartridge's BASIC program, the BUF+10 line, repl); a
   boot no disk ROM takes over runs the two itself (boot_main). The banner CALSLT to $7F7C, the $7F7C entry and
   hrunc_tail's zb_host_cmp branch are gone, and since 2026-12-29 the signature too. Pins: $4173 in front of
   exec_stmt (four helpers moved up to fill to it), $7D2F's word and $7D31's `jp` after eon_seek_nth's loop.
   The NMS 1200 now boots zerobas ([AE_zbnms_boot.out](../../evidence/AE_zbnms_boot.out)).

### 4. Done test

The rows the conversion turned red are the done test (D-FOREIGNCHAN, "BROKEN ON ZEROBAS BASIC"): unit-test
test_bootdate, test_hk_auto_name, test_hk_dpbload, test_hk_dpbsave, test_loadbase, test_loadrun, test_save_fathold,
test_seqin (rewritten on the MS chain or deleted with what they tested); spec-live's MKI$ / MKS$ / MKD$ rows;
kwsweep's disk-verb and MKx$ divergences. Then a FULL gate (Joost 2026-12-09: "static now, full later") and
D-IFACEVALID phase B: the hook-sequence diff of each foreignbasic row between zerobas BASIC and the VG-8020.

### 5. Room

Measured 2026-12-09 (`make basic-reloc`): page 1 has 45 B free at its end and 221 B in front of pins; the low
region 7 B and 22 B; the sub ROM 0 B (page 0) and 27 B (page 1). `tools/pin_plan.py` places the four new entries
(--pin per address): the split points give pads of 7, 38, 1 and 13 B, 61 B on page 1 unfilled against 45 free, so
the $521C pad is refilled with chunks the tool lists before the entries go in.

Main and sub are over the reference's size and the place to find room (Joost 2026-12-04); the disk ROM gives
nothing back for main. Each slice deletes the private code its family no longer needs before it adds, and reports
the bytes both ways.
