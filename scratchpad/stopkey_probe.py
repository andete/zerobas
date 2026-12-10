"""D-DISKCONTRACT gap 7: the STOP key typed WHILE MSX-DOS prints (TYPE BIG.TXT), against the CF-3300.

probes/disk/disk_probe_ctlout.py's harness and classes, with the STOP key (matrix row 7, bit 4) in place of
Ctrl-S, and Ctrl+STOP. PARTIAL = neither `^C` nor the file's last line on the screen 30 s later (paused).

    python3 -u scratchpad/stopkey_probe.py
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import disk_probe_ctlout as C

AT = C.AT
STOP = "keymatrixdown 7 16; after time 0.3 {keymatrixup 7 16}"
CSTOP = "keymatrixdown 6 2; keymatrixdown 7 16; after time 0.3 {keymatrixup 7 16; keymatrixup 6 2}"
ROWS = {
    "stop": f"after time {AT} {{{STOP}}}",
    "stopx": f"after time {AT} {{{STOP}}}; after time {AT + 3} {{type x}}",
    "stopstop": f"after time {AT} {{{STOP}}}; after time {AT + 3} {{{STOP}}}",
    "ctrlstop": f"after time {AT} {{{CSTOP}}}",
}
_cls = C.classify


def classify(rows):
    c = _cls(rows)
    if c.startswith("OTHER") and rows and "^C" not in "\n".join(rows) and "LINE 199" not in "\n".join(rows):
        return "PARTIAL"
    return c


for name, inject in ROWS.items():
    got = {tag: classify(C.run(m, inject)) for tag, m in C.MACHINES}
    print(f"{'SAME    ' if got['CF'] == got['ZB'] else 'DIVERGES'} {name:9s} CF {got['CF']:12s} ZB {got['ZB']}",
          flush=True)
