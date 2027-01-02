#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""suites -- the test suites of tests/suites.txt, for make, GitHub and the tools.

    python3 tools/suites.py a                the names of the suites that run in GitHub's job recorded-a (several words: of all of them)
    python3 tools/suites.py --mk             the same suites as make rules; the Makefile includes them as build/suites.mk
    python3 tools/suites.py --check          the table is sound: every entry complete, every script there, no name twice

tests/suites.txt says how an entry looks. A tool that looks for a test's recipe reads makefile_text(): the Makefile with the suites behind it.
"""
import os
import re
import sys
from dataclasses import dataclass, field

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join("tests", "suites.txt")
GITHUB = ("a", "b", "c")
RUNS = GITHUB + ("local", "handover", "kernel", "hand")
NEEDS = {"disk": "$(DISK_TEST_DSK)", "empty": "$(DISK_EMPTY_DSK)", "dosimage": "$(ZEROBAS_DOS_DSK)", "dos": "$(ZEROBAS_DOS_DSK)",
         "dos2": "$(DOS2_ROM)", "dist": "dist"}
HEAD = re.compile(r"^(\S+)  (\S+(?: \S+)*)  # (\S.*)$")
SCRIPT = re.compile(r"^((?:[A-Z_0-9]+=(?:\"[^\"]*\"|\S+) )*)((?:probes|evidence|tools|tests)/\S+\.py\b.*)$")


@dataclass
class Suite:
    name: str
    run: str
    needs: list
    what: str
    commands: list = field(default_factory=list)

    def shell(self):
        """the commands as the shell gets them"""
        out = []
        for c in self.commands:
            m = SCRIPT.match(c)
            c = f"{m[1]}python3 -u {m[2]}" if m else c
            out.append(f"ZEROBAS_DOS_DISK=$(abspath $(ZEROBAS_DOS_DSK)) {c}" if "dos" in self.needs else c)
        return out

    def rule(self):
        return f"{self.name}: " + " ".join(["machines"] + [NEEDS[n] for n in self.needs])


def parse(text):
    """-> (suites, problems)"""
    suites, bad = [], []
    for n, raw in enumerate(text.splitlines(), 1):
        if raw.startswith("    ") and suites:
            suites[-1].commands.append(raw.strip())
        elif raw.strip() and not raw.startswith("#"):
            m = HEAD.match(raw)
            if not m:
                bad.append(f"line {n}: not `NAME  RUN [NEEDS...]  # what it checks`: {raw[:60]}")
                continue
            run, *needs = m[2].split()
            suites.append(Suite(m[1], run, needs, m[3]))
            bad += [f"{m[1]}: no such RUN: {run}"] if run not in RUNS else []
            bad += [f"{m[1]}: no such NEED: {x}" for x in needs if x not in NEEDS]
    names = [s.name for s in suites]
    bad += [f"{x} is there twice" for x in sorted({x for x in names if names.count(x) > 1})]
    bad += [f"{s.name} has no command" for s in suites if not s.commands]
    return suites, bad


def load(root=ROOT):
    with open(os.path.join(root, TABLE), encoding="utf-8") as fh:
        suites, bad = parse(fh.read())
    if bad:
        sys.exit(f"{TABLE}: " + "\n   ".join(bad))
    return suites


def names(*runs, root=ROOT):
    return [s.name for s in load(root) if s.run in runs]


def makefile_text(root=ROOT):
    """the Makefile, and behind it a plain rule for each suite: a line for each command"""
    with open(os.path.join(root, "Makefile"), encoding="utf-8") as fh:
        text = fh.read()
    if not os.path.exists(os.path.join(root, TABLE)):
        return text
    return text + "\n" + "\n".join(s.rule() + "".join("\n\t" + c for c in s.shell()) + "\n" for s in load(root))


def make_rules(suites):
    """Every command of a suite runs, also after one that fails; the suite fails when one did."""
    out = ["# Made from tests/suites.txt by tools/suites.py.\n"]
    for s in suites:
        cmds = s.shell()
        body = "\t" + cmds[0] if len(cmds) == 1 else "\t@set -x; rc=0; \\\n" + "".join(f"\t{c} || rc=1; \\\n" for c in cmds) + "\texit $$rc"
        out.append(f".PHONY: {s.name}\n{s.rule()}\n{body}\n")
    return "\n".join(out)


def check():
    with open(os.path.join(ROOT, TABLE), encoding="utf-8") as fh:
        suites, bad = parse(fh.read())
    for s in suites:
        for c in s.commands:
            bad += [f"{s.name}: no such script: {p}" for p in re.findall(r"(?:probes|evidence|tools|tests)/[\w/.-]+\.py", c)
                    if not os.path.exists(os.path.join(ROOT, p))]
    # the table's reader itself: an entry with a wrong word has to be refused
    for text, want in (("x-acceptance  q  # a\n    probes/x.py\n", "RUN"), ("x  a nix  # a\n    probes/x.py\n", "NEED"), ("x  a\n", "not `NAME"),
                       ("x  a  # b\n", "no command"), ("x  a  # b\n    c\nx  b  # b\n    c\n", "twice")):
        if not any(want in b for b in parse(text)[1]):
            bad.append(f"the reader does not refuse {text!r}")
    return suites, bad


def main():
    if sys.argv[1:] == ["--mk"]:
        print(make_rules(load()))
    elif sys.argv[1:] == ["--check"]:
        suites, bad = check()
        for b in bad:
            print("🔴", b)
        print(f"suites: {len(suites)} suites, " + ", ".join(f"{r} {sum(s.run == r for s in suites)}" for r in RUNS))
        return 1 if bad else 0
    elif sys.argv[1:] and all(a in RUNS for a in sys.argv[1:]):
        print(" ".join(names(*sys.argv[1:])))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
