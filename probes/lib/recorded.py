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
    ZEROBAS_RECORDED=verify    a reference machine is booted for real (as in record) and its
                               answer is compared with the recorded entry. Nothing is written to
                               the file, and the live answer is what the suite sees, so the
                               suite's own verdict is the live verdict. Each call is AGREE
                               (silent), DIFFERS (the reference says something else than the
                               file) or NOT RECORDED (no entry). The last two are one line each
                               in $ZEROBAS_RECORDED_REPORT (appended; stderr only when unset).
                               An entry marked unread is not compared.

Only reference machines are affected. A zerobas machine (probe_refcache.is_subject)
is always booted, in every mode: what is under test is never replayed. The one
refinement is in replay: a machine whose XML is not installed cannot be classified
by its ROM bytes, and is_subject calls that a subject; here it counts as a reference
unless its name is a zerobas machine's, since not having the reference installed is
exactly the case replay exists for.

The file, tests/recorded/<suite>.json, one per suite (the calling script's basename,
or $ZEROBAS_RECORDED_SUITE). JSON has no comment syntax, so the format is stated here:

    {"format": 1,
     "machines": {"<machine>": [
         {"cases":  [["<label>", ["<line>", ...]], ...],   the cases handed to run_cases
          "params": {...},                                  its keyword arguments
          "result": [...],                                  what run_cases returned
          "media":  {"diska": "<b64 zlib>"},                a disk image the run changed
          "side":   ["<b64 zlib>" | null, ...],             a file the run wrote (below)
          "settle": {...}}]}}                               the caller's settle_out (below)

A launch that does not go through run_cases (probe_refcache.cached_run) is an entry of
another shape in the same list: {"key": <sha256 of the launch's inputs>, "argv": [...] (for
reading the diff), "outs": ["<b64 zlib>", ...]}, every file the caller reads afterwards, in
the order of cached_run's outs then inouts. The key is the machine plus what the launch
is given (probe_refcache.direct_inputs); a launch made again in one process is its own
entry. A replay writes the files back and the caller's callback is never run.

An entry is found by exact equality of machine, cases and params. Not the harness
bytes, not the openMSX version, not the path of the openMSX binary (the `omsx` parameter). params holds every run_cases keyword that changes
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
(a dict the caller reads afterwards: emulated-time marks and sentinel instants of the
run) stores it as "settle", encoded as the reference cache encodes it (probe_refcache._enc:
int keys and tuples are tagged, not flattened), and a replay fills the caller's dict with
it, plus replayed=True and replayed_subject=False as a cache hit does. A replayed instant
is the reference's own measured behaviour, recorded once. An entry recorded without it does
not serve a caller that passes settle_out: that is a miss.

    python3 probes/lib/recorded.py --selftest
"""
from __future__ import annotations

import base64
import contextlib
import json
import os
import stat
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
    if m not in ("", "record", "replay", "verify"):
        raise SystemExit(f"ZEROBAS_RECORDED={m!r}: expected record, replay or verify")
    return m


def suite() -> str:
    s = os.environ.get("ZEROBAS_RECORDED_SUITE")
    if not s and os.path.basename(sys.argv[0]) == "omsx_run.py":
        raise SystemExit("recorded: omsx_run.py is a helper a suite spawns; it cannot name the suite "
                         "whose answer this is. Set ZEROBAS_RECORDED_SUITE=<suite> for the run")
    return s or os.path.splitext(os.path.basename(sys.argv[0]))[0]


def child_env() -> dict:
    """The environment for a helper process a suite spawns (probes/lib/omsx_run.py): the same
    ZEROBAS_RECORDED mode, and the suite's own name, which the helper cannot work out for itself."""
    env = dict(os.environ)
    if mode():
        env["ZEROBAS_RECORDED_SUITE"] = suite()
    return env


def path_of(name: str) -> str:
    return os.path.join(DIR, name + ".json")


def is_reference(machine: str, cart=None) -> bool:
    """cart: one file, or a list of the launch's input files (a zerobas ROM among them
    makes the launch a subject whatever its machine)"""
    if machine.startswith("zerobas_"):
        return False
    if rc._machine_xml(machine) is None:
        return mode() == "replay"
    return not rc.is_subject(machine, cart if isinstance(cart, (list, tuple)) else [cart])


def _norm(o):
    """the form an entry has once written and read back (tuples become lists)"""
    return json.loads(json.dumps(o, sort_keys=True, default=str))


def _entry_key(cases, params):
    """cases and params as an entry holds them: media by their bytes, temp paths by
    what the machine can see of them (probe_refcache's own rules), so the same call
    on another run or another machine has the same key"""
    keyed = {k: rc._param_key(k, v) for k, v in params.items() if k not in _NOT_KEY}
    if keyed.get("omsx"):
        keyed["omsx"] = None            # which openMSX binary runs it is not part of what the machine is given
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


def _ekey(e) -> str:
    """how an entry is found: a run_cases entry by its cases and params, a launch entry
    (run_direct) by the hash of the launch's inputs"""
    if "key" in e:
        return "launch " + e["key"]
    return json.dumps({"cases": e["cases"], "params": e["params"]}, sort_keys=True)


def _index(cur, machine):
    idx = cur[2].get(machine)
    if idx is None:
        idx = cur[2][machine] = {_ekey(e): e for e in cur[1]["machines"].get(machine, [])}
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


@contextlib.contextmanager
def _update(name: str):
    """One writer of the suite's file at a time: this process's threads and other processes. The caller reads the
    file, changes it and writes it inside the block, so parallel runs can record into one file."""
    os.makedirs(DIR, exist_ok=True)
    with _LOCK, open(os.path.join(DIR, f".{name}.lock"), "w") as fh:
        try:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX)
        except ImportError:                                  # no fcntl on Windows: record one at a time there
            pass
        yield


def _write(name: str, cur) -> None:
    os.makedirs(DIR, exist_ok=True)
    p = path_of(name)
    new = f"{p}.{os.getpid()}.new"
    with open(new, "w", encoding="utf-8") as fh:
        fh.write(_layout(cur[1]))
    os.replace(new, p)                                       # a reader sees the old file or the new one, never a part
    cur[0] = os.stat(p).st_mtime_ns
    _DOCS[p] = cur


_REPORT_LOCK = threading.Lock()


def _report(line: str) -> None:
    """One line of the verify report: stderr always, and appended to $ZEROBAS_RECORDED_REPORT
    when set (several suites write it at once, each line in one write)"""
    line = line.replace("\n", " ")
    sys.stderr.write(f"recorded: {line}\n")
    path = os.environ.get("ZEROBAS_RECORDED_REPORT")
    if path:
        with _REPORT_LOCK:
            fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
            try:
                os.write(fd, (line + "\n").encode("utf-8", "replace"))
            finally:
                os.close(fd)


def _short(x, n=70) -> str:
    t = json.dumps(x, sort_keys=True, default=str, ensure_ascii=False)
    return t if len(t) <= n else t[:n - 3] + "..."


def _around(x: str, y: str, n=24) -> str:
    """the first column where two lines part, with a few characters either side of it"""
    k = next((i for i in range(min(len(x), len(y))) if x[i] != y[i]), min(len(x), len(y)))
    lo = max(0, k - n)
    return f"col {k}: recorded {_short(x[lo:k + n])} live {_short(y[lo:k + n])}"


def _first_difference(cases, old, new) -> str:
    """where a recorded result and a live one first part: the case, the text line, both sides"""
    if not (isinstance(old, list) and isinstance(new, list)):
        return f"recorded {_short(old)} live {_short(new)}"
    for i in range(max(len(old), len(new))):
        a = old[i] if i < len(old) else "<missing>"
        b = new[i] if i < len(new) else "<missing>"
        if a == b:
            continue
        label = cases[i][0] if i < len(cases) else f"#{i}"
        if isinstance(a, str) and isinstance(b, str):
            la, lb = a.split("\n"), b.split("\n")
            for j in range(max(len(la), len(lb))):
                x = la[j] if j < len(la) else "<missing>"
                y = lb[j] if j < len(lb) else "<missing>"
                if x != y:
                    return f"case {label!r} line {j} {_around(x, y)}"
        return f"case {label!r}: recorded {_short(a)} live {_short(b)}"
    return "same items, different form"


def _verify(machine, cases, params, settle, live, name, key, ktext, sides):
    """Boot the reference for real, compare with the entry, report, hand back the live answer."""
    result = live()
    first = cases[0][0] if cases else "<no cases>"
    with _LOCK:
        e = _index(_doc(name), machine).get(ktext)
    if e is None:
        _report(f"NOT RECORDED {name}: {machine}: first case {first!r} ({len(cases)} cases)")
        return result
    if e.get("unread"):
        return result
    now = _norm(rc._enc(result))
    if now != _norm(e["result"]):
        _report(f"DIFFERS {name}: {machine}: first case {first!r}: "
                + _first_difference(cases, rc._dec(e["result"]), result))
        return result
    for n, (p, blob) in enumerate(zip(sides, e.get("side") or ())):
        if blob is not None and _pack_bytes(p) != _unpack(blob):
            _report(f"DIFFERS {name}: {machine}: first case {first!r}: side file {n} "
                    f"(written by the prologue) has other bytes")
            break
    return result


def _unpack(blob):
    return zlib.decompress(base64.b64decode(blob))


def _pack_bytes(path):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return None


def _dos_files_ok(paths) -> None:
    """Refuse to record a run that starts from another DOS's disk. tests/recorded/ is in the public repository, and a
    recorded run can store the disk image it wrote back: a disk image the run is given whose root directory holds an
    MSXDOS.SYS or a COMMAND.COM other than zerobas-dos's pinned pair (tools/zerobas-dos.pin) stops the recording before
    the machine boots. The disk is checked as the run receives it; what the run writes over it later (a FORMAT) is
    the machine's own output."""
    import hashlib
    import struct
    pin = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                       "tools", "zerobas-dos.pin")
    want = {}
    for ln in open(pin, encoding="utf-8"):
        if ln.startswith(("sys_sha1 ", "com_sha1 ")):
            k, v = ln.split()
            want[b"MSXDOS  SYS" if k == "sys_sha1" else b"COMMAND COM"] = v
    for p in paths:
        if not (isinstance(p, str) and os.path.isfile(p)) or os.path.getsize(p) not in (368640, 737280):
            continue
        b = open(p, "rb").read()
        bps, spc, res, nf, rde = struct.unpack_from("<HBHBH", b, 11)
        spf = struct.unpack_from("<H", b, 22)[0]
        if not bps or not spc:
            continue
        root, cl = (res + nf * spf) * bps, bps * spc
        data, fat = root + rde * 32, res * bps
        for i in range(rde):
            e = b[root + 32 * i:root + 32 * i + 32]
            if e[0] == 0:
                break
            if e[0] == 0xE5 or e[:11] not in want:
                continue
            c, n, body = struct.unpack_from("<H", e, 26)[0], struct.unpack_from("<I", e, 28)[0], b""
            while 2 <= c < 0xFF8 and len(body) < n:
                body += b[data + (c - 2) * cl:data + (c - 1) * cl]
                v = struct.unpack_from("<H", b, fat + c * 3 // 2)[0]
                c = (v >> 4) if c & 1 else (v & 0xFFF)
            if hashlib.sha1(body[:n]).hexdigest() != want[e[:11]]:
                raise SystemExit(f"recorded: NOT RECORDED: {p} holds a {e[:8].decode().strip()}."
                                 f"{e[8:11].decode()} that is not zerobas-dos's (tools/zerobas-dos.pin). Record "
                                 f"MSX-DOS runs on build/zerobas-dos-720k.dsk only")


def run(machine, cases, params, settle, live):
    """Serve, record or verify one reference call. `live` runs the machine for real."""
    name = suite()
    key = _entry_key(cases, params)
    ktext = json.dumps(key, sort_keys=True)
    sides = _side_paths(params)
    if mode() == "verify":
        return _verify(machine, cases, params, settle, live, name, key, ktext, sides)
    if mode() == "record":
        before = rc.media_snapshot(params)
        _dos_files_ok([v[0] for v in before.values()])
        result = live()
        entry = {"cases": key["cases"], "params": key["params"], "result": rc._enc(result)}
        if not rc.storable(result):
            # A batch with a blank or missing reading is what the caller's self-heal acts on (run_differential
            # re-runs each case that does not agree, one boot per case). The reading is kept, marked, so a replay
            # hands the caller the same batch and the same re-runs follow; it is never what a verdict rests on.
            entry["unread"] = True
            sys.stderr.write(f"recorded: RECORDED UNREAD {name}: {machine}: first case "
                             f"{cases[0][0] if cases else '<none>'!r} ({len(cases)} cases): "
                             f"a blank or missing reading, kept for the caller's re-runs\n")
        media = rc.media_changes(before)
        if media:
            entry["media"] = media
        if sides:
            entry["side"] = [_pack(p) for p in sides]
        if settle is not None:
            entry["settle"] = _norm(rc._enc({k: v for k, v in settle.items()
                                             if k not in ("replayed", "replayed_subject")}))
        with _update(name):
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
    if e is None or (settle is not None and "settle" not in e):
        first = cases[0][0] if cases else "<no cases>"
        raise SystemExit(
            f"recorded: no recorded answer in {_shown(path_of(name))} for "
            f"suite {name!r}, machine {machine!r}, first case {first!r} "
            f"({len(cases)} cases){'' if e is None else ', recorded without its settle_out'}.\n  record it with:  ZEROBAS_RECORDED=record "
            f"{' '.join(sys.argv)}")
    import omsx_repl
    rc.replay_media({k: v for k, v in (e.get("media") or {}).items()
                     if omsx_repl._is_scratch(params.get(k) or "")}, params)
    for p, blob in zip(sides, e.get("side") or ()):
        if blob is not None:
            with open(p, "wb") as fh:
                fh.write(zlib.decompress(base64.b64decode(blob)))
    if settle is not None:
        settle.clear()
        settle.update(rc._dec(e["settle"]))
        settle["replayed"] = True
        settle["replayed_subject"] = False
        settle["replayed_from"] = "tests/recorded"
    return rc._dec(e["result"])


_SEEN: dict = {}        # launch key -> how many times this process has made it


def _temp_paths(text: str) -> str:
    """Every path still left under the probe temp roots, keyed as probe_refcache._tmp_paths_by_bytes
    keys it (the file's sha256, or <TMP> for an output yet to be written). Only the paths: that
    function also rewrites a printer log's name, which would move the key of every launch recorded
    before this one."""
    rc._tmp_paths_by_bytes("")                       # builds the path pattern on first use
    return rc._TMP_PATH.sub(
        lambda m: f"<TMP:{rc._file_sha(m.group(0))}>" if os.path.isfile(m.group(0)) else "<TMP>", text)


def run_direct(cmd, outs, run, *, inouts=(), media=(), ok=None, optional=()):
    """Serve or record one reference launch that does not go through run_cases
    (probe_refcache.cached_run's callers: the trap, tape and boot probes, run_programs).
    -> (served: bool, value) as cached_run: value is None when served.

    The entry is keyed by the machine and what the launch is given (probe_refcache.
    direct_inputs): the argv and the Tcl with their per-run paths replaced, the hashes of
    the media and of the in/out files as they were before the run. It holds every file the
    caller reads afterwards, `outs` and `inouts` in that order, which a replay writes back.
    A launch made again in one process (a probe's trials) is its own entry, as in the
    refcache."""
    name = suite()
    parts, why = rc.direct_inputs(cmd, outs, inouts, media)
    if parts is None:
        if mode() == "replay":
            raise SystemExit(f"recorded: {name}: this launch cannot be recorded ({why})")
        if mode() == "verify":
            _report(f"NOT RECORDED {name}: this launch cannot be recorded ({why})")
        else:
            sys.stderr.write(f"recorded: NOT RECORDED {name}: {why}\n")
        return False, run()
    machine = parts["machine"]
    argv = parts.pop("_argv")
    parts.pop("machine")
    # A path the Tcl hands to the machine to write (`cassetteplayer new {path}`, a printer log) and
    # that is not one of the caller's own files (those are already placeholders) has no bytes to hash: it is an output, <OUT>, whatever an
    # earlier run left there. Any other path under the probe temp roots is keyed as the reference
    # cache keys it (probe_refcache's rule, _temp_paths), so the key does not move with the temp dir.
    key_text = _SIDE.sub(lambda m: m.group(0) if m.group(1).startswith("<")
                         else m.group(0)[:m.start(1) - m.start(0)] + "<OUT>}",
                         json.dumps(parts, sort_keys=True))
    key_text = _temp_paths(key_text)
    parts = json.loads(key_text)
    key = rc._sha(key_text.encode())
    n = _SEEN.get(key, 0)
    _SEEN[key] = n + 1
    if n:
        key = rc._sha(f"{key}#{n}".encode())
    files = list(outs) + list(inouts)
    if mode() == "verify":
        for p in outs:
            try:
                os.unlink(p)
            except OSError:
                pass
        value = run()
        with _LOCK:
            e = _index(_doc(name), machine).get("launch " + key)
        argv_text = " ".join(parts["argv"])[:100]
        if e is None or len(e["outs"]) != len(files):
            _report(f"NOT RECORDED {name}: {machine}: launch {key[:12]} ({argv_text})")
            return False, value
        for n, (p, blob) in enumerate(zip(files, e["outs"])):
            if _pack_bytes(p) != _unpack(blob):
                _report(f"DIFFERS {name}: {machine}: launch {key[:12]} ({argv_text}): "
                        + _first_file_difference(os.path.basename(p), _unpack(blob), _pack_bytes(p)))
                break
        return False, value
    if mode() == "record":
        _dos_files_ok(list(inouts))
        for p in outs:
            try:
                os.unlink(p)
            except OSError:
                pass
        value = run()
        blobs = rc._read_outs(files, optional)
        if (ok is not None and not ok(value)) or \
                not rc.direct_storable(blobs, {i for i, p in enumerate(files) if p in optional}):
            sys.stderr.write(f"recorded: NOT RECORDED {name}: {machine}: a blank, missing or "
                             f"vetoed reading (launch {key[:12]})\n")
            return False, value
        entry = {"key": key, "argv": parts["argv"],
                 "outs": [base64.b64encode(zlib.compress(b, 9)).decode() for b in blobs]}
        with _update(name):
            cur = _doc(name)
            lst = cur[1]["machines"].setdefault(machine, [])
            idx = _index(cur, machine)
            old = idx.get("launch " + key)
            if old is not None:
                lst[lst.index(old)] = entry
            else:
                lst.append(entry)
            idx["launch " + key] = entry
            _write(name, cur)
        return False, value
    with _LOCK:
        e = _index(_doc(name), machine).get("launch " + key)
    if e is None or len(e["outs"]) != len(files):
        raise SystemExit(
            f"recorded: no recorded answer in {_shown(path_of(name))} for suite {name!r}, "
            f"machine {machine!r}, launch {key[:12]} (arguments: "
            f"{' '.join(parts['argv'])[:200]}).\n  record it with:  ZEROBAS_RECORDED=record "
            f"{' '.join(sys.argv)}")
    for p, blob in zip(files, e["outs"]):
        # a launch may mount a read-only image: write the recorded bytes and keep the file's mode, as replay_media
        fmode = os.stat(p).st_mode if os.path.exists(p) else None
        if fmode is not None and not fmode & stat.S_IWUSR:
            os.chmod(p, fmode | stat.S_IWUSR)
        with open(p, "wb") as fh:
            fh.write(zlib.decompress(base64.b64decode(blob)))
        if fmode is not None:
            os.chmod(p, stat.S_IMODE(fmode))
    return True, None


def _first_file_difference(label, old, new) -> str:
    if new is None:
        return f"{label}: recorded {len(old)} bytes, live file missing"
    ta, tb = old.decode("utf-8", "replace").split("\n"), new.decode("utf-8", "replace").split("\n")
    for j in range(max(len(ta), len(tb))):
        x = ta[j] if j < len(ta) else "<missing>"
        y = tb[j] if j < len(tb) else "<missing>"
        if x != y:
            return f"{label} line {j} {_around(x, y)}"
    return f"{label}: {len(old)} bytes recorded, {len(new)} live"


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
    # run as a script this module is __main__, and probe_refcache imports it again as
    # `recorded`: both names must be the one module that the arms below set up
    sys.modules.setdefault("recorded", sys.modules[__name__])
    saved, DIR = DIR, probe_tmp.tmp("recorded_selftest")
    os.environ["ZEROBAS_RECORDED_SUITE"] = "synthetic"
    try:
        cases = [("a", ["PRINT 1"]), ("b", ["PRINT 2", "PRINT 3"])]
        params = {"batch": True, "step": 2.5, "timeout": 5, "omsx": None}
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
        arm("the openMSX binary path is not part of the key",
            run("M", cases, dict(params, omsx="/some/where/openmsx"), None, live) == ["one", "uno"])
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
        # a batch with a blank reading: kept, marked, and served as it was, so the caller's re-runs follow in replay
        os.environ["ZEROBAS_RECORDED"] = "record"
        cases_b = [("a", ["PRINT 7"]), ("b", ["PRINT 8"])]
        run("M", cases_b, params, None, lambda: ["seven", ""])
        arm("a blank reading is kept, marked unread", _doc("synthetic")[1]["machines"]["M"][-1].get("unread") is True)
        os.environ["ZEROBAS_RECORDED"] = "replay"
        arm("a replay serves the batch with its blank", run("M", cases_b, params, None, live) == ["seven", ""])
        os.environ["ZEROBAS_RECORDED"] = "record"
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
        # settle_out: int keys and tuples come back exactly, and the replay says it is a replay
        st = {"sentinel": {0: 56.0, 1: 80.125}, "marks": {3: [(12.5, 255)]}, "fallback": {}}

        def live_settle():
            settle_run.clear()
            settle_run.update(st)
            return ["s"]
        settle_run: dict = {}
        scases = [("s", ["PRINT 5"])]
        os.environ["ZEROBAS_RECORDED"] = "record"
        run("M", scases, params, settle_run, live_settle)
        os.environ["ZEROBAS_RECORDED"] = "replay"
        got: dict = {"stale": 1}
        res = run("M", scases, params, got, lambda: ["never"])
        arm("settle_out replays with int keys and tuples exactly",
            res == ["s"] and all(got.get(k) == v for k, v in st.items()) and "stale" not in got
            and isinstance(next(iter(got["sentinel"])), int) and isinstance(got["marks"][3][0], tuple))
        arm("a replayed settle_out says so", got.get("replayed") is True and got.get("replayed_subject") is False)
        arm("an entry recorded with settle serves a caller that passes none",
            run("M", scases, params, None, lambda: ["never"]) == ["s"])
        os.environ["ZEROBAS_RECORDED"] = "record"
        run("M", [("p", ["PRINT 6"])], params, None, lambda: ["p"])
        os.environ["ZEROBAS_RECORDED"] = "replay"
        try:
            run("M", [("p", ["PRINT 6"])], params, {}, lambda: ["never"])
            arm("an entry without settle misses a settle_out caller", False)
        except SystemExit as ex:
            arm("an entry without settle misses a settle_out caller, saying why",
                "without its settle_out" in str(ex) and "ZEROBAS_RECORDED=record" in str(ex))
        # verify: the machine is booted, the entry compared, the file left alone
        rep_file = os.path.join(scratch, "report.txt")
        os.environ["ZEROBAS_RECORDED_REPORT"] = rep_file
        os.environ["ZEROBAS_RECORDED"] = "verify"
        before_bytes = open(path_of("synthetic"), "rb").read()
        n0 = len(calls)
        got = run("M", cases_b, params, None, lambda: (calls.append(1), ["seven", ""])[1])
        arm("verify on an unread entry returns the live answer, silently",
            got == ["seven", ""] and len(calls) == n0 + 1 and not os.path.exists(rep_file))
        got = run("M", scases, params, None, lambda: (calls.append(1), ["s"])[1])
        arm("verify agrees silently and ran the machine", got == ["s"] and len(calls) == n0 + 2
            and not os.path.exists(rep_file))
        got = run("M", scases, params, None, lambda: ["s CHANGED"])
        arm("verify returns the live value when it differs", got == ["s CHANGED"])
        rep_text = open(rep_file).read()
        arm("a differing answer is reported with suite, machine, case, both sides",
            rep_text.count("\n") == 1 and rep_text.startswith("DIFFERS synthetic: M: first case 's'")
            and "recorded \"s\" live \"s CHANGED\"" in rep_text)
        got = run("M", [("zz", ["PRINT 1234"])], params, None, lambda: ["new"])
        rep_text = open(rep_file).read()
        arm("a missing entry is reported NOT RECORDED and runs live",
            got == ["new"] and "NOT RECORDED synthetic: M: first case 'zz'" in rep_text)
        arm("verify never writes the recorded file", open(path_of("synthetic"), "rb").read() == before_bytes)
        os.environ.pop("ZEROBAS_RECORDED_REPORT")
        os.environ["ZEROBAS_RECORDED"] = "record"
        # a launch through probe_refcache.cached_run: files written back, nothing run on replay
        def launch_case(tcl_text, tag, writes=b"SCREEN\n", veto=False):
            d = probe_tmp.tmp("recorded_selftest_launch_" + tag)
            os.makedirs(d, exist_ok=True)
            tcl, out, log, dsk = (os.path.join(d, n) for n in ("a.tcl", "out.txt", "log.txt", "d.dsk"))
            with open(tcl, "w") as fh:
                fh.write(tcl_text.replace("@D@", d))
            with open(dsk, "wb") as fh:
                fh.write(b"IMG")
            ran = []

            def spawn():
                ran.append(1)
                with open(out, "wb") as fh:
                    fh.write(writes)
                with open(log, "wb") as fh:
                    fh.write(b"LOG")
                with open(dsk, "ab") as fh:
                    fh.write(b"+SAVED")
                return "TIMEOUT" if veto else "ok"
            cmd = ["openmsx", "-machine", "M", "-script", tcl]
            return cmd, [out, log], [dsk], spawn, ran, out, log, dsk
        rd = lambda p: open(p, "rb").read()
        real_is_ref, globals()["is_reference"] = is_reference, lambda m, c=None: True
        try:
            tcl = "puts @D@/out.txt\ntype PRINT"
            # a tape the Tcl creates in the launch's own directory is an output, whatever an earlier run left there
            tape_tcl = tcl + "\ncassetteplayer new {@D@/t.wav}"
            os.environ["ZEROBAS_RECORDED"] = "record"
            _SEEN.clear()
            cmd, outs, inouts, spawn, ran, out, log, dsk = launch_case(tcl, "a")
            r = rc.cached_run(cmd, outs, spawn, inouts=inouts, ok=lambda v: v == "ok")
            arm("a launch records and runs the callback", r == (False, "ok") and ran == [1])
            ent = _doc("synthetic")[1]["machines"]["M"][-1]
            arm("the launch entry holds no temp path", "recorded_selftest_launch" not in json.dumps(ent))
            cmd, outs, inouts, spawn, ran, out, log, dsk = launch_case(tcl, "a", veto=True)
            rc.cached_run(cmd, outs, spawn, inouts=inouts, ok=lambda v: v == "ok")
            arm("a vetoed launch is not recorded", ent in _doc("synthetic")[1]["machines"]["M"])
            _SEEN.clear()
            cmd, outs, inouts, spawn, ran, out, log, dsk = launch_case(tape_tcl, "t1")
            rc.cached_run(cmd, outs, spawn, inouts=inouts, ok=lambda v: v == "ok")
            with open(os.path.join(os.path.dirname(out), "t.wav"), "wb") as fh:
                fh.write(b"LEFT BEHIND")
            os.environ["ZEROBAS_RECORDED"] = "replay"
            _SEEN.clear()
            cmd, outs, inouts, spawn, ran, out, log, dsk = launch_case(tape_tcl, "t2")
            for p in outs:
                os.path.exists(p) and os.unlink(p)
            r = rc.cached_run(cmd, outs, spawn, inouts=inouts, ok=lambda v: v == "ok")
            arm("a tape the Tcl creates keys as an output: another dir, a file left there, still served",
                r == (True, None) and not ran)
            ent_t = _doc("synthetic")[1]["machines"]["M"][-1]
            arm("the tape launch entry holds no temp path", "recorded_selftest_launch" not in json.dumps(ent_t))
            _SEEN.clear()
            cmd, outs, inouts, spawn, ran, out, log, dsk = launch_case(tcl, "b")
            for p in outs:
                os.path.exists(p) and os.unlink(p)
            r = rc.cached_run(cmd, outs, spawn, inouts=inouts, ok=lambda v: v == "ok")
            arm("a launch replays from another temp dir without running", r == (True, None) and not ran)
            arm("replay writes the outs and the in/out file back",
                rd(out) == b"SCREEN\n" and rd(log) == b"LOG" and rd(dsk) == b"IMG+SAVED")
            # verify a launch: run for real, compare the files, report, change nothing
            os.environ["ZEROBAS_RECORDED"] = "verify"
            os.environ["ZEROBAS_RECORDED_REPORT"] = rep_file
            os.unlink(rep_file)
            before_bytes = open(path_of("synthetic"), "rb").read()
            _SEEN.clear()
            cmd, outs, inouts, spawn, ran, out, log, dsk = launch_case(tcl, "v1")
            r = rc.cached_run(cmd, outs, spawn, inouts=inouts, ok=lambda v: v == "ok")
            arm("a launch verifies in agreement: ran, silent", r == (False, "ok") and ran == [1]
                and not os.path.exists(rep_file))
            _SEEN.clear()
            cmd, outs, inouts, spawn, ran, out, log, dsk = launch_case(tcl, "v2", writes=b"OTHER\n")
            r = rc.cached_run(cmd, outs, spawn, inouts=inouts, ok=lambda v: v == "ok")
            rep_text = open(rep_file).read() if os.path.exists(rep_file) else ""
            arm("a launch whose file differs is reported DIFFERS and returns live",
                r == (False, "ok") and rep_text.startswith("DIFFERS synthetic: M: launch")
                and "out.txt line 0 col 0: recorded \"SCREEN\" live \"OTHER\"" in rep_text)
            _SEEN.clear()
            cmd, outs, inouts, spawn, ran, out, log, dsk = launch_case(tcl + "\nafter 5", "v3")
            r = rc.cached_run(cmd, outs, spawn, inouts=inouts, ok=lambda v: v == "ok")
            arm("a launch with no entry is reported NOT RECORDED", r == (False, "ok")
                and open(rep_file).read().count("NOT RECORDED synthetic: M: launch") == 1)
            arm("verify of launches never writes the file", open(path_of("synthetic"), "rb").read() == before_bytes)
            os.environ.pop("ZEROBAS_RECORDED_REPORT")
            os.environ["ZEROBAS_RECORDED"] = "replay"
            _SEEN.clear()
            cmd, outs, inouts, spawn, ran, out, log, dsk = launch_case(tcl + "\nafter 5", "c")
            try:
                rc.cached_run(cmd, outs, spawn, inouts=inouts)
                arm("a changed script misses", False)
            except SystemExit as ex:
                arm("a changed script misses, naming the command", "ZEROBAS_RECORDED=record" in str(ex)
                    and "launch" in str(ex))
            arm("a miss ran nothing", not ran)
        finally:
            globals()["is_reference"] = real_is_ref
        os.environ["ZEROBAS_RECORDED"] = ""
        os.environ["ZEROBAS_RECORDED"] = "replay"
        os.environ["ZEROBAS_RECORDED_SUITE"] = "synthetic"
        arm("a helper process is handed the mode and the suite's name",
            child_env().get("ZEROBAS_RECORDED") == "replay" and child_env()["ZEROBAS_RECORDED_SUITE"] == "synthetic")
        os.environ["ZEROBAS_RECORDED"] = ""
        os.environ.pop("ZEROBAS_RECORDED_SUITE")
        arm("with no recorded mode the helper's environment is the caller's own",
            "ZEROBAS_RECORDED_SUITE" not in child_env())
        arm("unset switch is mode ''", mode() == "")
        arm("a zerobas machine is never a reference", not is_reference("zerobas_MSX1_EU"))
    finally:
        DIR = saved
        os.environ.pop("ZEROBAS_RECORDED", None)
    print("selftest:", "GREEN" if ok else "RED")
    return 0 if ok else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        sys.exit(selftest())
    sys.exit(__doc__)
