# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the exec_stmt statement dispatch, no emulator.

`exec_stmt` dispatches through a `db token, dw handler` table and a search
loop (docs/archive/decision-missing-class-slicing.md §4). A dispatch change that drops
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

Oracle: the dispatch contract itself, as measured on the references
(evidence/subentry_probe.out). No reference ROM is involved here.

Run:  python3 tests/test_stmt_dispatch.py     (or `make unit-test`)
"""

import os
from _tmp import tp
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, StackLost, assemble_main  # noqa: E402

# --- the independent expectation ------------------------------------------
# Recovered mechanically from the old `cp`/`jp z` chain (pairing each
# `cp <token>` with the `j[pr] z,<handler>` after it), not retyped and not read
# from the assembled table. The gate compares the ROM's table against this
# list, so a dropped, added or re-pointed statement fails.
#
# Adding a statement means adding a row here: a new statement must not be able
# to appear in the dispatch without the gate being told.
EXPECTED = [
    # WAIT is not in the old chain: the statement did not exist then.
    ('WAIT_TOKEN', 'ms_wait'),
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
    # SET, IPL and CMD are an extension's on an MSX1: the row is the hook.
    ('SET_TOKEN', 'ex_set'),
    ('IPL_TOKEN', 'ex_ipl'),
    ('CMD_TOKEN', 'ex_cmd'),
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
    # token and reads it back to pick the DEFTBL type code.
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
    ('ELSE_TOKEN', 'ex_else'),
    ('LET_TOKEN', 'ex_let'),
    ('PEEK_PREFIX', 'ex_ff_stmt'),
    ('DIM_TOKEN', 'ex_dim'),
    ('ERASE_TOKEN', 'ex_erase'),
    ('ERROR_TOKEN', 'ex_error'),
    ('RESUME_TOKEN', 'ex_resume'),
    ('SOUND_TOKEN', 'ex_sound'),
    ('PLAY_TOKEN', 'basicint_73e5'),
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
    # --- the MISSING class (docs/archive/spec-basic-missing-class.md) ----------------
    # New statements, not in the old chain, so not recoverable from it.
    ('MOTOR_TOKEN', 'ex_motor'),
    ('TRON_TOKEN', 'ex_tron'),
    ('TROFF_TOKEN', 'ex_troff'),
    ('LOCATE_TOKEN', 'ex_locate'),
    ('SWAP_TOKEN', 'ex_swap'),
    # DELETE (docs/archive/spec-basic-delete.md): the first of the four editor verbs to
    # get a handler. A verb with a token and no dispatch must not appear here.
    ('DELETE_TOKEN', 'ex_delete'),
    # The other three editor verbs.
    ('LLIST_TOKEN', 'ex_llist'),
    ('RENUM_TOKEN', 'ex_renum'),
    ('AUTO_TOKEN', 'ex_auto'),
    # LPRINT (docs/archive/spec-basic-lptverb.md). LPOS is not here and must not be: it
    # is an $FF-prefixed function dispatched from basic/expr.asm's ev_f_ff
    # chain, and its token value $9C is also OUT_TOKEN in this statement
    # alphabet. A row for it would assert the wrong table.
    ('LPRINT_TOKEN', 'ex_lprint'),
    # LFILES (docs/archive/spec-basic-lfiles.md). `ex_lfiles` is not its own routine: it
    # is a 2-byte `ld a,DISKOP_SEL_LFILES` that falls into `do_files`, so this
    # row asserts the dispatch, not the body. The op byte those two entry points
    # load is what differs from FILES, and the lfl- battery reads that out.
    ('LFILES_TOKEN', 'ex_lfiles'),
]


BUF = 0xC000            # the statement buffer exec_stmt is pointed at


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
    assert a == 0x392E, "the table stands where programs look for it (docs/game-internal-addresses.md)"
    n_want = STMT_TOK_HI - STMT_TOK_LO + 1
    out = []
    for i in range(n_want):
        lo, hi = m.peek(a + 2 * i, 2)
        out.append((STMT_TOK_LO + i, lo | (hi << 8)))
    return out


# words that name a fixed address in page 1 which jumps to the handler: programs fetch the word and call it from another slot
PAGE1_ENTRIES = ("ms_wait", "basicint_73e5")


def handler_names(m):
    """address -> the ex_* label(s) (and PAGE1_ENTRIES) at it, from the symbol file. An address with
    no label means the table points somewhere that is not a statement handler."""
    byaddr = {}
    for name, addr in m.sym.items():
        if name.startswith("ex_") or name in PAGE1_ENTRIES:
            byaddr.setdefault(addr, []).append(name)
    return byaddr


class _Raised(Exception):
    """An error was raised; it never returns to the statement."""


def check_build(tag, rom_base):
    rom, sym = tp(f"zb_disp_{tag}.rom"), tp(f"zb_disp_{tag}.sym")
    assemble_main(rom, sym)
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

    # Every entry is unconditionally resident, so the whole table is expected.
    want = {tokval(tname): (tname, hname) for tname, hname in EXPECTED}
    got = {t: a for t, a in table}
    err_syntax = m.addr("err_syntax")

    # Tokens inside the dense range are table rows, compared by name. The three
    # outside it (COLON, '_', PEEK_PREFIX) are dispatched by `cp` in exec_stmt,
    # so they have no row and are asserted by execution in the loop below. An
    # unused row in the range holds `err_syntax`.
    code_dispatched = []
    for tok, (tname, hname) in sorted(want.items()):
        if tok not in got:
            if STMT_TOK_LO <= tok <= STMT_TOK_HI:
                fails.append(f"MISSING from stmt_table: {tname} (${tok:02X}) "
                             f"-> {hname}. The statement is gone: it now falls "
                             f"through to err_syntax and a program using it "
                             f"gets `syntax error`.")
            elif hname not in m.sym:
                fails.append(f"{tname} (${tok:02X}) should dispatch to {hname}, "
                             f"which is not a symbol in this build")
            else:
                code_dispatched.append((tok, m.sym[hname]))
        elif got[tok] != m.sym.get(hname):
            at = names.get(got[tok], [f"${got[tok]:04X}"])[0]
            if got[tok] == err_syntax:
                at = "err_syntax (an EMPTY row)"
            fails.append(f"RE-POINTED: {tname} (${tok:02X}) should dispatch to "
                         f"{hname} but the table says {at}")
    for tok in sorted(set(got) - set(want)):
        if got[tok] == err_syntax:
            continue                        # an empty row: the token is no statement
        at = names.get(got[tok], [f"${got[tok]:04X}"])[0]
        fails.append(f"UNEXPECTED entry ${tok:02X} -> {at}: not in the "
                     f"pre-refactor chain. If a statement was added on purpose, "
                     f"add it to EXPECTED in this file.")

    # --- structural: the table itself ------------------------------------
    # Every dispatch the behavioural half must exercise: the table rows that
    # are real statements, plus the code-dispatched specials.
    dispatch = [(t, a) for t, a in table if a != err_syntax] + code_dispatched
    toks = [t for t, _ in dispatch]
    # exec_stmt tests the letter range before it walks this table, so a token
    # byte in $41..$5A would be shadowed by the assignment path and run as
    # `LET <that byte>...` (docs/archive/spec-basic-speedprof.md). None is: COLON $3A,
    # the CALL abbreviation `'_'` $5F, every keyword token >= $80, PEEK_PREFIX
    # $FF. Asserted against the assembled table, not trusted from a reading.
    shadowed = sorted(t for t in toks if 0x41 <= t <= 0x5A)
    if shadowed:
        fails.append(
            "token(s) " + ", ".join(f"${t:02X}" for t in shadowed) +
            " lie in $41..$5A, which exec_stmt's D-LETFIRST range test reaches "
            "FIRST: the statement would run as an assignment. Move the token, or "
            "put the table walk back in front of the letter test.")
    unresolved = [(t, a) for t, a in table if a not in names and a != err_syntax]
    for t, a in unresolved:
        fails.append(f"token ${t:02X} -> ${a:04X}, which is not any ex_* label "
                     f"(stale or corrupt table entry)")

    # --- behavioural: every entry actually dispatches ---------------------
    # Rows and the code-dispatched specials; for the specials this is the only
    # assertion, since there is no table byte to compare.
    #
    # The contract, as measured on the references (evidence/subentry_probe.out):
    # HL = the first character behind the word, A = that character, Z when the
    # statement ends there, C = the token. `_` and the $FF prefix are entered
    # with HL on the byte itself. A statement's RET goes to exec_stmt; a row that
    # is a disk hook has Illegal function call in front of that.
    def run(line, addr, end):
        """exec_stmt on `line`; the arrivals at addr as (registers, stack words)."""
        mm = Machine(rom, sym, rom_base=rom_base)
        seen = []

        def at(_m):
            c = _m.cpu
            words = [_m.mem[c.sp + i] + 256 * _m.mem[c.sp + i + 1] for i in (0, 2)]
            seen.append(({"a": c.a, "hl": c.hl, "z": bool(c.f & 0x40), "c": c.bc & 0xFF}, words))
            c.hl = end                      # the handler leaves the cursor on the line's end
            if addr >= 0xFD9A:              # and a disk ROM drops the word under its hook
                c.sp += 2
        if addr == mm.addr("err_syntax"):   # it does not come back: SP goes to the test's own return address
            def at(_m, base=at):
                base(_m)
                raise _Raised
        mm.trap(addr, at)
        mm.trap(mm.addr("rp_end"), lambda _m: None)     # the program's end: back to this test
        mm.poke(BUF, bytes(line) + bytes(4))
        try:
            mm.call("exec_stmt", hl=BUF)
        except _Raised:
            pass
        return mm, seen

    for tok, addr in dispatch:
        who = f"token ${tok:02X} -> {names.get(addr, [f'${addr:04X}'])[0]}"
        special = tok not in got
        for rest in (b"", b"X"):
            line = bytes([0x3A, tok]) + rest
            try:
                mm, seen = run(line, addr, BUF + len(line))
            except (RuntimeError, StackLost) as e:
                fails.append(f"{who}: {e}")
                continue
            if len(seen) != 1:
                fails.append(f"{who} should be reached once, and was {len(seen)} times")
                continue
            r, words = seen[0]
            back = [mm.addr("exec_stmt")]
            if addr >= 0xFD9A:
                back = [mm.addr("err_illegal")] + back
            if words[:len(back)] != back:
                fails.append(f"{who}: the words under it are {[f'${w:04X}' for w in words]}")
            want_hl = BUF + 1 if special else BUF + 2
            if addr >= 0xFD9A:
                r["c"] = tok                # (a hook gets no token)
            if r["hl"] != want_hl or r["c"] != tok:
                fails.append(f"{who}: entered with HL=${r['hl']:04X} C=${r['c']:02X}, want ${want_hl:04X} ${tok:02X}")
            if not special and (r["a"] != (rest or bytes(1))[0] or r["z"] != (not rest)):
                fails.append(f"{who}: entered with A=${r['a']:02X} Z={r['z']} in front of {rest!r}")

    # --- the two tails: not-a-token letter, and not-a-token non-letter ----
    # `A` (a bare letter) must reach ex_let; a non-letter, non-token byte must
    # reach err_syntax.
    for byte_, want in ((ord('A'), "ex_let"), (ord('+'), "err_syntax")):
        if byte_ in toks:
            fails.append(f"test bug: ${byte_:02X} is itself a table token")
            continue
        _, seen = run([0x3A, byte_], m.addr(want), BUF + 2)
        if len(seen) != 1:
            fails.append(f"a non-token ${byte_:02X} ('{chr(byte_)}') reached {want} {len(seen)} times")

    # --- an empty statement dispatches nothing, and text behind a statement is a Syntax error ---
    for line, want in ((b":", 0), (b"X", 1)):
        _, seen = run(line, err_syntax, BUF + 1)
        if len(seen) != want:
            fails.append(f"{line!r} in front of a statement: err_syntax reached {len(seen)} times, want {want}")

    return table, fails


def main():
    total_fail = []
    for tag, base, label in (("main", MAIN_BASE, "the main ROM"),):
        table, fails = check_build(tag, base)
        print(f"{label}: {len(table)} table entries, "
              f"{len(table) - len([f for f in fails if 'token $' in f])} dispatch OK")
        for f in fails:
            print(f"  FAIL {f}")
        total_fail += fails

    if total_fail:
        print(f"\nFAILED: {len(total_fail)} problem(s)")
        return 1
    print("\nOK: every stmt_table entry dispatches to its handler; "
          "non-token letter -> ex_let, non-token symbol -> err_syntax, "
          "empty statement returns.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
