"""D-DISKCONTRACT gap 7: Ctrl-C / Ctrl-S / a letter typed during ONE long STROUT ($09), against the CF-3300.

LONGSTR.COM prints BIG.TXT's 200 numbered lines as a single `$`-terminated string through BDOS $09, then returns.
At A> `LONGSTR` is typed; 8 s later (as disk_probe_ctlout.py) one key goes in. The rows and classes are ctlout's:
STOPPED (^C, the last line never printed), FULL-CLEAN, FULL-X. A row is SAME when the two machines' classes agree.

    python3 -u scratchpad/strout_probe.py
"""
import os, subprocess, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import disk_probe_ctlout as C
import disk_probe_dossession as D
import omsx_preflight
from disk_probe_bdos import fat12_add

TEXT = b"".join(b"LINE %03d THE QUICK BROWN FOX JUMPS OVER\r\n" % i for i in range(200))
COM = bytes([0x11, 0x09, 0x01, 0x0E, 0x09, 0xCD, 0x05, 0x00, 0xC9]) + TEXT + b"$"   # ld de,$0109 / ld c,9 / call 5 / ret
D.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4), ("long", "LONGSTR", 1)]


def run(machine, inject):
    td = tempfile.mkdtemp(prefix="strout_")
    dsk = os.path.join(td, "d.dsk")
    img = bytearray(open(os.path.expanduser("~/Documents/msx/msx/disks/test.dsk"), "rb").read())
    fat12_add(img, "LONGSTR", "COM", COM)
    open(dsk, "wb").write(img)
    out = os.path.join(td, "o.txt")
    tcl = D.tcl(out)
    a = '  if {$tag ne "boot"} { type "$typed\\r" }'
    tcl = tcl.replace(a, a + "\n  if {$tag eq \"long\"} { " + inject + " }")
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-diska", dsk, "-command",
                                           "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
    lines = open(out).read().splitlines() if os.path.exists(out) else []
    shot = D.render(lines).get("long")
    return shot[1] if shot else None


def classify(rows):
    """ctlout's classes, with a `^C` split by the 40-column wrap (`...OVER^` / `C`) still seen as one."""
    if rows and "^C" in "".join(rows) and "LINE 199" not in "\n".join(rows):
        return "STOPPED"
    return C.classify(rows)


ROWS = {k: v for k, v in C.ROWS.items() if k in ("ctrlc", "ctrlsx", "letter", "ctrlstop")}
for name, (inject, _want) in ROWS.items():
    got = {tag: classify(run(m, inject)) for tag, m in C.MACHINES}
    print(f"{'SAME    ' if got['CF'] == got['ZB'] else 'DIVERGES'} {name:9s} CF {got['CF']:12s} ZB {got['ZB']}",
          flush=True)
