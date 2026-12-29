#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""cartcorpus_run.py -- does a cartridge start as well with BASIC in the machine as without?

    CARTCORPUS_DIR=... python3 -u probes/programs/cartcorpus_run.py [--set msx1|msx2|msx2p|msxtr] [--jobs 4]
        [--only SUBSTR] [--limit N] [--out FILE.json]

Each cartridge image of a collection is copied to a temporary folder and started on our machine and on a real one. Every three
seconds the screen is read: video memory, the mode, CURLIN. Space is pressed twice, as many games wait for it. The machines do not reach the
game at the same moment, so the last screens are compared with all the other's.

    SAME       both show the same (fewer than 1 in 50 bytes of video memory apart)
    BOTH-RUN   both run a program, the screens differ: a game that moves
    WORSE      it runs on the real machine and not on ours: ours to repair
    BETTER     the other way round
    NEITHER    neither runs it

The collection is private: its place and the names in it stay out of the repository. A file that is only in iCloud is skipped, not fetched.
CLEAN-ROOM: the cartridges are run as black boxes; nothing in them is decoded.
"""
import argparse, hashlib, json, os, shutil, signal, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
# Only the real machines' snapshots are kept: 1.5 MB each, and ours are measured anew every time.
os.environ.setdefault("ZEROBAS_REFCACHE", "refs")
import probe_refcache  # noqa: E402
import probe_tmp  # noqa: E402,F401

SETS = {"msx1": ("zerobas_MSX1_EU", "Philips_VG_8020"), "msx2": ("zerobas_MSX2_EU", "Philips_NMS_8250"),
        "msx2p": ("zerobas_MSX2P_JP", "Panasonic_FS-A1WSX"), "msxtr": ("zerobas_MSXTR_JP", "Panasonic_FS-A1GT")}
TIMES = list(range(9, 43, 3))
SF_DATALESS = 0x40000000


# Cartridges whose bank type is wrong in openMSX's own list: with these they run, with the listed one they do not.
TYPES = {"cc5cd994b44366c0984e59316602b95c008eca03": "ASCII16", "dc26c994cc0914854fd747869bcaafb98d4e3063": "ASCII16",
         "6d7da988b966a2928b6c37a2307dcbb4bcd92539": "KonamiSCC", "be7183464a0959bc70475571f16bac864723249a": "Konami",
         "8d02421692cb8e7449eae060a8b54734078fc15c": "KonamiSCC", "d5fefdce2c3ab28e8a0e335f8421e39b0f62ce97": "KonamiSCC"}


def complete(path):
    """Every snapshot is there and whole: a full disk cuts them short."""
    rows = [ln.split() for ln in open(path)] if os.path.exists(path) else []
    return len(rows) == len(TIMES) and all(len(r) == 6 and len(r[4]) == 4 and len(r[5]) in (0x8000, 0x20000) for r in rows)


def run_one(machine, image):
    td = tempfile.mkdtemp(prefix="ccorp_")
    rom, out, tcl = (os.path.join(td, x) for x in ("c.rom", "cap.txt", "s.tcl"))
    shutil.copy(image, rom)
    with open(tcl, "w") as f:
        f.write("\n".join([
            "set throttle off",
            "proc __cap {} {", f"  set f [open {{{out}}} a]",
            "  binary scan [debug read_block VRAM 0 [expr {min(65536, [debug size VRAM])}]] H* v",
            "  binary scan [debug read_block memory 0xF41C 2] H* cl",
            "  puts $f \"[vdpreg 0] [vdpreg 1] [vdpreg 2] [debug read memory 0xFCAF] $cl $v\"", "  close $f", "}",
            "proc __space {} { keymatrixdown 8 1; after time 0.3 { keymatrixup 8 1 } }",
            "after time 20 __space", "after time 26 __space"]
            + [f"after time {t} __cap" for t in TIMES] + [f"after time {TIMES[-1] + 1} exit"]) + "\n")
    kind = TYPES.get(hashlib.sha1(open(rom, "rb").read()).hexdigest())
    cmd = [omsx_preflight.find_omsx(), "-machine", machine, "-cart", rom, *(["-romtype", kind] if kind else []), "-command", "set renderer none; set sound_driver null",
           "-script", tcl]

    def run():
        p = subprocess.Popen(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        end = time.time() + 120
        while p.poll() is None and time.time() < end:
            time.sleep(0.1)
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
            return "TIMEOUT"
        return "OK"
    try:
        probe_refcache.cached_run(cmd, [out], run, media=[rom], ok=lambda v: v != "TIMEOUT" and complete(out))
        caps = []
        for ln in open(out) if os.path.exists(out) else ():
            a = ln.split()
            r = [int(x) for x in a[:4]]
            caps.append({"regs": r[:3], "scrmod": r[3], "curlin": int(a[4][2:4] + a[4][:2], 16), "vram": bytes.fromhex(a[5])})
        return caps
    finally:
        shutil.rmtree(td, ignore_errors=True)


def text(cap):
    """The rows of a text screen; None in a graphics mode."""
    r0, r1, r2 = cap["regs"]
    if r0 & 0x0E == 4 and r1 & 0x10:
        nt, w = (r2 & 0x7C) << 10, 80
    elif r0 & 0x0E:
        return None
    elif r1 & 0x10:
        nt, w = (r2 & 0x0F) << 10, 40
    elif r1 & 8:
        return None
    else:
        nt, w = (r2 & 0x7F) << 10, 32
    v = cap["vram"]
    rows = ["".join(chr(b) if 32 <= b < 127 else " " for b in v[nt + i * w:nt + i * w + w]).strip() for i in range(24)]
    return [x for x in rows if x]


def runs(caps):
    """Is a program running at the end? Not at BASIC's prompt, not C-BIOS's `no cartridge` text, not one empty screen."""
    if not caps:
        return False
    c = caps[-1]
    if c["scrmod"] > 12 or 3 * sum(x["scrmod"] > 12 for x in caps) > len(caps):     # no such mode, now or often: it has crashed
        return False
    if not any(x["regs"][1] & 0x40 for x in caps[-4:]):     # the display has been off for twelve seconds: a black picture
        return False
    t = text(c)
    if t is None:
        return len(set(c["vram"])) > 3
    s = " ".join(t)
    if not t or "cartridge found" in s.lower() or "Bytes free" in s or t[-1] in ("Ok", "ZB") or any(x in ("Ok", "ZB") for x in t[-3:]):
        return False
    return True


def apart(a, b):
    """The smallest share of different bytes between one of a's last four screens and any of b's."""
    n = [1.0]
    for x in a[-4:]:
        for y in b:
            if x["regs"][:2] == y["regs"][:2]:
                n.append(sum(p != q for p, q in zip(x["vram"], y["vram"])) / len(x["vram"]) if x["vram"] != y["vram"] else 0.0)
    return min(n)


def judge(image, machines):
    z, r = (run_one(m, image) for m in machines)
    rz, rr = runs(z), runs(r)
    near = apart(z, r) if z and r else 1.0
    cls = ("ERROR" if not z or not r else "WORSE" if rr and not rz else "BETTER" if rz and not rr else "NEITHER" if not rz
           else "SAME" if near < 0.02 else "BOTH-RUN")
    last = {k: (v[-1]["scrmod"], (text(v[-1]) or [])[:6]) if v else None for k, v in (("ours", z), ("real", r))}
    return {"image": os.path.basename(image), "class": cls, "apart": round(near, 4), "last": last}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.environ.get("CARTCORPUS_DIR"))
    ap.add_argument("--set", default="msx2", choices=SETS)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    if not a.dir or not os.path.isdir(a.dir):
        sys.exit("give the collection with CARTCORPUS_DIR or --dir")
    files = [os.path.join(a.dir, n) for n in sorted(os.listdir(a.dir)) if n.lower().endswith(".rom") and a.only.lower() in n.lower()]
    here = [f for f in files if not getattr(os.stat(f), "st_flags", 0) & SF_DATALESS]
    print(f"{len(files)} images, {len(files) - len(here)} only in iCloud and skipped", flush=True)
    here = here[:a.limit or None]
    rows, tally = [], {}
    with ThreadPoolExecutor(a.jobs) as e:
        for r in e.map(lambda f: judge(f, SETS[a.set]), here):
            rows.append(r)
            tally[r["class"]] = tally.get(r["class"], 0) + 1
            print(f"{r['class']:8s} {r['apart']:.3f} {r['image']}", flush=True)
            if a.out:
                json.dump({"set": a.set, "rows": rows, "tally": tally}, open(a.out, "w"), indent=1)
    print("TALLY", json.dumps(tally, sort_keys=True))


if __name__ == "__main__":
    main()
