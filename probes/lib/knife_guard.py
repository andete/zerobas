#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""Guard for knife runners: a knife that did not reach the ROM must say so, not report "0 rows".

A knife writes a source file and invokes `make`. If the rebuild does not happen,
the probe measures the previous machine and the runner reports "moved 0 row(s)",
which looks exactly like an arm that legitimately found nothing, and that verdict
gets written into specs as evidence. Measured: two runs of one runner on an
unchanged tree gave two different answers, and the wrong run was byte-identical
to the previous knife's (docs/archive/spec-basic-ngram2.md §3). Build non-determinism was
excluded first: three consecutive builds are byte-identical and converge in one pass.

Most knife runners in `evidence/` already hash the built images, and the
established shape (`circmiss_knives.py`) also does `rm -rf build` first so the
rebuild cannot be skipped. This module is the one shared implementation, with a
gate so a runner cannot quietly omit it. Specs distinguish "the cut reached the
artifact and reddened nothing" (a finding) from "the cut never happened".

Usage in a runner:

    import knife_guard
    ...
    before = knife_guard.hashes()
    ok, after, rc = knife_guard.build(f"{TMP}/mk_{tag}.log", before)
    if rc:        -> the build FAILED
    if not ok:    -> the cut is INERT; do not score it
"""
from __future__ import annotations

import hashlib
import re
import os, sys
import subprocess

if os.path.dirname(os.path.abspath(__file__)) not in sys.path:   # appended: never shadow a caller's modules
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import probe_tmp  # noqa: E402,F401 -- one temp root for the selftest's scratch files

# The images a `machines` produces. build/disk.rom is included on purpose:
# the machine config names four ROMs (tools/gate_wt.py).
IMAGES = ("build/zerobas-main-eu.rom", "build/disk.rom",
          "build/basic-reloc.rom")


# What a knife verdict depends on. A verdict says whether a kwsweep ROW notices its keyword's dispatch being cut:
# a property of the row and of the cut, not of the rest of the ROM. So it goes stale when the rows, the cut rules,
# the keyword set or the dispatch shape the cuts patch change -- not on any ROM change (a disk-ROM or a handler
# change leaves it standing; the row's own verdict is the sweep pin's, rebuilt every run).
SCOPE_FILES = ("probes/basic/basic_probe_kwsweep.py", "probes/basic/kwknife.py", "basic/kwtable.inc")
SCOPE_GLOBS = ("probes/basic/kwsweep_rows_*.py",)    # the sweep's rows, which basic_probe_kwsweep.py imports
SCOPE_BLOCKS = (("basic/strspace.asm", "stmt_table:", "STMT_TABLE_ROWS"),
                ("basic/str-engine.asm", "ev_optab:", "ev_f_point"))


def code_text(src: str, python: bool) -> str:
    """The part of a source a knife verdict can depend on: for Python the syntax tree without docstrings (comments
    and layout are not in it), for assembly the lines without their `;` comments, blank lines dropped."""
    if not python:
        return "\n".join(ln.split(";")[0].rstrip() for ln in src.split("\n") if ln.split(";")[0].strip())
    import ast
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            b = node.body
            if b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) \
                    and isinstance(b[0].value.value, str):
                node.body = b[1:] or [ast.Pass()]
    return ast.dump(tree)


def scope(root=None) -> str:
    """The knife's scope fingerprint: SCOPE_FILES and the rows files (SCOPE_GLOBS) as code (code_text), the dispatch tables (SCOPE_BLOCKS, from the
    label to the first line naming the end marker) and every `cp <X>_TOKEN` test in basic/ (the function
    cuts). A comment, a docstring or a move of a file leaves it unchanged; a changed row, cut rule or table entry
    does not."""
    root = root or os.getcwd()
    h = hashlib.sha256()

    def text(p):
        with open(os.path.join(root, p), encoding="utf-8", errors="replace") as f:
            return f.read()
    import glob
    rows = [os.path.relpath(f, root) for g in SCOPE_GLOBS for f in sorted(glob.glob(os.path.join(root, g)))]
    if not rows:
        raise SystemExit(f"knife_guard.scope: no file matches {SCOPE_GLOBS} under {root}: the rows are not found")
    for p in list(SCOPE_FILES) + rows:
        # a row's explanation may name a note: its move to the archive is no change of the row
        h.update(code_text(text(p), p.endswith(".py")).replace("docs/archive/", "docs/").encode() + b"\0")
    for p, start, end in SCOPE_BLOCKS:
        lines = text(p).split("\n")
        i = next(k for k, ln in enumerate(lines) if ln.startswith(start))
        j = next(k for k in range(i + 1, len(lines)) if end in lines[k])
        h.update("\n".join(ln.split(";")[0].rstrip() for ln in lines[i:j + 1]).encode() + b"\0")
    # from every source file and sorted: the routines move between the files when the ROM is laid out anew
    cps = sorted(" ".join(ln.split(";")[0].split()) for f in glob.glob(os.path.join(root, "basic", "*.asm")) for ln in text(os.path.relpath(f, root)).split("\n")
                 if re.search(r"^\s+cp\s+\w+_TOKEN\b", ln))
    h.update("\n".join(cps).encode())
    return h.hexdigest()[:12]


def hashes(images=IMAGES) -> str:
    return " ".join(
        (hashlib.sha256(open(p, "rb").read()).hexdigest()[:8]
         if os.path.exists(p) else "ABSENT") for p in images)


def log_path(log: str) -> str:
    """Where a build log really goes. A name with no directory part is a name,
    not a place: opened as given it lands in whatever directory the runner was
    started from, which for a knife is the repository root. It goes under the
    project temp root instead. The log is only read back in-process, by `report`
    on a failed build, so the root's cleanup at exit loses nothing."""
    return log if os.path.dirname(log) else probe_tmp.tmp(log)


def build(log: str, before: str | None = None, *, clean: bool = False):
    """Rebuild; report whether the ROM actually moved. -> (moved, after, rc)

    `clean=True` does `rm -rf build` first. It is off by default because it costs
    a full rebuild per knife and the hash comparison already catches the failure
    it prevents.
    """
    log = log_path(log)
    os.makedirs(os.path.dirname(log), exist_ok=True)
    if clean:
        subprocess.call(["rm", "-rf", "build"])
    with open(log, "w") as fh:
        rc = subprocess.call(["make", "machines"], stdout=fh, stderr=subprocess.STDOUT)
    after = hashes()
    # probe_refcache memoises each machine's identity per process (_MACHINE_ID); a
    # knife measuring in-process before and after a rebuild would keep the cut
    # ROM's identity and be served its own readings. A rebuild invalidates it.
    rc_mod = sys.modules.get("probe_refcache")
    if rc_mod is not None and hasattr(rc_mod, "_MACHINE_ID"):
        rc_mod._MACHINE_ID.clear()
    return moved(before, after), after, rc


def moved(before: str | None, after: str) -> bool:
    """`before is None` does not count as moved: a caller without a baseline gets
    False, not a free pass. Split out from `build` so the selftest exercises the
    decision rather than asserting the function exists."""
    return before is not None and after != before


def report(tag: str, moved: bool, before: str, after: str,
           rc: int | None = None, log: str | None = None) -> str:
    """`rc`/`log` are the build's own return code and log path, from build().

    Pass them: an unchanged ROM has two causes needing different words. A failed
    build (e.g. a byte-adding cut pushing the image over a size ceiling) leaves
    the old ROM on disk, which reads as "the cut is stale" but is not; that cause
    is only in the build log. A byte-adding cut is wall-dependent, so an unrelated
    commit can silently disarm a knife. Without `rc` this function cannot tell
    which happened.
    """
    if moved:
        return f"  ROM {before}  ->  {after}"
    if rc:
        why = ""
        if log and os.path.exists(log_path(log)):
            for ln in open(log_path(log), errors="replace"):
                if "ERROR:" in ln:
                    why = f"\n     {ln.strip()}"
                    break
        return (f"  🔴 {tag}: THE BUILD FAILED (rc={rc}) — the cut never "
                f"reached the assembler's output, so the ROM on disk is the UNCUT "
                f"one. This is NOT 'the arm found nothing' and NOT a stale anchor: "
                f"a byte-ADDING cut is wall-dependent, and the wall moves under it "
                f"between runs.{why}")
    return (f"  🔴 {tag}: KNIFE INERT — the ROM did not change ({after}); the "
            f"probe would measure the UNCUT machine, and any 'moved 0 rows' "
            f"below would be meaningless. The build SUCCEEDED (rc=0), so this is "
            f"a stale anchor or a cut with no effect — not a space failure; pass "
            f"`rc=` to keep those two apart")


# --- pattern_alive: the control an "expect 0" arm cannot do without ---
# A stale pattern element (a form that no longer occurs in the tree) is judged by
# which way the arm's expected count points, not by the tree: an "expect 0" arm
# reads as a clean tree, an "expect 1" arm goes red. A repair to an instrument can
# likewise invalidate a pattern written against its old output. Checking every
# element, not just the first, removes that coupling. Element presence is
# necessary, not sufficient: the elements can each exist while the sequence does not.
class CutError(RuntimeError):
    """The cut is not uniquely placed -- refuse, never patch the wrong copy."""


def _region(text, routine):
    """The source span of `routine`: its label line to the next column-0 label.

    Assembly labels here start at column 0 and end in `:`; everything indented
    belongs to the label above it."""
    lines = text.split("\n")
    start = None
    for i, ln in enumerate(lines):
        if ln.split(";")[0].strip() == f"{routine}:" and ln[:1] not in (" ", "\t"):
            start = i
            break
    if start is None:
        raise CutError(f"`{routine}` is not a column-0 label in this file")
    for j in range(start + 1, len(lines)):
        ln = lines[j]
        if ln[:1] not in (" ", "\t", "", ";") and ln.split(";")[0].strip().endswith(":"):
            return start, j
    return start, len(lines)


def cut(text, anchor, repl, *, routine=None):
    r"""Replace `anchor` with `repl`, refusing unless it occurs exactly once.

    `.replace(x, y, 1)` takes the first occurrence, which is a position, not a
    decision: a repeated line gets cut in the wrong copy, the knife still builds,
    runs and prints rows, and nothing downstream can tell. Hence the refusal
    (docs/archive/spec-basic-lineerr.md §9.6: a cut that hit the probe's own seed).

    `routine=` scopes the search to one label's region, which makes a repeated
    line cuttable at the copy you mean. Without it the anchor must be unique in
    the whole file: the stricter rule is the default so a runner that has not
    thought about which copy it wants does not get one.

    `dev-workflow.md` §Knives covers how a runner reads a report; this covers how
    it makes a cut. It lives here, like the ROM hash, because runners are
    throwaway and the machinery they share cannot be.
    """
    if routine is None:
        n = text.count(anchor)
        if n != 1:
            raise CutError(
                f"anchor occurs {n} time(s) in the file, not once -- pass "
                f"routine=<label> to scope it, or make the anchor unique. "
                f"`.replace(x, y, 1)` would have taken the FIRST, which is a "
                f"position and not a decision.")
        return text.replace(anchor, repl, 1)
    lo, hi = _region(text, routine)
    lines = text.split("\n")
    body = "\n".join(lines[lo:hi])
    n = body.count(anchor)
    if n != 1:
        raise CutError(
            f"anchor occurs {n} time(s) inside `{routine}` (and "
            f"{text.count(anchor)} in the file), not once -- the cut is not "
            f"uniquely placed.")
    patched = body.replace(anchor, repl, 1)
    return "\n".join(lines[:lo] + patched.split("\n") + lines[hi:])


def pattern_alive(pat, forms):
    """-> (ok, missing) — every element of `pat` occurs in the tree's `forms`."""
    forms = set(forms)
    missing = [e for e in pat if e not in forms]
    return (not missing), missing


def _selftest() -> int:
    r"""The arms that matter: a real change must read as MOVED, and everything
    else -- no change, a missing baseline, an absent image -- must NOT."""
    import tempfile
    fails = []

    def arm(name, cond, detail=""):
        print(f"{'PASS' if cond else 'FAIL'}  {name}{('  ' + detail) if detail else ''}")
        if not cond:
            fails.append(name)

    # --- cut(): a position mistaken for a decision. The fixture repeats one
    # --- anchor in three routines, as basic/graphics.asm does with `call gfx_point_gate`.
    FIX = ("one:\n                call    gate\n                ret\n"
           "two:\n                call    gate\n                ret\n"
           "three:\n                call    gate\n                ret\n")
    ANCH = "                call    gate\n"
    try:
        cut(FIX, ANCH, "                CUT\n")
        arm("cut refuses a repeated anchor when unscoped", False)
    except CutError as e:
        arm("cut refuses a repeated anchor when unscoped", "3 time(s)" in str(e))
    got = cut(FIX, ANCH, "                CUT\n", routine="two")
    # the cut must land in `two` and nowhere else
    arm("cut scoped to a routine hits THAT copy",
        got.split("two:")[1].split("three:")[0].count("CUT") == 1
        and got.split("two:")[0].count("CUT") == 0
        and got.split("three:")[1].count("CUT") == 0)
    try:
        cut(FIX, ANCH, "x", routine="nosuch")
        arm("cut refuses an unknown routine", False)
    except CutError:
        arm("cut refuses an unknown routine", True)
    try:
        cut(FIX, "                call    absent\n", "x", routine="two")
        arm("cut refuses an anchor absent from the routine", False)
    except CutError as e:
        arm("cut refuses an anchor absent from the routine", "0 time(s)" in str(e))
    # a unique unscoped anchor must still work, or existing runners would need routine=
    py = 'def f(x):\n    """doc"""\n    return x + 1  # note\n'
    arm("S1 a comment, a docstring or the layout leaves the Python scope text unchanged",
        code_text(py, True) == code_text('def f(x):\n\n    return x+1\n', True))
    arm("S2 a changed expression changes it", code_text(py, True) != code_text(py.replace("+ 1", "+ 2"), True))
    arm("S3 an assembly comment or blank line leaves it unchanged",
        code_text("  db 1 ; a\n\n  db 2\n", False) == code_text("  db 1\n  db 2 ; b\n", False))
    arm("S4 a changed assembly operand changes it",
        code_text("  db 1\n", False) != code_text("  db 3\n", False))
    arm("cut still takes a unique unscoped anchor",
        cut("a:\n  x\nb:\n  y\n", "  x\n", "  Z\n") == "a:\n  Z\nb:\n  y\n")

    d = tempfile.mkdtemp(prefix="knifeguard-")
    a, b = os.path.join(d, "a.rom"), os.path.join(d, "b.rom")
    open(a, "wb").write(b"\x00" * 64)
    open(b, "wb").write(b"\x11" * 64)
    imgs = (a, b)
    h0 = hashes(imgs)
    arm("K1 identical bytes hash identically (green control)", hashes(imgs) == h0, h0)
    open(b, "wb").write(b"\x11" * 63 + b"\x12")          # one byte
    arm("K2 one byte of one image -> a different reading", hashes(imgs) != h0)
    open(b, "wb").write(b"\x11" * 64)
    arm("K2b restoring it restores the reading (control)", hashes(imgs) == h0)
    os.unlink(b)
    arm("K3 a MISSING image reads ABSENT, never a silent match",
        "ABSENT" in hashes(imgs) and hashes(imgs) != h0)
    # the decision function
    arm("K4 no baseline -> NOT moved (absence of evidence is not evidence)",
        moved(None, "aa") is False)
    arm("K4b a changed reading -> moved", moved("aa", "bb") is True)
    arm("K4c an unchanged reading -> NOT moved", moved("aa", "aa") is False)
    arm("K5 equal before/after -> INERT wording names the risk",
        "INERT" in report("t", False, "aa", "aa")
        and "UNCUT" in report("t", False, "aa", "aa"))
    arm("K6 moved -> the transition is PRINTED, not just asserted",
        "->" in report("t", True, "aa", "bb"))
    forms = {"call foo", "jp nz,bar"}
    arm("K7 a pattern whose elements all exist is alive",
        pattern_alive(["call foo", "jp nz,bar"], forms) == (True, []))
    arm("K8 a STALE element is named, not silently tolerated",
        pattern_alive(["call foo", "jp nc,gone"], forms) == (False, ["jp nc,gone"]))
    arm("K9 a stale element in a LATER position is caught too (the D-NGRAM7 hole)",
        pattern_alive(["call foo", "jp nz,bar", "ld a,gone"], forms)[0] is False)
    import shutil
    shutil.rmtree(d, ignore_errors=True)
    print()
    print("ALL PASS — knife_guard" if not fails else f"🔴 {len(fails)} FAILED: {fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    import sys
    raise SystemExit(_selftest())
