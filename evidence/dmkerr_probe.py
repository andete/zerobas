"""D-DISKCONTRACT gap 2: CRC / seek / record-not-found through PHYDIO, the CF-3300 against ours.

disk_probe_phydioerr.py's rows (PHYDIO called directly; BASIC prints Cy, A = the error code, B = sectors left) on a
DMK copy of its fixture (scratchpad/dmk.py), clean or with one fault on logical sector 20 (cylinder 1, side 0,
sector 3):
  dmk_ok      sector 20, the clean DMK: the control (must read as the .dsk does)
  dmk_ok0     sector 0, the clean DMK
  dmk_crc     sector 20, its data CRC wrong
  dmk_nf      sector 20, its ID renumbered (no sector 3 on the track)
  dmk_cyl     sector 20, every ID on cylinder 1 side 0 says cylinder 2
  dmk_okw / dmk_nfw / dmk_cylw   the same three as 1-sector WRITEs

    python3 -u scratchpad/dmkerr_probe.py [ROW ...]
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "scratchpad")]
import disk_probe_phydioerr as P
import probe_tmp
import dmk

FAULTS = {"dmk_ok": {}, "dmk_ok0": {}, "dmk_crc": {(1, 0, 3): "crc"}, "dmk_nf": {(1, 0, 3): "nf"},
          "dmk_cyl": {(1, 0, r): "cyl" for r in range(1, 10)},
          "dmk_nfw": {(1, 0, 3): "nf"}, "dmk_cylw": {(1, 0, r): "cyl" for r in range(1, 10)}, "dmk_okw": {}}
WRITE = {"dmk_nfw", "dmk_cylw", "dmk_okw"}     # a 1-sector WRITE of $AA x 512 (the CF-3300's not-found write is slow)
SECTOR = {"dmk_ok0": 0}


def image(tag, kind):
    row = tag.split("_", 1)[1]
    path = probe_tmp.tmp(f"dmkerr_{tag}.dmk")
    open(path, "wb").write(dmk.dsk_to_dmk(open(P.FIXTURE, "rb").read(), FAULTS[row]))
    return path


P.image = image
rows = sys.argv[1:] or list(FAULTS)
for r in rows:
    got = {side: P.read(m, f"{side}_{r}", r in WRITE, SECTOR.get(r, 20), "dmk", run_gap=60.0 if r in WRITE else 25.0)[0]
           for side, m in (("CF", P.REF), ("ZB", P.OURS))}
    print(f"{'SAME    ' if got['CF'] == got['ZB'] else 'DIVERGES'} {r:8s} CF {got['CF']}   ZB {got['ZB']}", flush=True)
