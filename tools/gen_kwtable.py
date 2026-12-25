#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""gen_kwtable -- basic/kwpack.inc, the keyword table the ROM holds, GENERATED from basic/kwtable.inc.

basic/kwtable.inc is the list to read and to edit: a keyword and its token a line. The ROM's table holds it by first letter:

  a group for each letter A..Z:  [the group's size, this byte included] [keywords] [0]
  a keyword:                     [the letters behind the first, the last one with bit 7 set] [the token]
  the token:                     $80..$FF itself; $FF xx as xx - $80; ELSE (':' and $A1) as $A1

One walk finds a keyword in a line (match_kw, basic/keyword.asm), another a token's text for LIST (kw_text, the same file).
Both take the first that fits, so the list's order stays within a letter.

    python3 tools/gen_kwtable.py            # write basic/kwpack.inc
    python3 tools/gen_kwtable.py --check    # exit 1 if it is not up to date
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KWTABLE = os.path.join(ROOT, "basic", "kwtable.inc")
SYSVARS = os.path.join(ROOT, "basic", "sysvars.inc")
SWITCHES = os.path.join(ROOT, "basic", "switches.inc")   # included first by sysvars.inc
OUT = os.path.join(ROOT, "basic", "kwpack.inc")


def equates():
    raw = {}
    lines = open(SWITCHES, encoding="utf-8").readlines() + open(SYSVARS, encoding="utf-8").readlines()
    for line in lines:
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s+equ\s+([^;]+)", line, re.I)
        if m and m.group(1) not in raw:      # first wins, as the assembler's include order
            raw[m.group(1)] = m.group(2).strip()
    val = {}

    def ev(name, depth=0):
        if name in val:
            return val[name]
        if depth > 20 or name not in raw:
            raise KeyError(name)
        expr = raw[name]
        expr = re.sub(r"\$([0-9A-Fa-f]+)", r"0x\1", expr)
        expr = re.sub(r"\b([A-Za-z_][A-Za-z0-9_]*)\b",
                      lambda m: str(ev(m.group(1), depth + 1)) if not m.group(1).startswith("0x") else m.group(1),
                      expr)
        v = int(eval(expr, {"__builtins__": {}}))   # noqa: S307 -- our own source's arithmetic
        val[name] = v
        return v
    return ev


def entries(ev):
    """[(offset, klen, name, tokens)] in table order, the IF blocks evaluated."""
    out, off, live = [], 0, [True]
    started = False
    for line in open(KWTABLE, encoding="utf-8"):
        code = line.split(";", 1)[0].rstrip()
        if code.startswith("kwtable:"):
            started = True
            continue
        if not started or not code.strip():
            continue
        s = code.strip()
        m = re.match(r"IF\s+(\w+)$", s)
        if m:
            live.append(live[-1] and ev(m.group(1)) != 0)
            continue
        if s == "ENDIF":
            live.pop()
            continue
        if s.startswith("ELSE"):
            raise SystemExit("gen_kwtable: ELSE in kwtable.inc is not handled -- extend the parser")
        m = re.match(r'db\s+(\d+)\s*,\s*"([^"]*)"\s*,\s*(\d+)\s*,\s*(.+)$', s)
        if not m:
            if re.match(r"db\s+0$", s):
                if live[-1]:
                    return out, off + 1
                continue
            raise SystemExit(f"gen_kwtable: cannot parse kwtable line: {s!r}")
        if not live[-1]:
            continue
        klen, name, tlen = int(m.group(1)), m.group(2), int(m.group(3))
        if klen != len(name):
            raise SystemExit(f"gen_kwtable: {name!r} declares klen {klen}")
        toks = [ev(t.strip()) if not t.strip().startswith("$") else int(t.strip()[1:], 16)
                for t in m.group(4).split(",")]
        if len(toks) != tlen:
            raise SystemExit(f"gen_kwtable: {name!r} declares tlen {tlen}, has {len(toks)}")
        out.append((off, klen, name, toks))
        off += 1 + klen + 1 + tlen
    raise SystemExit("gen_kwtable: no terminating `db 0` in kwtable.inc")


def packed(toks, name):
    """The token's one byte in the table."""
    if len(toks) == 1 and toks[0] >= 0x80:
        return toks[0]
    if len(toks) == 2 and toks[0] == 0xFF and toks[1] >= 0x80:
        return toks[1] - 0x80
    if toks == [0x3A, 0xA1]:
        return 0xA1
    raise SystemExit(f"gen_kwtable: no packed form for {name!r}: {toks}")


def render():
    ents, _size = entries(equates())
    lines, total = [], 0
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        rows, size = [], 2
        for _off, klen, name, toks in ents:
            if name[0] != c:
                continue
            if klen < 2 or not name.isascii():
                raise SystemExit(f"gen_kwtable: {name!r} does not fit the table")
            mid = f'"{name[1:-1]}",' if klen > 2 else ""
            rows.append(f"                db      {mid}${ord(name[-1]) + 0x80:02X},${packed(toks, name):02X}".ljust(52) + f"; {name}")
            size += klen
        if size > 255:
            raise SystemExit(f"gen_kwtable: the group of {c} is too long for its size byte")
        lines += [f"                db      {size}".ljust(52) + f"; -- {c}"] + rows + ["                db      0"]
        total += size
    bad = [e[2] for e in ents if not "A" <= e[2][0] <= "Z"]
    if bad:
        raise SystemExit(f"gen_kwtable: no letter in front: {bad}")
    return "\n".join(["; Copyright (c) 2026 Joost Yervante Damad",
                      "; SPDX-License-Identifier: BSD-2-Clause",
                      "; kwpack.inc -- GENERATED by tools/gen_kwtable.py from basic/kwtable.inc; do not edit.",
                      "; Clean-room: computed mechanically from this project's own basic/kwtable.inc (its",
                      "; header gives the tokens' provenance: oracle-sourced, byte-identity verified) and",
                      "; basic/sysvars.inc's token equates. No reference ROM byte, no disassembly.",
                      f"; {len(ents)} keywords, {total} bytes. The layout is described in tools/gen_kwtable.py.",
                      "kwpack:"] + lines) + "\n"


def main() -> int:
    text = render()
    if "--check" in sys.argv:
        have = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        if have != text:
            print("🔴 kwpack-check: basic/kwpack.inc is not what tools/gen_kwtable.py makes of "
                  "kwtable.inc -- run `python3 tools/gen_kwtable.py`")
            return 1
        print("kwpack-check: basic/kwpack.inc matches kwtable.inc")
        return 0
    open(OUT, "w", encoding="utf-8").write(text)
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
