#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""Reference answers recorded into the repository and replayed from there.

A differential suite types the same BASIC lines into a reference machine on every
run and reads its text screen. That answer is a constant of the reference ROM: it
does not change when our harness or the emulator build does. This module keeps it
in a file under tests/recorded/, so a suite can run without the reference ROM.

    ZEROBAS_RECORDED unset     nothing changes; every machine is booted as before
    ZEROBAS_RECORDED=record    a reference machine is booted for real (the refcache is
                               bypassed) and its answer written to the suite's file
    ZEROBAS_RECORDED=replay    a reference machine is not booted; its answer is read
                               from the file. A missing entry is an error that names
                               the suite, the machine, the first case and the command
                               that records it. There is no fallback to booting.

Only reference machines are affected. A zerobas machine (probe_refcache.is_subject)
is always booted, in every mode: what is under test is never replayed. The one
refinement is in replay: a machine whose XML is not installed cannot be classified
by its ROM bytes, and is_subject calls that a subject; here it counts as a reference
unless its name is a zerobas repack, since not having the reference installed is
exactly the case replay exists for.

The file, tests/recorded/<suite>.json, one per suite (the calling script's basename,
or $ZEROBAS_RECORDED_SUITE). JSON has no comment syntax, so the format is stated here:

    {"format": 1,
     "machines": {"<machine>": [
         {"cases":  [["<label>", ["<line>", ...]], ...],   the cases handed to run_cases
          "params": {...},                                  its keyword arguments
          "result": [...]}]}}                               what run_cases returned

An entry is found by exact equality of machine, cases and params. Not the harness
bytes, not the openMSX version. params holds every run_cases keyword that changes
what the machine is given or how the screen is read, with its default applied; only
`timeout`, a limit on the wait, is left out. Keys are sorted and the indent is one,
so re-recording shows in git as a readable diff of only the lines that moved.
A call that passes settle_out (a caller-read side channel) cannot be recorded.

    python3 probes/lib/recorded.py --selftest
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probe_refcache as rc                                  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR = os.path.join(REPO, "tests", "recorded")
FORMAT = 1
_NOT_KEY = ("timeout",)


def mode() -> str:
    m = os.environ.get("ZEROBAS_RECORDED", "")
    if m not in ("", "record", "replay"):
        raise SystemExit(f"ZEROBAS_RECORDED={m!r}: expected record or replay")
    return m


def suite() -> str:
    s = os.environ.get("ZEROBAS_RECORDED_SUITE")
    return s or os.path.splitext(os.path.basename(sys.argv[0]))[0]


def path_of(name: str) -> str:
    return os.path.join(DIR, name + ".json")


def is_reference(machine: str, cart=None) -> bool:
    if machine.startswith("C-BIOS_MSX1_EU_REPACK"):
        return False
    if rc._machine_xml(machine) is None:
        return mode() == "replay"
    return not rc.is_subject(machine, [cart])


def _norm(o):
    """the form an entry has once written and read back (tuples become lists)"""
    return json.loads(json.dumps(o, sort_keys=True, default=str))


def _entry_key(cases, params):
    return _norm({"cases": [[c[0], list(c[1])] for c in cases],
                  "params": {k: v for k, v in params.items() if k not in _NOT_KEY}})


def _read(name: str) -> dict:
    try:
        with open(path_of(name), encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return {"format": FORMAT, "machines": {}}


def _write(name: str, doc: dict) -> None:
    os.makedirs(DIR, exist_ok=True)
    with open(path_of(name), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, sort_keys=True, indent=1, ensure_ascii=False)
        fh.write("\n")


def _find(doc, machine, key):
    for e in doc["machines"].get(machine, []):
        if _entry_key([(c[0], c[1]) for c in e["cases"]], e["params"]) == key:
            return e
    return None


def run(machine, cases, params, settle, live):
    """Serve or record one reference call. `live` runs the machine for real."""
    name = suite()
    if settle is not None:
        raise SystemExit(f"recorded: {name}: {machine}: a call with settle_out cannot be "
                         f"recorded or replayed (its side channel is not stored)")
    key = _entry_key(cases, params)
    doc = _read(name)
    if mode() == "record":
        result = live()
        if rc.storable(result):
            entry = {"cases": key["cases"], "params": key["params"], "result": rc._enc(result)}
            old = _find(doc, machine, key)
            lst = doc["machines"].setdefault(machine, [])
            if old is not None:
                lst[lst.index(old)] = entry
            else:
                lst.append(entry)
            _write(name, doc)
        return result
    e = _find(doc, machine, key)
    if e is None:
        first = cases[0][0] if cases else "<no cases>"
        raise SystemExit(
            f"recorded: no recorded answer in {_shown(path_of(name))} for "
            f"suite {name!r}, machine {machine!r}, first case {first!r} "
            f"({len(cases)} cases).\n  record it with:  ZEROBAS_RECORDED=record "
            f"{' '.join(sys.argv)}")
    return rc._dec(e["result"])


def _shown(p: str) -> str:
    return os.path.relpath(p, REPO) if p.startswith(REPO + os.sep) else p


def selftest() -> int:
    import tempfile
    import probe_tmp
    ok = True

    def arm(label, cond):
        nonlocal ok
        print(f"  {'ok  ' if cond else 'FAIL'} {label}")
        ok = ok and bool(cond)

    global DIR
    saved, DIR = DIR, probe_tmp.tmp("recorded_selftest")
    os.environ["ZEROBAS_RECORDED_SUITE"] = "synthetic"
    try:
        cases = [("a", ["PRINT 1"]), ("b", ["PRINT 2", "PRINT 3"])]
        params = {"batch": True, "step": 2.5, "timeout": 5}
        calls = []

        def live():
            calls.append(1)
            return ["one", "uno"]

        os.environ["ZEROBAS_RECORDED"] = "record"
        arm("record returns the live result", run("M", cases, params, None, live) == ["one", "uno"])
        arm("record wrote the file", os.path.exists(path_of("synthetic")))
        os.environ["ZEROBAS_RECORDED"] = "replay"
        arm("replay serves it without running", run("M", cases, params, None, live) == ["one", "uno"]
            and len(calls) == 1)
        arm("a timeout change still hits", run("M", cases, dict(params, timeout=99), None, live)
            == ["one", "uno"])
        for label, c, p, m in (("a changed line", [("a", ["PRINT 9"]), cases[1]], params, "M"),
                               ("a changed param", cases, dict(params, batch=False), "M"),
                               ("another machine", cases, params, "N")):
            try:
                run(m, c, p, None, live)
                arm(f"{label} misses", False)
            except SystemExit as ex:
                arm(f"{label} misses, naming the record command", "ZEROBAS_RECORDED=record" in str(ex))
        arm("replay never ran the machine", len(calls) == 1)
        os.environ["ZEROBAS_RECORDED_SUITE"] = "absent"
        try:
            run("M", cases, params, None, live)
            arm("a missing file errors", False)
        except SystemExit as ex:
            arm("a missing file errors clearly", "'absent'" in str(ex) and "'M'" in str(ex))
        os.environ["ZEROBAS_RECORDED_SUITE"] = "synthetic"
        os.environ["ZEROBAS_RECORDED"] = "record"
        run("M", cases, params, None, lambda: ["two", "x"])
        doc = _read("synthetic")
        arm("re-record replaces, not appends", len(doc["machines"]["M"]) == 1
            and doc["machines"]["M"][0]["result"] == ["two", "x"])
        os.environ["ZEROBAS_RECORDED"] = ""
        arm("unset switch is mode ''", mode() == "")
        arm("a zerobas repack is never a reference", not is_reference("C-BIOS_MSX1_EU_REPACK_NODISK"))
    finally:
        DIR = saved
        os.environ.pop("ZEROBAS_RECORDED", None)
    print("selftest:", "GREEN" if ok else "RED")
    return 0 if ok else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        sys.exit(selftest())
    sys.exit(__doc__)
