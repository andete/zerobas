"""What a cartridge's INIT finds in the cells of the BASIC program, on the originals and on ours.

CLEAN-ROOM: our own cartridge copies the published cells TXTTAB ($F676), VARTAB, ARYTAB, STREND and DATPTR ($F6C2-$F6C9)
to $C100 in its INIT; a BASIC program prints them. A cartridge may run a program of its own from its INIT, or
from H.STKE, and so never let the start-up end; the empty program is there by then.

  python3 probes/cartridge/initcells_probe.py --record     the originals -> evidence/initcells_probe.out
  python3 probes/cartridge/initcells_probe.py --check [OURS ...]
"""
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "initcells_probe.out")
REFS = ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP"]
NAMES = ["TXTTAB", "VARTAB", "ARYTAB", "STREND", "DATPTR"]
# ld hl,($F676) / ld ($C100),hl / ld hl,$F6C2 / ld de,$C102 / ld bc,8 / ldir / ret
CODE = bytes.fromhex("2A76F6" "2200C1" "21C2F6" "1102C1" "010800" "EDB0" "C9")
LINES = ["", "SCREEN0:WIDTH40:CLS", "10 FORI=0TO8STEP2", '20 ?"CELL ";HEX$(PEEK(&HC100+I)+256!*PEEK(&HC101+I))',
         "30 NEXT", "CLS:RUN"]


def one(machine):
    """The cells as this machine's cartridge finds them, a line per cell."""
    rom = (b"AB" + bytes([0x10, 0x80]) + bytes(12) + CODE).ljust(0x4000, b"\xff")
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "c.rom")
        with open(path, "wb") as f:
            f.write(rom)
        s = msxrun.session(machine, LINES, args=["-cart", path], silent=4, limit=60)
    if not s.screens:
        return ["no answer"]
    got = [x.rstrip() for x in s.screens[-1] if x[:5] == "CELL "]
    return [x.replace("CELL", n) for x, n in zip(got, NAMES)]


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(5) as ex:
        got = dict(zip(machines, ex.map(one, machines)))
    if record:
        if any(len(v) != 5 for v in got.values()):
            print("not recorded:", got)
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/initcells_probe.py --record\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
        print(open(OUT).read())
        return 0
    want = {tuple(x.rstrip("\n").split("\n")[1:]) for x in open(OUT).read().split("== ")[1:]}
    bad = [m for m in machines if tuple(got[m]) not in want]
    for m in bad:
        print("BAD", m, got[m])
    print(f"initcells: {len(machines) - len(bad)} of {len(machines)} as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
