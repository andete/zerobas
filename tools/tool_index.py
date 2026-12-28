#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""tool_index -- docs/tools.md: every top-level tools/*.py and probes/lib module, one line each, with who uses it.

    python3 tools/tool_index.py --write      -- write docs/tools.md
    python3 tools/tool_index.py --check      -- fail when the page is stale or a tool has no usable description
    python3 tools/tool_index.py --selftest

A tool's description is the first sentence of its module docstring, without a leading "name --" or item-ID prefix;
it must exist and be at most DESC_MAX characters. Who runs a tool is read from code only, never from prose:
  - make: the Makefile targets whose rule (target line or recipe) names tools/<tool>.py;
  - callers: the tracked Python files under tools/ and probes/ that import the tool or carry a string literal that is
    a path to <tool>.py, plus the git hooks that name it; files under tests/ are listed as "tested by" and do not
    count as running the tool.
Each tool goes in the first group that claims it: gate units (a make target that one of the runs executes: the
static tier of tools/run_gates.py, the suites of ci.yml and tests/local-suites.txt, or the pre-commit hook), build
and other make targets, helpers (called only by other code), by hand (nothing runs it).
"""
import ast
import os
import warnings
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = "docs/tools.md"
DESC_MAX = 160
SHOW = 4                    # targets / callers listed per row before "+N more"

GROUPS = [("gates", "Gate units", "Run by a gate unit (a make target in the static tier, in ci.yml or in "
                                  "tests/local-suites.txt) or by the pre-commit hook."),
          ("make", "Build and other make targets", "Run by a make target that is not a gate unit."),
          ("helper", "Helpers", "Imported or run only by other tools, probes or tests."),
          ("hand", "By hand", "Nothing in the tree runs these; the usage is in each tool's docstring.")]


def tracked(*pathspec):
    r = subprocess.run(["git", "ls-files", "--", *pathspec], cwd=ROOT, capture_output=True, text=True, check=True)
    return [p for p in r.stdout.split("\n") if p]


def tools():
    return sorted(p for p in tracked("tools/*.py") if p.count("/") == 1)


def libs():
    return sorted(p for p in tracked("probes/lib/*.py") if p.count("/") == 2)


def description(src, name):
    """The docstring's first sentence, prefix stripped; None when there is no docstring."""
    try:
        doc = ast.get_docstring(ast.parse(src))
    except SyntaxError:
        return None
    if not doc or not doc.strip():
        return None
    para = re.sub(r"\s+", " ", doc.strip().split("\n\n")[0])
    para = re.sub(r"^(tools/)?" + re.escape(name) + r"(\.py)?\s*(--|—|:)\s*", "", para)
    para = re.sub(r"^D-[A-Z0-9]+(-[A-Z0-9]+)*( gate| FUNDING| RAM HUNT)?\s*(--|—|:)\s*", "", para)
    m = re.match(r"(.+?(?<!\be\.g)(?<!\bi\.e)[.!?])(\s|$)", para)
    s = (m.group(1) if m else para).strip()
    return s[:1].upper() + s[1:] if s else None


def make_rules(text):
    """{target: rule text (target line + recipe)}, continuation lines joined."""
    rules, cur = {}, None
    for ln in text.replace("\\\n", " ").split("\n"):
        if ln.startswith("\t"):
            if cur:
                for t in cur:
                    rules[t] += "\n" + ln
            continue
        m = re.match(r"^([^\s#=:][^=:]*?)\s*::?(?!=)(.*)$", ln)
        if m and not ln.startswith((".PHONY", "export ", "ifeq", "ifneq", "define")):
            cur = m.group(1).split()
            for t in cur:
                rules[t] = rules.get(t, "") + "\n" + ln
        elif ln.strip() and not ln.startswith("#"):
            cur = None
    return rules


def literals_and_imports(src):
    """(imported module names, string constants other than docstrings) of one Python source."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(src)
    except SyntaxError:
        return set(), []
    docs = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body \
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            docs.add(id(n.body[0].value))
    mods, strs = set(), []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            mods.add(n.module.split(".")[0])
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
            strs.append(n.value)
    return mods, strs


def survey(read=None):
    """{tool path: {"desc", "make": [targets], "callers": [paths]}} for every top-level tools/*.py."""
    read = read or (lambda p: open(os.path.join(ROOT, p), encoding="utf-8", errors="replace").read())
    names = tools() + libs()
    rules = make_rules(read("Makefile"))
    code = [p for p in tracked("tools", "probes", "tests") if p.endswith(".py")]
    parsed = {p: literals_and_imports(read(p)) for p in code}
    hooks = {p: read(p) for p in tracked("tools/git-hooks")}
    out = {}
    for p in names:
        stem = os.path.basename(p)[:-3]
        lit = re.compile(r"^(.*/)?" + re.escape(stem) + r"\.py$")       # the whole literal is a path to the tool
        mk = sorted(t for t, r in rules.items() if re.search(r"(?<![\w/])" + re.escape(p) + r"\b", r))
        callers = sorted(q for q, (mods, strs) in parsed.items()
                         if q != p and (stem in mods or any(lit.search(s) for s in strs)))
        callers += sorted(h for h, s in hooks.items() if re.search(r"(?<![\w/])" + re.escape(p) + r"\b", s))
        out[p] = {"desc": description(read(p), stem), "make": mk,
                  "callers": [c for c in callers if not c.startswith("tests/")],
                  "tests": [c for c in callers if c.startswith("tests/")]}
    return out


def gate_units():
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import local_run
    return local_run.all_units()


def group(row, gates):
    if any(t in gates or re.match(r"gates(-|$)", t) for t in row["make"]) or any(c.startswith("tools/git-hooks/") or c in HOOK_TOOLS for c in row["callers"]):
        return "gates"
    if row["make"]:
        return "make"
    return "helper" if row["callers"] else "hand"


# the pre-commit hook runs these; a tool they call runs at every commit too
HOOK_TOOLS = ("tools/precommit_bookkeeping.py", "tools/precommit_generated.py")


def problems(rows):
    bad = []
    for p, r in rows.items():
        if not r["desc"]:
            bad.append(f"{p}: no module docstring, so no description")
        elif len(r["desc"]) > DESC_MAX:
            bad.append(f"{p}: the docstring's first sentence is {len(r['desc'])} characters (at most {DESC_MAX}); "
                       "start it with a one-line summary")
    return bad


def _few(xs, strip=""):
    xs = [x[len(strip):] if strip and x.startswith(strip) else x for x in xs]
    more = f" +{len(xs) - SHOW} more" if len(xs) > SHOW else ""
    return ", ".join(f"`{x}`" for x in xs[:SHOW]) + more


def _uses(r):
    """'imported by N files: dir n, ...' for a library module."""
    users = r["callers"] + r.get("tests", [])
    per = {}
    for u in users:
        d = os.path.dirname(u)
        per[d] = per.get(d, 0) + 1
    top = sorted(per.items(), key=lambda kv: (-kv[1], kv[0]))
    return (f"imported by {len(users)} file{'s' if len(users) != 1 else ''}: " + ", ".join(f"{d} {n}" for d, n in top[:SHOW])
            + (f" +{len(top) - SHOW} more directories" if len(top) > SHOW else "")) if users else "imported by nothing"


def render(rows, gates):
    lib = {p: r for p, r in rows.items() if p.startswith("probes/lib/")}
    rows = {p: r for p, r in rows.items() if p not in lib}
    by = {g: [] for g, _, _ in GROUPS}
    for p, r in rows.items():
        by[group(r, gates)].append((p, r))
    out = ["# Tools", "",
           "<!-- GENERATED by tools/tool_index.py --write from the tools' docstrings, the Makefile and the code that "
           "calls them; do not edit. -->", "",
           f"{len(rows)} top-level scripts in `tools/` and {len(lib)} modules in `probes/lib/`. Each line: the file, "
           "the first sentence of its docstring, "
           "then who runs it -- `make` targets, and the files that call it (from code, never from prose). "
           "Run a tool with `--help` or read its docstring for its options.", ""]
    for g, title, blurb in GROUPS:
        out += [f"## {title} ({len(by[g])})", "", blurb, ""]
        for p, r in by[g]:
            how = []
            if r["make"]:
                how.append("make " + _few(r["make"]))
            if r["callers"]:
                how.append("called by " + _few(r["callers"]))
            if r.get("tests"):
                how.append("tested by " + _few(r["tests"]))
            out.append(f"- [{os.path.basename(p)}](../{p}) -- {r['desc'] or '(no description)'}"
                       + (f" *{'; '.join(how)}*" if how else ""))
        out.append("")
    out += [f"## Probe library ({len(lib)})", "",
            "The shared modules in `probes/lib/`. A new probe or knife imports these instead of repeating their "
            "setup; each line says how many files in tools/, probes/ and tests/ import it.", ""]
    for p, r in lib.items():
        how = ("make " + _few(r["make"]) + "; ") if r["make"] else ""
        out.append(f"- [{os.path.basename(p)}](../{p}) -- {r['desc'] or '(no description)'} *{how}{_uses(r)}*")
    out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def selftest():
    fails = []

    def arm(name, ok):
        print(("PASS " if ok else "FAIL ") + name)
        if not ok:
            fails.append(name)

    arm("S1 prefix 'name -- ' is stripped", description('"""foo -- does a thing. More."""', "foo") == "Does a thing.")
    arm("S2 an item-ID prefix is stripped", description('"""D-ABC gate — every row. x"""', "foo") == "Every row.")
    arm("S3 no docstring -> None", description("x = 1\n", "foo") is None)
    arm("S4 only the first paragraph's first sentence",
        description('"""One line\ncontinued. Second.\n\nPara two."""', "f") == "One line continued.")
    arm("S5 an overlong sentence is refused", bool(problems({"t/x.py": {"desc": "a" * (DESC_MAX + 1)}})))
    arm("S6 NEGATIVE: a sentence of exactly DESC_MAX passes", not problems({"t/x.py": {"desc": "a" * DESC_MAX}}))
    arm("S7 a missing description is refused", bool(problems({"t/x.py": {"desc": None}})))
    r = make_rules("a b: tools/x.py\n\tpython3 tools/y.py \\\n\t  --z\nV = 1\nc:\n\techo\n")
    arm("S8 recipe lines belong to every target of the rule", "tools/y.py" in r["a"] and "tools/y.py" in r["b"])
    arm("S9 NEGATIVE: a later rule does not inherit the recipe", "tools/y.py" not in r["c"])
    mods, strs = literals_and_imports('"""see tools/q.py"""\nimport p\nfrom r import s\nx = ["tools/t.py"]\n')
    arm("S10 imports and literals are read, the docstring is not", mods == {"p", "r"} and strs == ["tools/t.py"])
    g = {"u-check"}
    arm("S11 a gate target wins over a build target",
        group({"make": ["build/x", "u-check"], "callers": []}, g) == "gates")
    arm("S12 a tool the hook's tools call is a gate tool",
        group({"make": [], "callers": ["tools/precommit_generated.py"]}, g) == "gates")
    arm("S13 nothing runs it -> by hand", group({"make": [], "callers": []}, g) == "hand")
    arm("S14 NEGATIVE: called only by a tool -> helper", group({"make": [], "callers": ["tools/a.py"]}, g) == "helper")
    arm("S15 a library row counts its importers by directory",
        _uses({"callers": ["probes/basic/a.py", "probes/basic/b.py", "tools/c.py"], "tests": []})
        == "imported by 3 files: probes/basic 2, tools 1")
    page = render({"probes/lib/m.py": {"desc": "D.", "make": [], "callers": [], "tests": []}}, set())
    arm("S16 NEGATIVE: a library module is listed under the library, never as a tool run by hand",
        "## Probe library (1)" in page and "## By hand (0)" in page)
    print(f"tool_index selftest: {16 - len(fails)}/16 pass")
    return 1 if fails else 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    rows = survey()
    bad = problems(rows)
    page = render(rows, gate_units())
    path = os.path.join(ROOT, PAGE)
    if "--write" in sys.argv:
        with open(path, "w") as f:
            f.write(page)
        print(f"tool_index: wrote {PAGE} ({len(rows)} tools)")
    elif "--check" in sys.argv:
        cur = open(path).read() if os.path.isfile(path) else ""
        if cur != page:
            bad.append(f"{PAGE} is stale: run `make tool-index`")
    else:
        sys.stdout.write(page)
    for b in bad:
        print("tool_index: " + b, file=sys.stderr)
    if bad:
        print(f"tool_index: REFUSING ({len(bad)} problems)", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
