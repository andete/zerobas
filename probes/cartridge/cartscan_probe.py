"""The order in which a machine starts its cartridges, what an INIT finds in the slots, and which BASIC program runs when there are two.

CLEAN-ROOM: cartridges of our own in slot 1 and 2, 32 KB each with a header at $4000 and one at $8000. Each INIT adds five bytes to a list at
$D100: its own letter, register C, the primary slot register (port $A8) and the stack pointer; a typed BASIC program prints the list. For the
BASIC programs each cartridge has one that prints its name. A program announced by a header at $4000 never lets an original get to BASIC ("no answer");
ours leaves it out and starts BASIC. And FILES, when a cartridge has lowered HIMEM before the disk ROM starts: "Disk offline" with the disk ROM there, "Illegal
function call" without. --check asks for neither: the originals differ among themselves, or hang.

  python3 probes/cartridge/cartscan_probe.py --record     the originals -> evidence/cartscan_probe.out
  python3 probes/cartridge/cartscan_probe.py --check [OURS ...]
"""
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "cartscan_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP"]
LIST = ["SCREEN0:WIDTH40:CLS", "10 FORI=&HD100TOPEEK(&HD0FE)+&HD0FFSTEP5", '20 ?"INIT ";CHR$(PEEK(I));" ";:FORJ=1TO4:?HEX$(PEEK(I+J));" ";:NEXT:?:NEXT', "CLS:RUN"]


def init(letter):
    """ld ($D0F4),sp / ld a,c / ld ($D0F2),a / ld hl,($D0F0) / ld de,$5A4B / or a / sbc hl,de / jr z,+10 / ld ($D0F0),de / ld hl,$D100 /
    ld ($D0FE),hl (the list is empty at the first INIT) / ld hl,($D0FE) / ld (hl),letter / inc hl / ld a,($D0F2) / ld (hl),a / inc hl / in a,($A8) /
    ld (hl),a / inc hl / ld de,($D0F4) / ld (hl),e / inc hl / ld (hl),d / inc hl / ld ($D0FE),hl / ret"""
    return bytes.fromhex("ED73F4D0 79 32F2D0 2AF0D0 114B5A B7 ED52 280A ED53F0D0 2100D1 22FED0 2AFED0 36") + letter.encode() + bytes.fromhex(
        "23 3AF2D0 77 23 DBA8 77 23 ED5BF4D0 73 23 72 23 22FED0 C9")


def half(start=0, text=0, code=b""):
    """16 KB: a header with INIT and TEXT, and what stands at +$10."""
    return (b"AB" + start.to_bytes(2, "little") + bytes(4) + text.to_bytes(2, "little") + bytes(6) + code).ljust(0x4000, b"\xff")


def program(name):
    """10 PRINT "name" at $8011, behind its zero byte at $8010."""
    line = b"\x0a\x00\x91\x22" + name.encode() + b"\x22\x00"
    return b"\0" + (0x8011 + 2 + len(line)).to_bytes(2, "little") + line + b"\0\0"


CASES = {
    "INIT": [half(0x4010, 0, init("A")) + half(0x8010, 0, init("B")), half(0x4010, 0, init("C")) + half(0x8010, 0, init("D"))],
    "a program in both": [b"\xff" * 0x4000 + half(0, 0x8010, program("PROGRAM 1")), b"\xff" * 0x4000 + half(0, 0x8010, program("PROGRAM 2"))],
    "a program, its header at $4000": [half(0, 0x8010) + (b"\xff" * 16 + program("PROGRAM 1")).ljust(0x4000, b"\xff")],
}


TAKEN = (200, 400, 512)
for n in TAKEN:                     # ld hl,(HIMEM) / ld de,-n / add hl,de / ld (HIMEM),hl / ret
    CASES["%d bytes taken, then FILES" % n] = [half(0x4010, 0, bytes.fromhex("2A4AFC11") + (0x10000 - n).to_bytes(2, "little") + bytes.fromhex(
        "19224AFCC9")) + b"\xff" * 0x4000]
LAST = "a program, its header at $4000"
RECORD_ONLY = [LAST] + [c for c in CASES if "taken" in c]


def where(row):
    """An INIT's row with the slots by name: C, and what pages 0 to 3 show. R is the primary slot of page 3, the RAM's."""
    letter, c, port, lo, hi = row.split()[1:]
    port = int(port, 16)
    pages = [port >> 2 * p & 3 for p in range(4)]
    cart = int(c, 16) & 3
    names = ["cartridge" if s == cart else "RAM" if s == pages[3] else "slot 0" if s == 0 else "other" for s in pages]
    return "INIT %s: C = %s, pages %s, SP %s%s" % (letter, c, ", ".join(names), hi.zfill(2), lo.zfill(2))


def one(job):
    machine, case = job
    with tempfile.TemporaryDirectory() as d:
        args = []
        for n, rom in enumerate(CASES[case]):
            path = os.path.join(d, "c%d.rom" % n)
            with open(path, "wb") as f:
                f.write(rom)
            args += ["-cart" + "ab"[n], path, "-romtype", "Normal4000"]
        s = msxrun.session(machine, LIST if case == "INIT" else ["FILES"] if "taken" in case else [""], args=args, silent=4, limit=60)
    if not s.screens:
        return ["no answer"]
    rows = [x.strip() for x in s.screens[-1]]
    return [where(x) for x in rows if x[:5] == "INIT "] if case == "INIT" else [
        x for x in rows if x[:8] == "PROGRAM " or x in ("Disk offline", "Illegal function call")]


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    cases = [c for c in CASES if record or c not in RECORD_ONLY]
    jobs = [(m, c) for m in machines for c in cases]
    with ThreadPoolExecutor(6) as ex:
        got = dict(zip(jobs, ex.map(one, jobs)))
    text = {m: "\n".join("%s\n  %s" % (c, "\n  ".join(got[m, c])) for c in cases) for m in machines}
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/cartscan_probe.py --record\n" + "".join("== %s\n%s\n" % (m, text[m]) for m in machines))
        print(open(OUT).read())
        return 0
    blocks = dict(b.split("\n", 1) for b in open(OUT).read().split("== ")[1:])
    want = {b.split(LAST)[0].strip() for b in blocks.values()}
    bad = 0
    for m in machines:
        ok = text[m].strip() in want
        bad += not ok
        print("ok  " if ok else "FAIL", m, "" if ok else "\n" + text[m])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
