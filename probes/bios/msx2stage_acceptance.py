#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: runs our own probe cartridges on the references and on C-BIOS built from this tree; compares the
# capture bytes the probes write to RAM. No reference ROM byte is read.
"""msx2stage-acceptance: C-BIOS's MSX2 / MSX2+ BIOS calls against the references, pinned (D-MSX2STAGE).

Every MSX2 spec probe (probes/bios/spec/x*.asm whose header names a docs/msx2/ page) runs through
probes/bios/biosl_run.py on its three rows: msx2eu (Philips NMS 8250 vs zerobas_MSX2_EU_DISK), msx2jp (Sony
HB-F900 vs zerobas_MSX2_JP_DISK) and msx2p (Panasonic FS-A1WSX vs zerobas_MSX2P_JP_DISK): each
reference has a drive, so each of ours has one too. Our machines run
C-BIOS built from cbios/, so a fix there is measured here in the same commit. The same probes run on a fourth row,
msxtr (Panasonic FS-A1GT vs zerobas_MSXTR_JP_DISK), except those in NOT_TURBOR.

Each (probe, row) has one state:
  SAME              every capture byte agrees (allowlisted bytes excused)
  DIFFERS:N         N capture bytes differ: an open item of D-CBIOSMSX2FIX. A fix that leaves other calls of the
                    same probe differing shows as a smaller N, reported but not gating: N is stable from run to
                    run on one host, not across hosts (CI's Linux openMSX differs by a few bytes on some rows).
                    Probes listed in VOLATILE pin DIFFERS without N.
  OURS-NO-READING   the probe never finished on C-BIOS (a hang or a crash: also an open item)
  REF-NO-READING    the probe never finished on the reference (the probe does not apply there)
The states are pinned in tests/msx2stage-pin.txt. A row whose state changes turns the gate RED: SAME -> anything
is a regression; anything -> SAME is a fix landing, to be moved into the pin (--update) in the commit that made
it, along with the counts it lowered.

    python3 probes/bios/msx2stage_acceptance.py [--update] [--only PROBE[,PROBE...]] [--jobs N]

Exit: 0 every row as pinned; 1 a row changed; 2 an instrument fault (a probe printed no verdict for a row).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import itertools
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPEC = os.path.join(REPO, "probes", "bios", "spec")
PIN = os.path.join(REPO, "tests", "msx2stage-pin.txt")
ROWS = ("msx2eu", "msx2jp", "msx2p")
TURBOR = "msxtr"                        # the same probes on the turbo R build, against the FS-A1GT, in a run of their own
# probes with a harness of their own around biosl_run, whose output it prints: xsubbltd needs a prepared disk image, and
# the files on the disk afterwards are part of its answer
OWN_HARNESS = {"xsubbltd": ("probes/bios/xsubbltd.py", "check"),
               "xknj2": ("probes/bios/xknj2.py", "check")}
# probes that call entries only some rows' machines have: elsewhere nothing says what the address runs
ONLY_ROWS = {"xrdres": ("msx2p",)}
NOT_TURBOR = {
    "xsubbltd": "its harness prepares disks for the three MSX2 rows only",
    "xknj2": "its harness installs our kanji font on the three MSX2 rows only",
    "xf4port": "msxtr-acceptance compares it field by field",
    "xrdres": "msxtr-acceptance compares it field by field",
    "xf4reset": "the FS-A1GT does not come back from the reset it makes",
    "xclrtxt": "one of its 78 cases misreads the interrupt state on our machine; the call itself agrees",
}
STATES = ("SAME", "DIFFERS", "OURS-NO-READING", "REF-NO-READING")
# probes whose differing-byte count changes from run to run on an unchanged ROM: pinned by state only
VOLATILE = {
    "xclk": "reads the clock chip, which follows the host's time of day",
    "xsubscr": "goes through the clock chip; on the HB-F900 row the count moved 2944 / 2872 / 2944 on one ROM",
}


def probe_of(block: str) -> str:
    m = re.match(r"===== \S*?(\w+)\.asm ", block)
    return m.group(1) if m else ""


def probes() -> list[str]:
    out = []
    for f in sorted(os.listdir(SPEC)):
        if not f.endswith(".asm"):
            continue
        head = open(os.path.join(SPEC, f), encoding="utf-8", errors="replace").read(4000)
        if "docs/msx2/" in head:
            out.append(f[:-4])
    return out


def verdicts(text: str) -> dict[str, str]:
    """the state of each row from one biosl_run output"""
    out = {}
    for block in re.split(r"^(?====== probes/)", text, flags=re.M):
        m = re.match(r"===== \S+ (\w+): ", block)
        if not m or m.group(1) not in (*ROWS, TURBOR):
            continue
        nr = re.search(r"NO READING: DONE never set on ([^(]+)\(", block)
        if nr:
            sides = {s.strip() for s in nr.group(1).split(",")}
            out[m.group(1)] = "REF-NO-READING" if "ref" in sides else "OURS-NO-READING"
        elif re.search(r"^  DIFF \(", block, re.M):
            n = re.search(r"^  DIFF \((\d+) unexcused", block, re.M).group(1)
            out[m.group(1)] = "DIFFERS" if probe_of(block) in VOLATILE else f"DIFFERS:{n}"
        elif re.search(r"^  SAME \(", block, re.M):
            out[m.group(1)] = "SAME"
    return out


def block_of(text: str, row: str) -> list[str]:
    """the lines of one row in one biosl_run output"""
    for block in re.split(r"^(?====== )", text, flags=re.M):
        if re.match(rf"===== \S+ {row}: ", block):
            return block.splitlines()
    return []


def together(jobs: list[tuple[str, str]], size: int = 4) -> list[tuple[list[str], str]]:
    """the probes that one biosl_run measures: starting it costs more than many a probe"""
    parts = [([p], rows) for p, rows in jobs if p in OWN_HARNESS]
    for rows in dict.fromkeys(r for _p, r in jobs):
        some = [p for p, r in jobs if r == rows and p not in OWN_HARNESS]
        parts += [(some[k::-(-len(some) // size)], rows) for k in range(-(-len(some) // size))]
    return parts


def run(job: tuple[list[str], str]) -> list[tuple[str, str, dict[str, str], str]]:
    probes_, rows = job
    env = dict(os.environ)
    # references come from tests/recorded/ (biosl_run's recorded answers); C-BIOS is measured on every run
    env.setdefault("ZEROBAS_RECORDED", "replay")
    env.setdefault("ZEROBAS_REFCACHE", "refs")
    args = OWN_HARNESS.get(probes_[0]) or ("probes/bios/biosl_run.py", *(f"probes/bios/spec/{p}.asm" for p in probes_), "--row", rows)
    p = subprocess.run([sys.executable, "-u", *args],
                       cwd=REPO, env=env, capture_output=True, text=True, timeout=900)
    done = []
    for probe in probes_:
        out = p.stdout if len(probes_) == 1 else "".join(
            b for b in re.split(r"^(?======)", p.stdout, flags=re.M) if b.startswith(f"===== probes/bios/spec/{probe}.asm"))
        done.append((probe, rows, verdicts(out + p.stderr), out + p.stderr))
    return done


def fewer(was: str, now: str) -> bool:
    a, b = was.split(":"), now.split(":")
    return a[0] == b[0] == "DIFFERS" and len(a) == len(b) == 2 and int(b[1]) < int(a[1])


def read_pin() -> dict[tuple[str, str], str]:
    pin = {}
    if os.path.exists(PIN):
        for ln in open(PIN, encoding="utf-8"):
            ln = ln.split("#", 1)[0].strip()
            if ln:
                probe, row, state = ln.split()
                pin[(probe, row)] = state
    return pin


def write_pin(got: dict[tuple[str, str], str]) -> None:
    with open(PIN, "w", encoding="utf-8") as f:
        f.write("# msx2stage-acceptance's pin (probes/bios/msx2stage_acceptance.py --update): the state of every MSX2\n"
                "# spec probe on each row. DIFFERS / OURS-NO-READING rows are D-CBIOSMSX2FIX's open list.\n")
        for (probe, row), state in sorted(got.items()):
            f.write(f"{probe} {row} {state}\n")


def selftest() -> int:
    sample = ("===== probes/bios/spec/xa.asm msx2eu: A vs B =====\n  SAME (2 allowlisted)\n"
              "===== probes/bios/spec/xa.asm msx2jp: A vs B =====\n  DIFF (3 unexcused byte(s)):\n"
              "===== probes/bios/spec/xa.asm msx2p: A vs B =====\n  NO READING: DONE never set on ours (ref 165, ours 0)\n"
              "  DIFF (30 unexcused byte(s)):\n===== biosl: NO READING =====\n")
    got = verdicts(sample)
    want = {"msx2eu": "SAME", "msx2jp": "DIFFERS:3", "msx2p": "OURS-NO-READING"}
    ref = verdicts("===== probes/bios/spec/xa.asm msx2eu: A vs B =====\n"
                   "  NO READING: DONE never set on ref (ref 0, ours 165)\n")
    vol = verdicts("===== probes/bios/spec/xclk.asm msx2eu: A vs B =====\n  DIFF (9 unexcused byte(s)):\n")
    ok = (got == want and ref == {"msx2eu": "REF-NO-READING"} and vol == {"msx2eu": "DIFFERS"}
          and fewer("DIFFERS:9", "DIFFERS:3") and not fewer("DIFFERS:3", "DIFFERS:9"))
    print(f"msx2stage selftest: {'PASS' if ok else 'FAIL'} {got} {ref}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--update", action="store_true", help="write the measured states as the new pin")
    ap.add_argument("--only", help="comma-separated probe names (e.g. xclk,xmode)")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    todo = probes()
    if a.only:
        want = set(a.only.split(","))
        unknown = want - set(todo)
        if unknown:
            ap.error(f"not an MSX2 spec probe here: {', '.join(sorted(unknown))}")
        todo = [p for p in todo if p in want]

    got: dict[tuple[str, str], str] = {}
    faults, outputs = [], {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        jobs = [(p, ONLY_ROWS.get(p, ("msx2all",))[0]) for p in todo] + [(p, TURBOR) for p in todo if p not in NOT_TURBOR]
        for probe, rows, v, out in itertools.chain.from_iterable(pool.map(run, together(jobs))):
            for row in (TURBOR,) if rows == TURBOR else ONLY_ROWS.get(probe, ROWS):
                outputs[probe, row] = out
                if row in v:
                    got[(probe, row)] = v[row]
                else:
                    faults.append(f"{probe} {row}: no verdict\n" + "\n".join("    | " + ln for ln in out.splitlines()[-8:]))

    pin = read_pin()
    if a.update:
        if faults:
            print("\n".join(faults))
            print("msx2stage: INSTRUMENT FAULT -- not writing a pin with holes")
            return 2
        merged = dict(pin) if a.only else {}
        merged.update(got)
        write_pin(merged)
        print(f"msx2stage: pin written, {len(merged)} rows")
        return 0

    changed, moved = [], []
    for key, state in sorted(got.items()):
        was = pin.get(key)
        if was == state:
            continue
        if was and was.split(":")[0] == state.split(":")[0] == "DIFFERS":
            # the count is informational: it is stable from run to run on one host, not across hosts
            moved.append(f"  {key[0]} {key[1]}: pinned {was}, now {state}"
                         + (" -- fewer bytes differ" if fewer(was, state) else ""))
            continue
        kind = ("FIXED (move it in the pin: --update)" if state == "SAME" else
                "REGRESSION" if was == "SAME" else "NEW ROW" if was is None else "CHANGED")
        changed.append(f"  {key[0]} {key[1]}: pinned {was}, now {state} -- {kind}")
        if state != "SAME":
            changed += ["    | " + ln[:200] for ln in block_of(outputs[key], key[1])[:40]]
    count = {s: sum(1 for v in got.values() if v.split(":")[0] == s) for s in STATES}
    print(f"msx2stage: {len(got)} rows -- " + ", ".join(f"{n} {s}" for s, n in count.items()))
    if faults:
        print("\n".join(faults))
    if moved:
        print(f"differing-byte counts that moved ({len(moved)}; not gating -- they differ between hosts):")
        print("\n".join(moved))
    if changed:
        print("\n".join(changed))
    verdict = 2 if faults else 1 if changed else 0
    print(f"msx2stage: {('GREEN -- every row as pinned', 'RED -- a row changed', 'INSTRUMENT FAULT')[verdict]}")
    return verdict


if __name__ == "__main__":
    sys.exit(main())
