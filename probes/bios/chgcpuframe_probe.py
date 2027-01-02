"""The registers one CPU of a turbo R leaves on the stack for the other: in what order, and what decides whether interrupts are on.

CLEAN-ROOM: our own cartridge. A program can switch the CPU by itself through the S1990's register 6: the CPU that wakes goes on inside CHGCPU ($0180),
takes the stack pointer from $FFFD, the registers from the stack, and returns. The cartridge lays a frame of marked words there, with a return address
of its own, switches, and stores the registers it gets. Then it calls CHGCPU with marked registers and copies the stack below the stack pointer,
which is RAM. Nothing of the ROM is read.

  python3 probes/bios/chgcpuframe_probe.py --record     the originals -> evidence/chgcpuframe_probe.out
  python3 probes/bios/chgcpuframe_probe.py --check [OURS ...]
"""
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "chgcpuframe_probe.out")
REFS = ["Panasonic_FS-A1GT", "Panasonic_FS-A1ST"]
OURS = ["zerobas_MSXTR_JP", "zerobas_MSXTR_JP_DISK"]
SHIFT = "after time 0.5 { keymatrixdown 6 1 }\nafter time 14 { keymatrixup 6 1 }\n"
FLAGS = [0x00, 0x01, 0x04, 0x05, 0xFA, 0xFB]        # F of the frame's first word: carry, parity, both, all but those, all but parity
RES = 0xC000                                        # 32 bytes per case
FRAME = 0xD000


def w(x):
    return bytes((x & 255, x >> 8))


class Code:
    def __init__(self, org):
        self.org, self.b = org, b""

    def __call__(self, text, *words):
        self.b += bytes.fromhex(text.replace(" ", ""))
        for x in words:
            self.b += w(x)
        return self

    @property
    def here(self):
        return self.org + len(self.b)


def store(c, at):
    """the registers to RAM: AF BC DE HL IX IY AF' BC' DE' HL' and I with P/V = interrupts; SP goes back to our own"""
    c("ED73", at + 22)("31", at + 22)               # ld (n),sp / ld sp: pushed downwards, so HL' last
    for op in ("F5", "C5", "D5", "E5", "DDE5", "FDE5", "08F5", "D9C5", "D5", "E5"):
        c(op)
    c("D908")                                       # exx / ex af,af'
    c("ED57 F5")                                    # ld a,i / push af: 2 below AT
    c("F3")


def cart():
    c = Code(0x4010)
    c("F3")
    c("ED73", 0xCFFE)                               # our own stack pointer
    c("AF CD8001 F3")                               # CHGCPU 0: the Z80 runs, the R800 waits inside CHGCPU
    c("3AE0F3 E6DF F3 D399 3E81 D399")              # the VDP's interrupt off
    for k, f in enumerate(FLAGS):
        res = RES + 2 + 32 * k
        # the frame: 11 words of our own and the return address, words $11x1 .. $1BxB
        words = [0x1200 | f] + [0x101 * (0x20 + i) for i in range(1, 11)]
        ld = b"".join(b"\x21" + w(v) + b"\x22" + w(FRAME + 2 * i) for i, v in enumerate(words))
        c.b += ld
        c("21", FRAME)("22", 0xFFFD)
        c("3E06 D3E4 3E40")
        back = c.here + 2 + 2 + 7                   # behind: out / jr over ld hl.. (see below)
        # the return address is filled in before the switch: ld hl,woken / ld (FRAME+22),hl
        c("21", back + 6)("22", FRAME + 22)         # (A is kept)
        c("D3E5")                                   # the R800 wakes in CHGCPU
        # the Z80 goes on here when it is picked again: it skips the R800's part
        c("00 C3", 0)
        jp_at = len(c.b) - 2
        assert c.here <= back + 6, (hex(c.here), hex(back + 6))
        c.b += b"\0" * (back + 6 - c.here)
        store(c, res)
        c("31", FRAME + 0x100)                      # the R800 back into CHGCPU: the Z80 goes on behind its own OUT
        c("AF CD8001")
        c("76")
        c.b = c.b[:jp_at] + w(c.here) + c.b[jp_at + 2:]
        c("F3")
    # CHGCPU itself with marked registers: what it leaves below the stack pointer
    c("31", 0xCF00)
    c("08 21", 0xA1A1)("E5 F1 08")                  # AF'
    c("D9 01", 0xB1B1)("11", 0xB2B2)("21", 0xB3B3)("D9")
    c("01", 0xC1C1)("11", 0xC2C2)("DD21", 0xC4C4)("FD21", 0xC5C5)
    c("21", 0x0101)("E5 F1")("21", 0xC3C3)          # AF = $0101: the R800
    c("CD8001 F3")
    c("21", 0xCF00 - 40)("11", RES + 32 * len(FLAGS))("01", 40)("EDB0")
    c("ED5B", 0xFFFD)("ED53", RES + 32 * len(FLAGS) + 40)
    c("AF CD8001 F3")
    c("ED7B", 0xCFFE)
    c("3AE0F3 D399 3E81 D399 FB C9")
    rom = (b"AB" + w(0x4010) + bytes(12) + c.b).ljust(0x4000, b"\xff")
    return rom + b"\xff" * 0x4000


def one(machine):
    n = 32 * len(FLAGS) + 42
    typed = [f'FORI=0TO{n - 1}:PRINTRIGHT$("0"+HEX$(PEEK(&HC000+I)),2);:NEXT:PRINT"#"']
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "c.rom")
        with open(path, "wb") as f:
            f.write(cart())
        s = msxrun.session(machine, typed, args=["-cart", path], silent=4, before=SHIFT, limit=45)
    text = "".join("".join(x.split()) for x in s.screens[-1]) if s.screens else ""
    i = text.rfind("#")
    raw = text[i - 2 * n:i]
    try:
        b = bytes.fromhex(raw)
    except ValueError:
        return ["nothing: " + text[-300:]]
    out = []
    for k, f in enumerate(FLAGS):
        r = b[32 * k + 2:32 * k + 26]
        v = [r[2 * i] | r[2 * i + 1] << 8 for i in range(12)]          # I, HL' DE' BC' AF' IY IX HL DE BC AF, SP
        names = ["HL'", "DE'", "BC'", "AF'", "IY", "IX", "HL", "DE", "BC", "AF", "SP"]
        regs = " ".join(f"{a}={x:04X}" for a, x in zip(names, v[1:]))
        out.append(f"F={f:02X}: I={v[0] >> 8:02X} interrupts {'on' if v[0] & 4 else 'off'} {regs}")
    t = b[32 * len(FLAGS):]
    sp = t[40] | t[41] << 8
    out.append(f"CHGCPU: SP {sp:04X}, the stack from there: " + " ".join(f"{t[i + 1]:02X}{t[i]:02X}" for i in range(sp - (0xCF00 - 40), 40, 2)) if 0xCF00 - 40 <= sp < 0xCF00
               else f"CHGCPU: SP {sp:04X}")
    return out


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(machines, pool.map(one, machines)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/chgcpuframe_probe.py --record\n# the frame's words from the bottom: 12ff (ff = F) 2121 2222 ... 2A2A and the return address\n")
            f.writelines(f"{m}: {x}\n" for m, a in got.items() for x in a)
        print(open(OUT).read())
        return 0
    with open(OUT) as f:
        want = [x.split(": ", 1)[1].rstrip("\n") for x in f if x.startswith(REFS[0] + ":")]
    bad = 0
    for m, a in got.items():
        for x, y in zip(a + ["-"] * len(want), want):
            if x != y:
                bad += 1
                print(f"{m}: {x}\n   the originals: {y}")
    print(f"chgcpuframe: {len(got) * len(want) - bad} of {len(got) * len(want)} as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
