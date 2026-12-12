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
          "result": [...],                                  what run_cases returned
          "media":  {"diska": "<b64 zlib>"},                a disk image the run changed
          "side":   ["<b64 zlib>" | null, ...]}]}}          a file the run wrote (below)

An entry is found by exact equality of machine, cases and params. Not the harness
bytes, not the openMSX version. params holds every run_cases keyword that changes
what the machine is given or how the screen is read, with its default applied; only
`timeout`, a limit on the wait, is left out. Keys are sorted and the indent is one,
so re-recording shows in git as a readable diff of only the lines that moved.

A call may carry files of the caller's, which sit at a fresh temp path on every run
(and on every machine). They are keyed as the reference cache keys them, so the key
does not move with the path: a media parameter (a disk image, a tape) by the sha256
of its bytes, and a path inside a prologue by the sha256 of the file when it exists
and by the word <TMP> when it is an output yet to be written. `media` is every media
file the run changed, which a replay writes back into the path the caller passed.
`side` is each file the prologue makes the machine write (a tape from `cassetteplayer
new`, a printer log from `printerlogfilename`), in the order the paths appear there;
a replay writes them to the paths the replaying caller passed, so a caller that reads
the file back afterwards sees what the reference wrote. A call that passes settle_out
(a caller-read side channel) cannot be recorded.

    python3 probes/lib/recorded.py --selftest
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
import threading
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probe_refcache as rc                                  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DIR = os.path.join(REPO, "tests", "recorded")
FORMAT = 1
_NOT_KEY = ("timeout",)
# a file the prologue makes the machine write, which the caller may read afterwards
_SIDE = re.compile(r"(?:cassetteplayer new|printerlogfilename) \{([^}]*)\}")
_LOCK = threading.RLock()
_DOCS: dict = {}        # path -> [mtime_ns, doc, {machine: {key text: entry}}]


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
    """cases and params as an entry holds them: media by their bytes, temp paths by
    what the machine can see of them (probe_refcache's own rules), so the same call
    on another run or another machine has the same key"""
    keyed = {k: rc._param_key(k, v) for k, v in params.items() if k not in _NOT_KEY}
    text = rc._tmp_paths_by_bytes(json.dumps(
        {"cases": [[c[0], list(c[1])] for c in cases], "params": keyed},
        sort_keys=True, default=str))
    return _norm(json.loads(text))


def _side_paths(params) -> list[str]:
    """the files the call's prologue makes the machine write, in order of appearance.
    A printer log the capture itself returns (screen_printer) is part of the answer
    and is left out."""
    cap = params.get("capture")
    own = cap[1] if isinstance(cap, (tuple, list)) and cap and cap[0] == "screen_printer" else None
    text = "\n".join(str(x) for x in (params.get("prologue") or ()))
    return [p for p in _SIDE.findall(text) if p != own]


def _pack(path):
    try:
        with open(path, "rb") as fh:
            return base64.b64encode(zlib.compress(fh.read(), 9)).decode()
    except OSError:
        return None


def _doc(name: str):
    """[mtime, document, index] of the suite's file, parsed once per change"""
    p = path_of(name)
    try:
        mt = os.stat(p).st_mtime_ns
    except FileNotFoundError:
        return [None, {"format": FORMAT, "machines": {}}, {}]
    cur = _DOCS.get(p)
    if cur is None or cur[0] != mt:
        with open(p, encoding="utf-8") as fh:
            doc = json.load(fh)
        cur = _DOCS[p] = [mt, doc, {}]
    return cur


def _index(cur, machine):
    idx = cur[2].get(machine)
    if idx is None:
        idx = cur[2][machine] = {
            json.dumps({"cases": e["cases"], "params": e["params"]}, sort_keys=True): e
            for e in cur[1]["machines"].get(machine, [])}
    return idx


def _compact(o) -> str:
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _layout(doc) -> str:
    """The file as written: valid JSON with one line per case and one line per result item, so a re-record shows
    as a diff of the cases that changed, without the size of one value per line."""
    out = ["{"]
    top = [k for k in sorted(doc) if k != "machines"]
    for k in top:
        out.append(f" {_compact(k)}:{_compact(doc[k])},")
    out.append(' "machines":{')
    ms = sorted(doc.get("machines", {}))
    for mi, m in enumerate(ms):
        out.append(f"  {_compact(m)}:[")
        ents = doc["machines"][m]
        for ei, e in enumerate(ents):
            out.append("   {")
            ks = sorted(e)
            for ki, k in enumerate(ks):
                v, sep = e[k], ("," if ki < len(ks) - 1 else "")
                if isinstance(v, list) and v:
                    out.append(f"    {_compact(k)}:[")
                    out.extend(f"     {_compact(x)}{',' if xi < len(v) - 1 else ''}" for xi, x in enumerate(v))
                    out.append(f"    ]{sep}")
                else:
                    out.append(f"    {_compact(k)}:{_compact(v)}{sep}")
            out.append("   }" + ("," if ei < len(ents) - 1 else ""))
        out.append("  ]" + ("," if mi < len(ms) - 1 else ""))
    out.append(" }")
    out.append("}")
    return "\n".join(out) + "\n"


def _write(name: str, cur) -> None:
    os.makedirs(DIR, exist_ok=True)
    p = path_of(name)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(_layout(cur[1]))
    cur[0] = os.stat(p).st_mtime_ns
    _DOCS[p] = cur


def run(machine, cases, params, settle, live):
    """Serve or record one reference call. `live` runs the machine for real."""
    name = suite()
    if settle is not None:
        raise SystemExit(f"recorded: {name}: {machine}: a call with settle_out cannot be "
                         f"recorded or replayed (its side channel is not stored)")
    key = _entry_key(cases, params)
    ktext = json.dumps(key, sort_keys=True)
    sides = _side_paths(params)
    if mode() == "record":
        before = rc.media_snapshot(params)
        result = live()
        if not rc.storable(result):
            sys.stderr.write(f"recorded: NOT RECORDED {name}: {machine}: first case "
                             f"{cases[0][0] if cases else '<none>'!r} ({len(cases)} cases): "
                             f"a blank or missing reading\n")
            return result
        entry = {"cases": key["cases"], "params": key["params"], "result": rc._enc(result)}
        media = rc.media_changes(before)
        if media:
            entry["media"] = media
        if sides:
            entry["side"] = [_pack(p) for p in sides]
        with _LOCK:
            cur = _doc(name)
            lst = cur[1]["machines"].setdefault(machine, [])
            idx = _index(cur, machine)
            old = idx.get(ktext)
            if old is not None:
                lst[lst.index(old)] = entry
            else:
                lst.append(entry)
            idx[ktext] = entry
            _write(name, cur)
        return result
    with _LOCK:
        e = _index(_doc(name), machine).get(ktext)
    if e is None:
        first = cases[0][0] if cases else "<no cases>"
        raise SystemExit(
            f"recorded: no recorded answer in {_shown(path_of(name))} for "
            f"suite {name!r}, machine {machine!r}, first case {first!r} "
            f"({len(cases)} cases).\n  record it with:  ZEROBAS_RECORDED=record "
            f"{' '.join(sys.argv)}")
    import omsx_repl
    rc.replay_media({k: v for k, v in (e.get("media") or {}).items()
                     if omsx_repl._is_scratch(params.get(k) or "")}, params)
    for p, blob in zip(sides, e.get("side") or ()):
        if blob is not None:
            with open(p, "wb") as fh:
                fh.write(zlib.decompress(base64.b64decode(blob)))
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
        doc = _doc("synthetic")[1]
        arm("re-record replaces, not appends", len(doc["machines"]["M"]) == 1
            and doc["machines"]["M"][0]["result"] == ["two", "x"])
        # a call that carries the caller's own temp files
        scratch = probe_tmp.tmp("recorded_selftest_files")
        os.makedirs(scratch, exist_ok=True)

        def fresh(tag, data=None):
            fd, p = tempfile.mkstemp(suffix=tag, dir=scratch)
            os.close(fd)
            if data is None:
                os.unlink(p)
            else:
                with open(p, "wb") as fh:
                    fh.write(data)
            return p

        def call(disk, log, tape):
            prm = {"diska": disk, "capture": "screen",
                   "prologue": (f"set printerlogfilename {{{log}}}", "plug printerport logger",
                                f"cassetteplayer new {{{tape}}}")}
            ran = []

            def live2():
                ran.append(1)
                with open(disk, "ab") as fh:
                    fh.write(b"WRITTEN")
                for p, b in ((log, b"LPT"), (tape, b"CAS")):
                    with open(p, "wb") as fh:
                        fh.write(b)
                return ["x"]
            return prm, live2, ran

        os.environ["ZEROBAS_RECORDED"] = "record"
        d1, l1, t1 = fresh(".dsk", b"IMG"), fresh(".prn", b""), fresh(".wav")
        prm, lv, ran = call(d1, l1, t1)
        run("M", cases, prm, None, lv)
        ent = _doc("synthetic")[1]["machines"]["M"][-1]
        arm("a temp path is not in the entry", d1 not in json.dumps(ent) and t1 not in json.dumps(ent))
        os.environ["ZEROBAS_RECORDED"] = "replay"
        d2, l2, t2 = fresh(".dsk", b"IMG"), fresh(".prn", b""), fresh(".wav")
        prm, lv, ran = call(d2, l2, t2)
        got = run("M", cases, prm, None, lv)
        arm("other temp paths with the same bytes hit, nothing run", got == ["x"] and not ran)
        rd = lambda p: open(p, "rb").read()
        arm("a media change is written back", rd(d2) == b"IMGWRITTEN")
        arm("a side output is written to the new path", rd(l2) == b"LPT" and rd(t2) == b"CAS")
        d3 = fresh(".dsk", b"OTHER")
        prm, lv, ran = call(d3, fresh(".prn", b""), fresh(".wav"))
        try:
            run("M", cases, prm, None, lv)
            arm("other disk bytes miss", False)
        except SystemExit:
            arm("other disk bytes miss", True)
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
