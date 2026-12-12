#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""check_report_shape -- one report-row grammar on every exit path of a probe.

docs/spec-probe-rowshape.md. A knife runner parses a probe's report to decide
whether a cut reddened anything. A runner can be defeated by the report's shape:
an `^`-anchored row regex matched every green run and no knifed one (the exit-2
rows are indented two spaces), and a runner diffing report lines scored every
row as moved (the same reading prints as `ok  label  'value'` when the sides
agree and `....  label  a='..'  b='..'` when nothing is scored).

This gate is static on purpose. The branch that carries the fault only executes
under a knife, so a behavioural gate would have to fail a control to see its
own subject.

What is a report row (spec §3). All three, or it is prose:

  1. a width-padded label field -- `{lab:<22}`, `{key:14}`. A string pad;
     `{addr:04X}` pads a number and is prose.
  2. at least one value in the tail rendered with `repr()`. repr delimits a
     value that may contain spaces, `=` or nothing at all; without it no runner
     can parse the line. A probe whose rows fail this is out of contract and
     said so out loud (`basic_probe_kwsweep.py`, spec §2.4), never skipped.
  3. printed by `print()` with the label field in the first argument.

The contract (spec §4). A probe is in contract when it prints report rows on an
exit-2 path and on another path, the only shape in which a runner meets two
renderings of the same reading. Then:

  I1  every row's label starts at the same column. A constant-width tag is fine
      however it is written: `{'PASS' if ok else 'FAIL'}` is 4 either way.
      `{'ok ' if ok else 'DIFF'}` is 3-or-4 and is exactly the fault.
  I2  one value encoding: `side=repr` pairs on every row, or a bare repr on
      every row. Never both.
  I3  every block that prints rows and exits prints a `footer()` terminator, so
      a runner reads a count instead of guessing a layout.

    python3 tools/check_report_shape.py           # gate
    python3 tools/check_report_shape.py --list    # every site + verdict
"""
from __future__ import annotations

import argparse
import ast
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PROBES = os.path.join(REPO, "probes")

sys.path.insert(0, os.path.join(PROBES, "lib"))
import probe_report                                              # noqa: E402

# Module-level `NAME = <int>` of the file being walked, so a label pad written as
# a named constant (`LABEL_W`) reads as a number in --list, not None.
_CONSTS: dict[str, int] = {}

# A label column is a string pad: ':<22', ':22', ':^12', ':.<22s'. Not '04X'.
WIDTH_SPEC = re.compile(r"^(.?[<>^])?(\d+)s?$")

# Zero probes in contract is a broken classifier, not a clean tree: the floors
# guard against a walk that finds no subject and has gone blind.
MIN_CONTRACT = 1
MIN_FILES = 100


# --------------------------------------------------------------- f-string bits
def spec_text(node: ast.FormattedValue) -> str | None:
    """A FormattedValue's literal format_spec, or None if absent/computed."""
    if node.format_spec is None:
        return None
    out = []
    for v in node.format_spec.values:
        if isinstance(v, ast.Constant) and isinstance(v.value, str):
            out.append(v.value)
        else:
            return None
    return "".join(out)


def parts_of(node: ast.AST) -> list:
    """Flatten a print() argument that may be `f".." + expr + f".."`."""
    if isinstance(node, ast.JoinedStr):
        out = []
        for v in node.values:
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                out.append(("t", v.value))
            elif isinstance(v, ast.FormattedValue):
                out.append(("f", v))
        return out
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return parts_of(node.left) + parts_of(node.right)
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [("t", node.value)]
    return [("x", node)]


def const_width(fv: ast.FormattedValue) -> int | None:
    """Rendered width of an unpadded field when it is provably constant.

    A tag written as an IfExp of two string literals is fine when both have the
    same length (`{'PASS' if ok else 'FAIL'}`), and is the fault when they do
    not: `{'ok ' if ok else 'DIFF'}` is 3 on an agreeing row and 4 on a
    diverging one, so the label column moves between rows of the same run."""
    if spec_text(fv) is not None:
        return None                     # padded: handled by the caller
    v = fv.value
    if isinstance(v, ast.Constant) and isinstance(v.value, str):
        return len(v.value)
    if isinstance(v, ast.IfExp):
        a, b = v.body, v.orelse
        if (isinstance(a, ast.Constant) and isinstance(a.value, str)
                and isinstance(b, ast.Constant) and isinstance(b.value, str)
                and len(a.value) == len(b.value)):
            return len(a.value)
    return None                          # not provably constant -> variable


def has_repr(tail: list) -> bool:
    for k, v in tail:
        if k == "f" and v.conversion == ord("r"):
            return True
        src = ""
        if k == "f":
            src = ast.unparse(v.value)
        elif k == "x":
            src = ast.unparse(v)
        if "!r" in src or "repr(" in src:
            return True
    return False


def encoding(tail: list) -> str:
    """'pairs' if the tail renders `side=value`, else 'bare'."""
    for k, v in tail:
        if k == "t" and "=" in v:
            return "pairs"
        src = ""
        if k == "f":
            src = ast.unparse(v.value)
        elif k == "x":
            src = ast.unparse(v)
        if re.search(r"=\{|\}=|=.\{|f['\"][^'\"]*=", src) or \
                ("join" in src and "=" in src):
            return "pairs"
    return "bare"


class Site:
    __slots__ = ("lineno", "column", "enc", "padded")

    def __init__(self, lineno, column, enc, padded):
        self.lineno, self.column, self.enc, self.padded = lineno, column, enc, padded

    @property
    def col_str(self):
        return "VARIABLE" if self.column is None else str(self.column)


# `probe_report.row(tag, label, width, vals, note)` renders `{tag:<TAG_W} ` then
# the padded label and always names every side, so its column and encoding are
# fixed by the module, not by the call site.
SHARED_COL = probe_report.TAG_W + 1


def _shared_row_call(node: ast.AST) -> ast.Call | None:
    """A call to probe_report.row(...), however it was imported."""
    if not isinstance(node, ast.Call):
        return None
    f = node.func
    if isinstance(f, ast.Attribute) and f.attr == "row" \
            and isinstance(f.value, ast.Name) and f.value.id == "probe_report":
        return node
    if isinstance(f, ast.Name) and f.id == "row":
        return node
    return None


def site_of(call: ast.Call) -> Site | None:
    """The report-row Site this print() is, or None."""
    if not (isinstance(call.func, ast.Name) and call.func.id == "print"
            and call.args):
        return None

    # The shared formatter is a row site too: a checker that only recognised
    # inline f-strings would let a probe migrated to probe_report.row() drop out
    # of the contract and the gate go green by ceasing to look.
    shared = _shared_row_call(call.args[0])
    if shared is not None:
        w = None
        if len(shared.args) >= 3:
            a = shared.args[2]
            if isinstance(a, ast.Constant):
                w = a.value
            elif isinstance(a, ast.Name):
                w = _CONSTS.get(a.id)
        return Site(call.lineno, SHARED_COL, "pairs", w)

    parts = parts_of(call.args[0])
    for i, (k, v) in enumerate(parts):
        if k != "f":
            continue
        spec = spec_text(v)
        if spec is None or not WIDTH_SPEC.match(spec):
            continue
        head, tail = parts[:i], parts[i + 1:]
        if not has_repr(tail):
            return None                  # prose, not a machine-parseable row
        col, ok = 0, True
        for k2, v2 in head:
            if k2 == "t":
                if "\n" in v2:
                    return None          # a banner
                col += len(v2)
            elif k2 == "f":
                w = const_width(v2)
                if w is None:
                    ok = False
                else:
                    col += w
            else:
                ok = False
        return Site(call.lineno, col if ok else None, encoding(tail),
                    int(WIDTH_SPEC.match(spec).group(2)))
    return None


# ------------------------------------------------------------- block analysis
def rows_in(stmts: list) -> list[Site]:
    out = []
    for s in stmts:
        for n in ast.walk(s):
            if isinstance(n, ast.Call):
                st = site_of(n)
                if st:
                    out.append(st)
    return out


def exits(stmts: list):
    """The status this statement list terminates with, or None if it does not.

    Any `return` counts, not only a constant one (`return 0 if ok else 1` ends
    a success path too); scoping I3 by how a return is spelled has no principle."""
    for s in stmts:
        if isinstance(s, ast.Return):
            if isinstance(s.value, ast.Constant) and isinstance(s.value.value, int):
                return s.value.value
            return "?"
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call):
            f = s.value.func
            if isinstance(f, ast.Attribute) and f.attr == "exit" and s.value.args:
                a = s.value.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, int):
                    return a.value
    return None


def calls_footer(stmts: list) -> bool:
    for s in stmts:
        for n in ast.walk(s):
            if isinstance(n, ast.Call):
                f = n.func
                name = f.attr if isinstance(f, ast.Attribute) else (
                    f.id if isinstance(f, ast.Name) else "")
                if name == "footer":
                    return True
    return False


def blocks(tree: ast.AST):
    """Every statement list in the module."""
    for n in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            blk = getattr(n, field, None)
            if isinstance(blk, list) and blk:
                yield n, blk


class Probe:
    def __init__(self, rel, tree):
        global _CONSTS
        _CONSTS = {t.id: s.value.value
                   for s in tree.body if isinstance(s, ast.Assign)
                   and isinstance(s.value, ast.Constant)
                   and isinstance(s.value.value, int)
                   for t in s.targets if isinstance(t, ast.Name)}
        self.rel = rel
        self.sites = rows_in(tree.body)
        self.exit2_lines, self.rowblocks = set(), []
        for owner, blk in blocks(tree):
            r = rows_in(blk)
            if not r:
                continue
            self.rowblocks.append((owner, blk, r))
            if exits(blk) == 2:
                self.exit2_lines |= {s.lineno for s in r}
        self.other_lines = {s.lineno for s in self.sites} - self.exit2_lines

    @property
    def in_contract(self):
        return bool(self.exit2_lines) and bool(self.other_lines)

    def violations(self):
        """(rule, message) for each invariant this probe breaks."""
        bad = []
        cols = {s.col_str for s in self.sites}
        if len(cols) > 1 or cols == {"VARIABLE"}:
            where = ", ".join(f"{s.lineno}:col={s.col_str}" for s in self.sites)
            bad.append(("I1", f"the label column is not constant ({where})"))
        encs = {s.enc for s in self.sites}
        if len(encs) > 1:
            where = ", ".join(f"{s.lineno}:{s.enc}" for s in self.sites)
            bad.append(("I2", f"two value encodings in one probe ({where})"))
        for owner, blk, r in self.rowblocks:
            if exits(blk) is None or calls_footer(blk):
                continue
            bad.append(("I3", f"the block printing row(s) at "
                              f"{sorted({s.lineno for s in r})} exits "
                              f"{exits(blk)} with no footer() terminator"))
        return bad


# A summary that looks like a row marker.
# `probes/basic/filed_row_sweep.py` counts divergent rows with a marker regex that
# includes `^\s*DIFF\s`. A probe that prints its total in the same shape is
# counted as one more diverging row, or, with a colon, as none at all:
#   `DIFF: n/m`      -> does not match, so the sweep saw zero markers and read
#                       the probe's pinned rows as "NO LONGER DIVERGING" while
#                       all of them were still failing (dskibytes_probe);
#   `DIFF total ...` -> matches, inflating the count (reclendom_probe);
#   `  DIFF 2/5 ...` -> matches, reported 2 and swept as 3 (asciidigit_probe).
# The remedy is to word the summary `rows diverging`; this enforces it.
# The rule is about the summary, not the marker: a per-row `DIFF <label>` stays
# legal; forbidden is `DIFF` followed by a count or by punctuation that breaks
# the marker.
# Each branch is anchored tight: a leading `\s*` on the punctuation branch would
# let a per-row `DIFF {label}` match (`{` read as punctuation), and the caller's
# `DIFF` match needs a word boundary so `DIFFER`, the other marker word, stays
# legal. The selftest's negative arms cover both.
SUMMARY_TAIL = re.compile(r"""^(?:
      [^\sA-Za-z]                # DIFF immediately followed by punctuation
    | \s+(?:\{\}|\d+)\s*/      # DIFF <n>/<m> or DIFF {}/{}
    | \s+total\b                # DIFF total
)""", re.X)


def literal_prefix(node: ast.AST) -> str | None:
    """The printed text with every {placeholder} rendered as `{}`.

    Only the leading run matters: whether the line starts `DIFF` and what
    follows it."""
    out = []
    for k, v in parts_of(node):
        if k == "t":
            out.append(v)
        elif k == "f":
            out.append("{}")
        else:
            out.append("{}")
    return "".join(out) if out else None


def marker_summary_lines(tree: ast.AST):
    """[(lineno, text)] for every print whose line reads as a sweep marker but
    is a summary, in both failure directions."""
    bad = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "print" and node.args):
            continue
        text = literal_prefix(node.args[0])
        if not text:
            continue
        m = re.match(r"\s*DIFF(?![A-Za-z])", text)   # not DIFFER
        if not m:
            continue
        if SUMMARY_TAIL.match(text[m.end():]):
            bad.append((node.lineno, text.strip()[:60]))
    return bad


def selftest() -> int:
    """Arms for the gate. It is static over a clean corpus, so it could rot to
    `return None` and still print clean; every arm plants its subject rather
    than trusting the tree to contain one."""
    fails = 0

    def arm(label, cond):
        nonlocal fails
        if not cond:
            print(f"  check_report_shape: FAIL {label}")
            fails += 1

    def lines(src):
        return marker_summary_lines(ast.parse(src))

    # --- the three marker-shaped summaries, each planted ---
    arm("`DIFF: n/m` is caught (the colon that matched NOTHING)",
        lines('print(f"DIFF: {n}/{m}")'))
    arm("`DIFF total` is caught", lines('print(f"DIFF total {n}")'))
    arm("`  DIFF 2/5` is caught (indented summary)",
        lines('print(f"  DIFF {n}/{m} rows")'))
    arm("a literal count is caught too", lines('print("DIFF 2/5 rows")'))
    # --- negative: the legitimate per-row marker must stay legal ---
    arm("NEGATIVE: a per-row `DIFF <label>` is NOT flagged",
        not lines('print(f"DIFF {label}  {a!r} vs {b!r}")'))
    arm("NEGATIVE: the agreed remedy wording is NOT flagged",
        not lines('print(f"{n} rows diverging")'))
    arm("NEGATIVE: an unrelated line is NOT flagged",
        not lines('print("all good")'))
    arm("NEGATIVE: DIFFER (the other marker word) is NOT flagged",
        not lines('print(f"DIFFER {label}")'))
    # --- arms for the machinery the gate already turns on ---
    fv = ast.parse("f'{x:<22}'").body[0].value.values[0]
    arm("a width spec is read", WIDTH_SPEC.match(spec_text(fv) or ""))
    both = ast.parse("f\"{'PASS' if ok else 'FAIL'}\"").body[0].value.values[0]
    arm("two same-length literals are a CONSTANT width",
        const_width(both) == 4)
    # The moving-column fault itself: 'ok ' is 3 and 'DIFF' is 4.
    moves = ast.parse("f\"{'ok ' if ok else 'DIFF'}\"").body[0].value.values[0]
    arm("NEGATIVE: two DIFFERENT-length literals are NOT constant",
        const_width(moves) is None)
    arm("a repr tail is seen",
        has_repr(parts_of(ast.parse('f"{v!r}"').body[0].value)))
    arm("NEGATIVE: a bare tail has no repr",
        not has_repr(parts_of(ast.parse('f"{v}"').body[0].value)))
    print("  check_report_shape: PASS" if not fails
          else f"  check_report_shape: {fails} FAILURE(S)")
    return 1 if fails else 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()

    files, unparseable, probes = [], [], []
    marker_bad: list = []
    padded_only = 0
    for root, dirs, names in os.walk(PROBES):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for n in sorted(names):
            if not n.endswith(".py"):
                continue
            path = os.path.join(root, n)
            rel = os.path.relpath(path, REPO)
            files.append(rel)
            try:
                tree = ast.parse(open(path, encoding="utf-8").read())
            except SyntaxError as e:
                unparseable.append((rel, e))
                continue
            # the wider tabular-prose population, for the denominator only
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                        and node.func.id == "print" and node.args:
                    for k, v in parts_of(node.args[0]):
                        if k == "f" and WIDTH_SPEC.match(spec_text(v) or ""):
                            padded_only += 1
                            break
                    else:
                        continue
                    break
            for ln, txt in marker_summary_lines(tree):
                marker_bad.append((rel, ln, txt))
            p = Probe(rel, tree)
            if p.sites:
                probes.append(p)

    contract = [p for p in probes if p.in_contract]
    offenders = [(p, p.violations()) for p in contract]
    offenders = [(p, v) for p, v in offenders if v]

    if args.list:
        for p in probes:
            tag = "CONTRACT" if p.in_contract else "        "
            print(f"  {tag} {p.rel}")
            for s in sorted(p.sites, key=lambda s: s.lineno):
                kind = "exit2" if s.lineno in p.exit2_lines else "     "
                print(f"           :{s.lineno:<5} {kind}  col={s.col_str:<8} "
                      f"enc={s.enc:<5} labelw={s.padded}")

    print(f"\nprobe .py files walked             : {len(files)}")
    print(f"  unparseable                      : {len(unparseable)}")
    print(f"  print a width-padded label line  : {padded_only}")
    print(f"  print a REPORT ROW (spec s3)     : {len(probes)}")
    print(f"  IN CONTRACT (rows on exit 2 AND  : {len(contract)}")
    print(f"              another path)")
    print(f"    conform                        : {len(contract) - len(offenders)}")
    print(f"    VIOLATIONS                     : {len(offenders)}")
    for p in contract:
        v = dict(offenders).get(p)
        print(f"      {'RED ' if v else 'ok  '} {p.rel}")

    if unparseable:
        for rel, e in unparseable:
            print(f"\nUNPARSEABLE {rel}: {e}", file=sys.stderr)
        return 2
    if len(files) < MIN_FILES or len(contract) < MIN_CONTRACT:
        print(f"\nAPPARATUS FAILURE: {len(files)} file(s) walked, "
              f"{len(contract)} in contract (floors {MIN_FILES}/{MIN_CONTRACT}). "
              "A gate that finds no subject is not reporting a clean tree, it is "
              "reporting a broken classifier -- and a gate whose answer is an "
              "error must never pass a dead subject.", file=sys.stderr)
        return 3
    # Reported before the row-grammar violations, failing the same run: a
    # marker-shaped summary corrupts the filed-row sweep's count or blinds it.
    if marker_bad:
        print("\nMARKER-SHAPED SUMMARY LINES -- `filed_row_sweep.py` counts "
              "these\nas one more DIVERGING ROW than the run has (or, after a "
              "colon, as\nnone at all):\n", file=sys.stderr)
        for rel, ln, txt in marker_bad:
            print(f"  {rel}:{ln}\n        {txt}", file=sys.stderr)
        print("\nFIX: a per-row marker is `DIFF <label>`; a SUMMARY must not "
              "start with\n     it -- say `<n> rows diverging` "
              "(D-RECLENV's remedy, used three times).", file=sys.stderr)
        return 1
    if offenders:
        print("\nREPORT-SHAPE VIOLATIONS -- a knife runner holding a baseline "
              "taken\non one exit path cannot read this probe's other path:\n",
              file=sys.stderr)
        for p, v in offenders:
            for rule, msg in v:
                print(f"  {rule}  {p.rel}\n        {msg}", file=sys.stderr)
        print("\nFIX: route every report row through probes/lib/probe_report.py "
              "row()\n     and print footer() on every exit path "
              "(docs/spec-probe-rowshape.md s5).", file=sys.stderr)
        return 1
    print(f"\nALL PASS -- {len(contract)} probe(s) print two exit paths' worth of "
          "report rows,\nand every one of them prints ONE grammar on both.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
