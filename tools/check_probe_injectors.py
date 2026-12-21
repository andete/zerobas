#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""check_probe_injectors -- there is ONE type-ahead injector in this tree.

Spec: docs/spec-probe-lastinj.md §3.4. The obvious way to inject a REPL line
(write the payload at KEYBUF, set GETPNT := KEYBUF, PUTPNT := KEYBUF + n) moves
GETPNT backwards. A callback landing on the instruction boundary inside C-BIOS
`chget` between `ld hl,(GETPNT)` and `ld de,(PUTPNT)` then reads the fresh
buffer from offset len(previous line). `omsx_repl.key_proc()` writes at the
current GETPNT and never moves it, so it is immune by construction rather than
by alignment.

Fixing the shared injector does nothing for a file that composed its own copy of
the body, so this gate finds every such copy instead of relying on a hand-kept
list.

    python3 tools/check_probe_injectors.py          # gate: non-zero if any copy
    python3 tools/check_probe_injectors.py --list   # print every file + verdict

The two rules. A `.py` file under the repository offends when

  (a) it COMPOSES -- its string literals emit `debug write memory` and the file
      also names one of the type-ahead cursors (GETPNT/PUTPNT, by identifier or
      by address). Both halves are needed: plenty of probes poke RAM through
      Tcl, and plenty describe the cursors. Only writing them is composing an
      injector.

  (b) it HANDLES -- it names a frozen-body symbol defined in another module
      (docs/spec-probe-injsink.md §2.2). `import latch_check; return
      latch_check.OLD_KEY` ships the whole delivery race past rule (a) without a
      literal of its own. Rule (b) is deliberately blunt: the offence is
      reaching for the body, not what is done with it afterwards, because a use
      analysis fine enough to excuse a legitimate reader cannot see through
      `"".join(parts)`, which is how half the probes build Tcl (spec §2.3).

Comments do not count, which is why the walk is over the AST. A raw-text grep
flags every probe that merely explains the mechanism in prose. The subject is
what the file emits.

Docstrings do count, so there is no "emitted vs matched against" rule. Measured
(spec §2.3): a per-literal sink whitelist clears a regex needle but not the
prose sentence next to it, and the all-uses rule that would clear prose is
defeated by one ordinary local call. An exemption is a reviewed line in a file;
a hole is not.

It fails closed: a file that cannot be parsed is an offender, not an exemption.

It scores itself on every run. With no offenders left in the tree, a gutted
classifier would report a clean walk over a tree that has one. So four frozen
bodies are classified before the walk, two per rule, each pair two-sided so that
"flag everything" fails as loudly as "flag nothing". A failure refuses to judge
rather than reporting a tally.

Rule (b)'s registry is generated, so it can go empty and take the rule with it.
Three symbols that exist by construction are pinned; their absence is `CANNOT
JUDGE`, not a clean walk -- 0 files scanned is not a clean tree either.

The denominator is derived, not listed (docs/spec-probe-injjudge.md §2.4). A
walk over three named directories missed files outside them, three of which
compose the pre-latch body, one character-for-character the frozen
`latch_check.OLD_KEY`. A gate whose subject is "this tree" derives its file list
from the tree.

Those three are frozen characterization records cited from PROVENANCE documents,
so they may not be rewritten -- see the RECORD class below.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

# Everything in the repository except generated output and tool state. Shaped
# after audit_citations.SWEEP_SKIP, minus `scratchpad`: three unseen injector
# bodies were found there. `cbios` is C-BIOS's own source tree, whose tools are
# its build helpers (Python 2), never a probe.
SKIP_DIRS = {"build", ".git", ".claude", ".vscode", "__pycache__", "node_modules", "cbios"}

# The walk floor: a shrunken walk must not read as a clean tree. PINNED catches
# the loss of probes/lib/, but deleting probes/disk/ or tests/ would otherwise
# leave a green ALL PASS over a quietly smaller denominator (spec §2.7).
MIN_FILES = 300

# The Tcl primitive that actually moves a byte into the emulated machine.
WRITE = "debug write memory"
# The type-ahead cursors, by identifier and by address. KEYBUF itself is not
# here: writing the buffer is harmless, moving the cursors is the fault.
CURSORS = ("GETPNT", "PUTPNT", "0xF3FA", "0xF3F8", "0xf3fa", "0xf3f8",
           "62458", "62456")

# Structural exemptions. Each states its class, and the class is what a reader
# has to agree with, not the file's name (docs/spec-probe-injsink.md §3.4):
#
#   SHIPS    this file is the one injector.
#   HOLDS    this file defines a frozen fault body, kept as a control.
#   HANDLES  this file names a frozen body defined elsewhere, to assert about
#            it. A narrow claim, and it is checked: a HANDLES file must carry
#            no `debug write memory` literal of its own.
#
# A fourth class, RECORD, lives in tools/injector-record-allow.txt because its
# members are data, not structure -- see RECORD_ALLOW below.
#
# Adding an entry: state the class, the symbols it names, and why they cannot
# reach the machine. The gate checks the first half; the reviewer owns the
# second (spec §5).
EXEMPT = {
    "probes/lib/omsx_repl.py": (
        "SHIPS",
        "THE one injector -- key_proc() is what every probe must call"),
    "probes/lib/latch_check.py": (
        "HOLDS",
        "defines OLD_KEY (pre-D-LATCH) and GETPNT_KEY (pre-D-LATCH2) FROZEN as "
        "rows A/D's subjects; they must still mangle or `make latch-check` "
        "goes red"),
    "tools/check_probe_injectors.py": (
        "HOLDS",
        "this file -- it defines the frozen bodies of its own self-test"),
    "tests/test_key_drain_guard.py": (
        "HANDLES",
        "host-side ASSERTIONS about key_proc()'s two rules (D-LATCH2). It names "
        "latch_check.OLD_KEY and .GETPNT_KEY as R4's positive controls, passes "
        "them to a bool-returning predicate, emits no Tcl and boots nothing"),
}

# --- the self-test bodies, frozen ------------------------------------------
# Rule (a), row A. FROZEN_FAULT is `disk_probe_getput.build_tcl`'s __inj at
# 76ea851, character-identical (after constant folding) to latch_check.OLD_KEY.
FROZEN_FAULT = '''
_GETPNT = 0xF3FA
_PUTPNT = 0xF3F8
def build_tcl():
    return ("proc __inj {s} {\\n"
            "  append s \\"\\\\r\\"\\n"
            "  set n [string length $s]\\n"
            f"  debug write memory [expr {{{_GETPNT}}}] 0\\n"
            f"  debug write memory {_PUTPNT} 0\\n"
            "}\\n")
'''
# Rule (a), row B. FROZEN_CLEAN is the shape a re-pointed probe has: it calls the
# injector and names no cursor. It pokes RAM on purpose: without the `debug write
# memory` line it would be clean trivially, and a classifier that dropped the
# cursor half and flagged every memory writer would still pass. A negative
# control has to be the thing that would actually be mis-flagged: a probe that
# writes emulated memory for an ordinary reason and leaves the cursors alone.
FROZEN_CLEAN = '''
import omsx_repl
SCRMOD = 0xFCAF
def build_tcl():
    return ("set throttle off\\n"
            f"debug write memory {SCRMOD} 1\\n"
            + omsx_repl.key_proc()
            + "proc __inj {s} { append s \\"\\\\r\\"; __key $s }\\n")
'''
# Rule (b), row C. The frozen fault shipped without a literal of its own. This
# body passes rule (a) clean while emitting the pre-latch injector verbatim
# (docs/spec-probe-injsink.md §2.2, H2). It is the positive that stops rule (b)
# from being decoration.
FROZEN_LAUNDER = '''
import latch_check
def build_tcl():
    return "set throttle off\\n" + latch_check.OLD_KEY
'''
# Rule (b), row D. The two-sided half: importing from the same module is not the
# offence, naming a frozen body is. Without this row "flag every importer" would
# pass, and `probes/lib` is on sys.path for every probe.
FROZEN_IMPORT_OK = '''
import latch_check
def run():
    return latch_check.HIT
'''
# The registry the self-test judges against: fixed, so the four rows mean the
# same whatever the tree looks like.
FROZEN_REGISTRY = {"latch_check": {"OLD_KEY": "probes/lib/latch_check.py",
                                   "GETPNT_KEY": "probes/lib/latch_check.py"}}

# Registry symbols that exist by construction. A generated registry that comes
# back without these did not find the tree, and rule (b) would pass every file
# silently.
PINNED = (("latch_check", "OLD_KEY"),
          ("latch_check", "GETPNT_KEY"),
          ("check_probe_injectors", "FROZEN_FAULT"))

# --- the RECORD class ------------------------------------------------------
# A file can compose the body and still not be fixable. The three RECORD files
# are one-shot characterization scripts, each cited from a provenance document as
# the apparatus behind a landed spec (spec §2.6). A provenance record is a
# statement about what was run: rewriting the injector inside one makes the file
# no longer that, and deleting them breaks six citations. So they are
# acknowledged rather than repaired.
#
# Two-directional, like tools/citations-advisory-allow.txt. An entry that stops
# being reported is stale and exits 2; a composer that is not listed exits 1. A
# list that only suppresses is rot; one that must keep matching is a control.
#
# The class is machine-checked on both its claims:
#   FROZEN      the entry carries sha256(contents)[:12]. Any edit to the file,
#               including to "fix" the injector, makes the entry stale.
#   UNREACHABLE no scanned file may import a record's module. An import makes
#               the body reachable from live code (a scratchpad sweep that
#               became tools/check_dead_code.py, a hard gate, is the precedent).
RECORD_ALLOW = os.path.join(HERE, "injector-record-allow.txt")

# The self-test table must not be emptiable silently: a PASS line naming rows
# that never ran is false. The floor bars an emptied table, and the sense check
# in selftest_table_failures bars trimming it down to one polarity.
MIN_SELFTEST_ROWS = 4


def _emitted_strings(tree: ast.AST) -> str:
    """Every string literal in the module, concatenated. Docstrings are included:
    they cannot emit Tcl, so including them only makes the classifier more eager,
    never less."""
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.append(node.value)
    return "\n".join(out)


def _named(tree: ast.AST) -> set[str]:
    """Every identifier and attribute the module names. This sees through an
    f-string (`{_GETPNT}`) and a %-placeholder whose value comes from
    `R.GETPNT`, neither of which appears as text in a literal."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.arg):
            names.add(node.arg)
    return names


def _frozen_bodies(tree: ast.AST) -> set[str]:
    """The module-level names this file binds to an expression whose string
    literals carry a `debug write memory`: a frozen injector body by any other
    name. `latch_check.OLD_KEY` is a triple-quoted template followed by
    `% dict(...)`, not a bare constant, so this looks at the whole expression
    rather than its type."""
    out = set()
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if WRITE not in _emitted_strings(value):
            continue
        for t in targets:
            if isinstance(t, ast.Name):
                out.add(t.id)
    return out


def _foreign_frozen(tree: ast.AST, own_module: str,
                    registry: dict[str, dict[str, str]]) -> list[str]:
    """Frozen-body symbols this module names from another module, resolved
    through its imports. Module identity is the basename: `probes/lib` is on
    sys.path for every probe, so `import latch_check` is how the tree spells it,
    and the basenames are measured collision-free (spec §2.4)."""
    alias: dict[str, str] = {}      # local module alias -> module basename
    frm: dict[str, tuple[str, str]] = {}   # local name -> (module, original)
    star: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                alias[(a.asname or a.name).split(".")[-1]] = \
                    a.name.split(".")[-1]
        elif isinstance(node, ast.ImportFrom) and node.module:
            mod = node.module.split(".")[-1]
            for a in node.names:
                if a.name == "*":
                    star.add(mod)
                else:
                    frm[a.asname or a.name] = (mod, a.name)

    hits: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            mod = alias.get(node.value.id)
            if mod and node.attr in registry.get(mod, {}):
                hits.add(f"{mod}.{node.attr}")
        elif isinstance(node, ast.Name) and node.id in frm:
            mod, orig = frm[node.id]
            if orig in registry.get(mod, {}):
                hits.add(f"{mod}.{orig}")
    # `import *` is eager on purpose: the names are not enumerable from here.
    for mod in star:
        for sym in registry.get(mod, {}):
            hits.add(f"{mod}.{sym} (via `import *`)")
    return sorted(h for h in hits if not h.startswith(own_module + "."))


def classify(src: str, registry: dict[str, dict[str, str]] | None = None,
             own_module: str = "") -> tuple[str, str]:
    """-> (verdict, why). COMPOSES / HANDLES / CLEAN / UNPARSEABLE.

    Rule (a) is checked first: a file that composes its own body is reported as
    composing even if it also reaches for a frozen one."""
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return "UNPARSEABLE", f"cannot parse ({e})"
    lits = _emitted_strings(tree)
    if WRITE in lits:
        names = _named(tree)
        hits = sorted({c for c in CURSORS if c in lits or c in names}
                      | {n for n in names
                         if "getpnt" in n.lower() or "putpnt" in n.lower()})
        if hits:
            return "COMPOSES", f"emits {WRITE!r} and names {', '.join(hits)}"
        why_a = f"emits {WRITE!r} but names no type-ahead cursor"
    else:
        why_a = f"emits no {WRITE!r}"
    foreign = _foreign_frozen(tree, own_module, registry or {})
    if foreign:
        return "HANDLES", ("names the frozen injector body "
                           + ", ".join(foreign))
    return "CLEAN", why_a


SELFTEST_ROWS = (
    ("A", FROZEN_FAULT, "COMPOSES", "the FROZEN pre-D-LATCH injector",
     "this classifier no longer recognises the fault it exists for, so a "
     "clean walk would prove nothing"),
    ("B", FROZEN_CLEAN, "CLEAN", "the FROZEN re-pointed body",
     "this classifier flags the FIX, so every walk is noise"),
    ("C", FROZEN_LAUNDER, "HANDLES",
     "the FROZEN body shipped by import, with no literal of its own",
     "rule (b) is decoration: the pre-D-LATCH injector can be emitted "
     "verbatim past this gate (docs/spec-probe-injsink.md §2.2)"),
    ("D", FROZEN_IMPORT_OK, "CLEAN",
     "an ordinary import from the same module",
     "rule (b) flags every importer of probes/lib, so every walk is noise"),
)


def selftest_table_failures() -> list[str]:
    """The table too small, or missing a whole sense. Either way the control
    controls nothing, which is an instrument verdict, not a tree one."""
    bad = []
    if len(SELFTEST_ROWS) < MIN_SELFTEST_ROWS:
        bad.append(f"SELFTEST_ROWS has {len(SELFTEST_ROWS)} rows, floor is "
                   f"{MIN_SELFTEST_ROWS} -- an emptied table used to print a "
                   f"PASS naming rows it never ran")
    senses = {want for _t, _b, want, _w, _h in SELFTEST_ROWS}
    for need in ("COMPOSES", "HANDLES", "CLEAN"):
        if need not in senses:
            bad.append(f"no self-test row expects {need} -- that sense of the "
                       f"classifier is uncontrolled")
    return bad


def self_test() -> list[str]:
    """Rows A-D: two per rule, each pair two-sided. Returns the failures; empty
    means the classifier still recognises both faults and still clears both
    fixes."""
    bad = []
    for tag, body, want, what, hurt in SELFTEST_ROWS:
        v, why = classify(body, FROZEN_REGISTRY, own_module="_selftest")
        if v != want:
            bad.append(f"row {tag}: {what} classifies {v} ({why}), want {want} "
                       f"-- {hurt}")
    return bad


# --- the RECORD list -------------------------------------------------------
def parse_record_allow() -> dict[str, tuple[str, str]] | str:
    """`<path> <sha256(contents)[:12]> <reason>` per line. Returns a message
    instead of a dict when the file itself is unusable: the list is a control, so
    it may not fail open."""
    if not os.path.exists(RECORD_ALLOW):
        return f"{os.path.basename(RECORD_ALLOW)} is missing"
    out: dict[str, tuple[str, str]] = {}
    with open(RECORD_ALLOW, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 2)
            if len(parts) < 3:
                return f"{os.path.basename(RECORD_ALLOW)}:{n}: expected " \
                       f"`<path> <digest> <reason>`"
            out[parts[0]] = (parts[1], parts[2])
    return out


def digest(src: str) -> str:
    return hashlib.sha256(src.encode("utf-8")).hexdigest()[:12]


def _imported_modules(tree: ast.AST) -> set[str]:
    """Every module basename this file imports, however spelled."""
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                mods.add(a.name.split(".")[-1])
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[-1])
    return mods


def frozen_registry() -> dict[str, dict[str, str]]:
    """Every module-level frozen injector body in the tree, by module basename.
    Generated, not hand-maintained."""
    reg: dict[str, dict[str, str]] = {}
    for rel, src in _sources():
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue          # the walk reports it as UNPARSEABLE
        mod = os.path.basename(rel)[:-3]
        for name in _frozen_bodies(tree):
            reg.setdefault(mod, {})[name] = rel
    return reg


def _sources():
    """Every `.py` in the repository. Derived, not a list of directory names:
    bodies outside a fixed list would never be seen (spec §2.4)."""
    for root, dirs, files in os.walk(REPO):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for fn in sorted(files):
            if not fn.endswith(".py"):
                continue
            path = os.path.join(root, fn)
            with open(path, encoding="utf-8", errors="replace") as f:
                yield os.path.relpath(path, REPO), f.read()


def walk(registry) -> tuple[list[tuple[str, str, str]], dict[str, str]]:
    out = []
    srcs: dict[str, str] = {}
    for rel, src in _sources():
        srcs[rel] = src
        verdict, why = classify(registry=registry, src=src,
                                own_module=os.path.basename(rel)[:-3])
        if rel in EXEMPT:
            cls, why_x = EXEMPT[rel]
            # A HANDLES claim is narrow, and it is checked here: it covers
            # naming someone else's frozen body, not composing one.
            if cls == "HANDLES" and verdict in ("COMPOSES", "UNPARSEABLE"):
                verdict = "BAD EXEMPTION"
                why = (f"claims HANDLES but {why} -- a HANDLES exemption covers "
                       f"naming someone else's frozen body, not composing one "
                       f"(spec §3.4)")
            else:
                verdict, why = f"EXEMPT/{cls}", why_x
        out.append((rel, verdict, why))
    return out, srcs


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true",
                    help="print every scanned file and its verdict")
    args = ap.parse_args()

    table = selftest_table_failures()
    if table:
        sys.stdout.flush()
        print("injector-check: CANNOT JUDGE -- the self-test table is not a "
              "control:", file=sys.stderr)
        for m in table:
            print(f"  {m}", file=sys.stderr)
        return 2

    records = parse_record_allow()
    if isinstance(records, str):
        sys.stdout.flush()
        print(f"injector-check: CANNOT JUDGE -- {records}", file=sys.stderr)
        return 2

    failures = self_test()
    if failures:
        sys.stdout.flush()
        print("injector-check: CANNOT JUDGE -- the classifier failed its own "
              "frozen self-test:", file=sys.stderr)
        for m in failures:
            print(f"  {m}", file=sys.stderr)
        return 2
    print(f"injector-check: self-test {len(SELFTEST_ROWS)}/"
          f"{len(SELFTEST_ROWS)}  (rows "
          f"{', '.join(r[0] for r in SELFTEST_ROWS)}: the frozen pre-D-LATCH "
          f"body COMPOSES, the re-pointed body is CLEAN, the imported frozen "
          f"body HANDLES, an ordinary import is CLEAN)")

    registry = frozen_registry()
    missing = [f"{m}.{n}" for m, n in PINNED if n not in registry.get(m, {})]
    if missing:
        sys.stdout.flush()
        print("injector-check: CANNOT JUDGE -- the frozen-body registry is "
              "missing symbols that exist by construction, so rule (b) would "
              "pass every file silently:", file=sys.stderr)
        for m in missing:
            print(f"  {m}", file=sys.stderr)
        return 2
    n_sym = sum(len(v) for v in registry.values())
    print(f"injector-check: frozen-body registry: {n_sym} symbols across "
          f"{len(registry)} modules, all {len(PINNED)} pinned symbols present")

    files, srcs = walk(registry)
    reported = [f for f in files
                if f[1] in ("COMPOSES", "HANDLES", "UNPARSEABLE",
                            "BAD EXEMPTION")]
    exempt = [f for f in files if f[1].startswith("EXEMPT/")]

    # --- the RECORD list, both directions ----------------------------------
    acked = [f for f in reported if f[0] in records]
    offenders = [f for f in reported if f[0] not in records]
    instrument: list[str] = []
    reported_paths = {f[0] for f in reported}
    for path, (dg, _reason) in sorted(records.items()):
        if path not in reported_paths:
            instrument.append(
                f"{path}: acknowledged as a RECORD but this walk does not "
                f"report it -- either the file is gone, or the rule stopped "
                f"seeing it. A list that no longer matches is not a control.")
            continue
        have = digest(srcs[path])
        if have != dg:
            instrument.append(
                f"{path}: contents changed ({dg} -> {have}). A RECORD's whole "
                f"claim is that it is FROZEN; re-verify what it now is and "
                f"update or delete the entry.")
    # UNREACHABLE: no scanned file may import a record's module.
    record_mods = {os.path.basename(p)[:-3]: p for p in records}
    reachable = []
    for rel, src in sorted(srcs.items()):
        if rel in records:
            continue
        try:
            mods = _imported_modules(ast.parse(src))
        except SyntaxError:
            continue
        for m in sorted(mods & set(record_mods)):
            reachable.append((rel, record_mods[m]))

    if args.list:
        for rel, verdict, why in files:
            tag = "RECORD" if rel in records else verdict
            print(f"  {tag:<14} {rel}\n{'':18}{why}")
        print("\n  frozen-body registry:")
        for mod in sorted(registry):
            for sym in sorted(registry[mod]):
                print(f"    {mod}.{sym:<14} <- {registry[mod][sym]}")

    print(f"\nfiles scanned                      : {len(files)}")
    print(f"  exempt (named, structural)       : {len(exempt)}")
    print(f"  acknowledged RECORDs (frozen)    : {len(acked)}")
    print(f"  compose their own injector       : "
          f"{sum(1 for f in offenders if f[1] == 'COMPOSES')}")
    print(f"  handle a frozen injector body    : "
          f"{sum(1 for f in offenders if f[1] == 'HANDLES')}")
    print(f"  UNPARSEABLE (fails closed)       : "
          f"{sum(1 for f in offenders if f[1] == 'UNPARSEABLE')}")
    print(f"  exemption claimed too wide       : "
          f"{sum(1 for f in offenders if f[1] == 'BAD EXEMPTION')}")

    # A shrunken walk is not a clean tree.
    if len(files) < MIN_FILES:
        sys.stdout.flush()
        print(f"\nAPPARATUS FAILURE: this gate scanned {len(files)} files, "
              f"floor is {MIN_FILES}. A shrunken walk reads as a clean tree.",
              file=sys.stderr)
        return 2

    if instrument:
        sys.stdout.flush()
        print("\ninjector-check: CANNOT JUDGE -- the RECORD list has stopped "
              "matching the tree (tools/injector-record-allow.txt):",
              file=sys.stderr)
        for m in instrument:
            print(f"  {m}", file=sys.stderr)
        return 2

    if reachable:
        sys.stdout.flush()
        print("\nA RECORD IS REACHABLE FROM LIVE CODE -- the acknowledgement "
              "covers a frozen, undispatched characterization script, not a "
              "module something imports:", file=sys.stderr)
        for rel, rec in reachable:
            print(f"  {rel} imports {rec}", file=sys.stderr)
        print("\nFIX: re-point the importer at `omsx_repl.key_proc()`, or "
              "promote the record properly and drop its allowlist entry "
              "(docs/spec-probe-injjudge.md §3.3).", file=sys.stderr)
        return 1

    if offenders:
        sys.stdout.flush()
        print("\nFILES THAT CAN PUT A TYPE-AHEAD INJECTOR INTO THE MACHINE "
              "WITHOUT GOING THROUGH `omsx_repl.key_proc()` -- each one ships "
              "the D-LATCH delivery race that key_proc no longer has, and no "
              "oracle covers them:", file=sys.stderr)
        for rel, verdict, why in offenders:
            print(f"  {verdict:<14} {rel}\n{'':18}{why}", file=sys.stderr)
        print("\nFIX: emit `omsx_repl.key_proc()` and call `__key`, instead of "
              "writing GETPNT/PUTPNT here or reaching for a frozen body "
              "(docs/spec-probe-lastinj.md §3.3, docs/spec-probe-injsink.md §3.3).",
              file=sys.stderr)
        return 1

    # The headline counts what is there, not a claimed "one injector in the
    # tree" (spec §2.4).
    print(f"\nALL PASS -- one LIVE injector across {len(files)} files, and it "
          f"is the one `make latch-check` scores; {len(acked)} frozen "
          f"characterization record(s) acknowledged and unreachable.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
