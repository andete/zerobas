#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DOSDRVBX: a B: (and back an A:) NAMED in a command at A> on a one-drive machine, against the CF-3300
(`make dosdrvbx-acceptance`).

Both machines boot the reference DOS disk (disk_probe_dossession's harness) and at A> type:

    dira    DIR MSX*.*        -> the listing, A>                     (the default drive)
    dirb    DIR B:MSX*.*      -> the swap prompt for B:, waiting     ("Insert diskette for drive B:")
    keyb    a key (Enter)     -> the listing, A>
    dira2   DIR A:MSX*.*      -> the swap prompt for A:, waiting
    keya    a key (Enter)     -> the listing, A>

Each step's screen is classed (PROMPT-B / PROMPT-A / LISTING / other); a row is SAME when the two machines' classes
agree. zerobas listed drive A three times with no prompt until D-DOSDRVBX (2026-12-02): the BDOS FCB functions now
take the drive from the FCB's drive byte ($80 + the named drive) under MSX-DOS (disk/kernel-chanrand.asm fcb_ix / fcb_drv).

Clean room: typed keys in, the screen out; Microsoft's DOS files run as they are. Exit 0 all SAME; 1 a divergence;
2 no reading.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "lib")]
import disk_probe_dossession as D  # noqa: E402
import omsx_preflight  # noqa: E402

STEPS = [("dira", "DIR MSX*.*"), ("dirb", "DIR B:MSX*.*"), ("keyb", ""), ("dira2", "DIR A:MSX*.*"), ("keya", "")]
STABLE = ["dirb", "dira2"]          # steps that end at the swap prompt, not at A>: the screen still is enough
WANT = {"dira": "LISTING", "dirb": "PROMPT-B", "keyb": "LISTING", "dira2": "PROMPT-A", "keya": "LISTING"}
D.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4)] + [(t, x, 3) for t, x in STEPS]
MACHINES = (("CF", "National_CF-3300"), ("ZB", os.environ.get("DOSSESSION_ZB_MACHINE") or "C-BIOS_MSX1_EU_REPACK_DISK"))


def run(machine):
    td = tempfile.mkdtemp(prefix="dosdrvbx_")
    dsk = os.path.join(td, "d.dsk")
    subprocess.run(["cp", D.DOS, dsk], check=True)      # the session's DOS disk (ZEROBAS_DOS_DISK picks another)
    out = os.path.join(td, "o.txt")
    tcl = D.tcl(out)
    b = "{" + " ".join(D.NO_PROMPT) + "}"
    assert tcl.count(b) == 1, "the prompt-free tag list"
    tcl = tcl.replace(b, "{" + " ".join(D.NO_PROMPT + tuple(STABLE)) + "}")
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-diska", dsk, "-command",
                                           "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
    lines = open(out).read().splitlines() if os.path.exists(out) else []
    return D.render(lines)


def classify(shot):
    if not shot:
        return "NO READING"
    rows = [r.strip() for r in shot[1]]
    tail = "\n".join(rows[-4:])
    if "Insert diskette for drive B:" in tail:
        return "PROMPT-B"
    if "Insert diskette for drive A:" in tail:
        return "PROMPT-A"
    if "bytes free" in tail and rows and rows[-1] == "A>":     # DIR's summary, under 1.08 and 1.11 alike
        return "LISTING"
    return "OTHER: " + " / ".join(rows[-3:])


def main():
    shots = {tag: run(m) for tag, m in MACHINES}
    verdict = 0
    for step, _ in STEPS:
        got = {tag: classify(shots[tag].get(step)) for tag, _ in MACHINES}
        same = got["CF"] == got["ZB"]
        if "NO READING" in got.values():
            verdict = max(verdict, 2)
        elif not same:
            verdict = max(verdict, 1)
        note = "" if got["CF"] == WANT[step] else f"   (the CF-3300's class is not the expected {WANT[step]})"
        print(f"{'SAME    ' if same else 'DIVERGES'} {step:6s} CF {got['CF']:10s} ZB {got['ZB']}{note}")
    print({0: "dosdrvbx: every row SAME", 1: "dosdrvbx: DIVERGENCE", 2: "dosdrvbx: NO READING"}[verdict])
    return verdict


if __name__ == "__main__":
    sys.exit(main())
