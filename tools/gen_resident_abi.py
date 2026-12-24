#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Generate the sub-ROM's resident-ABI import (docs/spec-basic-subrom-mathpack.md §4).

Sub-ROM page-1 tenants call back into a fixed set of main-ROM page-0-resident
routines (docs/spec-basic-subrom-mathpack.md §4; sub/lineedit.asm's vars_reset
call, docs/spec-eviction-g4-space.md §4). Their absolute addresses live in
build/basic-reloc.sym and shift whenever the page-0 low region changes (any
edit to basic/float-arith.asm / basic/str-engine.asm / basic/input.asm /
basic/subromcall.asm / basic/arrays.asm, all assembled below $4000). This tool re-extracts exactly the routines the sub-ROM needs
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
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ram_map  # noqa: E402

# The resident-ABI surface the sub-ROM's page-1 tenants need: compute-only
# leaves, all page-0-resident (docs/spec-basic-subrom-mathpack.md §4). The
# CIRCLE-parse tenant (sub/circleparse.asm) needs flt_to_int16 for its 8.8/brad
# rounds; fp_atan/fp_exp/fp_log/fp_pow/fp_sin/fp_cos/fp_tan/fp_rnd reuse a
# subset. vars_reset (docs/spec-eviction-g4-space.md §4) is sub/lineedit.asm's
# relink-tail call (basic/arrays.asm). Never add a symbol here without updating
# the spec and the calling tenant's own header comment that documents its exact
# resident-ABI list.
# raise_now raises an error from inside a tenant: it maps main's page 1 back and never returns.
# It is page-0-resident (basic/str-engine.asm, low region), which low_ceiling() enforces.
REQUIRED_SUB = [
    "fp_add",
    "fp_sub",
    "fp_mul",
    "mul_digits",               # RND: the low 14 digits of a product
    "fp_div",
    "fp_cmp",
    "fp_trunc",
    "dop_round",                # SQR: DAC and its guard digit, rounded, as an operation's result
    "raf_zero_ok",              # DAC := 0, a double
    "zero_fill",
    "dbl_int",                  # an integer as a double, anywhere
    "dbl_uint",
    "dac_dbl",
    "dac_sng",
    "flt_to_int16",
    "vars_reset",
    "raise_now",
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
    # real ISR through CLPRIM at this main page-0 helper (basic/island-0b18.asm).
    "sub_isr_main",
    # PLAY looks up the variables its strings name (`=A;`, `=A(1);`, `XA$;`) with the searches BASIC itself uses
    # (basic/varfind.asm).
    "var_find_typed",
    "ary_find",
    # The paint tenant's border test, in main's low region.
    "scan_isbd",
    # The console's bottom row (CRTCNT + CNSDFG), read by the line editor.
    "crt_rows",
    "crt_cp",
]

# --- the DISK ROM's profile (docs/disk/disk-code-home.md §2, §4) ------------------
# RAM cells and constants only. The disk ROM calls BASIC at MS-BASIC's published addresses and through the hooks,
# so one disk ROM serves every generation and every BASIC; tools/check_dead_code.py refuses a code address here.
# RAM: not ceiling-checked. These are work-area cells above $8000, always
# mapped, and the page-0-resident test would reject every one. They are here
# rather than in disk/equates.inc so that a sysvar move cannot leave disk.rom
# writing the old address.
REQUIRED_DISK_RAM = [
    "ZB_HOST",
    "ZB_HOST_SIG",
    "ENDFLAG",
    "ONEFLG",
    "DISK_FCB_NAME",
    "FILES_HIT",
    "FILES_OP",
    "FAC",
    "FACTYP",
    "FSECTOR_BUF",
    "FWBUF",
    "DISKOP_ERR",
    "TXTTAB",
    "TXTMAX_NODISK",
    "DISKSLOT_OK",
    "COPY_SRC",
    "LPTPOS",
    "FCH_RECLENS",
    "GP_RECNO",
    "GP_FLAGS",
    "GP_RECLEN",
    "LRSET_JUST",
    "FLD_CUROFF",
    "FLD_END",
    "LINEBUF",
]
Profile = collections.namedtuple("Profile", "code ram what p0cb",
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
    "p0_maxf_set=maxf_set",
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
    "p0_raise_now=raise_now",
    "p0_eval_byte_arg=eval_byte_arg",
    "p0_stmt_bare_end=stmt_bare_end",
    "p0_mxf_require_end=mxf_require_end",
    "p0_ms_open=ms_open",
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
    "p0_dpl_oom=dpl_oom",             # a store overflow, shared with the disk LOAD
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

# out-path -> Profile(code symbols, ram symbols, what, p0cb symbols)
PROFILES = {
    "sub/basic-resident-abi.inc":  Profile(REQUIRED_SUB, [], "sub-ROM",
                                           REQUIRED_SUB2_P0CB),
    "disk/basic-resident-abi.inc": Profile([], REQUIRED_DISK_RAM, "disk ROM"),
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
    code, ram, what = prof.code, prof.ram, prof.what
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
            for n in prof.code + prof.ram + list(prof.p0cb)]
    p0cb_first = sym_of(prof.p0cb[0]) if prof.p0cb else None
    p0cb = [sym_of(n) for n in prof.p0cb]

    missing = [n for n in code + ram + p0cb if n not in syms]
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
        if p0cb_first and sym == p0cb_first:
            lines.append("")
            lines.append(P0CB_HEADER)
        # Leading "0" (as pasmo's own --sym output, e.g. "fp_div EQU 03632H") so a
        # value whose hex form starts A-F never parses as an identifier.
        # Carry the source comment across: main's `equ` comments in
        # basic/sysvars.inc often end in a bare `(N)` giving the width in bytes,
        # so copying it gives the other ROM's declaration the width and the
        # cell's meaning, and evidence/ram_map.py can attribute every run.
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
    cbios = ram_map.cbios_defs()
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
                    continue
                # BASIC's note on a cell C-BIOS defines: `; NAME: note` (tools/ram_map.py NOTE).
                n = ram_map.NOTE.match(ln.rstrip("\n"))
                if n and n.group(2) and n.group(1) in cbios:
                    out.setdefault(n.group(1), n.group(2).strip())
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
