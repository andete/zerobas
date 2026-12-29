#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""D-DISKRUN (2026-10-21, Joost: a disk test run like the earlier tape run): boot
every image of a disk COLLECTION on the National CF-3300 (the MSX1 disk reference)
and on zerobas's disk machine, and compare what is on screen.

Black box only. Each image is COPIED to a fresh /tmp directory first (the run writes
nothing back to the collection), booted with `-diska`, run with the throttle off,
and at each capture time the probe reads VRAM (16 KB), the VDP registers and the
PC. Nothing in an image is decoded or disassembled -- the software is RUN.
🔒 The collection's location is never written into this repo: pass it with
DISKCORPUS_DIR, or --dir. Joost, 2026-10-20: the private `my_disks` folder is NOT
test data -- this tool refuses a directory of that name.

  per image:  ref / zb  VRAM sha  screen mode  PC  ->  class
    SAME      VRAM byte-identical at the last capture
    NEAR      < 128 VRAM bytes apart (an animation phase, a clock digit)
    DIFF      both show something, far apart
    REF-BLANK the CF-3300 shows only its own boot screen state at every capture
              (MSX2-only software, an unbootable image, a data disk) -- not ours
    ZB-ONLY   zerobas shows something the CF-3300 does not (rare; read it)
    ERROR     a machine did not run

    DISKCORPUS_DIR=... python3 -u probes/disk/diskcorpus_run.py [--limit N] [--only SUBSTR]
        [--times 20,45] [--out /tmp/diskcorpus.json]
"""
import argparse, hashlib, json, os, shutil, signal, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight  # noqa: E402
import probe_refcache  # noqa: E402

OMSX = omsx_preflight.find_omsx()
REF, ZB = "National_CF-3300", "zerobas_MSX1_EU_DISK"
EXTS = (".dsk", ".di1", ".di2", ".xsa")


def run_one(machine: str, image: str, times: list[float], typed: str | None = None) -> dict | None:
    td = tempfile.mkdtemp(prefix="dcorp_")
    ext = os.path.splitext(image)[1].lower()
    dsk = os.path.join(td, "d" + (".xsa" if ext == ".xsa" else ".dsk"))
    shutil.copy(image, dsk)
    out = os.path.join(td, "cap.txt")
    lines = ["set throttle off",
             "proc __cap {tag} {",
             f"  set f [open {{{out}}} a]",
             "  binary scan [debug read_block VRAM 0 16384] H* v",
             "  set r {}",
             "  for {set i 0} {$i < 8} {incr i} { lappend r [vdpreg $i] }",
             "  binary scan [debug read_block memory 0xF41C 2] H* cl",
             # On a reference the capture writes only the classifier's bucket -- 32768 when the PC is in $8000-$F37F
             # (a program in RAM), else 0 -- because the classifier needs nothing finer and the cached reference rows
             # (probe_refcache) are keyed on this output. zerobas's own PC is written as is.
             ("  puts $f \"$tag [expr {([reg pc] >= 0x8000 && [reg pc] < 0xF380) ? 32768 : 0}] $r $cl $v\""
              if not machine.startswith("zerobas") else "  puts $f \"$tag [reg pc] $r $cl $v\""),
             "  close $f",
             "}"]
    for k, t in enumerate(times):
        lines.append(f"after time {t} {{ __cap T{t:g} }}")   # T20, T4.25 (roboseries)
    end = times[-1] + 0.5
    if typed:
        # after the last capture, type a command at whatever is on screen and capture
        # again 6 s later (tag F): FILES at a BASIC prompt is the Disk BASIC check
        lines.append(f'after time {times[-1] + 0.2} {{ type "{typed}\\r" }}')
        lines.append(f"after time {times[-1] + 6.0} {{ __cap F }}")
        end = times[-1] + 6.5
    lines.append(f"after time {end} {{ exit }}")
    tcl = os.path.join(td, "s.tcl")
    open(tcl, "w").write("\n".join(lines) + "\n")
    cmd = [OMSX, "-machine", machine, "-diska", dsk, "-command",
           "set renderer none; set sound_driver null", "-script", tcl]
    def run():
        proc = subprocess.Popen(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
        deadline = time.time() + 30 + times[-1] * 2
        while proc.poll() is None and time.time() < deadline:
            time.sleep(0.2)
        if proc.poll() is None:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            time.sleep(1)
            if proc.poll() is None:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            return "TIMEOUT"
        return "OK"
    try:
        # D-REFBYPASS (2026-11-04, Joost: "Cache it, then re-run"): the launch goes
        # through the reference store -- the CF-3300's reading of an image is a
        # constant, so a re-run boots only the machine whose ROM moved. The disk is
        # keyed by its bytes (a fresh /tmp copy per run); it is an INPUT only here,
        # the corpus never reads it back. A watchdog kill is never stored.
        probe_refcache.cached_run(cmd, [out], run, media=[dsk],
                                  ok=lambda v: v != "TIMEOUT")
        caps = {}
        if os.path.exists(out):
            for ln in open(out):
                p = ln.split()
                tag, pc, regs, cl, v = p[0], int(p[1]), [int(x) for x in p[2:10]], p[10], p[11]
                curlin = int(cl[2:4] + cl[0:2], 16)
                caps[tag] = {"pc": pc, "regs": regs, "curlin": curlin, "vram": bytes.fromhex(v)}
        return caps or None
    finally:
        shutil.rmtree(td, ignore_errors=True)


def mode_of(regs):
    m1, m2, m3 = (regs[1] >> 4) & 1, (regs[1] >> 3) & 1, (regs[0] >> 1) & 1
    return {(1, 0, 0): "S0", (0, 0, 0): "S1", (0, 0, 1): "S2", (0, 1, 0): "S3"}.get((m1, m2, m3), "?")


def screen_text(cap) -> list[str]:
    """The text rows of a SCREEN 0 / 1 capture (name table, 7-bit ASCII), blank rows
    dropped; [] for a graphics mode."""
    r, v = cap["regs"], cap["vram"]
    mode = mode_of(r)
    if mode not in ("S0", "S1"):
        return []
    nt, w = (r[2] & 0x0F) * 0x400, (40 if mode == "S0" else 32)
    rows = []
    for row in range(24):
        line = "".join(chr(b) if 32 <= b < 127 else " " for b in v[nt + row * w: nt + row * w + w])
        if line.strip():
            rows.append(line.rstrip())
    return rows


LOGO_ROWS = {"MSX", "MSX system", "version 1.0", "Copyright 1983 by Microsoft"}


def is_logo(rows) -> bool:
    """🔴 2026-11-07: a machine still on its BOOT LOGO is not running a program. The
    CF-3300 sat on its logo (SCREEN 1, CURLIN = 0 -- not $FFFF) for GAUNT.DSK at 15..90 s
    and was scored RUNNING. True when every non-blank row is one of the logo's rows
    (spaces collapsed; the logo is drawn in pieces, so a subset counts)."""
    rows = [" ".join(r.split()) for r in (rows or []) if r.strip()]
    return bool(rows) and all(r in LOGO_ROWS for r in rows)


def is_unsettled(curlin, pc, mode, text) -> bool:
    """🔴 2026-11-11: a BLANK text screen with CURLIN 0 and the PC in ROM is not a reading.
    CURLIN 0 is also the work area BEFORE BASIC sets it, so one sample cannot tell a
    machine still booting from a program that keeps a blank text screen (zerobas's
    Seedofda / quinpl rows, the CF-3300's GAUNT row read RUNNING on exactly this).
    UNSETTLED is reported as itself, never as RUNNING or PROMPT."""
    if text is None:                  # a row that KEPT no screen is not a blank screen
        return False
    rows = [r for r in text if r.strip()]
    return (not rows and curlin == 0 and mode in ("S0", "S1")
            and not 0x8000 <= pc < 0xF380)


def state_of(cap) -> str:
    """RUNNING: a BASIC program is executing (the published CURLIN, $F41C, is not
    $FFFF -- both machines keep it there), or the PC is in RAM, or the screen is a
    graphics mode: the disk's own program has the machine. PROMPT: direct mode, text
    screen. 🔴 The PC alone cannot tell: a BASIC program runs in the ROM interpreter
    and waits for a key in the BIOS exactly as the prompt does (BREAKER, smoke run)."""
    # 🔴 2026-11-07: NOT a PC in the BIOS's own RAM ($F380 up: the hooks, CALSLT's
    # clprim). One interrupt sampled at $FD9A (H.TIMI) read as "the disk's program
    # has the machine" -- SDSNAT1C, UR-1 (zerobas) and Multiple (CF-3300) were
    # BOTH-RUN on that alone while the screens said otherwise (SDSNAT1C: SCREEN 2 and
    # a program there, SCREEN 1 and no line here), and GAUNT flipped class on a
    # layout-only change with an identical screen.
    if is_logo(screen_text(cap)):
        return "PROMPT"
    if is_unsettled(cap["curlin"], cap["pc"], mode_of(cap["regs"]), screen_text(cap)):
        return "UNSETTLED"
    if (cap["curlin"] != 0xFFFF or 0x8000 <= cap["pc"] < 0xF380
            or mode_of(cap["regs"]) not in ("S0", "S1")):
        return "RUNNING"
    return "PROMPT"


def files_listed(cap) -> list[str]:
    """The 8.3 names a FILES listing put on screen, normalised (`NAME    .EXT`
    -> NAME.EXT), in screen order."""
    import re
    names = []
    for line in screen_text(cap):
        if "BASIC version" in line:         # the start-up text's `2.1` is no file name
            continue
        for m in re.finditer(r"([A-Z0-9_$#&!%'()@^{}~-]{1,8})\s*\.\s*([A-Z0-9_$#&!%'()@^{}~-]{0,3})", line):
            names.append(f"{m.group(1)}.{m.group(2)}")
    return names


def classify(ref, zb):
    if not ref or not zb:
        return "ERROR", None
    last = max((t for t in ref if t != "F"), key=lambda t: float(t[1:]))
    if last not in zb:
        return "ERROR", None
    sr, sz = state_of(ref[last]), state_of(zb[last])
    if "UNSETTLED" in (sr, sz):
        return "UNSETTLED", ("ref" if sr == "UNSETTLED" else "") + ("zb" if sz == "UNSETTLED" else "")
    if sr == "RUNNING" and sz == "RUNNING":
        apart = sum(1 for x, y in zip(ref[last]["vram"], zb[last]["vram"]) if x != y)
        return "BOTH-RUN", apart
    if sr == "RUNNING":
        return "ZB-NOBOOT", None          # the reference runs the disk, we sit at a prompt
    if sz == "RUNNING":
        return "ZB-ONLY", None
    if "F" not in ref or "F" not in zb:
        return "PROMPT-NOFILES", None
    fr, fz = files_listed(ref["F"]), files_listed(zb["F"])
    if not fr and not fz:
        return "FILES-EMPTY", None
    return ("FILES-SAME" if fr == fz else "FILES-DIFF"), (len(fr), len(fz))


def summary_state(curlin, pc, mode, text=None) -> str:
    """state_of, from a stored row's summary fields instead of a capture."""
    if is_logo(text):
        return "PROMPT"
    if is_unsettled(curlin, pc, mode, text):
        return "UNSETTLED"
    if curlin != 0xFFFF or 0x8000 <= pc < 0xF380 or mode not in ("S0", "S1"):  # (state_of's rule)
        return "RUNNING"
    return "PROMPT"


def rerun_zb(a, names, times) -> int:
    """--reuse-ref: zerobas only, classified against the previous run's reference
    summary (state from CURLIN / PC / mode, FILES from its listing)."""
    prev = {r["image"]: r for r in json.load(open(a.reuse_ref))["results"]}
    want = {c for c in a.classes.split(",") if c}
    rows, tally = [], {}
    for i, n in enumerate(names, 1):
        old = prev.get(n)
        if old is None or (want and old["class"] not in want):
            continue
        zb = run_one(ZB, os.path.join(a.dir, n), times, typed="FILES")
        last = max((t for t in zb or {} if t != "F"), key=lambda t: float(t[1:])) if zb else None
        if not zb or last is None:
            cls = "ERROR"
        else:
            sr = summary_state(old["ref_curlin"], old["ref_pc"], old["ref_mode"],
                               old.get("ref_text"))
            sz = state_of(zb[last])
            if "UNSETTLED" in (sr, sz):
                cls = "UNSETTLED"
            elif sr == "RUNNING" and sz == "RUNNING":
                cls = "BOTH-RUN"
            elif sr == "RUNNING":
                cls = "ZB-NOBOOT"
            elif sz == "RUNNING":
                cls = "ZB-ONLY"
            else:
                fr, fz = old["ref_files"] or [], files_listed(zb["F"]) if "F" in zb else []
                cls = ("FILES-EMPTY" if not fr and not fz
                       else "FILES-SAME" if fr == fz else "FILES-DIFF")
        tally[cls] = tally.get(cls, 0) + 1
        row = {"image": n, "class": cls, "was": old["class"],
               "zb_mode": mode_of(zb[last]["regs"]) if last else None,
               "zb_pc": zb[last]["pc"] if last else None,
               "zb_curlin": zb[last]["curlin"] if last else None,
               "zb_files": files_listed(zb["F"]) if zb and "F" in zb else None,
               "zb_text": screen_text(zb[last]) if last else None}
        # the reference fields travel with every row (2026-11-01): a re-run's
        # output used to drop them, so each later re-run leaned on the FIRST full
        # run's file -- in /tmp, cleaned, and the whole chain went with it
        # ref_text too (2026-11-11): without it every later re-run's is_logo /
        # is_unsettled saw NO reference screen at all (diskcorpus_f37.json has none)
        row.update({k: old[k] for k in ("ref_curlin", "ref_pc", "ref_mode", "ref_files",
                                         "ref_text") if k in old})
        rows.append(row)
        print(f"[{i:3d}/{len(names)}] {old['class']:10s} -> {cls:10s} zb {row['zb_mode']} "
              f"pc={row['zb_pc']!s:>5s} curlin={row['zb_curlin']!s:>5s}  {n}", flush=True)
        json.dump({"times": times, "reuse_ref": a.reuse_ref, "results": rows, "tally": tally},
                  open(a.out, "w"), indent=1)
    print("TALLY", json.dumps(tally, sort_keys=True))
    return 0


def rescore(path, ref_path=None) -> int:
    """--rescore: today's state rules over stored rows (2026-11-11, D-DISKRUN's UNSETTLED).
    The FILES classes need the listing, which a stored row keeps; BOTH-RUN keeps no
    VRAM distance here (the summary has none)."""
    rows = json.load(open(path))["results"]
    if ref_path:                      # the reference rows, where this file dropped them
        refs = {x["image"]: x for x in json.load(open(ref_path))["results"]}
        for r in rows:
            src = refs.get(r["image"], {})
            for k in ("ref_curlin", "ref_pc", "ref_mode", "ref_files", "ref_text"):
                if k not in r and k in src:
                    r[k] = src[k]
    tally, moved = {}, []
    for r in rows:
        if "ref_text" not in r or "zb_text" not in r:
            cls = r["class"]
        else:
            sr = summary_state(r["ref_curlin"], r["ref_pc"], r["ref_mode"], r["ref_text"])
            sz = summary_state(r["zb_curlin"], r["zb_pc"], r["zb_mode"], r["zb_text"])
            if "UNSETTLED" in (sr, sz):
                cls = "UNSETTLED"
            elif sr == "RUNNING" and sz == "RUNNING":
                cls = "BOTH-RUN"
            elif sr == "RUNNING":
                cls = "ZB-NOBOOT"
            elif sz == "RUNNING":
                cls = "ZB-ONLY"
            else:
                fr, fz = r.get("ref_files") or [], r.get("zb_files") or []
                cls = ("FILES-EMPTY" if not fr and not fz
                       else "FILES-SAME" if fr == fz else "FILES-DIFF")
            if cls != r["class"]:
                moved.append(f"{r['image']}: {r['class']} -> {cls}  (ref {sr} {r['ref_mode']} "
                             f"CURLIN {r['ref_curlin']} PC {'ram' if r['ref_pc'] and 0x8000 <= r['ref_pc'] < 0xF380 else 'rom'}; zb {sz} "
                             f"{r['zb_mode']} CURLIN {r['zb_curlin']} PC ${r['zb_pc']:04X})")
        tally[cls] = tally.get(cls, 0) + 1
    for m in moved:
        print(m)
    print(f"{len(rows)} rows, {len(moved)} moved: " +
          ", ".join(f"{k} {v}" for k, v in sorted(tally.items())))
    return 0


def main() -> int:
    global REF, ZB
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.environ.get("DISKCORPUS_DIR"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--times", default="20,45")
    # not /tmp: the 2026-10-21 run's JSON was lost there, and --reuse-ref / the
    # zerobas-only re-run need it (2026-11-04)
    ap.add_argument("--out", default=os.path.expanduser("~/.cache/zerobas/diskcorpus.json"))
    ap.add_argument("--resume", action="store_true", help="keep --out's rows, run the rest")
    ap.add_argument("--reuse-ref", metavar="PREV_JSON",
                    help="run ZEROBAS ONLY, against the reference rows a previous --out holds "
                         "(the reference does not change between zerobas fixes)")
    ap.add_argument("--classes", default="",
                    help="with --reuse-ref: only the images whose PREVIOUS class is in this "
                         "comma list (e.g. ZB-NOBOOT,ZB-ONLY,FILES-DIFF,FILES-EMPTY)")
    ap.add_argument("--rescore", metavar="JSON",
                    help="OFFLINE: re-classify a previous --out's stored rows with today's "
                         "rules (both sides from their summary fields); no emulator, no disks")
    ap.add_argument("--rescore-ref", metavar="JSON",
                    help="with --rescore: take missing reference fields from this run's rows")
    ap.add_argument("--ref", default=REF, help="the reference machine (an MSX2: Philips_NMS_8250)")
    ap.add_argument("--zb", default=ZB, help="our machine beside it (zerobas_MSX2_EU_DISK)")
    a = ap.parse_args()
    REF, ZB = a.ref, a.zb
    if a.rescore:
        return rescore(a.rescore, a.rescore_ref)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    if not a.dir or not os.path.isdir(a.dir):
        sys.exit("give the collection with DISKCORPUS_DIR or --dir")
    if os.path.basename(os.path.normpath(a.dir)).lower() == "my_disks":
        sys.exit("REFUSED: my_disks is private, not test data (Joost, 2026-10-20)")
    times = [float(x) for x in a.times.split(",")]
    names = sorted(n for n in os.listdir(a.dir) if os.path.splitext(n)[1].lower() in EXTS
                   and os.path.isfile(os.path.join(a.dir, n))   # a DIRECTORY named *.dsk
                   and a.only.lower() in n.lower())             # exists in the wild
    if a.limit:
        names = names[:a.limit]
    results, tally = [], {}
    if a.reuse_ref:
        return rerun_zb(a, names, times)
    if a.resume and os.path.exists(a.out):
        prev = json.load(open(a.out))
        results = prev["results"]
        for r in results:
            tally[r["class"]] = tally.get(r["class"], 0) + 1
    done = {r["image"] for r in results}
    for i, n in enumerate(names, 1):
        if n in done:
            continue
        img = os.path.join(a.dir, n)
        ref = run_one(REF, img, times, typed="FILES")
        zb = run_one(ZB, img, times, typed="FILES")
        cls, apart = classify(ref, zb)
        tally[cls] = tally.get(cls, 0) + 1
        last = max((t for t in ref if t != "F"), key=lambda t: float(t[1:])) if ref else None
        row = {"image": n, "class": cls, "apart": apart,
               "ref_mode": mode_of(ref[last]["regs"]) if ref else None,
               "zb_mode": mode_of(zb[last]["regs"]) if zb and last in zb else None,
               "ref_pc": ref[last]["pc"] if ref else None,
               "zb_pc": zb[last]["pc"] if zb and last in zb else None,
               "ref_curlin": ref[last]["curlin"] if ref else None,
               "zb_curlin": zb[last]["curlin"] if zb and last in zb else None,
               "ref_sha": hashlib.sha1(ref[last]["vram"]).hexdigest()[:10] if ref else None,
               "zb_sha": hashlib.sha1(zb[last]["vram"]).hexdigest()[:10] if zb and last in zb else None,
               "ref_files": files_listed(ref["F"]) if ref and "F" in ref else None,
               "zb_files": files_listed(zb["F"]) if zb and "F" in zb else None,
               "ref_text": screen_text(ref[last]) if ref else None,
               "zb_text": screen_text(zb[last]) if zb and last in zb else None}
        results.append(row)
        print(f"[{i:3d}/{len(names)}] {cls:9s} {str(apart):>6s}  ref {row['ref_mode']} "
              f"pc={('ram' if row['ref_pc'] else 'rom') if row['ref_pc'] is not None else '-':>5s}  zb {row['zb_mode']} pc={row['zb_pc']!s:>5s}  {n}",
              flush=True)
        json.dump({"times": times, "results": results, "tally": tally}, open(a.out, "w"), indent=1)
    print("TALLY", json.dumps(tally, sort_keys=True))
    print(probe_refcache.summary())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
