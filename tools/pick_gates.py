#!/usr/bin/env python3
r"""pick_gates — which battery does THIS change need? (D-GATESCOPE)

🏗️ RULED BY JOOST, 2026-09-24: *"running the full battery takes a really long
time ... only running the full after genuinely large or risky fixes"* -> scoped
batteries, the full one on risk, and at least every 5th commit.
⏱ RE-RULED BY JOOST, 2026-10-13 (*"yes, do 1 and 2, it is a tradeoff allowing to
move faster"*): the FULL battery runs **once a day** and at every hand-off, and
per commit only when RAM ADDRESSES MOVE; kwtime / kwram left the per-ROM canary
(and, 2026-10-31, FULL itself: `make gates-sweeps`, alone, daily -- this plan
says when they are due)
(they run in FULL). A day can now carry a commit that only FULL would catch.

  change                              runs
  docs / TODO / scratchpad only       STATIC  -- the static tier (TODO = the TODO.md
                                                 skeleton AND its item files
                                                 todo/open/*.md, todo/done/*.md)
    ... and every path prose          DOCS    -- OFFERED, never chosen: only the units that
      (tools/docs_tier.py)                       read prose; `gate_wt.py --tier docs`
                                                 re-proves the range and refuses otherwise
  probe or tool, no ROM change        SCOPED  -- static + the emulator suites whose
                                                 scripts IMPORT a changed file
  ROM change (any handler, shared     SCOPED  -- static + suites that mention the
    code, unknown blast radius)                  keyword + a fixed CANARY (kwsweep)
  a RAM address added or moved        FULL    -- (+ the five excluded suites)
  a C-BIOS patch on the interrupt     FULL    -- every suite runs under that
    path (D-ISRPLAN, 2026-11-20)                 handler (INTERRUPT_PATH)
  the gate harness itself             FULL    -- an instrument change cannot be
                                                 vouched for by a scoped run of it
  --handoff, or 24 h since the last full green   FULL

🔴 WHY A BACKSTOP AT ALL: on 2026-08-26 a fix that was right by its own gate broke
a DIFFERENT suite three times, and a later one turned 32 other suites red. Each
was caught by a gate the change did not obviously touch. Scoping trades that
coverage for time; the every-5th rule and the shared-code list bound the trade.
⏱ Since 2026-10-13 the bound is a DAY, not five commits, and an unknown blast
radius runs the canary (kwsweep included) instead of everything -- Joost chose
the speed knowing a breakage can sit on public main until the daily FULL. What
still runs FULL at once is the class that breaks ANYTHING ANYWHERE: a RAM
address added or moved (layout_moves) -- D-ARYCUR's hang was one cell landing
on another. And, since 2026-11-20 (D-ISRPLAN, Joost: *"yes, make interrupt-path
patches plan FULL"*), a cbios-repack/ patch on the interrupt path: D-TRGFLGISR part 2
changed the key scan, planned SCOPED, and a PLAY race it tipped reached main.

    python3 tools/pick_gates.py              # print the plan
    python3 tools/pick_gates.py --run        # run it (`make gates-scoped`)
    python3 tools/pick_gates.py --handoff    # force FULL (session end)
    python3 tools/pick_gates.py --selftest
"""
from __future__ import annotations

import glob
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import run_gates  # noqa: E402  -- EMULATOR, SCRIPT_REF, _make_n, LAST_GREEN
import probe_tmp  # noqa: E402  -- the temp root run_gates keeps flake logs under
import docs_tier  # noqa: E402  -- D-GATEKNIFESKIP (2): the DOCS tier's allowlist

DAILY_HOURS = 24               # Joost 2026-10-13: the full battery once a day
# The gate HARNESS: a change here changes the instrument, so it runs FULL.
# Prefix entries end in "/". (Until 2026-10-13 this list also held the
# interpreter's shared files -- interp/expr/str-engine/main/sub/kernel and
# sysvars.inc; those are planned like any ROM file now, and a RAM-address move
# in sysvars.inc is caught by layout_moves() instead.)
SHARED = ("Makefile", "tools/run_gates.py", "tools/pick_gates.py", "probes/lib/")
# 🔴 D-TAPEPLAN (2026-11-19): tape/ (the cassette / LPTOUT / GTPAD module, overlaid into the merged
# main ROM at $09EE) and cbios-repack/ (the C-BIOS patches the merged ROM is built from) ARE ROM
# sources. Without them the six-item cassette fix (4aabd3cd) planned "probe/tool change" and ZERO
# emulator suites, and gate_wt skipped its knives and tape corpus for it.
ROM_TREES = ("basic/", "sub/", "disk/", "tape/", "cbios-repack/")
TAPE_SUITES = ("tape", "cas", "lstout")      # name prefixes a tape/ change schedules
# Broad, FAST suites that exercise the interpreter core -- the canary for a
# handler-local ROM change (each measured well under a minute in the battery).
CANARY = ("error-acceptance", "string-acceptance", "runline-acceptance",
          "keystr-acceptance", "cursor-acceptance",
          # D-STATICEMU (2026-10-08): the keyword sweeps left the STATIC tier, so
          # a ROM change gets them HERE -- they are the keyword-level net.
          # ⏱ kwtime / kwram left 2026-10-13 (daily, in FULL): only kwsweep stays.
          "kwsweep")
EXCLUDED5 = ("input-devices-acceptance",
             "diskbasic-acceptance", "bdos-acceptance", "fat-error-acceptance")
# 🔴 GENERATED FILES ARE NOT INPUTS. `disk/basic-resident-abi.inc` is regenerated
# whenever a main-ROM address moves -- i.e. on almost EVERY handler change -- so
# counting it as a ROM input made every commit FULL (found replaying D-WIDTHKEEP's
# own diff through this tool). It does mean disk.rom was rebuilt against new
# addresses, which `diskrom-abi-check` (static) verifies agree; the three disk
# suites ride along as a DISK CANARY rather than forcing the whole battery.
GENERATED = tuple(run_gates.REGENERATED) + ("disk/basic-resident-abi.inc",)
DISK_CANARY = ("diskbasic-acceptance", "bdos-acceptance", "fat-error-acceptance")
MODULE_DIRS = ("probes/lib", "probes/basic", "probes/disk", "probes/programs", "tools",
               "scratchpad")
# 🔴 D-PLANDATA (2026-10-29): a BASIC program a suite RUNS is an input too, and no
# `import` names it. Two shapes, both found the day the program ladder gained two
# programs and the plan ran ZERO emulator suites:
#   * the ladder: run_programs.py GLOBS probes/programs/L*.bas -- a changed program
#     there plans every suite whose OWN script is run_programs.py;
#   * a literal path: basic_probe_catcopy.py names "scratchpad/catcopy_temp.bas" --
#     a changed .bas named that way in a suite's closure plans that suite.
# `.bas` only: a broader "a probe reads this file" rule would catch
# kwsweep-rig-carry.json, which changes in nearly every commit, and drag the
# 10-minute sweep into every plan. (`probes/programs` above: gcdi-acceptance
# imports run_programs, and the closure could not resolve it.)
LADDER_DIR, LADDER_RUNNER = "probes/programs/", "probes/programs/run_programs.py"
# D-SESSIONS (2026-11-06): the typed sessions are the same shape -- run_sessions.py
# GLOBS probes/sessions/S*.ses, so a changed session plans its runner's suite.
LADDERS = ((LADDER_DIR, LADDER_RUNNER),
           ("probes/sessions/", "probes/programs/run_sessions.py"))
DATA_EXT = (".bas", ".ses")
IMPORT = re.compile(r"^\s*(?:import|from)\s+([A-Za-z_]\w*)", re.M)
# 🔴 D-PLANCHILD (2026-09-27): an acceptance WRAPPER can run its child probes
# as SUBPROCESSES, by path -- `STRING = os.path.join(HERE, "basic_probe_string.py")`
# in string_acceptance.py -- which no `import` names. The closure missed every
# such child, so an edit to basic_probe_string.py planned ZERO emulator suites
# while string-acceptance runs it. A quoted `<name>.py` literal that resolves to
# a local module is followed too; over-inclusion only widens scope.
PYLIT = re.compile(r"""["']([A-Za-z_]\w*)\.py["']""")
HANDLER = re.compile(r"^ex_(\w+):", re.M)


# D-GATEWT: tools/gate_wt.py plans a COMMIT in its worktree, where nothing is staged:
# it sets ZEROBAS_GATE_BASE to the commit's parent, and every diff below is taken
# against that instead of HEAD.
BASE = os.environ.get("ZEROBAS_GATE_BASE") or "HEAD"


def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True,
                          text=True).stdout


# ⏱ D-STATICSLOW (3) (2026-11-22): spec-live boots zerobas once per run file (~40 s and growing with every page),
# and a STATIC plan ran it for every TODO / docs commit. It reads the spec pages (their Differences tables), the
# rules modules and probes, the committed run files and its own tools -- a STATIC change to none of them cannot
# move it (a ROM change is never STATIC). So a STATIC plan leaves it out unless one of these changed.
SPEC_LIVE_DIRS = ("docs/bios/", "docs/bdos/", "docs/disk/", "probes/bios/", "tools/spec_", "docs/keywords/",
                  "probes/basic/spec/")   # the keyword pages too since D-KWSPEC (2026-11-24)


def spec_live_inputs(changed):
    """the changed files spec-live reads"""
    return [f for f in changed if f.startswith(SPEC_LIVE_DIRS)
            or (f.startswith("scratchpad/") and f.endswith(".out"))]


SPEC_DIRS = ("probes/bios/spec", "probes/basic/spec")


def spec_module_file(name):
    """module_file, plus the spec dirs (a rules module imports its model and probe from beside it)"""
    for d in SPEC_DIRS:
        if os.path.exists(os.path.join(ROOT, d, name + ".py")):
            return f"{d}/{name}.py"
    return module_file(name)


_FOOT = {}


def spec_footprints():
    """{rules module: its footprint} -- one evaluate() pass per process (~5 s), shared by every scope question"""
    if not _FOOT:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import spec_live
        for d in SPEC_DIRS:
            for f in sorted(os.listdir(os.path.join(ROOT, d))):
                if f.endswith("_rules.py"):
                    m = f"{d}/{f}"
                    mod, _, runs = spec_live.evaluate(os.path.join(ROOT, m), {})
                    _FOOT[m] = (closure(m, resolve=spec_module_file) | {os.path.relpath(r, ROOT) for r in runs}
                                | {getattr(mod, "PAGE", "")})
    return _FOOT


def spec_live_scope(changed):
    """⏱ A1 (2026-11-25, gate_time_review): the rules modules spec-live must re-run for `changed`, or None = all.

    A page's live result depends on the ROMs, the spec tools, its rules module and what that imports, the run files
    it READS (spec_live.evaluate records every scratchpad/*.out it opens -- exact, not a guess from a regex) and the
    page itself. So: a module is selected when its footprint meets the changed spec-live inputs. Every changed input
    must be claimed by SOME footprint, else None: an input nobody claims could be read by anybody (tools/spec_*.py
    are never claimed, so a spec tool change runs every page). A ROM change is None too -- every zerobas reading moves.
    Errs toward MORE pages, never fewer: the only way to drop a page is for its footprint to miss the change."""
    if any(f.startswith(ROM_TREES) or f in GENERATED for f in changed):
        return None
    inputs = set(spec_live_inputs(changed))
    if not inputs:
        return []
    claimed, pick = set(), []
    for m, foot in spec_footprints().items():
        hit = inputs & foot
        if hit:
            pick.append(m)
            claimed |= hit
    return None if inputs - claimed else pick


def changed_files():
    """Tracked files changed against BASE (HEAD), staged or not (a staged ADD counts)."""
    return sorted({l for l in git("diff", "--name-only", BASE).splitlines() if l})


# D-SUITESWEEP side finding (2026-11-01): `check_todo_citations.py --fix` rewrites
# the `TODO.md:<n>` line numbers that probes cite in their comments whenever
# TODO.md moves, so EVERY TODO edit changed three probes and a docs-only commit
# planned SCOPED (~9 min of emulator suites for a comment). A diff whose removed
# and added lines are equal once those numbers are normalised changes nothing a
# suite runs.
# 📂 2026-11-23 (one file per item): a citation of an item file, todo/open/<id>.md:<n>
# or todo/done/<id>.md:<n>, is renumbered the same way and is normalised too.
CITE_NUM = re.compile(r"((?:TODO(?:-done)?|todo/(?:open|done)/[A-Za-z0-9][A-Za-z0-9._-]*)\.md):\d+")


def citation_only(diff_text):
    """True iff a unified diff (-U0) only rewrites TODO(-done).md:<n> (or item-file) numbers."""
    old, new = [], []
    for ln in diff_text.splitlines():
        if ln.startswith(("---", "+++", "@@", "diff ", "index ")):
            continue
        if ln.startswith("-"):
            old.append(CITE_NUM.sub(r"\1:N", ln[1:]))
        elif ln.startswith("+"):
            new.append(CITE_NUM.sub(r"\1:N", ln[1:]))
    return bool(old or new) and sorted(old) == sorted(new)


# 🧩 2026-12-05 (Joost approved): a Makefile diff that only changes WHICH FILES a ROM part list names (DISK_PARTS /
# SUB_PARTS) is a ROM change -- the build reads other sources -- not a change of the gate harness. The carve e4f566bf
# (sub/loadwalk.asm in, basic/tokpay-body.inc out) went FULL on it. Both Makefile versions are compared with every
# `<X>_PARTS :=` assignment (continuations joined) cut out: equal rest -> list-only, and the files whose membership
# changed stand in for "Makefile" in the plan, as ROM files. Any other difference (a rule, a recipe, a variable)
# keeps "Makefile" -- FULL, as before.
PARTS_VAR = re.compile(r"^([A-Z0-9_]+_PARTS)\s*:?=(.*)$")


def _parts_split(text):
    """-> (the text with every *_PARTS assignment cut out, {var: set of its words})."""
    rest, parts, lines, i = [], {}, text.splitlines(), 0
    while i < len(lines):
        m = PARTS_VAR.match(lines[i])
        if not m:
            rest.append(lines[i])
            i += 1
            continue
        body = m.group(2)
        while body.rstrip().endswith("\\") and i + 1 < len(lines):
            i += 1
            body = body.rstrip()[:-1] + " " + lines[i]
        parts[m.group(1)] = set(body.split())
        rest.append(f"<{m.group(1)}>")
        i += 1
    return "\n".join(rest), parts


def parts_only_delta(old_text, new_text):
    """None when the Makefiles differ outside the part lists; else the set of files added to / dropped from one."""
    old_rest, old_parts = _parts_split(old_text)
    new_rest, new_parts = _parts_split(new_text)
    if old_rest != new_rest or set(old_parts) != set(new_parts):
        return None
    delta = set()
    for v in old_parts:
        delta |= old_parts[v] ^ new_parts[v]
    return delta


def drop_parts_only_makefile(changed):
    """`changed` with "Makefile" replaced by the part files it added / dropped, when that is all it changed."""
    if "Makefile" not in changed:
        return changed
    new = _text("Makefile") if os.path.isfile(os.path.join(ROOT, "Makefile")) else ""
    delta = parts_only_delta(git("show", f"{BASE}:Makefile"), new)
    if delta is None:
        return changed
    return sorted((set(changed) - {"Makefile"}) | delta)


def drop_citation_only(changed):
    """`changed` minus the .py / .tcl files whose diff is citation numbers only."""
    keep = []
    for f in changed:
        if f.endswith((".py", ".tcl")) and citation_only(git("diff", "-U0", BASE, "--", f)):
            continue
        keep.append(f)
    return keep


def module_file(name):
    for d in MODULE_DIRS:
        p = os.path.join(d, name + ".py")
        if os.path.exists(os.path.join(ROOT, p)):
            return p
    return None


def closure(script, read=None, resolve=None):
    """`script` plus every local module it imports, transitively."""
    resolve = resolve or module_file
    if read is None:
        def read(p):
            try:
                return open(os.path.join(ROOT, p), errors="replace").read()
            except OSError:
                return ""
    seen, todo = set(), [script]
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        src = read(p)
        for m in IMPORT.findall(src) + PYLIT.findall(src):
            f = resolve(m)
            if f and f not in seen:
                todo.append(f)
    return seen


def suite_files(targets):
    """-> (target -> every file its recipe runs, imports included,
           target -> ONLY the scripts its recipe names).

    🔴 TWO SETS, BECAUSE THEY ANSWER TWO QUESTIONS. A changed FILE is matched
    against the whole import closure; a changed KEYWORD only against the suite's
    OWN scripts. The first cut matched keywords over the closure, and 81 of 90
    suites "mentioned WIDTH" -- through omsx_repl.py's comments, which every
    suite imports -- so a WIDTH fix scoped to nearly the whole battery."""
    out, own = {}, {}
    for t in targets:
        recipe = run_gates._make_n(t) or ""
        files, mine = set(), set()
        for ref in run_gates.SCRIPT_REF.findall(recipe):
            ref = ref.lstrip("./")
            if os.path.exists(os.path.join(ROOT, ref)):
                mine.add(ref)
                files |= closure(ref)
        out[t], own[t] = files, mine
    return out, own


def changed_handlers(path, text=None, hunks=None):
    """The keywords (from `ex_<name>:` labels) whose bodies a change touches in an
    asm file -- or None when some changed line has no enclosing handler (then the
    blast radius is unknown and the caller must treat it as shared)."""
    if text is None:
        try:
            text = open(os.path.join(ROOT, path), errors="replace").read()
        except OSError:
            return None
    if hunks is None:
        hunks = []
        for m in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@",
                             git("diff", "-U0", BASE, "--", path), re.M):
            start, n = int(m.group(1)), int(m.group(2) or 1)
            hunks.append((start, max(n, 1)))
    lines = text.splitlines()
    kws = set()
    for start, n in hunks:
        for ln in range(start, start + n):
            owner = None
            for i in range(min(ln, len(lines)) - 1, -1, -1):
                lab = re.match(r"^([A-Za-z_]\w*):", lines[i])
                if lab:
                    h = HANDLER.match(lines[i])
                    if h:
                        owner = h.group(1).upper()
                        break
                    # a local label: keep walking up to its handler
            if owner is None:
                return None
            kws.add(owner)
    return kws


# 🔧 D-PICKPLAY (2026-11-06): a SUB-ROM TENANT has no `ex_<name>:` of its own, so a
# change inside one (sub/playparse.asm, sub/fp_sin.asm) planned the canary only --
# twice, and math-acceptance went red the next day unseen. The keyword is reached
# through the tenant's INDEX: the file defines a label that an index table jumps to
# (`jp play_parse_tenant ; index 14 (SUBROM_IDX_PLAY_PARSE)`), and main uses that
# index either inside a handler (walk up to its `ex_<name>:`) or in a token
# dispatch row (`db SIN_TOKEN, (... SUBROM_IDX_SIN) & $FF`).
TENANT_ROW = re.compile(r"^\s*jp\s+(\w+)\s*;.*?\((SUBROM_IDX_\w+)\)", re.M)
TOKEN_ROW = re.compile(r"\b([A-Z][A-Z0-9]*)_TOKEN\b")


def tenant_keywords(path, read=None):
    """The keywords whose main-ROM code calls a tenant this sub-ROM file defines,
    or None (unknown) when no index resolves to one."""
    read = read or _text
    labels = set(re.findall(r"^([A-Za-z_]\w*):", read(path), re.M))
    tables = [os.path.relpath(q, ROOT) for q in
              glob.glob(os.path.join(ROOT, "sub", "*.asm")) + glob.glob(os.path.join(ROOT, "sub2", "*.asm"))]
    rows = [(m.group(1), m.group(2)) for t in tables for m in TENANT_ROW.finditer(read(t))]
    idx = {i for lab, i in rows if lab in labels}
    if not idx and labels:
        # one hop: the tenant ENTRY lives in another file that calls into this one
        # (sub/fp_sin.asm's routines behind mw_sin)
        word = re.compile(r"\b(" + "|".join(sorted(map(re.escape, labels))) + r")\b")
        for t in tables:
            if t == path:
                continue
            txt = read(t)
            here = set(re.findall(r"^([A-Za-z_]\w*):", txt, re.M))
            if word.search(txt):
                idx |= {i for lab, i in rows if lab in here}
    if not idx:
        return None
    kws = set()
    for f in sorted(glob.glob(os.path.join(ROOT, "basic", "*.asm"))):
        rel = os.path.relpath(f, ROOT)
        lines = read(rel).splitlines()
        for n, line in enumerate(lines):
            if not any(re.search(r"\b" + i + r"\b", line) for i in idx):
                continue
            tok = TOKEN_ROW.search(line.split(";")[0])
            if tok:
                kws.add(tok.group(1))
                continue
            for k in range(n, -1, -1):
                h = HANDLER.match(lines[k])
                if h:
                    kws.add(h.group(1).upper())
                    break
    return kws or None


def _text(p):
    try:
        return open(os.path.join(ROOT, p), errors="replace").read()
    except OSError:
        return ""


def mentions(files, word, read=None):
    if read is None:
        def read(p):
            try:
                return open(os.path.join(ROOT, p), errors="replace").read()
            except OSError:
                return ""
    pat = re.compile(r"(?<![A-Za-z])" + re.escape(word) + r"(?![A-Za-z])")
    return any(pat.search(read(f)) for f in files)


def hours_since_full():
    """Hours since the last FULL, fully green battery (run_gates.LAST_GREEN's
    `when`, local time), or None when there is no record."""
    try:
        import json
        import time
        with open(run_gates.LAST_GREEN) as fh:
            when = json.load(fh).get("when")
        return (time.time() - time.mktime(time.strptime(when, "%Y-%m-%d %H:%M:%S"))) / 3600
    except (OSError, ValueError, TypeError):
        return None


EQU = re.compile(r"^\s*([A-Za-z_]\w*)\s*:?\s+equ\s+([^;]*)", re.I)


def _equ_num(e):
    """An `equ` value as a number when it is a plain literal ($F3DE, 0F3DEH, 0xF3DE, 62430), else None."""
    e = e.strip()
    try:
        if e.startswith("$"):
            return int(e[1:], 16)
        if e.lower().startswith("0x"):
            return int(e, 16)
        if e[:1].isdigit() and e[-1:] in "hH":
            return int(e[:-1], 16)
        return int(e) if e.isdigit() else None
    except ValueError:
        return None


def base_values(name):
    """The plain-literal values `name` has in BASE's ROM trees (git grep; a set, empty when it is not defined there)."""
    r = subprocess.run(["git", "-C", ROOT, "grep", "-h", "-i", "-E", rf"^[[:space:]]*{name}[[:space:]]*:?[[:space:]]+equ[[:space:]]", BASE, "--",
                        *ROM_TREES], capture_output=True, text=True)
    out = set()
    for ln in r.stdout.splitlines():
        m = EQU.match(ln.split(":", 1)[1] if ln.startswith(BASE + ":") else ln)
        if m and m.group(1) == name and _equ_num(m.group(2)) is not None:
            out.add(_equ_num(m.group(2)))
    return out


def layout_moves(diff=None, value_of=None, base_of=None):
    """Names whose `equ` line was ADDED or CHANGED in this diff and whose value is
    a RAM address ($8000+) -- a RAM layout move, which runs FULL (Joost
    2026-10-13). A comment-only edit, a constant (`GFX_DFCAP equ 8`) and a removed
    cell are not moves; nor is an ADDED name the base already defines, in a ROM tree,
    with the same number -- an alias in another tree (D-GATEALIAS, 2026-12-04: the
    disk ROM's CNSDFG / CURLIN, basic/sysvars.inc's for months). `diff` / `value_of` /
    `base_of` are injectable for the selftest."""
    if diff is None:
        diff = git("diff", "-U0", BASE, "--", *ROM_TREES)
    old, new = {}, {}
    for ln in diff.splitlines():
        if ln.startswith(("---", "+++")) or not ln[:1] in "+-":
            continue
        m = EQU.match(ln[1:])
        if m:
            (old if ln[0] == "-" else new)[m.group(1)] = m.group(2).strip()
    cand = sorted(n for n, e in new.items() if old.get(n) != e)
    if base_of is None:
        base_of = base_values
    cand = [n for n in cand if n in old or _equ_num(new[n]) is None or _equ_num(new[n]) not in base_of(n)]
    if not cand:
        return []
    if value_of is None:
        import ram_map
        maps = [ram_map.Map(c, 0, 0x10000, use_sym=False) for c in ("basic", "disk")]
        value_of = lambda n: next((m.vals[n] for m in maps if n in m.vals), None)
    return [n for n in cand if (value_of(n) or 0) >= 0x8000]


# D-ISRPLAN (Joost, 2026-11-20: "yes, make interrupt-path patches plan FULL"): a C-BIOS
# patch that touches the interrupt path -- the handler (keyint / int_end), its hooks
# (H.KEYI / H.TIMI) or the key scan's counter -- runs under EVERY suite. D-TRGFLGISR
# part 2 planned SCOPED ("canary only") and a PLAY race it tipped reached main.
INTERRUPT_PATH = re.compile(r"keyint|int_end|H_TIMI|H_KEYI|KEY_SCAN|SCNCNT")


def plan(changed, suites, handlers_of, since, handoff=False, read=None, own=None,
         layout=()):
    """-> (mode, reasons, emulator suites, excluded-five suites).

    Pure: `suites` is target->files, `handlers_of(path)` the keyword set or None,
    `since` the HOURS since the last full green (None = unknown), `own` the
    suites' own scripts for the keyword match (default: `suites`), `layout` the
    RAM-address moves (layout_moves())."""
    own = suites if own is None else own
    reasons, pick = [], set()
    disk_moved = any(f.startswith("disk/") for f in changed if f in GENERATED)
    changed = [f for f in changed if f not in GENERATED]
    rom = [f for f in changed if f.startswith(ROM_TREES)]
    shared = [f for f in changed if f in SHARED
              or any(f.startswith(s) for s in SHARED if s.endswith("/"))]
    code = [f for f in changed if f.endswith(".py") or f.endswith(".tcl")]
    data = [f for f in changed if f.endswith(DATA_EXT)]
    if handoff:
        reasons.append("--handoff: every hand-off runs the full battery")
    if shared:
        reasons.append("the gate harness changed: " + " ".join(shared))
    if layout:
        reasons.append("RAM addresses added or moved: " + " ".join(layout[:8])
                       + (f" (+{len(layout) - 8})" if len(layout) > 8 else ""))
    isr = [f for f in changed if f.startswith("cbios-repack/") and f.endswith(".patch")
           and INTERRUPT_PATH.search(read(f) if read else _text(f))]
    if isr:
        reasons.append("a C-BIOS patch on the interrupt path (D-ISRPLAN): " + " ".join(isr))
    kws, unknown = set(), []
    for f in rom:
        if f.endswith(".asm"):
            h = handlers_of(f)
            if h is None and f.startswith(("sub/", "sub2/")):
                h = tenant_keywords(f, read)     # D-PICKPLAY: through the tenant index
            if h is None:
                unknown.append(f)        # ⏱ SCOPED with the canary since 2026-10-13
            else:
                kws |= h
        else:
            unknown.append(f)
    if not reasons and (rom or code) and (since is None or since >= DAILY_HOURS):
        reasons.append("the once-a-day rule: "
                       + ("no full green on record" if since is None
                          else f"{since:.0f} h since the last full green"))
    if reasons:
        return "FULL", reasons, sorted(suites), sorted(
            EXCLUDED5 if (rom or shared) else ())
    if not rom and not code and not data and not disk_moved:
        return "STATIC", ["no ROM, probe or tool change"], [], []
    if disk_moved:
        pick |= set(DISK_CANARY)
        reasons.append("disk.rom rebuilt against a regenerated ABI: the disk canary")
    for t, files in suites.items():
        hit = [f for f in code if f in files]
        if hit:
            pick.add(t)
        if kws and any(mentions(own.get(t, ()), k, read) for k in kws):
            pick.add(t)
        for f in data:   # D-PLANDATA
            if any(f.startswith(d) and r in own.get(t, ()) for d, r in LADDERS):
                pick.add(t)
            elif any(f in (read(g) if read else _text(g)) for g in files):
                pick.add(t)
    if any(f.startswith("tape/") for f in rom):
        tp = sorted(t for t in suites if t.startswith(TAPE_SUITES))
        pick |= set(tp)
        reasons.append("tape module change: its suites (" + " ".join(tp) + ")")
    if rom:
        pick |= set(c for c in CANARY if c in suites)
        if kws:
            reasons.append("ROM change in handler(s): " + " ".join(sorted(kws)))
        if unknown:
            reasons.append("ROM change with no enclosing ex_ handler (canary only, "
                           "the daily FULL backs it): " + " ".join(unknown))
    if code:
        reasons.append("probe/tool change: " + " ".join(code))
    if data:
        reasons.append("program (data) change: " + " ".join(data))
    emu = sorted(t for t in pick if t not in EXCLUDED5)
    x5 = sorted(t for t in pick if t in EXCLUDED5)
    return "SCOPED", reasons, emu, x5


def selftest():
    ok = True

    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'}  {name}")
        ok = ok and cond
    files = {"width-acceptance": {"probes/basic/basic_probe_width.py", "probes/lib/omsx_repl.py"},
             "math-acceptance": {"probes/basic/basic_probe_math.py", "probes/lib/helper.py"},
             "error-acceptance": {"probes/basic/basic_probe_error.py"},
             "diskbasic-acceptance": {"probes/disk/diskbasic_acceptance.py"}}
    text = {"probes/basic/basic_probe_width.py": 'rows = ["WIDTH 37"]',
            "probes/basic/basic_probe_math.py": "SQR(4) and COLOR in a comment",
            "probes/basic/basic_probe_error.py": "ERROR 7",
            "probes/disk/diskbasic_acceptance.py": "FILES"}
    rd = lambda p: text.get(p, "")
    h_width = lambda f: {"WIDTH"}
    m, r, e, x = plan(["TODO.md", "docs/a.md"], files, h_width, 0, read=rd)
    arm("P1 docs-only -> STATIC, no emulator suite", m == "STATIC" and e == [])
    m, r, e, x = plan(["TODO.md", "todo/open/D-X.md", "todo/done/D-Y.md"], files, h_width, 0, read=rd)
    arm("P1b one-file-per-item: the skeleton + todo/open/*.md + todo/done/*.md -> STATIC, "
        "no emulator suite, like TODO.md", m == "STATIC" and e == [] and x == [])
    m, r, e, x = plan(["todo/open/D-X.md"], files, h_width, 99.0, read=rd)
    arm("P1c an item file alone never triggers the daily FULL by itself", m == "STATIC")
    arm("P-SPECLIVE an item-file change reads nothing spec-live reads",
        spec_live_inputs(["todo/open/D-X.md", "todo/done/D-Y.md"]) == [])
    arm("P-SPECLIVE a TODO / concept-page change reads nothing spec-live reads",
        spec_live_inputs(["TODO.md", "docs/concepts/disk.md", "docs/tier-status.md"]) == [])
    arm("P-SPECLIVE NEGATIVE: a spec page, a rules module, a run file or its tool does",
        all(spec_live_inputs([f]) for f in ("docs/disk/DSKIO.md", "docs/bdos/CONIN.md", "docs/bios/CHPUT.md",
                                             "probes/bios/spec/xbcon_rules.py", "scratchpad/XBCON1_run1.out",
                                             "tools/spec_rules.py", "tools/spec_live.py",
                                             "docs/keywords/RND.md", "probes/basic/spec/krnd.py")))
    # ⏱ A1: spec-live's scope. The NEGATIVES are the safety: an input nobody claims, and a ROM change, run ALL.
    sc = spec_live_scope(["docs/bios/CHPUT.md"])
    arm("P-SLSCOPE a page change re-runs that page's module only",
        sc == ["probes/bios/spec/chput_rules.py"])
    sc = spec_live_scope(["probes/basic/spec/kdim.py"])
    arm("P-SLSCOPE a keyword probe change re-runs the module(s) importing it, and only those",
        bool(sc) and all("spec/" in m for m in sc) and any("dim" in m for m in sc) and len(sc) < 20)
    sc = spec_live_scope(["scratchpad/KDM_run1.out"])
    arm("P-SLSCOPE a run file re-runs every page that READS it (evaluate's record, not a regex)",
        bool(sc) and "probes/basic/spec/dim_rules.py" in sc)
    arm("P-SLSCOPE NEGATIVE: a spec tool change runs every page (nobody claims it)",
        spec_live_scope(["tools/spec_live.py"]) is None)
    arm("P-SLSCOPE NEGATIVE: a ROM change runs every page",
        spec_live_scope(["docs/bios/CHPUT.md", "basic/interp.asm"]) is None)
    arm("P-SLSCOPE a docs-only change runs no page", spec_live_scope(["TODO.md", "docs/concepts/x.md"]) == [])
    arm("P-LASTGREENPATH the full-green record's path has no `..` step (it does not "
        "resolve in a freshly cleaned worktree, where gate_logs does not exist yet)",
        ".." not in os.path.normpath(run_gates.LAST_GREEN).split(os.sep)
        and ".." not in run_gates.LAST_GREEN.split(os.sep))
    m, r, e, x = plan(["probes/lib/omsx_repl.py"], files, h_width, 0, read=rd)
    arm("P2 NEGATIVE: the harness is shared -> FULL", m == "FULL")
    tfiles = dict(files, **{"tapebios-acceptance": {"probes/bios/x.py"},
                            "lstout-acceptance": {"probes/disk/y.py"}})
    m, r, e, x = plan(["tape/tape.asm"], tfiles, lambda f: None, 0, read=rd)
    arm("P-TAPEPLAN a tape/ change is a ROM change: SCOPED with the tape suites and the canary",
        m == "SCOPED" and "tapebios-acceptance" in e and "lstout-acceptance" in e
        and "error-acceptance" in e)
    m, r, e, x = plan(["cbios-repack/x.patch"], tfiles, lambda f: None, 0, read=rd)
    arm("P-TAPEPLAN a cbios-repack/ patch is a ROM change (the canary), not STATIC -- and "
        "NEGATIVE: it does not drag the tape suites in",
        m == "SCOPED" and "error-acceptance" in e and "tapebios-acceptance" not in e)
    rdi = lambda p: dict(text, **{"cbios-repack/isr.patch": "@@ -2301 +2301 @@ keyint:\n+ ld a,$0F"}).get(p, "")
    m, r, e, x = plan(["cbios-repack/isr.patch"], tfiles, lambda f: None, 0, read=rdi)
    arm("P-ISRPLAN a cbios-repack/ patch on the interrupt path (keyint) -> FULL with the five "
        "excluded suites", m == "FULL" and x == sorted(EXCLUDED5)
        and any("D-ISRPLAN" in w for w in r))
    m, r, e, x = plan(["cbios-repack/x.patch"], tfiles, lambda f: None, 0, read=rdi)
    arm("P-ISRPLAN NEGATIVE: a patch off the interrupt path stays SCOPED", m == "SCOPED")
    m, r, e, x = plan(["basic/screen.asm"], files, h_width, 0, read=rd)
    arm("P3 a WIDTH-handler change -> SCOPED: the WIDTH suite + the canary, "
        "not math", m == "SCOPED" and "width-acceptance" in e
        and "error-acceptance" in e and "math-acceptance" not in e)
    m, r, e, x = plan(["basic/screen.asm"], files, lambda f: None, 0, read=rd)
    arm("P4 an asm change outside any ex_ handler -> SCOPED with the canary "
        "(⏱ 2026-10-13: was FULL; the daily FULL backs it)",
        m == "SCOPED" and "error-acceptance" in e and "math-acceptance" not in e)
    m, r, e, x = plan(["basic/interp.asm"], files, lambda f: None, 0, read=rd)
    arm("P4b interpreter shared code with no RAM move -> SCOPED (⏱ was FULL)",
        m == "SCOPED")
    m, r, e, x = plan(["basic/sysvars.inc"], files, lambda f: None, 0, read=rd,
                      layout=["FSECTOR_BUF"])
    arm("P4c NEGATIVE: a RAM-address move -> FULL with the five excluded suites",
        m == "FULL" and x == sorted(EXCLUDED5))
    _diff = ("--- a/basic/sysvars.inc\n+++ b/basic/sysvars.inc\n"
             "-FSECTOR_BUF     equ     $E5C0   ; buf\n+FSECTOR_BUF     equ     $E36A   ; buf\n"
             "-GFX_DFCAP       equ     8\n+GFX_DFCAP       equ     9\n"
             "-ISRCH_B         equ     ISRCH_A + 2 ; $E3E3\n+ISRCH_B         equ     ISRCH_A + 2 ; $E7E3\n"
             "+NEW_CELL        equ     $EB46   ; new (2)\n-OLD_CELL        equ     $EB2F   ; gone\n")
    _vals = {"FSECTOR_BUF": 0xE36A, "GFX_DFCAP": 9, "NEW_CELL": 0xEB46}.get
    arm("P15 layout_moves: a changed RAM literal and an ADDED cell are moves; a "
        "constant, a comment-only edit and a REMOVED cell are not",
        layout_moves(_diff, _vals, lambda n: set()) == ["FSECTOR_BUF", "NEW_CELL"])
    _adiff = ("--- a/disk/equates.inc\n+++ b/disk/equates.inc\n"
              "+CNSDFG          equ     $F3DE   ; alias\n+NEW_CELL        equ     $EB46   ; new\n"
              "+MOVED          equ     $EB48   ; base has $EB40\n")
    _abase = {"CNSDFG": {0xF3DE}, "MOVED": {0xEB40}}
    arm("P15b layout_moves: an ADDED name the base defines with the SAME number elsewhere is an alias, no move; a "
        "different number or a name new to the base still is",
        layout_moves(_adiff, {"CNSDFG": 0xF3DE, "NEW_CELL": 0xEB46, "MOVED": 0xEB48}.get,
                     lambda n: _abase.get(n, set())) == ["MOVED", "NEW_CELL"])
    m, r, e, x = plan(["probes/lib/helper.py"], files, h_width, 0, read=rd)
    arm("P5 a probes/lib file is shared even when only one suite imports it",
        m == "FULL")
    m, r, e, x = plan(["probes/basic/basic_probe_math.py"], files, h_width, 0, read=rd)
    arm("P6 a probe change selects ITS suite and not an unrelated one",
        m == "SCOPED" and e == ["math-acceptance"])
    m, r, e, x = plan(["basic/screen.asm"], files, h_width, float(DAILY_HOURS), read=rd)
    arm("P7 NEGATIVE: 24 h since the last full green -> FULL", m == "FULL")
    m, r, e, x = plan(["basic/screen.asm"], files, h_width, DAILY_HOURS - 0.5, read=rd)
    arm("P7b 23.5 h since the last full green -> still SCOPED", m == "SCOPED")
    m, r, e, x = plan(["TODO.md"], files, h_width, 99.0, read=rd)
    arm("P7c a docs-only change never triggers the daily FULL by itself", m == "STATIC")
    # D-PLANDATA: a program a suite runs is an input
    fl = dict(files, **{"programs-acceptance": {"probes/programs/run_programs.py"},
                        "catcopy-acceptance": {"probes/basic/basic_probe_catcopy.py",
                                               "probes/programs/run_programs.py"}})
    ow = dict(files, **{"programs-acceptance": {"probes/programs/run_programs.py"},
                        "catcopy-acceptance": {"probes/basic/basic_probe_catcopy.py"}})
    tx = dict(text, **{"probes/basic/basic_probe_catcopy.py": '"scratchpad/catcopy_temp.bas"'})
    rdx = lambda p: tx.get(p, "")
    m, r, e, x = plan(["probes/programs/L9_new.bas"], fl, h_width, 0, read=rdx, own=ow)
    arm("P16 a new ladder program -> SCOPED with programs-acceptance only (the "
        "catcopy probe IMPORTS the runner but does not run the ladder)",
        m == "SCOPED" and e == ["programs-acceptance"])
    # D-PICKPLAY: a sub-ROM tenant file reaches its keyword through the index
    arm("P18 sub/playparse.asm -> PLAY (index row + ex_play's use of the index)",
        tenant_keywords("sub/playparse.asm") == {"PLAY"})
    arm("P18b sub/fp_sin.asm -> SIN among the math words (one hop through "
        "mathwrap's mw_sin; a TOKEN dispatch row, not an ex_ handler)",
        "SIN" in (tenant_keywords("sub/fp_sin.asm") or set()))
    arm("P18c NEGATIVE: the string heap (no ex_ / token use of its index) stays "
        "unknown -> the canary, as before",
        tenant_keywords("sub/strheap.asm") is None)
    fs = dict(fl, **{"sessions-acceptance": {"probes/programs/run_sessions.py",
                                             "probes/programs/run_programs.py"}})
    os_ = dict(ow, **{"sessions-acceptance": {"probes/programs/run_sessions.py"}})
    m, r, e, x = plan(["probes/sessions/S9_new.ses"], fs, h_width, 0, read=rdx, own=os_)
    arm("P16d a new typed session -> SCOPED with sessions-acceptance only (it IMPORTS "
        "the ladder runner but is not the ladder)",
        m == "SCOPED" and e == ["sessions-acceptance"])
    m, r, e, x = plan(["scratchpad/catcopy_temp.bas"], fl, h_width, 0, read=rdx, own=ow)
    arm("P16b a .bas a probe names by path -> that suite",
        m == "SCOPED" and e == ["catcopy-acceptance"])
    m, r, e, x = plan(["scratchpad/kwsweep-rig-carry.json"], fl, h_width, 0, read=rdx, own=ow)
    arm("P16c NEGATIVE: a non-.bas data file plans nothing (STATIC)", m == "STATIC")
    m, r, e, x = plan(["basic/screen.asm"], files, h_width, None, read=rd)
    arm("P8 NEGATIVE: no full green on record -> FULL, never 'assume recent'",
        m == "FULL")
    sw = dict(files, kwsweep={"probes/basic/basic_probe_kwsweep.py"},
              kwtime={"probes/basic/basic_probe_kwtime.py"},
              kwram={"probes/basic/basic_probe_kwram.py"})
    m, r, e, x = plan(["basic/screen.asm"], sw, h_width, 0, read=rd)
    arm("P-STATICEMU a handler-local ROM change schedules kwsweep -- and NOT "
        "kwtime / kwram (⏱ daily since 2026-10-13)",
        m == "SCOPED" and "kwsweep" in e and not {"kwtime", "kwram"} & set(e))
    m, r, e, x = plan(["TODO.md", "docs/a.md"], sw, h_width, 0, read=rd)
    arm("P-STATICEMU NEGATIVE: a docs-only plan schedules NO emulator unit, sweeps "
        "included", m == "STATIC" and e == [])
    m, r, e, x = plan(["probes/basic/basic_probe_math.py"], sw, h_width, 0, read=rd)
    arm("P-STATICEMU a probe-only change does not drag the sweeps in",
        m == "SCOPED" and e == ["math-acceptance"])
    m, r, e, x = plan(["TODO.md"], files, h_width, 0, handoff=True, read=rd)
    arm("P9 --handoff forces FULL even on docs", m == "FULL")
    arm("P10 the handler walk: a local label inside ex_width belongs to WIDTH",
        changed_handlers("x.asm", "ex_width:\n  nop\nwid_bound:\n  cp b\n", [(4, 1)])
        == {"WIDTH"})
    arm("P11 NEGATIVE: a line above every ex_ label has no handler -> None",
        changed_handlers("x.asm", "helper:\n  nop\nex_cls:\n  ret\n", [(2, 1)]) is None)
    _src = {"a.py": "import b", "b.py": "from c import x", "c.py": "", "d.py": ""}
    _res = {"b": "b.py", "c": "c.py", "d": "d.py"}.get
    arm("P12 the closure follows imports TRANSITIVELY (a -> b -> c) and adds "
        "nothing unimported (NEGATIVE: d)",
        closure("a.py", read=lambda p: _src.get(p, ""), resolve=_res)
        == {"a.py", "b.py", "c.py"})
    _src2 = {"w.py": 'CHILD = os.path.join(HERE, "kid.py")\nimport os',
             "kid.py": "", "other.py": ""}
    _res2 = {"kid": "kid.py", "other": "other.py"}.get
    arm("P12b a child run BY PATH (a quoted `kid.py`) is in the closure "
        "(D-PLANCHILD); NEGATIVE: an unnamed module is not",
        closure("w.py", read=lambda p: _src2.get(p, ""), resolve=_res2)
        == {"w.py", "kid.py"})
    _own = {t: {f for f in fs if not f.startswith("probes/lib/")} for t, fs in files.items()}
    text["probes/lib/omsx_repl.py"] = "a comment naming WIDTH"
    files["math-acceptance"] |= {"probes/lib/omsx_repl.py"}
    m, r, e, x = plan(["basic/screen.asm"], files, h_width, 0, read=rd, own=_own)
    arm("P14 NEGATIVE: a keyword named only in a SHARED LIBRARY's comment does not "
        "select the suite (the 81-of-90 fault)", m == "SCOPED"
        and "width-acceptance" in e and "math-acceptance" not in e)
    m, r, e, x = plan(["basic/screen.asm", "disk/basic-resident-abi.inc",
                       "zerobas-main-eu.bps", "tools/kwforms.py"], files, h_width, 1, read=rd)
    arm("P13 D-WIDTHKEEP's real shape (a handler + the regenerated ABI + patches) "
        "is SCOPED with the disk canary, not FULL",
        m == "SCOPED" and "width-acceptance" in e and set(DISK_CANARY) <= set(x))
    cite = ("--- a/x.py\n+++ b/x.py\n@@ -3 +3 @@\n-# see TODO.md:12236 (T-1)\n"   # NOT-A-CITATION
            "+# see TODO.md:12238 (T-1)\n")   # NOT-A-CITATION
    arm("P17 a probe whose diff only renumbers TODO.md citations is NOT a change",
        citation_only(cite))
    arm("P17b NEGATIVE: a real line change beside a citation renumber IS a change",
        not citation_only(cite + "@@ -9 +9 @@\n-x = 1\n+x = 2\n"))
    arm("P17c NEGATIVE: an empty diff is not 'citation only' (nothing to drop)",
        not citation_only(""))
    icite = ("--- a/x.py\n+++ b/x.py\n@@ -3 +3 @@\n-# see todo/open/D-X.md:12 (T-1)\n"
             "+# see todo/open/D-X.md:14 (T-1)\n")
    arm("P17d an item-file citation renumber (todo/open/<id>.md:<n>) is NOT a change",
        citation_only(icite))
    arm("P17e NEGATIVE: repointing a citation at a DIFFERENT item file IS a change",
        not citation_only(icite.replace("+# see todo/open/D-X.md", "+# see todo/done/D-Z.md")))
    _mk = "A := 1\nDISK_PARTS := a.asm \\\n  b.inc\nall:\n\tpasmo x\n"
    arm("P18 a Makefile that only changes a part list's MEMBERSHIP is those files, not the harness",
        parts_only_delta(_mk, _mk.replace("  b.inc", "  b.inc c.asm")) == {"c.asm"}
        and parts_only_delta(_mk, _mk.replace("a.asm \\\n  b.inc", "a.asm b.inc")) == set())
    arm("P18 NEGATIVE: a recipe or another variable changed keeps the Makefile (FULL)",
        parts_only_delta(_mk, _mk.replace("pasmo x", "pasmo y")) is None
        and parts_only_delta(_mk, _mk.replace("A := 1", "A := 2")) is None)
    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 2


def main(argv):
    if "--selftest" in argv:
        return selftest()
    handoff = "--handoff" in argv
    changed = drop_parts_only_makefile(drop_citation_only(changed_files()))
    targets = list(run_gates.EMULATOR) + list(EXCLUDED5)
    suites, own = suite_files(targets)
    since = hours_since_full()
    layout = layout_moves()
    mode, reasons, emu, x5 = plan(changed, suites, changed_handlers, since, handoff,
                                  own=own, layout=layout)
    print(f"GATE TIER: {mode}")
    for r in reasons:
        print(f"  why: {r}")
    if mode == "STATIC":
        # D-GATEKNIFESKIP (2): the raw change list, NOT the citation-dropped one -- gate_wt's proof drops nothing
        raw = changed_files()

        def _read(p):
            q = subprocess.run(["git", "-C", ROOT, "show", f"{BASE}:{p}"], capture_output=True, text=True)
            return (_text(p) if os.path.exists(os.path.join(ROOT, p)) else "") + (q.stdout if q.returncode == 0 else "")
        bad = docs_tier.refusals(raw, _read)
        if not bad:
            print(f"  DOCS tier available: all {len(raw)} path(s) are prose -- `python3 tools/gate_wt.py --tier docs` "
                  f"runs only the prose readers ({len(docs_tier.DOCS_UNITS)} units)")
        else:
            print(f"  DOCS tier not available: {bad[0][0]} ({bad[0][1]})"
                  + (f" and {len(bad) - 1} more" if len(bad) > 1 else ""))
    print(f"  hours since the last full green: "
          f"{'unknown' if since is None else f'{since:.1f}'} (full once a day, "
          f"at every hand-off, and on a RAM-address move)")
    # ⏱ (Joost 2026-10-31) kwtime / kwram left every battery: say when they are due.
    import time
    ages = []
    for p in ("kwtime.json", "kwram.json"):
        try:
            ages.append((time.time() - os.path.getmtime(
                os.path.join(ROOT, run_gates.SLOW_PIN_KEEP, p))) / 3600)
        except OSError:
            ages.append(None)
    try:
        dh = (time.time() - os.path.getmtime(os.path.join(
            ROOT, run_gates.SLOW_PIN_KEEP, run_gates.DAILY_STAMP))) / 3600
    except OSError:
        dh = None
    if dh is None or dh >= DAILY_HOURS:
        print(f"  ⏱ the {len(run_gates.DAILY_SUITES)} daily suites are due (last green "
              + ("never" if dh is None else f"{dh:.0f} h ago")
              + "): run `make gates-sweeps` ALONE, not beside a battery")
    if any(h is None or h >= DAILY_HOURS for h in ages):
        print("  ⏱ kwtime / kwram are due (last measured "
              + ", ".join("never" if h is None else f"{h:.0f} h ago" for h in ages)
              + "): run `make gates-sweeps` ALONE, not beside a battery")
    if mode == "SCOPED":
        print(f"  emulator suites ({len(emu)}): {' '.join(emu) or '-'}")
    if x5:
        print(f"  excluded-five suites: {' '.join(x5)}")
    if "--run" not in argv:
        return 0
    # ⚠️ LIST LITERALS, NOT A `cmd` VARIABLE: `preflight-check` cannot prove a
    # variable argv is not an openMSX launch, and caught this file's first cut.
    # ⏱ A1 (2026-11-25): below FULL, spec-live runs only the pages a change can move (spec_live_scope); FULL runs all
    scope = None if mode == "FULL" else spec_live_scope(changed)
    env = dict(os.environ)
    noslive = []
    if scope == []:
        print("  spec-live left out: no spec page, rules module, probe, run file or spec tool changed "
              "(D-STATICSLOW (3))")
        noslive = ["spec-live"]
    elif scope:
        print(f"  spec-live scoped to {len(scope)} page(s) (A1): " + " ".join(os.path.basename(m) for m in scope))
        env["SPEC_LIVE_MODS"] = " ".join(scope)
    if mode == "STATIC" and noslive:
        rc = subprocess.run(["python3", "tools/run_gates.py", "--static", "--skip-proven", "--exclude", "spec-live"],
                            cwd=ROOT, env=env).returncode
    elif mode == "STATIC":
        rc = subprocess.run(["python3", "tools/run_gates.py", "--static", "--skip-proven"],
                            cwd=ROOT, env=env).returncode
    elif mode == "FULL":
        rc = subprocess.run(["python3", "tools/run_gates.py", "--full"],
                            cwd=ROOT).returncode
    else:
        skip = ",".join([t for t in run_gates.EMULATOR if t not in emu] + noslive)
        keep = ",".join(t for t in emu if t in run_gates.DAILY_SUITES)
        rc = subprocess.run(["python3", "tools/run_gates.py", "--full", "--skip-proven",
                             "--exclude", skip, "--keep", keep], cwd=ROOT, env=env).returncode
    for t in x5:
        _t0 = time.time()       # ⏱ W11 (2026-11-26): the excluded-five run serially after FULL -- now timed
        # 🔴 (2026-11-26) REFS MODE HERE TOO. run_gates sets ZEROBAS_REFCACHE=refs in ITS process; these run from
        # this one, where the default mode SERVES ZEROBAS READINGS from the store -- input-devices "passed" 50 cases
        # in 0 s on replayed zerobas screens. A suite here must measure the ROM it gates.
        r = subprocess.run(["make", t], cwd=ROOT, capture_output=True, text=True,
                           env=dict(os.environ, ZEROBAS_REFCACHE=os.environ.get("ZEROBAS_REFCACHE") or "refs"))
        print(f"{t} exit={r.returncode} {time.time() - _t0:.0f}s")
        # 🔴 D-X5LOG (2026-09-30): a failing suite's output used to be DROPPED.
        # bdos-acceptance exited 2 in a FULL run and was 12/12 green alone, and
        # the failing run had left nothing to read -- "read the log before
        # believing any red" had no log. Keep it whenever the exit is non-zero.
        if r.returncode:
            log = os.path.join(probe_tmp.ROOT, "gate_flakes", f"x5-{t}.log")
            os.makedirs(os.path.dirname(log), exist_ok=True)
            with open(log, "w", encoding="utf-8") as fh:
                fh.write(r.stdout + r.stderr)
            print(f"  log kept: {log}")
        rc = rc or r.returncode
    print(f"GATE TIER RAN: {mode}" + (f" ({len(emu)} emulator suites)"
                                      if mode == "SCOPED" else ""))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
