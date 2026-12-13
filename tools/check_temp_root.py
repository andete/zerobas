#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""check_temp_root — every temp file this project writes lands under ONE root.

`probes/lib/probe_tmp.py` owns `/tmp/zerobas` and points `tempfile.tempdir` at
it, so "clean up everything this project wrote" is one `rm -rf`. That property
is worth exactly as much as its weakest new call site, which is why it is gated
statically rather than written down.

🔴 THIS IS THE FAILURE THIS TREE ALREADY HAD ONCE. `tests/_tmp.py` solved this
class for the unit tests and its lesson was never carried across to the probes --
the half that runs eight processes at a time -- which cost 2165 orphaned files,
1.1 GB, and a stochastic gate flake. A rule nobody enforces is a rule that holds
until the next person writes the obvious thing.

FIVE RULES:

  1. A file that calls `tempfile.mkstemp/mkdtemp/NamedTemporaryFile/
     TemporaryDirectory` without an explicit `dir=` must REACH `probe_tmp` --
     directly, or through one of the lib chokepoints that imports it. Reaching
     it is what relocates the call.
  2. `tempfile.tempdir` may be assigned in `probe_tmp.py` and nowhere else. Two
     modules setting the root is two roots.
  3. Hardcoded `"/tmp/..."` literals are PINNED (temp-root-allow.txt). ⚠️ They
     may SHRINK, never grow. They are not automatically wrong -- eleven are
     `argparse` defaults, a documented output location someone may rely on --
     but a new one is a new thing outside the root, and must be a decision.

  4. In the shared probe library (probes/lib), a function must not open a
     file for writing under a name with no directory and hand the handle to a
     child process as its stdout/stderr. The name is the caller's or a
     literal, so the file lands in whatever directory the runner was started
     from. This is how a knife runner left `scrbaud_*` build logs in the
     repository root: the guard's `build(log)` opened `log` as given and the
     runner passed a bare tag. The fix is to rebind the name (to a path under
     the temp root) before opening it, which is what clears the rule.
     Deliberately narrow: only an unrebound parameter, or a string with no
     "/", feeding a child's output. A parameter written by a nested helper, or
     a path built with a directory, is not reported.

  5. No tracked .py/.tcl/.sh/Makefile outside tools/openmsx_paths.py and
     evidence/ may spell `/opt/homebrew` or `/Applications/openMSX`. Those are
     one machine's install locations; a probe that names one works on that
     machine only (three suites failed on the Linux CI runner with
     `FileNotFoundError: '/opt/homebrew/bin/openmsx'`). Find the binary with
     `openmsx_paths.find_openmsx_binary()` (probes: `omsx_preflight.find_omsx()`).

⚠️ AN ALLOWLIST THAT ONLY SUPPRESSES IS ROT (see the deadcode gate's own note).
This one is a CONTROL: an entry that no longer matches is an ERROR, so the file
cannot drift away from what it claims.
"""
from __future__ import annotations

import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOW = os.path.join(ROOT, "tools", "temp-root-allow.txt")
TREES = ("probes", "tools", "tests")
OWNER = os.path.join("probes", "lib", "probe_tmp.py")

# importing any of these reaches probe_tmp (they import it at their top)
CHOKEPOINTS = ("probe_tmp", "omsx_repl", "omsx_run", "omsx_preflight",
               "probe_report")

BARE = re.compile(r"tempfile\.(mkstemp|mkdtemp|NamedTemporaryFile|"
                  r"TemporaryDirectory)\(([^)]*)\)", re.S)
LITERAL = re.compile(r"""["']/tmp/[^"']*["']""")
TEMPDIR_SET = re.compile(r"^\s*tempfile\.tempdir\s*=", re.M)


HOST_PATH = re.compile(r"/opt/homebrew|/Applications/openMSX")
HOST_PATH_OWNERS = (os.path.join("tools", "openmsx_paths.py"),
                    os.path.join("tools", "check_temp_root.py"))
HOST_PATH_SUFFIXES = (".py", ".tcl", ".sh", ".mk")


def host_path_scannable(rel: str) -> bool:
    """Rule 5's scope: code files, not the frozen evidence or the owners."""
    if rel in HOST_PATH_OWNERS or rel.split(os.sep)[0] == "evidence":
        return False
    base = os.path.basename(rel)
    return rel.endswith(HOST_PATH_SUFFIXES) or base == "Makefile"


def host_path_hits(text: str) -> list[int]:
    """Line numbers that spell a host-specific openMSX install location."""
    return [text[:m.start()].count("\n") + 1 for m in HOST_PATH.finditer(text)]


def tracked_files() -> list[str]:
    import subprocess
    try:
        out = subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True,
                             text=True, check=True).stdout.split("\n")
        return sorted(p for p in out if p)
    except (OSError, subprocess.CalledProcessError):
        out = []
        for dirpath, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in (".git", "build", ".claude")]
            out += [os.path.relpath(os.path.join(dirpath, f), ROOT) for f in files]
        return sorted(out)


def sources() -> list[str]:
    out = []
    for t in TREES:
        for dirpath, _d, files in os.walk(os.path.join(ROOT, t)):
            if "__pycache__" in dirpath:
                continue
            for f in files:
                if f.endswith(".py"):
                    out.append(os.path.relpath(os.path.join(dirpath, f), ROOT))
    return sorted(out)


def code_only(src: str) -> str:
    """`src` with COMMENTS and STRING literals blanked out, same length so line
    numbers still line up.

    🔴 WHY THIS EXISTS. This checker matched the PROSE written to explain its own
    subject: a comment reading *"the first cut made a
    `tempfile.TemporaryDirectory()`"* was reported as a bare call, in a file that
    makes none. That is a class this project keeps meeting -- an instrument
    counting the words about the thing instead of the thing -- and the standing
    remedy is to anchor to the instruction form or strip comments. Stripping is
    exact here because the input is Python.

    ⚠️ STRINGS GO TOO, and that is deliberate: `"tempfile.mkdtemp()"` inside a
    literal is not a call either. ⚠️ AND A FILE THAT WILL NOT TOKENIZE FALLS BACK
    TO THE RAW TEXT -- a syntax error must not silently switch the scan off.
    """
    import io
    import tokenize
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return src
    lines = src.splitlines(keepends=True)
    out = [list(l) for l in lines]
    for tok in toks:
        if tok.type not in (tokenize.COMMENT, tokenize.STRING):
            continue
        (r1, c1), (r2, c2) = tok.start, tok.end
        for r in range(r1, r2 + 1):
            if r - 1 >= len(out):
                break
            row = out[r - 1]
            lo = c1 if r == r1 else 0
            hi = c2 if r == r2 else len(row)
            for c in range(lo, min(hi, len(row))):
                if row[c] != "\n":
                    row[c] = " "
    return "".join("".join(r) for r in out)


LIB = os.path.join("probes", "lib") + os.sep


def _own_nodes(fn):
    """The nodes of `fn` itself, not of functions nested inside it."""
    stack = list(fn.body)
    while stack:
        n = stack.pop()
        yield n
        for c in ast.iter_child_nodes(n):
            if not isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef,
                                  ast.Lambda, ast.ClassDef)):
                stack.append(c)


def _is_write_open(call) -> bool:
    if not (isinstance(call.func, ast.Name) and call.func.id == "open"):
        return False
    mode = call.args[1] if len(call.args) > 1 else None
    for k in call.keywords:
        if k.arg == "mode":
            mode = k.value
    return (isinstance(mode, ast.Constant) and isinstance(mode.value, str)
            and any(c in mode.value for c in "wax+"))


def _bare_name(arg, params, rebound) -> str | None:
    """Why `arg` is a path with no directory, or None if it may have one."""
    if isinstance(arg, ast.Name) and arg.id in params and arg.id not in rebound:
        return f"the parameter `{arg.id}`, used as given"
    if isinstance(arg, ast.Constant) and isinstance(arg.value, str) \
            and "/" not in arg.value:
        return f"the literal {arg.value!r}"
    if isinstance(arg, ast.JoinedStr) and arg.values \
            and isinstance(arg.values[0], ast.Constant):
        lit = "".join(v.value for v in arg.values if isinstance(v, ast.Constant))
        if "/" not in lit:
            return f"the f-string starting {arg.values[0].value!r}"
    return None


def cwd_log_writers(src: str) -> list[tuple[int, str]]:
    """Rule 4: (line, why) for each write-open of a directory-less name whose
    handle becomes a child process's stdout/stderr."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []
    out = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        own = list(_own_nodes(fn))
        params = {a.arg for a in fn.args.args + fn.args.kwonlyargs}
        rebound = {n.id for n in own if isinstance(n, ast.Name)
                   and isinstance(n.ctx, ast.Store)}
        handles = {}                    # handle name -> the open() call
        for n in own:
            if isinstance(n, ast.With):
                for it in n.items:
                    if isinstance(it.context_expr, ast.Call) \
                            and _is_write_open(it.context_expr) \
                            and isinstance(it.optional_vars, ast.Name):
                        handles[it.optional_vars.id] = it.context_expr
            elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) \
                    and _is_write_open(n.value) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], ast.Name):
                handles[n.targets[0].id] = n.value
        # a handle's own name is rebound by definition; judge only the path
        used = {k.value.id for n in own if isinstance(n, ast.Call)
                for k in n.keywords if k.arg in ("stdout", "stderr")
                and isinstance(k.value, ast.Name)}
        for h, call in handles.items():
            if h not in used or not call.args:
                continue
            why = _bare_name(call.args[0], params, rebound)
            if why:
                out.append((call.lineno, f"opens {why} for writing and gives "
                            "the handle to a child process"))
    return out


def selftest() -> int:
    fails = 0
    real = "import tempfile\nd = tempfile.mkdtemp()\n"
    prosed = "import tempfile\n# the first cut used tempfile.mkdtemp() here\nx = 1\n"
    strung = 'msg = "call tempfile.mkdtemp() instead"\n'
    def hits(src):
        c = code_only(src)
        return [m for m in BARE.finditer(c) if "dir=" not in m.group(2)]
    if len(hits(real)) != 1:
        print(f"  selftest: a REAL bare call was not seen ({len(hits(real))})"); fails += 1
    if hits(prosed):
        print("  selftest: a call named in a COMMENT was reported"); fails += 1
    if hits(strung):
        print("  selftest: a call named in a STRING was reported"); fails += 1
    # line numbers must survive the blanking, or every report points elsewhere
    padded = "x = 1\n" * 40 + real
    h = hits(padded)
    if not h or padded[:h[0].start()].count("\n") + 1 != 42:
        print("  selftest: blanking moved the reported line number"); fails += 1
    # a file that will not tokenize must still be scanned, not skipped
    if not hits("def f(:\n" + real):
        print("  selftest: an untokenizable file switched the scan OFF"); fails += 1
    # rule 4: the shape that leaked, the shape that fixed it, and near misses
    leaked = ("import subprocess\n"
              "def build(log, before=None):\n"
              "    with open(log, 'w') as fh:\n"
              "        rc = subprocess.call(['make'], stdout=fh)\n")
    fixed = ("import subprocess\n"
             "def build(log, before=None):\n"
             "    log = log_path(log)\n"
             "    with open(log, 'w') as fh:\n"
             "        rc = subprocess.call(['make'], stdout=fh)\n")
    literal = ("import subprocess\n"
               "def run():\n"
               "    fh = open(f'build_{tag}.log', 'w')\n"
               "    subprocess.call(['make'], stdout=fh, stderr=fh)\n")
    dirred = ("import subprocess\n"
              "def run(tag):\n"
              "    with open(f'{TMP}/{tag}.log', 'w') as fh:\n"
              "        subprocess.call(['make'], stdout=fh)\n")
    closure = ("def fake_run(out, data):\n"
               "    def r():\n"
               "        open(out, 'wb').write(data)\n"
               "    return r\n")
    plain = ("def save(path, text):\n"
             "    with open(path, 'w') as fh:\n"
             "        fh.write(text)\n")
    if len(cwd_log_writers(leaked)) != 1:
        print("  selftest: the leaked build() shape was not seen"); fails += 1
    if len(cwd_log_writers(literal)) != 1:
        print("  selftest: a directory-less literal log was not seen"); fails += 1
    for name, src in (("a rebound name", fixed), ("a name with a directory", dirred),
                      ("a nested helper's write", closure),
                      ("a write that is not a child's output", plain)):
        if cwd_log_writers(src):
            print(f"  selftest: {name} was reported"); fails += 1
    # rule 5: a planted homebrew path is caught; the owner, evidence/ and prose
    # files are out of scope
    if host_path_hits("x = 1\nOMSX = '/opt/homebrew/bin/openmsx'\n") != [2]:
        print("  selftest: a planted /opt/homebrew path was not seen"); fails += 1
    if host_path_hits("p = '/Applications/openMSX.app/Contents/MacOS/openmsx'\n") != [1]:
        print("  selftest: a planted /Applications/openMSX path was not seen"); fails += 1
    if host_path_hits("OMSX = find_omsx()\n"):
        print("  selftest: a clean line was reported"); fails += 1
    for rel, want in (("probes/disk/x.py", True), ("probes/disk/x.tcl", True),
                      ("tools/run.sh", True), ("Makefile", True),
                      ("tools/openmsx_paths.py", False),
                      ("evidence/old/probe.py", False), ("docs/notes.md", False)):
        if host_path_scannable(rel.replace("/", os.sep)) != want:
            print(f"  selftest: rule 5 scope wrong for {rel}"); fails += 1
    print("  selftest: PASS" if not fails else f"  selftest: {fails} FAILURE(S)")
    return fails


def main() -> int:
    if "--selftest" in sys.argv:
        return 2 if selftest() else 0
    allow = set()
    if os.path.exists(ALLOW):
        allow = {l.strip() for l in open(ALLOW)
                 if l.strip() and not l.startswith("#")}

    bad, seen_allow = [], set()
    for rel in sources():
        s = open(os.path.join(ROOT, rel), errors="replace").read()
        # 🔴 ONLY THE CALL RULE GETS THE STRIPPED TEXT. Rule 3 hunts `/tmp/...`
        # STRING LITERALS, so handing it a string-blanked source deletes its
        # entire subject: the first cut applied code_only() to `s` itself and
        # every one of the 110 pinned literals went "stale", i.e. the check
        # reported the tree as clean by having stopped looking.
        code = code_only(s)

        # rule 2
        if TEMPDIR_SET.search(s) and rel != OWNER:
            bad.append((rel, "sets `tempfile.tempdir`; only "
                             f"{OWNER} may (two roots is no root)"))

        # rule 1
        bare = [m for m in BARE.finditer(code) if "dir=" not in m.group(2)]
        if bare and rel != OWNER:
            reaches = any(re.search(rf"^import {c}\b", s, re.M)
                          for c in CHOKEPOINTS)
            if not reaches:
                n = code[:bare[0].start()].count("\n") + 1
                bad.append((f"{rel}:{n}",
                            f"{len(bare)} bare `tempfile.*` call(s) but the file "
                            "reaches no chokepoint, so they escape the root -- "
                            "`import probe_tmp` (or a lib module that does)"))

        # rule 4: the AST needs the real source, comments and all
        if rel.startswith(LIB):
            for n, why in cwd_log_writers(s):
                bad.append((f"{rel}:{n}",
                            f"{why}, so the file lands in the runner's current "
                            "directory -- rebind the name to a path under the "
                            "temp root (`probe_tmp.tmp(name)`) before opening"))

        # rule 3
        for m in LITERAL.finditer(s):
            n = s[:m.start()].count("\n") + 1
            key = f"{rel}:{m.group(0)}"
            if key in allow:
                seen_allow.add(key)
            else:
                bad.append((f"{rel}:{n}",
                            f"hardcoded {m.group(0)} outside the root -- route it "
                            "through `probe_tmp.tmp()`, or pin it in "
                            "tools/temp-root-allow.txt with a reason"))

    # rule 5
    for rel in tracked_files():
        if not host_path_scannable(rel):
            continue
        try:
            txt = open(os.path.join(ROOT, rel), errors="replace").read()
        except OSError:
            continue
        for n in host_path_hits(txt):
            bad.append((f"{rel}:{n}",
                        "names a host-specific openMSX install path -- find the "
                        "binary with openmsx_paths.find_openmsx_binary() "
                        "(probes: omsx_preflight.find_omsx())"))

    stale = sorted(allow - seen_allow)
    print(f"check_temp_root — root {os.environ.get('ZEROBAS_TMP') or '/tmp/zerobas'}"
          f"   {len(sources())} source(s), {len(allow)} pinned literal(s)")
    for where, why in bad:
        print(f"  RED   {where}\n        {why}")
    for k in stale:
        print(f"  STALE {k}\n        pinned but no longer present -- an allowlist "
              f"entry that stops matching is rot; delete it")
    if bad or stale:
        print(f"\n{len(bad)} violation(s), {len(stale)} stale pin(s)")
        return 1
    print(f"ALL PASS — no host openMSX path outside tools/openmsx_paths.py; every bare tempfile call reaches the root, no library log lands in the cwd; "
          f"{len(seen_allow)} pinned literal(s) all still present")
    return 0


if __name__ == "__main__":
    sys.exit(main())
