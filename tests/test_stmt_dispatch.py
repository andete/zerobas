# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the exec_stmt statement dispatch, no emulator.

`exec_stmt` dispatches through a `db token, dw handler` table and a search
loop (docs/decision-missing-class-slicing.md §4). A dispatch change that drops
one statement is silent: the dropped statement falls through to `is_letter`, a
statement token is not a letter, so a working program gets `syntax error`. The
acceptance suites do not cover every statement, and every other test calls the
handlers directly, so nothing else executes the switch itself.

This test asserts, for every entry rather than a sample: the token that reached
handler X still reaches handler X, and nothing else does.

Method: two halves, both needed.

  * `EXPECTED` (below) is an independent expectation, recovered mechanically
    from the old `cp`/`jp z` chain in git rather than from the table. An
    expectation read out of the assembled table is a copy of the subject: it
    passes with the PRINT entry deleted or CLS pointed at `ex_color`. Comparing
    the ROM's table against EXPECTED catches a dropped, an added and a
    re-pointed statement.
  * Every entry is then executed: `exec_stmt` runs the real Z80 code with that
    token in the statement buffer and the handler is trapped, so arrival is the
    assertion. This catches what a byte comparison cannot (a search loop with
    the wrong stride, a misplaced $00 terminator) where the table bytes are
    perfect but unreachable.

`dw` targets are also resolved against the symbol file, so an address that is
not any `ex_*` label is reported rather than accepted.

There is one image and one column; the lean 16 KB cart and its `IF ROM_BASE`
gates are retired (docs/archive/spec-lean-retire-s3-gates.md), so EXPECTED has
no per-entry guard field.

Oracle: the dispatch contract itself. A handler's `in:` is HL = the statement
cursor, and control arrives by jump, not call. No reference ROM is involved.

Run:  python3 tests/test_stmt_dispatch.py     (or `make unit-test`)
"""

import os
from _tmp import tp
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine  # noqa: E402

# --- the independent expectation ------------------------------------------
# Recovered mechanically from the old `cp`/`jp z` chain (pairing each
# `cp <token>` with the `j[pr] z,<handler>` after it), not retyped and not read
# from the assembled table. The gate compares the ROM's table against this
# list, so a dropped, added or re-pointed statement fails.
#
# Adding a statement means adding a row here: a new statement must not be able
# to appear in the dispatch without the gate being told.
EXPECTED = [
    # exec_stmt's own `:` arm (es_sep: SAVTXT, then the dispatch again); ex_sep
    # stays for the handlers that end on a `:`.
    ('COLON', 'es_sep'),
    # WAIT is not in the old chain: the statement did not exist then.
    ('WAIT_TOKEN', 'ex_wait'),
    ('BLOAD_TOKEN', 'ex_bload'),
    ('CLOAD_TOKEN', 'ex_cload'),
    ('LOAD_TOKEN', 'ex_load'),
    ('RUN_TOKEN', 'ex_run'),
    # NEW is not in the old chain. It was reachable only from dispatch_line's
    # pre-tokenise match of the bare word, so a program reaching `NEW` gave
    # `Syntax error in <line>` while the reference erased and stopped (measured
    # on the VG-8020: `10 PRINT"[A]":NEW` + `20 LIST` prints `[A]`, then
    # nothing). This entry is now the only path to NEW, for the prompt and a
    # program alike.
    ('NEW_TOKEN', 'ex_new'),
    ('BSAVE_TOKEN', 'ex_bsave'),
    ('SAVE_TOKEN', 'ex_save'),
    ('FILES_TOKEN', 'ex_files'),
    # SET / IPL / CMD are tokenised and then refused on sight (ERR 5, tail
    # unparsed) on both references, so all three share one handler:
    # `ex_donothing`, a 0-byte `equ` alias of `gb_illegal`.
    ('SET_TOKEN', 'ex_donothing'),
    ('IPL_TOKEN', 'ex_donothing'),
    ('CMD_TOKEN', 'ex_donothing'),
    ('MERGE_TOKEN', 'ex_merge'),
    ('OPEN_TOKEN', 'ex_open'),
    ('INPUT_TOKEN', 'ex_input'),
    ('LINE_TOKEN', 'ex_line'),
    ('CLOSE_TOKEN', 'ex_close'),
    ('KILL_TOKEN', 'ex_kill'),
    ('NAME_TOKEN', 'ex_name'),
    ('DSKO_TOKEN', 'ex_dsko'),       # DSKO$ d,s
    ('COPY_TOKEN', 'ex_copy'),       # COPY src TO dst
    ('MAX_TOKEN', 'ex_maxfiles'),
    ('FIELD_TOKEN', 'ex_field'),
    ('LSET_TOKEN', 'ex_lset'),
    ('RSET_TOKEN', 'ex_rset'),
    ('GET_TOKEN', 'ex_get'),
    ('PUT_TOKEN', 'ex_put'),
    ('CALL_TOKEN', 'ex_call'),
    ("'_'", 'ex_call_us'),
    ('CSAVE_TOKEN', 'ex_csave'),
    ('POKE_TOKEN', 'ex_poke'),
    ('VPOKE_TOKEN', 'ex_vpoke'),
    ('OUT_TOKEN', 'ex_out'),
    ('CLEAR_TOKEN', 'ex_clear'),
    ('DEF_TOKEN', 'ex_def'),
    # The four DEF<type> verbs each crunch to their own single byte ($AB..$AE,
    # matching the reference) and share one handler: ex_deftype steps over the
    # token and the sub-ROM tenant reads it back to pick the DEFTBL type code.
    # DEF_TOKEN ($97) above is DEF USR only.
    ('DEFSTR_TOKEN', 'ex_deftype'),
    ('DEFINT_TOKEN', 'ex_deftype'),
    ('DEFSNG_TOKEN', 'ex_deftype'),
    ('DEFDBL_TOKEN', 'ex_deftype'),
    ('PRINT_TOKEN', 'ex_print'),
    ('CLS_TOKEN', 'ex_cls'),
    ('SCREEN_TOKEN', 'ex_screen'),
    ('COLOR_TOKEN', 'ex_color'),
    ('WIDTH_TOKEN', 'ex_width'),
    ('KEY_TOKEN', 'ex_key'),
    ('LIST_TOKEN', 'ex_list'),
    ('REM_TOKEN', 'ex_rem'),
    ('DATA_TOKEN', 'ex_data'),
    ('READ_TOKEN', 'ex_read'),
    ('RESTORE_TOKEN', 'ex_restore'),
    ('GOTO_TOKEN', 'ex_goto'),
    ('GOSUB_TOKEN', 'ex_gosub'),
    ('ON_TOKEN', 'ex_on'),
    ('RETURN_TOKEN', 'ex_return'),
    ('FOR_TOKEN', 'ex_for'),
    ('NEXT_TOKEN', 'ex_next'),
    ('IF_TOKEN', 'ex_if'),
    ('END_TOKEN', 'ex_end'),
    ('STOP_TOKEN', 'ex_stop'),
    ('CONT_TOKEN', 'ex_cont'),
    ('ELSE_TOKEN', 'ex_rem'),
    ('LET_TOKEN', 'ex_letkw'),
    ('PEEK_PREFIX', 'ex_ff_stmt'),
    ('DIM_TOKEN', 'ex_dim'),
    ('ERASE_TOKEN', 'ex_erase'),
    ('ERROR_TOKEN', 'ex_error'),
    ('RESUME_TOKEN', 'ex_resume'),
    ('SOUND_TOKEN', 'ex_sound'),
    ('PLAY_TOKEN', 'ex_play'),
    ('BEEP_TOKEN', 'ex_beep'),
    ('PSET_TOKEN', 'ex_pset'),
    ('PRESET_TOKEN', 'ex_preset'),
    ('CIRCLE_TOKEN', 'ex_circle'),
    ('PAINT_TOKEN', 'ex_paint'),
    ('DRAW_TOKEN', 'ex_draw'),
    ('SPRITE_TOKEN', 'ex_sprite'),
    ('VDP_TOKEN', 'ex_vdp_assign'),
    ('BASE_TOKEN', 'ex_base_assign'),
    ('TIME_TOKEN', 'ex_time_assign'),
    # --- the MISSING class (docs/spec-basic-missing-class.md) ----------------
    # New statements, not in the old chain, so not recoverable from it. Repack
    # only, with the rest of the class.
    ('MOTOR_TOKEN', 'ex_motor'),
    ('TRON_TOKEN', 'ex_tron'),
    ('TROFF_TOKEN', 'ex_troff'),
    ('LOCATE_TOKEN', 'ex_locate'),
    # SWAP: gated at SWAP_RESIDENT = 0 and split out of the class. A statement
    # with no dispatch arm shows up here as UNEXPECTED on the first build that
    # carries it.
    ('SWAP_TOKEN', 'ex_swap'),
    # DELETE (docs/spec-basic-delete.md): the first of the four editor verbs to
    # get a handler. A verb with a token and no dispatch must not appear here.
    ('DELETE_TOKEN', 'ex_delete'),
    # The other three editor verbs.
    ('LLIST_TOKEN', 'ex_llist'),
    ('RENUM_TOKEN', 'ex_renum'),
    ('AUTO_TOKEN', 'ex_auto'),
    # LPRINT (docs/spec-basic-lptverb.md). LPOS is not here and must not be: it
    # is an $FF-prefixed function dispatched from basic/expr.asm's ev_f_ff
    # chain, and its token value $9C is also OUT_TOKEN in this statement
    # alphabet. A row for it would assert the wrong table.
    ('LPRINT_TOKEN', 'ex_lprint'),
    # LFILES (docs/spec-basic-lfiles.md). `ex_lfiles` is not its own routine: it
    # is a 2-byte `ld a,DISKOP_SEL_LFILES` that falls into `do_files`, so this
    # row asserts the dispatch, not the body. The op byte those two entry points
    # load is what differs from FILES, and the lfl- battery reads that out.
    ('LFILES_TOKEN', 'ex_lfiles'),
]


BUF = 0xC000            # the statement buffer exec_stmt is pointed at
RELOC_BASE = 0x2781


def build(src_name, rom, sym):
    src = os.path.join(ROOT, "basic", src_name)
    subprocess.run(["pasmo", "--bin", src, rom, sym], check=True,
                   capture_output=True)


# The table is indexed: one `dw handler` per keyword statement token, in token
# order, $81 (END) .. $D8 (LOCATE), the dense range. The three non-keyword
# statement bytes (COLON, '_', PEEK_PREFIX) have no row: exec_stmt tests them in
# code, so they are asserted by execution only, below.
STMT_TOK_LO, STMT_TOK_HI = 0x81, 0xD8


def read_table(m):
    """Decode stmt_table out of the assembled image: [(token, handler_addr)].

    Row i is the handler of token STMT_TOK_LO + i. basic/interp.asm asserts at
    build time that the table is exactly one word per token, so this reads the
    fixed row count; a row dropped or doubled would shift every later row one
    token over, and the by-name comparison below then reports the cascade."""
    a = m.addr("stmt_table")
    n_want = STMT_TOK_HI - STMT_TOK_LO + 1
    out = []
    for i in range(n_want):
        lo, hi = m.peek(a + 2 * i, 2)
        out.append((STMT_TOK_LO + i, lo | (hi << 8)))
    return out


def handler_names(m):
    """address -> the ex_* label(s) at it, from the symbol file. An address with
    no label means the table points somewhere that is not a statement handler."""
    byaddr = {}
    for name, addr in m.sym.items():
        if name.startswith("ex_"):
            byaddr.setdefault(addr, []).append(name)
    return byaddr


def check_build(src_name, tag, rom_base):
    rom, sym = tp(f"zb_disp_{tag}.rom"), tp(f"zb_disp_{tag}.sym")
    build(src_name, rom, sym)
    m = Machine(rom, sym, rom_base=rom_base)
    table = read_table(m)
    names = handler_names(m)
    fails = []

    # --- the independent comparison: table vs the old chain ----------------
    # Resolved by name through the symbol file, so this compares meanings
    # ("PRINT_TOKEN dispatches to ex_print") rather than two copies of the same
    # bytes. `'_'` is a character literal in the source and has no symbol.
    def tokval(name):
        if name.startswith("'") and len(name) == 3:
            return ord(name[1])
        return m.sym[name]

    # Every entry is unconditionally resident (the lean build is retired,
    # docs/archive/spec-lean-retire-s3-gates.md), so the whole table is expected.
    want = {tokval(tname): (tname, hname) for tname, hname in EXPECTED}
    got = {t: a for t, a in table}
    stmt_error = m.addr("stmt_error")

    # Tokens inside the dense range are table rows, compared by name. The three
    # outside it (COLON, '_', PEEK_PREFIX) are dispatched by `cp` in exec_stmt,
    # so they have no row and are asserted by execution in the loop below. An
    # unused row in the range holds `stmt_error`.
    code_dispatched = []
    for tok, (tname, hname) in sorted(want.items()):
        if tok not in got:
            if STMT_TOK_LO <= tok <= STMT_TOK_HI:
                fails.append(f"MISSING from stmt_table: {tname} (${tok:02X}) "
                             f"-> {hname}. The statement is gone: it now falls "
                             f"through to stmt_error and a program using it "
                             f"gets `syntax error`.")
            elif hname not in m.sym:
                fails.append(f"{tname} (${tok:02X}) should dispatch to {hname}, "
                             f"which is not a symbol in this build")
            else:
                code_dispatched.append((tok, m.sym[hname]))
        elif got[tok] != m.sym.get(hname):
            at = names.get(got[tok], [f"${got[tok]:04X}"])[0]
            if got[tok] == stmt_error:
                at = "stmt_error (an EMPTY row)"
            fails.append(f"RE-POINTED: {tname} (${tok:02X}) should dispatch to "
                         f"{hname} but the table says {at}")
    for tok in sorted(set(got) - set(want)):
        if got[tok] == stmt_error:
            continue                        # an empty row: the token is no statement
        at = names.get(got[tok], [f"${got[tok]:04X}"])[0]
        fails.append(f"UNEXPECTED entry ${tok:02X} -> {at}: not in the "
                     f"pre-refactor chain. If a statement was added on purpose, "
                     f"add it to EXPECTED in this file.")

    # --- structural: the table itself ------------------------------------
    # Every dispatch the behavioural half must exercise: the table rows that
    # are real statements, plus the code-dispatched specials.
    dispatch = [(t, a) for t, a in table if a != stmt_error] + code_dispatched
    toks = [t for t, _ in dispatch]
    # exec_stmt tests the letter range before it walks this table, so a token
    # byte in $41..$5A would be shadowed by the assignment path and run as
    # `LET <that byte>...` (docs/spec-basic-speedprof.md). None is: COLON $3A,
    # the CALL abbreviation `'_'` $5F, every keyword token >= $80, PEEK_PREFIX
    # $FF. Asserted against the assembled table, not trusted from a reading.
    shadowed = sorted(t for t in toks if 0x41 <= t <= 0x5A)
    if shadowed:
        fails.append(
            "token(s) " + ", ".join(f"${t:02X}" for t in shadowed) +
            " lie in $41..$5A, which exec_stmt's D-LETFIRST range test reaches "
            "FIRST: the statement would run as an assignment. Move the token, or "
            "put the table walk back in front of the letter test.")
    unresolved = [(t, a) for t, a in table if a not in names and a != stmt_error]
    for t, a in unresolved:
        fails.append(f"token ${t:02X} -> ${a:04X}, which is not any ex_* label "
                     f"(stale or corrupt table entry)")

    # --- behavioural: every entry actually dispatches ---------------------
    # Rows and the code-dispatched specials; for the specials this is the only
    # assertion, since there is no table byte to compare.
    for tok, addr in dispatch:
        arrived, regs = [], []
        mm = Machine(rom, sym, rom_base=rom_base)

        def _at(_m, a=addr, _arr=arrived, _rg=regs):
            _arr.append(a)
            _rg.append({"a": _m.cpu.a, "hl": _m.cpu.hl, "f": _m.cpu.f})

        mm.trap(addr, _at)
        # A handler is entered by jump, never CALL, so its RET lands on the
        # sentinel and ends the run, which is what the trap models.
        mm.poke(BUF, bytes([tok, 0x00]))
        try:
            mm.call("exec_stmt", hl=BUF)
        except RuntimeError as e:
            fails.append(f"token ${tok:02X} -> {names[addr][0] if addr in names else addr:}: {e}")
            continue
        if arrived != [addr]:
            got = "nothing" if not arrived else ", ".join(f"${x:04X}" for x in arrived)
            want = names.get(addr, [f"${addr:04X}"])[0]
            fails.append(f"token ${tok:02X} should reach {want} (${addr:04X}) "
                         f"but reached {got}")
        elif regs:
            # The entry register contract, which arrival alone cannot see. The
            # `cp`/`jp z` chain left A = the statement token, HL = the cursor
            # and Z set; a handler reading A on entry would break silently under
            # a dispatch that clobbers it, so the contract is asserted.
            r = regs[0]
            if r["a"] != tok:
                fails.append(f"token ${tok:02X} -> {names.get(addr,['?'])[0]}: "
                             f"entered with A=${r['a']:02X}, but the chain "
                             f"entered handlers with A = the statement token")
            if r["hl"] != BUF:
                fails.append(f"token ${tok:02X} -> {names.get(addr,['?'])[0]}: "
                             f"entered with HL=${r['hl']:04X}, want the cursor "
                             f"${BUF:04X}")
            if not (r["f"] & 0x40):
                fails.append(f"token ${tok:02X} -> {names.get(addr,['?'])[0]}: "
                             f"entered with Z clear; the chain arrived via "
                             f"`jp z` so Z was always set")

    # --- the two tails: not-a-token letter, and not-a-token non-letter ----
    # `A` (a bare letter) must reach ex_let; a non-letter, non-token byte must
    # reach stmt_error. These are the paths the table search falls through to; a
    # search loop that never terminates would break them without breaking any
    # row above.
    for byte_, want in ((ord('A'), "ex_let"), (ord('+'), "stmt_error")):
        if byte_ in toks:
            fails.append(f"test bug: ${byte_:02X} is itself a table token")
            continue
        arrived = []
        mm = Machine(rom, sym, rom_base=rom_base)
        mm.trap(mm.addr(want), lambda _m: arrived.append(1))
        mm.poke(BUF, bytes([byte_, 0x00]))
        mm.call("exec_stmt", hl=BUF)
        if not arrived:
            fails.append(f"a non-token ${byte_:02X} ('{chr(byte_)}') did not "
                         f"reach {want} -- the table-search fallthrough is broken")

    # --- end of line must return without dispatching anything -------------
    mm = Machine(rom, sym, rom_base=rom_base)
    hit = []
    for _, addr in dispatch:
        mm.trap(addr, lambda _m, a=addr: hit.append(a))
    mm.poke(BUF, bytes([0x00]))
    mm.call("exec_stmt", hl=BUF)
    if hit:
        fails.append(f"an empty statement dispatched to ${hit[0]:04X} instead "
                     f"of returning to the prompt")

    return table, fails


def main():
    total_fail = []
    for src_name, tag, base, label in (
            ("main.asm", "reloc", RELOC_BASE, "the BASIC image"),):
        table, fails = check_build(src_name, tag, base)
        print(f"{label}: {len(table)} table entries, "
              f"{len(table) - len([f for f in fails if 'token $' in f])} dispatch OK")
        for f in fails:
            print(f"  FAIL {f}")
        total_fail += fails

    if total_fail:
        print(f"\nFAILED: {len(total_fail)} problem(s)")
        return 1
    print("\nOK: every stmt_table entry dispatches to its handler; "
          "non-token letter -> ex_let, non-token symbol -> stmt_error, "
          "empty statement returns.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
