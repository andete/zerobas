#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Gate: the shipped MSX1 main ROM holds no C-BIOS code that nothing reaches, such as an MSX2 routine without its IF.

    python3 tools/check_cbios_dead.py [cbios/src/main_msx1_eu.asm]

check_dead_code.py does this for the BASIC, sub and disk ROMs. Here the source is read as the assembler sees it (IF / ELSE
and the constants of the variant), and a label's lines are live when a live part names it or runs into it. Live from the
start: the first line, every part at a fixed address (`ds $xxxx - $`) or holding BASIC's code (`include "basic/...`), and every
name basic/ uses."""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = os.path.join(ROOT, "cbios", "src")
CONST = {}
JUMP = r"(ret|reti|retn|jp\s+(?!\s|nz|z,|nc|c,|pe|po|p,|m,).*|jr\s+(?!\s|nz|z,|nc|c,).*)$"


def value(e):
    e = re.sub(r"\$([0-9A-Fa-f]+)", r"0x\1", e.strip())
    e = re.sub(r"\b(AND|OR|NOT)\b", lambda m: m[1].lower(), e, flags=re.I)
    e = re.sub(r"(?<![<>!=])=(?!=)", "==", e).replace("<>", "!=")
    return eval(e, {}, CONST)  # our own source's constant expressions


def condition(word, e):
    d = re.match(r"(NOT\s+)?DEFINED\s+(\w+)", e, re.I)
    if d:
        return (d[2] in CONST) != bool(d[1])
    if word.upper() != "IF":
        return (e.strip() in CONST) == (word.upper() == "IFDEF")
    try:
        return bool(value(e))
    except NameError:       # an address, not a constant: a check that stops the build when a routine has moved
        return False


def load(name, on, out):
    """The active lines of file `name` and its includes, without comments."""
    for n, line in enumerate(open(os.path.join(SRC, name), encoding="latin1"), 1):
        t = re.sub(r'("[^"]*")|;.*', lambda m: m[1] or "", line.rstrip())
        m = re.match(r"\s*(IFDEF|IFNDEF|IF)\b\s*(.*)", t, re.I)
        if m:
            on.append(all(on) and condition(m[1], m[2]))
        elif re.match(r"\s*ELSE\b", t, re.I):
            on[-1] = not on[-1] and all(on[:-1])
        elif re.match(r"\s*ENDIF\b", t, re.I):
            on.pop()
        elif all(on):
            m = re.match(r'\s*include\s+"([^"]+)"', t, re.I)
            if m:
                if os.path.exists(os.path.join(SRC, m[1])):
                    load(m[1], on, out)
                else:
                    out.append((name, n, t))    # basic/'s: check_dead_code.py's
                continue
            m = re.match(r"(\w+):?\s+equ\s+(.+)", t, re.I)
            if m:
                try:
                    CONST[m[1]] = value(m[2])
                except (NameError, SyntaxError):
                    pass                    # an address: no IF uses it
            m = re.match(r"\s+(\w+)\s+macro\b|(\w+):?\s+macro\b", t, re.I)
            if m:
                CONST[m[1] or m[2]] = 1
            out.append((name, n, t))


def main():
    variant = os.path.basename(sys.argv[1]) if len(sys.argv) > 1 else "main_msx1_eu.asm"
    lines, blocks = [], [["(start)", variant, 1, []]]
    load(variant, [True], lines)
    for f, n, t in lines:
        m = re.match(r"(\w+):(.*)", t)
        if m and not re.match(r"\s*equ\b", m[2], re.I):
            blocks.append([m[1], f, n, []])
            t = m[2]
        if t.strip():
            blocks[-1][3].append(t.strip())
    index = {b[0]: i for i, b in enumerate(blocks)}
    words = set()
    for d, _, files in os.walk(os.path.join(ROOT, "basic")):
        for f in files:
            if f.endswith((".asm", ".inc")):
                src = open(os.path.join(d, f), encoding="latin1").read()
                words |= set(re.findall(r"\b[A-Za-z_]\w*", re.sub(r";.*", "", src)))
    todo = [0] + [index[w] for w in words if w in index]
    todo += [i for i, b in enumerate(blocks)
             if any(re.match(r"(ds\s+\$[0-9A-F]+\s*-\s*\$|org|include\s+.basic/)", x, re.I) for x in b[3])]
    live = set()
    while todo:
        i = todo.pop()
        if i in live:
            continue
        live.add(i)
        body = blocks[i][3]
        todo += [index[w] for x in body for w in re.findall(r"\b[A-Za-z_]\w*", x) if w in index]
        if i + 1 < len(blocks) and not (body and re.match(JUMP, body[-1], re.I)):
            todo.append(i + 1)
    dead = [b for i, b in enumerate(blocks) if i not in live and b[3]]
    # inside a live part: an instruction right after an unconditional jump, unless that jump is at a fixed address
    code = r"(?!(db|dw|ds|org|equ|include|incbin|macro|endm)\b)[a-z]+\b"
    after = [(b, x) for i, b in enumerate(blocks) if i in live
             for pin, last, x in zip([""] + b[3], b[3], b[3][1:])
             if re.match(JUMP, last, re.I) and re.match(code, x, re.I) and not re.match(r"ds\s+\$", pin, re.I)]
    for b, x in after:
        print(f"DEAD: cbios/src/{b[1]}:{b[2]} {b[0]}: `{x}` follows an unconditional jump in {variant}")
    for name, f, n, body in dead:
        print(f"DEAD: cbios/src/{f}:{n} {name} ({len(body)} lines): nothing reaches it in {variant}")
    print(f"check_cbios_dead: {variant}: {len(blocks)} parts, {len(dead) + len(after)} dead")
    if len(blocks) < 500 or len(live) < 400:
        sys.exit("check_cbios_dead: too few parts read: the source was not followed")
    sys.exit(1 if dead or after else 0)


main()
