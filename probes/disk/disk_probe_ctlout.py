#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-CTLOUTPUT: Ctrl-C and Ctrl-S typed WHILE MSX-DOS prints, against the CF-3300 (`make ctlout-acceptance`).

Both machines boot the reference DOS disk (disk_probe_dossession's harness) with BIG.TXT (200 numbered lines) added,
and at A> type `TYPE BIG.TXT`; 8 s later -- while the lines print on both machines -- one of:

    ctrlc    Ctrl-C                        -> STOPPED: `^C` on the screen, A> long before the file's end
    ctrlsx   Ctrl-S, then `x` 3 s later    -> PAUSED: the whole file, and a CLEAN A> (the resuming key eaten)
    letter   `x`                           -> TYPE-AHEAD: the whole file, then `A>x` (the key kept)
    stop     the STOP key                  -> not a pause under MSX-DOS: the whole file, a clean A>
    stopx    STOP, then `x` 3 s later      -> the whole file, then `A>x`
    ctrlstop CTRL+STOP                     -> STOPPED, as Ctrl-C

Each run's outcome is classed from its own screen (STOPPED / FULL-CLEAN / FULL-X / other); a row is SAME when the two
machines' classes agree. (The keys go in at 8 s, not earlier: before the file is read, zerobas's disk read masks
interrupts and loses keys -- D-FDCDI's class, evidence/AE_ctlout_fix1.out@a5bdd1314.) Measured and fixed 2026-12-02
(evidence/ctlout_probe.py@a5bdd1314, AE_ctlout1/2.out, AE_ctlout_fix2.out; disk/kernel.asm con_chk).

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
import probe_refcache  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

AT = 8.0
CTRL = "keymatrixdown 6 2; after time 0.1 {type %s}; after time 0.5 {keymatrixup 6 2}"
STOP = "keymatrixdown 7 16; after time 0.3 {keymatrixup 7 16}"
CSTOP = "keymatrixdown 6 2; keymatrixdown 7 16; after time 0.3 {keymatrixup 7 16; keymatrixup 6 2}"
ROWS = {
    "ctrlc": (f"after time {AT} {{{CTRL % 'c'}}}", "STOPPED"),
    "ctrlsx": (f"after time {AT} {{{CTRL % 's'}}}; after time {AT + 3} {{type x}}", "FULL-CLEAN"),
    "letter": (f"after time {AT} {{type x}}", "FULL-X"),
    # the STOP key (matrix row 7, bit 4): alone it does not pause MSX-DOS's output; with CTRL it stops it like ^C
    # (evidence/AE_stopkey.out, 2026-12-10)
    "stop": (f"after time {AT} {{{STOP}}}", "FULL-CLEAN"),
    "stopx": (f"after time {AT} {{{STOP}}}; after time {AT + 3} {{type x}}", "FULL-X"),
    "ctrlstop": (f"after time {AT} {{{CSTOP}}}", "STOPPED"),
}
TEXT = b"".join(b"LINE %03d THE QUICK BROWN FOX JUMPS OVER\r\n" % i for i in range(200)) + b"\x1a"
MACHINES = (("CF", "National_CF-3300"), ("ZB", os.environ.get("DOSSESSION_ZB_MACHINE") or "zerobas_MSX1_EU_DISK"))
D.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4), ("long", "TYPE BIG.TXT", 1)]


def run(machine, inject):
    td = tempfile.mkdtemp(prefix="ctlout_")
    dsk = os.path.join(td, "d.dsk")
    img = bytearray(open(D.DOS, "rb").read())
    fat12_add(img, "BIG", "TXT", TEXT)
    open(dsk, "wb").write(img)
    out = os.path.join(td, "o.txt")
    tcl = D.tcl(out)
    a = D.TYPE_LINE
    assert tcl.count(a) == 1, "next's type"
    tcl = tcl.replace(a, a + "\n  if {$tag eq \"long\"} { " + inject + " }")
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    cmd = ["openmsx", "-machine", machine, "-diska", dsk, "-command",
           "set renderer none; set sound_driver null", "-script", sf]

    def spawn():
        try:
            subprocess.run(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=900)
        except subprocess.TimeoutExpired:
            return "TIMEOUT"
        return None
    # A reference machine's run can be recorded into tests/recorded/ and replayed from there (probes/lib/recorded.py)
    probe_refcache.cached_run(cmd, [out], spawn, media=[dsk], ok=lambda v: v is None)
    lines = open(out).read().splitlines() if os.path.exists(out) else []
    shot = D.render(lines).get("long")
    return shot[1] if shot else None


def classify(rows):
    if rows is None:
        return "NO READING"
    text = "\n".join(rows)
    last = rows[-1].strip() if rows else ""
    # `^C` can fall in the last column and wrap ("...OVER^" / "C"): the rows joined without a break see it too
    if ("^C" in text or "^C" in "".join(rows)) and "LINE 199" not in text:
        return "STOPPED"
    if "LINE 199" in text and last == "A>":
        return "FULL-CLEAN"
    if "LINE 199" in text and last == "A>x":
        return "FULL-X"
    return "OTHER: " + " / ".join(r.strip() for r in rows[-3:])


def main():
    verdict = 0
    for name, (inject, want) in ROWS.items():
        got = {tag: classify(run(m, inject)) for tag, m in MACHINES}
        same = got["CF"] == got["ZB"]
        if any(v == "NO READING" for v in got.values()):
            verdict = max(verdict, 2)
        elif not same:
            verdict = max(verdict, 1)
        note = "" if got["CF"] == want else f"   (the CF-3300's class is not the expected {want}: re-read the row)"
        print(f"{'SAME    ' if same else 'DIVERGES'} {name:7s} CF {got['CF']:12s} ZB {got['ZB']}{note}")
    print({0: "ctlout: every row SAME", 1: "ctlout: DIVERGENCE", 2: "ctlout: NO READING"}[verdict])
    return verdict


if __name__ == "__main__":
    sys.exit(main())
