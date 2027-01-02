#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""H.GONE ($FF43), before each statement: which statements call it, and what the A it returns does. Our own handler returns another
A for `|`; H.CMD ($FE0D) holds a handler of ours that skips the rest of the statement.

    python3 probes/cartridge/goneword_probe.py > evidence/goneword_probe.out
    python3 probes/cartridge/goneword_probe.py --check           ours against the recorded answers

Each answer is the A at every call of H.GONE, `CMD` for a call of H.CMD, `error n`, and at the end what is on the screen.

CLEAN-ROOM: hooks, which are RAM and published, the registers at them, and the text on the screen.
"""
import concurrent.futures
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import msxrun  # noqa: E402

REFS, OURS = ("Philips_VG_8020", "Philips_NMS_8250"), ("zerobas_MSX1_EU", "zerobas_MSX2_EU")
SKIP = [0xF1, 0x7E, 0xB7, 0xC8, 0xFE, 0x3A, 0xC8, 0x23, 0x18, 0xF8]       # pop af; to the end of the statement at HL; ret


def handler(*tail):
    return [0xFE, 0x7C, 0xC0, *tail, 0xC9]                                # cp '|'; ret nz; ...; ret


WORD = "10 |AB 1:PRINT 5"
CASES = {
    "empty statements": ("10 ::A=1: :PRINT 5:", None),
    "a word nobody knows": (WORD, None),
    "A = CMD's token, Z": (WORD, handler(0x3E, 0xD7)),
    "A = CMD's token, NZ and C": (WORD, handler(0x3E, 0xD7, 0xB7, 0x37)),
    "A = PRINT's token, Z": (WORD, handler(0x3E, 0x91)),
}


HOOKS = """set on 0
proc say {text} { if {$::on} { mr_note "$text " } }
debug set_bp 0xFF43 {} { say [format %02X [reg A]] }
debug set_bp 0xFE0D {} { say CMD }
debug set_bp 0xFFB1 {} { say "error [reg E]" }
"""


# the cases of one start; with CMD's token the machine does not come back, so those are alone
STARTS = ((0, 1, 4), (2,), (3,))


def run(machine, cases):
    """{case: answer}; the hooks get their own bytes back after each"""
    lines = ["!set was [debug read_block memory 0xFE0D 3][debug read_block memory 0xFF43 3]"]
    for line, code in [list(CASES.values())[n] for n in cases]:
        poke = []
        if code:
            for at, data in ((0xD000, SKIP), (0xD020, code), (0xFE0D, [0xC3, 0x00, 0xD0]), (0xFF43, [0xC3, 0x20, 0xD0])):
                poke += [f"{at + i} {b}" for i, b in enumerate(data)]
        lines += ["CLS:NEW", line, f"!foreach {{a b}} {{{' '.join(poke)}}} {{ debug write memory $a $b }}; set on 1", "GOTO 10",
                  "!set on 0; mr_note |; debug write_block memory 0xFE0D [string range $was 0 2]; debug write_block memory 0xFF43 [string range $was 3 5]"]
    got = msxrun.session(machine, lines, before=HOOKS, limit=20 + 15 * len(cases))
    answers = {}
    for k, n in enumerate(cases):
        said = (got.notes + "|" * len(cases)).split("|")[k].split()
        rows = [x.strip() for x in got.screens[5 * k + 4]] if len(got.screens) > 5 * k + 4 else []
        answers[n] = " ".join(said + [f"'{w}'" for w in (" 0", " 5", "Syntax error in 10") if w.strip() in rows]) or got.messages
    return answers


def main():
    check = "--check" in sys.argv
    machines = OURS if check else REFS + OURS
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        jobs = [(m, cases) for m in machines for cases in STARTS]
        got = {(m, n): x for (m, _), answers in zip(jobs, pool.map(lambda j: run(*j), jobs)) for n, x in answers.items()}
    if check:
        for line in open(os.path.join(HERE, "..", "..", "evidence", "goneword_probe.out")):
            if line.startswith(REFS):
                machine, rest = line.rstrip("\n").split(None, 1)
                name, answer = rest.split(" | ")
                got[machine, list(CASES).index(name.strip())] = answer
    else:
        print("# command: python3 probes/cartridge/goneword_probe.py")
        for m in REFS:
            for n, name in enumerate(CASES):
                print(f"{m:18} {name:26} | {got[m, n]}")
    bad = sum("89" not in got[m, n] for m in REFS for n in range(len(CASES)))        # GOTO's own call must be there
    for ref, m in zip(REFS, OURS):
        unlike = [n for n in range(len(CASES)) if got[m, n] != got[ref, n]]
        bad += len(unlike)
        print(f"{m:18} {len(CASES) - len(unlike)} of {len(CASES)} as the {ref}" + "".join(f"; {list(CASES)[n]}: {got[m, n]}" for n in unlike))
    print("PASS" if not bad else f"FAIL: {bad} different")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
