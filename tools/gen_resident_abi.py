#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Generate the sub-ROM's resident-ABI import (docs/spec-basic-subrom-mathpack.md §4).

Sub-ROM page-1 tenants call back into a fixed set of main-ROM page-0-resident
routines (docs/spec-basic-subrom-mathpack.md §4; sub/lineedit.asm's vars_reset
call, docs/spec-eviction-g4-space.md §4). Their absolute addresses live in
build/basic-reloc.sym and shift whenever the page-0 low region changes (any
edit to basic/float-arith.asm / basic/str-engine.asm / basic/input.asm /
basic/subromcall.asm / basic/arrays.asm, all assembled below $4000 in the
repack build). This tool re-extracts exactly the routines the sub-ROM needs
from a fresh build/basic-reloc.sym and emits pasmo equates the sub-ROM build
includes, so a page-0-low shift cannot leave a stale sub.rom calling wrong
addresses.

Fails loudly (nonzero exit) if:
  * any of the required symbols is missing from the reloc sym file, or
  * any of them resolves to __MEAS_LOW_END or above, i.e. it is not
    page-0-resident (< $4000), so a page-1 CALSLT could never reach it
    by absolute address (page 0 is switched out while the page-1 tenant
    runs, spec §2).

    python3 tools/gen_resident_abi.py build/basic-reloc.sym sub/basic-resident-abi.inc
"""
from __future__ import annotations

import collections
import glob
import re
import sys

# The resident-ABI surface the sub-ROM's page-1 tenants need: compute-only
# leaves, all page-0-resident (docs/spec-basic-subrom-mathpack.md §4). The
# CIRCLE-parse tenant (sub/circleparse.asm) needs flt_to_int16 for its 8.8/brad
# rounds; fp_atan/fp_exp/fp_log/fp_pow/fp_sin/fp_cos/fp_tan/fp_rnd reuse a
# subset. vars_reset (docs/spec-eviction-g4-space.md §4) is sub/lineedit.asm's
# relink-tail call (basic/arrays.asm). Never add a symbol here without updating
# the spec and the calling tenant's own header comment that documents its exact
# resident-ABI list.
# penderr_set (docs/spec-basic-penderr.md §4) is the interpreter's single
# set-if-empty writer for the pending-error cell FPERR. sub/fp_pow.asm and
# sub/fp_exp.asm raise deferred codes into that cell from page-1 tenant code,
# so they must use the same writer, or first-error-wins would not hold for
# `x^y` and `EXP(x)`. It is page-0-resident (basic/str-engine.asm, low
# region), which low_ceiling() enforces.
REQUIRED_SUB = [
    "fp_add",
    "fp_sub",
    "fp_mul",
    "fp_div",
    "fp_cmp",
    "dig15_iszero",
    "arga_pack_fac",
    "widen_fac_to",
    "widen_uint_to",
    "flt_to_int16",
    "vars_reset",
    "penderr_set",
    # PRINT USING's numeric renderer (sub/punum.asm) formats the live value with
    # the main ROM's own float formatter, so `PRINT USING` and `PRINT` cannot
    # disagree about what a number looks like (basic/float.asm).
    "flt_fmt",
    # The screen editor's cell helpers live in main's low region
    # (basic/edscreen.asm), shared by main's CTRL-B/E/F/N/U handlers; the
    # readline tenant imports them here.
    "rl_vpeek",
    "rl_vpoke",
    "rl_vaddr",
    "rl_lastrow",
    # PLAY's start is the BIOS's STRTMS body: the parser tenant calls its second
    # entry (PLYCNT - 1, MUSICF := 7) when a window queued something while the
    # music is idle (basic/biosfnk.asm).
    "st_go",
    # The sub ROM's page-0 interrupt handler (sub/sub.asm sub_isr) reaches the
    # real ISR through CLPRIM at this main page-0 helper (basic/islands.asm).
    "sub_isr_main",
    # The paint tenant's border test, in main's low region.
    "scan_isbd",
    # The console's bottom row (CRTCNT + CNSDFG), read by the line editor.
    "crt_rows",
    "crt_cp",
]

# --- the DISK ROM's profile (docs/disk/disk-code-home.md §2, §4) ------------------
# disk.rom is a page-1 ROM like a sub-ROM page-1 tenant, so it faces the same
# rule and gets the same bridge: while it is mapped at $4000-$7FFF, page 0
# still holds slot 0, so main's low region is callable by absolute address and
# main page 1 is not.
#
# CODE: ceiling-checked, as the sub list is.
REQUIRED_DISK_CODE = [
    "zb_frcsng",                # FRCSNG ($2FB2): MKS$ / MKD$ call it by its published address, disk ROM in page 1
    "widen_int_to",             # MKS$/MKD$: an int argument
    "widen_fac_to",             # ...or a float one, widened into ARGA here
    "round_single_and_pack",    # MKS$/MKD$: pack ARGA as single
    "round_and_finalize",       # ...or as double
    "pu_deref_body",            # hk_cv turns the evaluator's string descriptor
                                # into a body pointer itself: STRSCR is where
                                # MKI$/MKS$/MKD$ stage their result, so a pointer
                                # parked there would be overwritten
    "subrom_call",              # hk_format dispatches the sub-ROM page-1
                                # format_tenant. The dispatcher is low-region by
                                # policy (basic/subrom-boot.asm), so it is callable
                                # by absolute address while disk.rom holds page 1;
                                # CALSLT nests
]
# RAM: not ceiling-checked. These are work-area cells above $8000, always
# mapped, and the page-0-resident test would reject every one. They are here
# rather than in disk/equates.inc so that a sysvar move cannot leave disk.rom
# writing the old address.
REQUIRED_DISK_RAM = [
    "ARGA",                     # the 15-digit working record
    "ZB_HOST",                  # zerobas BASIC's host marker (C-BIOS integration)
    "ZB_HOST_SIG",              # a constant: its value
    "ENDFLAG",                  # BDOS $00 through $F37D ends the BASIC
    "ONEFLG",                   # program as END does (ENDFLAG 1, ONEFLG 0)
    "STRSCR",                   # [len][bytes] staging buffer
    "FN_RESUME",                # main stages the statement cursor here for the
                                # handler, and fname_expr overwrites it with the
                                # resume point: one cell, both ways
    "DISKOP_STATUS",            # the dirverb tenant's disposition, which main's
                                # kill_status decodes after the hook
    "DISK_FCB_NAME",            # the one 8.3 name field, which NAME fills
                                # twice: old to look up, then new to stamp
    "FILES_HASPAT",             # 1 = a filespec pattern is staged,
                                # 0 = list the whole directory
    "FAC",                      # the packed float accumulator
    "FPERR",                    # the evaluator's deferred error;
                                # hk_dskf counts nothing while one is pending
    "FACTYP",                   # 2 / 4 / 8
    # disk/disk.asm asserts that this ROM's SECTOR_BUF is main's buffer.
    "FSECTOR_BUF",              # main's data sector buffer = this ROM's SECTOR_BUF
    # install_basic_hooks publishes the DSKI$/DSKO$ raw-sector buffer through
    # DSKBUF_PTR ($F351); it must be the directory/raw tier, because FSECTOR_BUF
    # is the open channel's staged data sector and sharing it let `DSKO$` write
    # an open file's records over the sector it was given.
    "FWBUF",                    # the FAT/dir metadata sector buffer
    "STRPTR",                   # the evaluator's string descriptor pointer, which
                                # hk_cv derefs (see pu_deref_body above);
                                # read-only from the disk side
    # The tokenised LOAD loop runs in disk.rom and writes main's program area
    # directly (docs/disk/disk-code-home.md §2); these are what it
    # touches. TXTBASE/TXTMAX are repack-dependent constants, not sysvars:
    # publishing them here rather than re-declaring them in disk/equates.inc
    # means a repack that moves the text ceiling cannot leave the loader's bounds
    # check reading the old one, and a hand-copied constant drifts silently
    # where a generated one cannot.
    "DISKOP_OP",                # the hook's verb selector (FOPEN_SEL aliases it)
    "DISKOP_ERR",               # the ERR code of the last DSKIO failure. disk.rom's
                                # FAT engine reaches the drive locally, so it must
                                # map and publish this itself: main's `disk_error`
                                # raises whatever is here, and with nothing written
                                # it printed instead
    "CLPTR",                    # store cursor into the program area
    "CLINK",                    # saved link word of the current line
    "TXTBASE",                  # text base: where the seed puts CLPTR/CLINK
    "TXTTAB",                   # the program start a SAVE walks from
                                # (sv-savdisk.inc; a cartridge program is not at TXTBASE)
    "TXTMAX",                   # text ceiling: the loop's out-of-memory bound
    "TXTMAX_NODISK",            # the diskless ceiling: disk.asm asserts its cell block under it
    # The tokenised SAVE write engine runs in disk.rom
    # (docs/disk/disk-code-home.md §3). basic/sv-savdisk.inc is assembled
    # into disk.rom; every main cell it spells is published here, so the body
    # needs no disk-side re-declaration.
    "PRGEND",                   # addr of the $0000 end-of-program marker: the
                                # image walk's inclusive end is PRGEND+1
    "DSV_PTR",                  # SAVE: the image walk's current source byte
    "DSV_END",                  # SAVE: its last source byte, inclusive
    "DISKSLOT_OK",              # disk_write_begin's own guard. The body is shared
                                # and the cell is main's: reading it costs nothing
                                # and keeps the source identical in all three builds
    # BSAVE's disk write engine (basic/sv-bsvdisk.inc) runs in disk.rom. Main's
    # do_bsave parses into these cells (DSV_END, above, is the end) and crosses
    # H_FOPEN once; the engine reads them, and walks CURPTR.
    "CURPTR",                   # BSAVE: start, then the data walk's cursor
    "EXECPTR",                  # BSAVE: the exec address (header bytes 5-6)
    "VRAM_FLAG",                # BSAVE: 1 = `,S`, the data comes from VRAM
    # BLOAD from disk runs in disk.rom (hk_dpbload). It reads the $FE header into
    # CURPTR / ENDPTR / EXECPTR (contiguous: the tape path's layout, sysvars.inc),
    # adds main's parsed `,offset` to all three and, with VRAM_FLAG (above) set,
    # stores through WRTVRM. Main's ,R hand-off reads EXECPTR after the crossing.
    "ENDPTR",                   # BLOAD: the header's end address (inclusive)
    "BL_OFS",                   # BLOAD: the `,offset` main's pcr_bload parsed
    # hk_name finds the old entry with disk.rom's own fat_find, so the directory
    # position is in disk.rom's own cells and the stamp reads them by their bare
    # names.
    # COPY's body runs in disk.rom (docs/disk/disk-code-home.md §3).
    # COPY_SRC/COPY_CLUS/COPY_LEFT are not aliased: they have exactly one
    # consumer in the tree, the body being moved, and no disk-side twin, so the
    # same address serves both sides. The declaration stays in basic/sysvars.inc
    # and arrives here generated, which keeps it from drifting.
    # COPY_SRC is not scratch. DISK_FCB_NAME is the only 8.3 buffer, so the
    # source name has to survive main evaluating the destination expression
    # through a call-back. A main sysvar owned by COPY alone is a cell main's
    # evaluator does not touch; a disk-local scratch pick would have had to
    # argue that.
    "COPY_SRC",                 # the source's 11-byte 8.3 name, across fname_expr
    "COPY_CLUS",                # the source's first cluster, saved across the
                                # destination's delete/create (both clobber
                                # FAT_FIRSTCLUS through fat_find)
    "COPY_LEFT",                # bytes still to copy (4-byte LE)
    # FILES/LFILES' walk and emit run in disk.rom
    # (docs/disk/disk-code-home.md §3). FILES_HASPAT is published above.
    # FILES_ENTIDX is an aliased cell on purpose. basic/sysvars.inc puts
    # IN_RDLEN on the same address ($E0FC) because a directory listing and a file
    # read are mutually exclusive. Publishing the address unchanged keeps that
    # exclusion: the walk is the only writer of this name and cannot overlap a
    # read. A disk-local twin would be a second cell and would silently retire it.
    "FILES_ENTIDX",             # dir entry index 0..15 within the current sector
    "LPTPOS",                   # printer head column: LFILES zeroes it at the end
                                # of a listing that emitted something
    # KILL walks the channel table to refuse an OPEN file (64). Read only. The
    # channels are the CF-3300's 37-byte FCB slots.
    "FCH_ACTIVE",               # channel live in the engine globals, 0 = none
    "FCH_MODES",                # [ch] = 0 closed / 1..4 disk / 5.. device, cassette
    "FCH_CEIL",                 # a constant: the channel ceiling, shared so the two
                                # ROMs cannot drift
    "LPT_MODE",                 # a constant, not a cell: modes below it are
                                # disk files. Published so the disk side's test
                                # cannot drift from fch_mode_class's `cp LPT_MODE`
    # An output channel is an MSX-DOS FCB disk.rom keeps in the channel's engine
    # row. The mode and the row's layout are main's declarations, published so
    # the ROMs agree on one layout.
    "DOUT_MODE",                # a constant: FCH_MODES value of such a channel
    "DOUT_BLK",                 # a constant: row offset of the cached block address
    "FCH_RECMAX",               # a constant: the record's size at block+9; RANDOM's
                                # record lives there, and hk_frnd / GET's clean end
                                # space-fill all of it
    "DOUT_FLG",                 # a constant: row offset of the flags byte
    "DOUT_RFULL",               # a constant: flag bit, a full record awaits its write
    "DOUT_DEAD",                # a constant: flag bit, a CLOSE failed
    # LOF / LOC ask disk.rom through H_CHIN ops 6 / 8 and get the FCB's value in
    # DE:HL, so no main cell is written from this ROM for them.
    # RANDOM files (OPEN / GET / PUT / CLOSE) run in disk.rom (hk_frnd / hk_dget).
    # The per-channel tables stay main's (OPEN's LEN= parse writes FCH_RECLENS)
    # and the record engine's scratch cells are main's GP_* block, which nothing
    # in main reads any more. Not aliased, as with COPY_SRC: disk.rom has no
    # cells of these names, one address serves the one consumer, and a sysvar
    # move reaches it by regeneration.
    "FCH_RECLENS",              # [ch] word: the record length, OPEN's LEN= (default 256)
    # LOC is the FCB row's +33..36 (disk.rom's rnd_loc, read unsigned through
    # H_CHIN op 8), so no record-number cell is published.
    "GP_RECNO",                 # the record number, 1-based
    "GP_SEC",                   # the record's file sector
    "GP_WITHIN",                # its offset in that sector
    "GP_CLUS",                  # chain walk: the current cluster
    "GP_CLIDX",                 # chain walk: clusters still to step
    "GP_SECINCL",               # the sector within the final cluster
    "GP_PHYS",                  # the absolute sector
    "GP_FLAGS",                 # 1 = extend (PUT), 0 = read only (GET)
    "GP_RECLEN",                # the live channel's record length
    "GP_SRC",                   # the pass cursor into the record
    "GP_LEFT",                  # record bytes still to move
    # An input channel is disk.rom's FCB too, and its text rules run there
    # (hk_chin, disk/fat.asm). Main keeps the read loops (read_into_strscr,
    # INPUT$'s str_inputd_read) and sets the mode they read in; the numeric item
    # is built straight into STRSCR (published above), its length byte the
    # counter, so main's IN_RDLEN is not needed here.
    "FCH_RDMODE",               # 2 = INPUT$ (raw: a CR-LF is two bytes of data),
                                # else INPUT# / LINE INPUT# (the CR eats its LF)
    "STRMAX",                   # a constant: the longest string; a numeric
                                # item's bytes past it are read and dropped
    # hk_lrset stores the justify flag and the target's descriptor itself, and
    # compares the `=` token.
    "LRSET_JUST",               # the verb's token: bit 0 = RSET
    "MIDS_DEST",                # the target's descriptor, for lrset_finish
    "EQ_TOKEN",                 # a constant: the `=` token
    # hk_field sets the record's span for field_item.
    "FLD_CUROFF",               # where the next field starts (block+9 first)
    "FLD_END",                  # the byte past the record: the ERR 50 bound
    "RVDESC",                   # the [w][ptr] descriptor FIELD stores
    # CALL FORMAT's menu and its dispatch to the sub-ROM format_tenant run in
    # disk.rom's hk_format; main keeps the DISKSLOT_OK gate and the H_FORM
    # crossing. The two tenant cells and the entry constants come from main's sym
    # file so a sysvar move or an entry-table change cannot leave disk.rom stale.
    "LINEBUF",                  # read_line's line buffer: the typed choice
    "SUBROM_ENTRY_BASE_P1",     # a constant: the sub-ROM page-1 jp-table base
    "SUBROM_IDX_FORMAT",        # a constant: format_tenant's entry index
]
# CALL-BACK: main page-1 targets, reached by an inter-slot call, not an
# absolute one: the third class (docs/archive/disk/spec-diskbasic-hook-rearchitecture.md
# §4 phase 0a). `calbak` (disk/kernel.asm) is `ld iy,(EXPTBL-1) / jp CALSLT`.
#
# It is ceiling-checked in the opposite direction. The CODE list must be below
# __MEAS_LOW_END because a page-1 ROM reaches it by absolute address with page 0
# still mapped. A call-back target must be at or above $4000, in page 1: if it
# were in page 0 it would already be reachable that way and the inter-slot call
# would be pure cost. Misfiling in either direction is fatal.
#
# The ABI is measured (scratchpad/xslot_abi.py leg 4): HL/DE/BC/A cross both
# ways intact, and CF crosses too (a callee that sets it comes back set, one
# that clears it comes back clear).
# A name here must also be reachable through that entry: this list makes the
# address available and says nothing about the call sequence.
REQUIRED_DISK_CALLBACK: list[str] = [
    # KILL's body runs in disk.rom and calls back for the three things only main
    # can do. HL/DE/BC/A cross both ways intact, so nothing here needs RAM
    # staging it does not already use.
    "fname_expr",               # HL = cursor in; stashes FN_RESUME + STRSCR
    "pdfcb_resume",             # parse_disk_fcb, then HL = (FN_RESUME)
    # NAME. CF crosses (scratchpad/xslot_abi.py leg 4), so a call-back may be
    # read for its carry. NAME mounts and finds with disk.rom's own FAT, as KILL
    # and COPY do.
    "parse_disk_fcb",           # HL = [len]name text -> DISK_FCB_NAME
    # fat_count_free is assembled into disk.rom; hk_dskf calls it locally.
    # LSET/RSET's bundles. Each is one logical act, not one helper: the target
    # parse alone would otherwise be five crossings. All may raise, which is safe
    # from a call-back.
    # FIELD's two bundles. field_item returns a carry for "another item
    # follows", so the handler's crossings scale with the item count. hk_field
    # does the prologue and calls back for its three main-side steps:
    "eval",                     # FIELD's channel expression: DE
    "fch_check",                # 5 / 59 / 52
    "fch_mode_class",           # A = the mode, 59 if not open, CF = disk
    "tgt_store_desc",           # the variable := RVDESC (BC = key, TGT_ADDR)
    # hk_lrset parses LSET / RSET itself and calls back one helper at a time:
    "req_letter",               # the target must be a name (ERR 2)
    "var_str_type",             # A = 1 for a string target
    "tgt_parse_req",            # BC = key, (TGT_ADDR), HL past the reference
    "tgt_desc",                 # HL = the target's descriptor / element offset
    "skip_eq",                  # A = the next non-space byte (Z does not cross)
    "req_operand",              # `LSET A$=` -> ERR 24
    "str_eval",                 # STRPTR = the RHS descriptor; CF = string
    "type_mismatch_error",      # ERR 13, raised from a call-back
    "stmt_error",               # ERR 2, likewise
    # KILL refuses a file that is OPEN (64), which needs every open channel's
    # directory position: the live channel's in the engine globals, a saved one
    # in its context block, whose address only main can compute (the sub-ROM
    # strheap op 18). The walk compares the FCB rows' names (hoc_dout).
    "fch_ctx_addr",             # A = channel -> HL = its context block
    # A record write that fails (66 disk full, or a DSKIO code) raises from
    # inside H_CHOUT / H_CHCLOSE, as hk_kill's call-backs may: the code is
    # pending in DISKOP_ERR, and disk_error raises it (load_error if none).
    "disk_error",
    # CALL FORMAT's menu runs in disk.rom (hk_format) and reads its answer with
    # main's line editor, so the CHGET wait happens with main in page 1 (PLAY and
    # the traps keep ticking, basic/repl.asm's rule). The prompt is CHPUT'd from
    # disk.rom: its text is there, and a print_string call-back would read main
    # page 1 at the text's address.
    "read_line",                # LINEBUF <- one edited line, echoed
    # CALL FORMAT's dialogue takes one key per answer, as the CF-3300's does:
    # INPUT$'s key source, so the wait is in main (a page-1 tenant must not
    # wait). No echo; HL kept; CF clear.
    "chget_getbyte",
    # CALL SYSTEM closes every file before handing over to MSX-DOS, as the
    # CF-3300 does (scratchpad/callsystem_peek.out `dosfile`).
    "fch_close_all",
    # GET / PUT's `, recno` is parsed in disk.rom's hk_dget, as the CF-3300's
    # disk ROM parses it (scratchpad/dget_run*.out): HL = the cursor in, DE = the
    # record and HL past it out; it may raise (13, 6), which is safe from here.
    # The record is `eval` + check_expr_errors, and disk.rom's rnd_parse applies
    # the CF-3300's domain (truncated, 1..65535, negatives wrapping), which no
    # int16 converter can; eval_int16_checked stays for hk_dget's other user.
    "eval_int16_checked",
    "check_expr_errors",        # a pending evaluator error (13, 11, ...) raised
    # DSKI$ / DSKO$'s `d,s` is parsed in hk_dsk.
    "eval_byte_arg",            # the drive: A = E (0..255, else ERR 5)
    "skip_comma",               # A = the next non-blank byte (Z does not cross)
    # hk_dget makes its channel live with a plain store to FCH_ACTIVE, after the
    # evaluator, whose expression may itself select another (`GET #1,LOF(2)`).
    # The record's own refusals (5 record 0, 55 past EOF) are raised with their
    # code in A. disk_error would need the code parked in DISKOP_ERR, where a
    # later verb's `disk_error` could find it stale.
    "raise_error",
]

Profile = collections.namedtuple("Profile", "code ram callback what p0cb",
                                 defaults=((),))

# P0CB: main addresses a zerobas-sub2 page-0 tenant calls through p0cb
# (docs/spec-sub2-p0cb.md). The BIOS's RAM CLPRIM maps main's page 0 back in for
# the call, so a target may sit anywhere in main (the low region, the islands,
# page 1). This fourth class has no ceiling in either direction. It must not be
# mistaken for a CODE import: a page-1 tenant calling one of these by absolute
# address would find its page 0 switched out. So it is emitted under its own
# header, and check_tenant_closure.py's seed scan stops there.
P0CB_HEADER = ("; --- page-0 call-back (p0cb) targets: zerobas-sub's p0cb / p1cb reach "
               "these through CLPRIM, never by absolute address ---")
REQUIRED_SUB2_P0CB: list[str] = [
    # Every name is aliased `p0_`: the file is shared with zerobas-sub, which has
    # its own skip_spaces (sub/readdata.asm), and the prefix says at each call
    # site that the address is for p0cb's IX, never for a `call`.
    "p0_chrgtr=chrgtr",         # sub2's RST 10h (s2_chrgtr)
    "p0_outdo=outdo",           # sub2's RST 18h (s2_outdo)
    "p0_bp_ret=bp_ret",         # a bare `ret` (loadsave's continuation)
    "p0_skip_spaces=skip_spaces",  # a page-1 routine with a contract
    # The event-trap statements are in main's low region (basic/trapstmt.asm),
    # every crossing a direct call.
    "p0_exec_stmt=exec_stmt",   # the continuation most arms return in DE
    "p0_gb_illegal=gb_illegal",  # ERR 5
    "p0_eval_addr=eval_addr",
    "p0_ztrap_entry=ztrap_entry",
    "p0_skip_comma=skip_comma",
    # CONTINUATION (returned in DE, never p0cb'd): KEY(n) ON|OFF|STOP, which
    # sub2's scr_key hands back to main's trap arm on the `(`.
    "p0_ex_key_stmt=ex_key_stmt",
    # OPEN / CLOSE / MERGE / MAXFILES, sub/filestmt.asm. Raises (never return
    # through p0cb):
    "p0_stmt_error=stmt_error",
    "p0_raise_error=raise_error",
    "p0_pdf_badname=pdf_badname",
    "p0_oo_fail_bfn=oo_fail_bfn",
    "p0_dpl_dio=dpl_dio",
    "p0_dpl_direct=dpl_direct",
    "p0_loc_missing=loc_missing",
    # CONTINUATIONS, handed back in DE for main's ex_sub2 to `push de / ret` --
    # never called through p0cb (disk_error / load_error print and return):
    "p0_clr_wipe=clr_wipe",
    "p0_end_line_end=end_line_end",
    "p0_disk_error=disk_error",
    "p0_load_error=load_error",
    # DATA in main page 1, read by main's dev_cmp (called through p0cb):
    "p0_dev_lpt=dev_lpt",
    "p0_dev_crt=dev_crt",
    "p0_dev_grp=dev_grp",
    "p0_dev_cas=dev_cas",
    # ordinary returning routines:
    "p0_fname_expr=fname_expr",
    "p0_dev_cmp=dev_cmp",
    "p0_nodisk_dev=nodisk_dev",
    "p0_pdfcb_resume=pdfcb_resume",
    "p0_skipsp_test=skipsp_test",
    "p0_upcase=upcase",
    "p0_eval=eval",
    "p0_eval_byte_arg=eval_byte_arg",
    "p0_stmt_bare_end=stmt_bare_end",
    "p0_mxf_require_end=mxf_require_end",
    "p0_ms_open=ms_open",
    "p0_fch_check_d=fch_check_d",
    "p0_fch_check_nz=fch_check_nz",
    "p0_fch_modes_ptr=fch_modes_ptr",
    "p0_fch_ctx_addr=fch_ctx_addr",
    "p0_fch_do_close_ch=fch_do_close_ch",
    "p0_fch_close_all=fch_close_all",
    "p0_fatprim_op=fatprim_op",
    "p0_cas_capture_cut=cas_capture_cut",
    "p0_cas_open_match=cas_open_match",
    "p0_cas_bufp_set=cas_bufp_set",
    "p0_cas_ascii_setup=cas_ascii_setup",
    "p0_cas_write_ea_header=cas_write_ea_header",
    "p0_cas_ascii_drive=cas_ascii_drive",
    "p0_ms_load_open=ms_load_open",   # MERGE's file 0 on H.NULO
    "p0_ms_close0=ms_close0",
    "p0_ms_save_open=ms_save_open",   # SAVE ,A's file 0 on H.NULO
    "p0_ms_save_tok=ms_save_tok",     # SAVE's NULO $80 + H.BINS
    "p0_ms_bsave=ms_bsave",           # BSAVE of a disk name: H.PARD
    "p0_ms_fname=ms_fname",           # OPEN: H.PARD, H.NODE
    "p0_ms_fname_merg=ms_fname_merg", # LOAD / RUN / MERGE: H.PARD, H.NODE, H.MERG
    "p0_ms_fname_save=ms_fname_save", # SAVE: H.PARD, H.NODE, H.SAVE
    "p0_ms_bload=ms_bload",           # BLOAD of a disk name: H.PARD
    "p0_dsk_ascii_drive=dsk_ascii_drive",
    # SAVE / CSAVE / BSAVE / LOAD / CLOAD / BLOAD / RUN <name>, sub/loadsave.asm.
    # CONTINUATIONS (returned in DE, never p0cb'd):
    "p0_run_prog_top=run_prog_top",   # LOAD ,R / RUN <name>
    # (p0_bp_ret above doubles as the handler's own `ret`)
    # ordinary returning routines; the loaders and writers stay main's:
    "p0_disk_prog_load=disk_prog_load",
    "p0_sv_tenant=sv_tenant",         # the sub-ROM tape writers (an inline-byte call)
    "p0_bload_cont=bload_cont",       # BLOAD: the load + its status, in main
    "p0_fch_park=fch_park",
    "p0_list_all=list_all",
    "p0_cas_ascii_finish=cas_ascii_finish",
    "p0_cas_capture_name=cas_capture_name",
    "p0_cas_name_cut=cas_name_cut",
    "p0_req_comma=req_comma",
    "p0_check_expr_errors=check_expr_errors",
    # SCREEN / COLOR / WIDTH / KEY, sub/scrstmt.asm.
    # CONTINUATION (returned in DE, never p0cb'd):
    "p0_key_drain=key_drain",         # KEY LIST / KEY n,"str": the print loop, in main
    # ordinary returning routines (CHGMOD / CHGCLR / ERAFNK / DSPFNK are the
    # BIOS's fixed jump-table addresses, from sysvars.inc -- not imports):
    "p0_req_operand=req_operand",
    "p0_eval_byte_checked=eval_byte_checked",
    "p0_spr_tenant=spr_tenant",       # SCREEN's sprite-size ops (shared with SPRITE)
    "p0_key_repaint=key_repaint",     # shared with CLS and the prompt
    "p0_key_op=key_op",               # the keystr tenant (an inline-byte call)
    # The tape program reader, sub/tapeprog.asm. Its TAPION / TAPIN / TAPIOF are
    # the BIOS's fixed jump-table addresses (sysvars.inc), not imports. All are
    # p0cb tails or returning calls; the read's per-byte path imports nothing:
    "p0_cas_ascii_load=cas_ascii_load",       # an $EA program (the ASCII reader)
    "p0_load_commit_prog=load_commit_prog",   # the commit, shared with the disk LOAD
    "p0_dpl_err=dpl_err",             # an unknown id / CLOAD? of $EA: printed, CF set
    "p0_dpl_oom=dpl_oom",             # a store overflow, shared with the disk LOAD
    "p0_print_msg=print_msg",         # CLOAD?'s "Verify error"
    # DATA in main page 1, read by main's print_msg (called through p0cb):
    "p0_err_verify=err_verify",       # err_msgtab[20] names it too
    # DELETE / AUTO / RENUM, sub/pgmedit.asm. CONTINUATION (returned in DE,
    # never p0cb'd):
    "p0_exa_loop=exa_loop",           # AUTO's modal loop: blocks on the keyboard, in main
    # ordinary returning routines (end_line_end / raise_error are imported above):
    "p0_le_call_op=le_call_op",       # the lineedit tenant (LIST and the line store too)
    "p0_print_string=print_string",
    "p0_list_num=list_num",
    "p0_print_in_hl=print_in_hl",     # " in <HL>" + CRLF: RENUM's report tail
    # DATA in main's page-0 islands, read by main's print_string (through p0cb):
    "p0_rn_undefined=rn_undefined",   # "Undefined line "
]

# out-path -> Profile(code symbols, ram symbols, page-1 call-back symbols, what, p0cb symbols)
PROFILES = {
    "sub/basic-resident-abi.inc":  Profile(REQUIRED_SUB, [], [], "sub-ROM",
                                           REQUIRED_SUB2_P0CB),
    "disk/basic-resident-abi.inc": Profile(REQUIRED_DISK_CODE,
                                           REQUIRED_DISK_RAM,
                                           REQUIRED_DISK_CALLBACK, "disk ROM"),
}


def profile_for(out_path: str, name: str | None = None):
    """`name` wins when given; otherwise the profile is inferred from the path.

    The explicit name exists because the path is not always the real one:
    `check_patch_freshness.py` regenerates into a temp directory to diff
    against the tracked copy, and that path carries no `sub/` or `disk/` hint."""
    if name is not None:
        for key, prof in PROFILES.items():
            if key.startswith(name + "/"):
                return prof
        raise SystemExit(f"FAIL: gen_resident_abi.py: unknown --profile {name!r}")
    """Pick the symbol set from the OUTPUT path -- the one thing both call sites
    already state explicitly, so neither Makefile rule needs a new flag."""
    key = out_path.replace("\\", "/")
    for name, prof in PROFILES.items():
        if key.endswith(name):
            return prof
    raise SystemExit(
        f"FAIL: gen_resident_abi.py: no ABI profile for output path {out_path!r} "
        f"-- known: {', '.join(sorted(PROFILES))}")


# Page-0-resident ceiling. Any resident-ABI address must be strictly below the
# end of the low region, or a page-1 CALSLT (which switches page 0 out to the
# sub-ROM) could never call it by absolute address. The build measures
# __MEAS_LOW_END on every run and this tool already loads the sym file it lives
# in, so the ceiling is read from there rather than hardcoded: a hardcoded
# constant drifts above the real label and the guard silently weakens.
LOW_CEILING_FALLBACK = 0x4000       # a symbol at/above $4000 is page 1, always fatal


def low_ceiling(syms: dict[str, int]) -> int:
    """The measured end of the low region, from the same sym file."""
    return syms.get("__MEAS_LOW_END", LOW_CEILING_FALLBACK)


def load_syms(path: str) -> dict[str, int]:
    syms = {}
    pat = re.compile(r"^(\S+)\s+EQU\s+([0-9A-Fa-f]+)H", re.IGNORECASE)
    with open(path) as fh:
        for line in fh:
            m = pat.match(line.strip())
            if m:
                syms[m.group(1)] = int(m.group(2), 16)
    return syms


def generate(sym_path: str, out_path: str, write: bool = True,
             profile: str | None = None) -> str:
    """`out_path` always selects the profile, even when `write` is False: the
    checker regenerates into memory and still has to know which ABI it is
    checking."""
    prof = profile_for(out_path, profile)
    code, ram, callback, what = prof.code, prof.ram, prof.callback, prof.what
    syms = load_syms(sym_path)

    # The alias split happens once, here, before any check runs. An entry may be
    # written "local=symbol" when the importing ROM already defines that name
    # itself. The checks must see the symbol half, or an alias could smuggle an
    # unresolvable or mis-classed import past them. `local_of` is only used for
    # the emitted spelling.
    def sym_of(entry: str) -> str:
        return entry.rpartition("=")[2]

    def local_of(entry: str) -> str:
        head, _, tail = entry.rpartition("=")
        return head or tail

    code = [sym_of(n) for n in code]
    ram = [sym_of(n) for n in ram]
    emit = [(local_of(n), sym_of(n))
            for n in prof.code + prof.ram + prof.callback + list(prof.p0cb)]
    callback_first = sym_of(prof.callback[0]) if prof.callback else None
    p0cb_first = sym_of(prof.p0cb[0]) if prof.p0cb else None
    callback = [sym_of(n) for n in callback]
    p0cb = [sym_of(n) for n in prof.p0cb]

    missing = [n for n in code + ram + callback + p0cb if n not in syms]
    if missing:
        raise SystemExit(
            "FAIL: gen_resident_abi.py: missing resident symbol(s) in "
            f"{sym_path}: {', '.join(missing)} — the resident-ABI surface "
            "(docs/spec-basic-subrom-mathpack.md §4) could not be resolved"
        )

    ceiling = low_ceiling(syms)
    # The ceiling applies to code only. A RAM cell is above $8000 and mapped in
    # every configuration; testing it here would reject the whole disk profile.
    not_resident = [
        f"{name}=${syms[name]:04X}" for name in code if syms[name] >= ceiling
    ]
    if not_resident:
        raise SystemExit(
            "FAIL: gen_resident_abi.py: resident-ABI symbol(s) resolve at or "
            f"above __MEAS_LOW_END (${ceiling:04X}), so they are NOT "
            f"page-0-resident: {', '.join(not_resident)} — a page-1 tenant "
            "cannot reach them by absolute address (page 0 is switched out "
            "under a page-1 CALSLT)"
        )

    # The opposite test: a target below $4000 is already mapped while disk.rom
    # runs, so an inter-slot call buys nothing and costs. PAGE_BASE, not
    # `ceiling`: the low-region end moves with every carve, page 1 does not.
    not_page1 = [
        f"{name}=${syms[name]:04X}" for name in callback
        if syms[name] < LOW_CEILING_FALLBACK
    ]
    if not_page1:
        raise SystemExit(
            "FAIL: gen_resident_abi.py: call-back symbol(s) resolve BELOW "
            f"${LOW_CEILING_FALLBACK:04X}, so they are not in page 1: "
            f"{', '.join(not_page1)} — page 0 stays mapped while disk.rom "
            "runs, so these are callable by absolute address and belong in the "
            "CODE list; an inter-slot call to them would be pure overhead"
        )

    lines = [
        "; Copyright (c) 2026 Joost Yervante Damad",
        "; SPDX-License-Identifier: BSD-2-Clause",
        "",
        "; GENERATED FILE -- do not hand-edit. Produced by",
        "; tools/gen_resident_abi.py from build/basic-reloc.sym (Makefile rule);",
        "; regenerated on every build so a page-0-low shift can never leave this",
        f"; {what} calling stale addresses. docs/spec-basic-subrom-mathpack.md §4.",
        ";",
        "; Clean-room: every value below is an address inside THIS project's own",
        "; main ROM, read out of our own build's symbol file. Nothing here is derived",
        "; from a disassembly or byte-copy of any reference ROM.",
        "",
    ]
    for local, sym in emit:
        # The section marker goes where the block starts, not where the emit loop
        # does, so a header is never printed above the wrong block.
        if callback_first and sym == callback_first:
            lines.append("")
            lines.append("; --- page-1 call-back targets: reached by an "
                         "INTER-SLOT call (MSX2 TH), not an absolute one ---")
        if p0cb_first and sym == p0cb_first:
            lines.append("")
            lines.append(P0CB_HEADER)
        # Leading "0" (as pasmo's own --sym output, e.g. "fp_div EQU 03632H") so a
        # value whose hex form starts A-F never parses as an identifier.
        # Carry the source comment across: main's `equ` comments in
        # basic/sysvars.inc often end in a bare `(N)` giving the width in bytes,
        # so copying it gives the other ROM's declaration the width and the
        # cell's meaning, and scratchpad/ram_map.py can attribute every run.
        note = ORIGIN.get(sym, "")
        tail = f"   ; main's {sym}" if local != sym else ""
        if note:
            tail = (tail + " -- " + note) if tail else f"   ; {note}"
        lines.append(f"{local} equ 0{syms[sym]:04X}H" + tail)
    lines.append("")
    text = "\n".join(lines)

    if write and out_path:
        with open(out_path, "w") as fh:
            fh.write(text)
    return text


# Where the names are declared, for the comment carry-over above. Sorted globs
# keep the generator deterministic: check_resident_abi.py re-runs it in memory
# and diffs byte-for-byte.
ORIGIN_TREES = ("basic/*.inc", "basic/*.asm", "sub/*.inc", "sub/*.asm")
_ORIGIN_EQU = re.compile(r"^([A-Za-z_]\w*)\s+equ\s+[^;]*;\s*(.+?)\s*$",
                         re.IGNORECASE)


def _scrape_origin():
    """name -> the source comment on its `equ` line. First declaration wins,
    matching the assembler's own view."""
    out = {}
    for pat in ORIGIN_TREES:
        for p in sorted(glob.glob(pat)):
            try:
                lines = open(p).readlines()
            except OSError:
                continue
            for ln in lines:
                m = _ORIGIN_EQU.match(ln.rstrip("\n"))
                if m:
                    out.setdefault(m.group(1), m.group(2))
    return out


ORIGIN = _scrape_origin()


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--profile")]
    prof = next((a.split("=", 1)[1] for a in sys.argv[1:]
                 if a.startswith("--profile=")), None)
    if len(args) != 2:
        sys.exit(__doc__)
    text = generate(args[0], args[1], profile=prof)
    n = text.count("equ")
    print(f"wrote {args[1]}: {n} resident-ABI symbols (from {args[0]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
