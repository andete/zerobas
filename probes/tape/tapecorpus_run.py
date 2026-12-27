#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""D-TAPELOAD's tape run, rebuilt and TRACKED (2026-10-22): load each tape of a pick
on the VG-8020 (the tape reference) and on zerobas's diskless machine, and compare
what is on screen. The old one-off harness and its pick (pick_martos, 51) lived in a
session scratchpad and were lost; D-TAPELOAD's standing rule -- re-run ALL the tapes
after any page-0 / page-1 layout change -- needs one that survives.

Black box only. Each title's zip is unpacked into a fresh /tmp directory (the first
.cas in it, by name); openMSX's own `autoruncassettes` types the load command; the
throttle is off; at each capture time the probe reads VRAM (16 KB), the VDP
registers, the PC and the published CURLIN ($F41C). The software is RUN, never
decoded. 🔒 The collection's location is never written into this repo: pass it as
TAPECORPUS_DIR (or --dir). The pick is probes/tape/tapecorpus_pick.list.

  per title (the last capture):
    SAME      VRAM byte-identical            NEAR  < 128 VRAM bytes apart
    RUNS?     both running (a program line, or a graphics screen), far apart
    RESET     zerobas back at its boot banner while the reference is not
    ZB-LOADING / REF-LOADING  that machine still loading the tape (its `Found:` line
              on a direct-mode text screen) while the other one runs -- D-TAPELOAD
              2026-10-27: Space read RESET at T300 because the banner was still
              above `Found:Pyrami`, not because anything reset
    ZB-PROMPT zerobas in direct mode at a text screen, the reference running
    REF-PROMPT the reference in direct mode, zerobas running
    BOTH-PROMPT both in direct mode     ERROR a machine did not run / no .cas

    TAPECORPUS_DIR=... python3 -u probes/tape/tapecorpus_run.py [--only SUBSTR]
        [--all] [--zb MACHINE] [--times 60,180,300,420] [--out FILE.json] [--resume] [--jobs 6]
"""
import argparse, hashlib, json, os, shutil, signal, subprocess, sys, tempfile, time, zipfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import diskcorpus_run as D  # noqa: E402  (screen_text, mode_of)
import omsx_preflight  # noqa: E402
import probe_refcache  # noqa: E402

OMSX = omsx_preflight.find_omsx()
REF, ZB = "Philips_VG_8020", "zerobas_MSX1_EU"
PICK = os.path.join(HERE, "tapecorpus_pick.list")


def unpack(zpath, td):
    """The first .cas in the zip (by name), copied to td; None if there is none."""
    with zipfile.ZipFile(zpath) as z:
        cas = sorted(n for n in z.namelist() if n.lower().endswith(".cas"))
        if not cas:
            return None
        out = os.path.join(td, "t.cas")
        with z.open(cas[0]) as src, open(out, "wb") as dst:
            shutil.copyfileobj(src, dst)
        return out


def run_one(machine, cas, times):
    td = tempfile.mkdtemp(prefix="tcorp_")
    try:
        out = os.path.join(td, "cap.txt")
        # the setting BEFORE the insert: given on the command line, openMSX inserted the
        # tape first and typed nothing (the smoke run: both machines at the prompt)
        # 🔴 and omsx_preflight.guarded() un-arms autorun on every launch, so -- as
        # probes/basic/basic_probe_autorun.py does -- drop its trace and insert from
        # an `after`, still long before the first prompt
        lines = ["after time 0.3 {",
                 "  trace remove execution cassetteplayer leave ::__zb_unarm",
                 "  set autoruncassettes on",
                 f"  cassetteplayer insert {{{cas}}}",
                 omsx_preflight.AUTORUN_FIX,
                 "}",
                 "set throttle off",
                 "proc __cap {tag} {",
                 f"  set f [open {{{out}}} a]",
                 "  binary scan [debug read_block VRAM 0 16384] H* v",
                 "  set r {}",
                 "  for {set i 0} {$i < 8} {incr i} { lappend r [vdpreg $i] }",
                 "  binary scan [debug read_block memory 0xF41C 2] H* cl",
                 "  puts $f \"$tag [reg pc] $r $cl $v\"",
                 "  close $f",
                 "}"]
        for t in times:
            lines.append(f"after time {t} {{ __cap T{int(t)} }}")
        lines.append(f"after time {times[-1] + 0.5} {{ exit }}")
        tcl = os.path.join(td, "s.tcl")
        open(tcl, "w").write("\n".join(lines) + "\n")
        cmd = [OMSX, "-machine", machine,
               "-command", "set renderer none; set sound_driver null", "-script", tcl]
        def run():
            proc = subprocess.Popen(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, start_new_session=True)
            deadline = time.time() + 60 + times[-1] * 2
            while proc.poll() is None and time.time() < deadline:
                time.sleep(0.2)
            if proc.poll() is None:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                time.sleep(1)
                if proc.poll() is None:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                return "TIMEOUT"
            return "OK"
        # D-REFBYPASS (2026-11-04): through the reference store -- the VG-8020's
        # reading of a tape is a constant, so a re-run boots only the machine whose
        # ROM moved. The tape is keyed by its bytes; a watchdog kill is never stored.
        probe_refcache.cached_run(cmd, [out], run, media=[cas],
                                  ok=lambda v: v != "TIMEOUT")
        caps = {}
        if os.path.exists(out):
            for ln in open(out):
                p = ln.split()
                caps[p[0]] = {"pc": int(p[1]), "regs": [int(x) for x in p[2:10]],
                              "curlin": int(p[10][2:4] + p[10][0:2], 16),
                              "vram": bytes.fromhex(p[11])}
        return caps or None
    finally:
        shutil.rmtree(td, ignore_errors=True)


def state(cap, banner):
    text = " ".join(D.screen_text(cap))
    if "Found:" in text and cap["curlin"] == 0xFFFF and cap["pc"] < 0x8000 \
            and D.mode_of(cap["regs"]) in ("S0", "S1"):
        return "LOADING"                    # checked BEFORE the banner: see the legend
    if banner in text and cap["curlin"] == 0xFFFF:
        return "BANNER"
    if cap["curlin"] != 0xFFFF or D.mode_of(cap["regs"]) not in ("S0", "S1") \
            or cap["pc"] >= 0x8000:
        return "RUNNING"
    return "PROMPT"


def classify(ref, zb, last):
    if not ref or not zb or last not in ref or last not in zb:
        return "ERROR", None
    apart = sum(1 for x, y in zip(ref[last]["vram"], zb[last]["vram"]) if x != y)
    if apart == 0:
        return "SAME", 0
    if apart < 128:
        return "NEAR", apart
    sr = state(ref[last], "MSX BASIC version")
    sz = state(zb[last], "C-BIOS BASIC version")
    if sz == "BANNER" and sr != "BANNER":
        return "RESET", apart
    if sz == "LOADING" and sr == "RUNNING":
        return "ZB-LOADING", apart
    if sr == "LOADING" and sz == "RUNNING":
        return "REF-LOADING", apart
    if sr == "RUNNING" and sz == "RUNNING":
        return "RUNS?", apart
    if sr == "RUNNING":
        return "ZB-PROMPT", apart
    if sz == "RUNNING":
        return "REF-PROMPT", apart
    return "BOTH-PROMPT", apart


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.environ.get("TAPECORPUS_DIR"))
    ap.add_argument("--only", default="")
    ap.add_argument("--times", default="60,180,300,420")
    # not /tmp, which is wiped (2026-11-04)
    ap.add_argument("--out", default=os.path.expanduser("~/.cache/zerobas/tapecorpus.json"))
    ap.add_argument("--resume", action="store_true")
    # Joost 2026-11-01 (D-BASICINT / D-BASICPUB scope): does a title run on OTHER
    # MSX models at all? --ref puts another machine in the reference's place.
    ap.add_argument("--ref", default=REF)
    ap.add_argument("--zb", default=ZB)
    ap.add_argument("--all", action="store_true", help="every zip of the collection, not the pick")
    ap.add_argument("--jobs", type=int, default=6, help="titles side by side (the whole pick: about a minute)")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    if not a.dir or not os.path.isdir(a.dir):
        sys.exit("give the collection with TAPECORPUS_DIR or --dir")
    times = [float(x) for x in a.times.split(",")]
    last = f"T{int(times[-1])}"
    titles = [ln.strip() for ln in open(PICK) if ln.strip() and not ln.startswith("#")]
    if a.all:
        titles = sorted(f[:-4] for f in os.listdir(a.dir) if f.lower().endswith(".zip"))
    only = [o.strip().lower() for o in a.only.split(",") if o.strip()]
    titles = [t for t in titles if not only or any(o in t.lower() for o in only)]
    results, tally = [], {}
    if a.resume and os.path.exists(a.out):
        results = json.load(open(a.out))["results"]
        for r in results:
            tally[r["class"]] = tally.get(r["class"], 0) + 1
    done = {r["title"] for r in results}

    def pair(t):
        zpath = os.path.join(a.dir, t + ".zip")
        td = tempfile.mkdtemp(prefix="tcorpz_")
        try:
            cas = unpack(zpath, td) if os.path.exists(zpath) else None
            ref = run_one(a.ref, cas, times) if cas else None
            return ref, run_one(a.zb, cas, times) if cas else None
        finally:
            shutil.rmtree(td, ignore_errors=True)

    todo = [t for t in titles if t not in done]
    pool = ThreadPoolExecutor(a.jobs)
    for t, (ref, zb) in zip(todo, pool.map(pair, todo)):
        i = titles.index(t) + 1
        cls, apart = classify(ref, zb, last)
        tally[cls] = tally.get(cls, 0) + 1
        row = {"title": t, "class": cls, "apart": apart,
               "ref": {k: {"pc": c["pc"], "curlin": c["curlin"], "mode": D.mode_of(c["regs"]),
                           "sha": hashlib.sha1(c["vram"]).hexdigest()[:10],
                           "text": D.screen_text(c)[-3:]} for k, c in (ref or {}).items()},
               "zb": {k: {"pc": c["pc"], "curlin": c["curlin"], "mode": D.mode_of(c["regs"]),
                          "sha": hashlib.sha1(c["vram"]).hexdigest()[:10],
                          "text": D.screen_text(c)[-3:]} for k, c in (zb or {}).items()}}
        results.append(row)
        rl, zl = row["ref"].get(last, {}), row["zb"].get(last, {})
        print(f"[{i:2d}/{len(titles)}] {cls:11s} {str(apart):>6s}  ref {rl.get('mode')} "
              f"L{rl.get('curlin')}  zb {zl.get('mode')} L{zl.get('curlin')}  {t}", flush=True)
        json.dump({"times": times, "results": results, "tally": tally}, open(a.out, "w"),
                  indent=1)
    print("TALLY", json.dumps(tally, sort_keys=True))
    print(probe_refcache.summary())


if __name__ == "__main__":
    main()
