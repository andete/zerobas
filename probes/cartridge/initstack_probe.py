"""What a cartridge finds on the stack when its INIT is called, and a call of $0040, on the originals and on ours.

CLEAN-ROOM: our own cartridge copies the words above its stack pointer to $C010. Of these the slot, the address of the header's next
word, the slot's entry in SLTATR ($FCC9) and its entry in EXPTBL ($FCC1) are printed; at least one game takes its entry in SLTATR
from there. $0040 is the last byte of the jump at $003E (INIFNK), and at least one program calls it for DISSCR ($0041).

  python3 probes/cartridge/initstack_probe.py --record     the originals -> evidence/initstack_probe.out
  python3 probes/cartridge/initstack_probe.py --check [OURS ...]
"""
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "initstack_probe.out")
REFS = ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP"]
# ld ($C002),bc / ld hl,0 / add hl,sp / ld de,$C010 / ld bc,24 / ldir / ret
CODE = bytes.fromhex("ED4302C0" "210000" "39" "1110C0" "011800" "EDB0" "C9")
LINES = ["", "SCREEN0:WIDTH40:CLS", "10 DEFFNW(I)=PEEK(&HC010+I)+256!*PEEK(&HC011+I)", '20 ?"SLOT IS C:";FNW(6)=PEEK(&HC002)',
         '30 ?"HEADER ";HEX$(FNW(8))', '40 ?"SLTATR ";HEX$(FNW(10)-16*FNW(6))', '50 ?"EXPTBL ";HEX$(FNW(12)-FNW(6))',
         "60 DEFUSR=&H40:X=USR(0)", "70 A=PEEK(&HF3E0)AND64:DEFUSR=&H44", '80 X=USR(0):?"SCREEN ON";A', "CLS:RUN"]


def one(machine):
    """The lines the program prints on this machine."""
    rom = (b"AB" + bytes([0x10, 0x80]) + bytes(12) + CODE).ljust(0x4000, b"\xff")
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "c.rom")
        with open(path, "wb") as f:
            f.write(rom)
        s = msxrun.session(machine, LINES, args=["-cart", path], silent=4, limit=60)
    if not s.screens:
        return ["no answer"]
    return [x.rstrip() for x in s.screens[-1] if x[:6] in ("SLOT I", "HEADER", "SLTATR", "EXPTBL", "SCREEN")]


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(5) as ex:
        got = dict(zip(machines, ex.map(one, machines)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/initstack_probe.py --record\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
        print(open(OUT).read())
        return 0
    want = {tuple(x.split("\n")[1:]) for x in open(OUT).read().rstrip("\n").split("== ")[1:]}
    want = {tuple(y for y in w if y) for w in want}
    bad = [m for m in machines if tuple(got[m]) not in want]
    for m in bad:
        print("BAD", m, got[m])
    print(f"initstack: {len(machines) - len(bad)} of {len(machines)} as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
