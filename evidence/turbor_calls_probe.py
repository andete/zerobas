"""What a caller of the turbo R's CHGCPU, PCMPLY and PCMREC meets: silence, short areas, a full call's interrupts, video memory, refusals.

CLEAN-ROOM: our own cartridge calls published entries and stores registers, the timer's port, published cells and its own RAM and video memory.
Nothing of a ROM is read.

  python3 evidence/turbor_calls_probe.py --record     the originals -> evidence/turbor_calls_probe.out
  python3 evidence/turbor_calls_probe.py --check [OURS ...]
"""
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
sys.path.insert(0, HERE)
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402
from chgcpuframe_probe import Code, SHIFT, w  # noqa: E402

OUT = os.path.join(HERE, "turbor_calls_probe.out")
REFS = ["Panasonic_FS-A1GT", "Panasonic_FS-A1ST"]
OURS = ["zerobas_MSXTR_JP"]
RES = 0xC000
BUF = 0x8000
KNOWN = {"refused on the Z80": "DE", "refused on the R800": "DE", "PCMREC over 16 KB, SCREEN 1": "place",
         "200 calls of GETCPU": "mode 2"}           # what differs on ours: the pages name it
ENTRIES = ((0x0020, "210080 110080", "DCOMPR"), (0x004A, "210000", "RDVRM"), (0x0141, "3E00", "SNSMAT"), (0x0047, "0E07 06F4", "WRTVDP"),
           (0x0183, "", "GETCPU"))


def fill(c, at, n, v):
    c("21", at)("11", at + 1)("01", n - 1)(f"36{v:02X} EDB0")


def store(c, at):
    """the interrupt state, AF, BC, DE and HL to AT, 10 bytes"""
    c("ED73", 0xCFFC)("31", at + 10)("E5 D5 C5 F5 ED57 F5")("ED7B", 0xCFFC)


def cpu(c, n):
    c(f"3E{n:02X} CD8001")


def poke(c, at):
    """A to AT"""
    c("32", at)


def quiet(c):
    c("F3 3AE0F3 E6DF D399 3E81 D399")              # the VDP's interrupt off


def area(c):
    quiet(c)
    cpu(c, 2)
    for k, (a, n) in enumerate(((4, 16), (7, 16), (7, 1), (7, 2), (7, 3))):
        c("F3")
        fill(c, BUF, 64, 0x5A)
        c(f"3E{a:02X}")("21", BUF)("01", n)("11", 0)("CD8901")
        store(c, RES + 40 * k)
        c("21", BUF)("11", RES + 40 * k + 10)("01", 20)("EDB0")


def area_text(b):
    for k, what in enumerate(("speed 0, 16 bytes", "speed 3, 16 bytes", "speed 3, 1 byte", "speed 3, 2 bytes", "speed 3, 3 bytes")):
        r = b[40 * k:]
        yield f"PCMREC of silence with $04, {what}", regs(r), "area " + r[10:30].hex(" ").upper()


def interrupts(c):
    hook = bytes.fromhex("F5E521F0C034E1F1C9")      # counts in $C0F0
    for i, x in enumerate(hook):
        c(f"3E{x:02X}")
        poke(c, 0xC0E0 + i)
    for k, m in enumerate((2, 0)):
        c("F3 3EC3 329FFD")("21", 0xC0E0)("22", 0xFDA0)
        fill(c, BUF, 64, 0)
        c("3AE0F3 F620 D399 3E81 D399")
        cpu(c, m)
        c("F3 AF 32F0C0")("21", 0)("229EFC")
        c("FB 3E03")("21", BUF)("01", 64)("11", 0)("CD8601 F3")
        store(c, RES + 20 * k)
        c("3A9EFC")
        poke(c, RES + 20 * k + 10)
        c("3AF0C0")
        poke(c, RES + 20 * k + 11)
        cpu(c, 0)
        c("F3 3EC9 329FFD")


def interrupts_text(b):
    for k, what in enumerate(("R800", "Z80")):
        r = b[20 * k:]
        yield f"PCMPLY of 2 seconds, interrupts on, from the {what}", "JIFFY moved " + ("0 or 1" if r[10] < 2 else str(r[10])), "H.TIMI " + ("0 or 1" if r[11] < 2 else str(r[11]))


def refused(c):
    quiet(c)
    for k, m in enumerate((0, 1)):
        cpu(c, m)
        c("F3")("21", 0x1234)("22", 0xFFFD)("AF")("21", BUF)("01", 16)("11", 0x5678)("CD8901")
        store(c, RES + 20 * k)
        c("2AFDFF")("22", RES + 20 * k + 12)
        cpu(c, 0)


def refused_text(b):
    for k, what in enumerate(("Z80", "R800")):
        r = b[20 * k:]
        yield f"refused on the {what}", regs(r), "$FFFD " + ("kept" if r[12:14] == b"\x34\x12" else "written")


def border(c):
    for k, s in enumerate((1, 8)):
        c(f"3E{s:02X} CD5F00")
        quiet(c)
        for a in list(range(0x3FF0, 0x4010)) + list(range(16)):
            c("21", a)("3E5A CD7701")
        cpu(c, 2)
        c("F3 3E83")("21", 0x3FF8)("01", 16)("11", 0)("CD8901")
        cpu(c, 0)
        c("F3")
        for i, a in enumerate((0x3FF7, 0x3FF8, 0x3FFF, 0x4000, 0x4007, 0x4008, 0, 7, 8)):
            c("21", a)("CD7401")
            poke(c, RES + 9 * k + i)
    c("AF CD5F00")


def border_text(b):
    for k, s in enumerate((1, 8)):
        r = [x == 0x80 for x in b[9 * k:9 * k + 9]]
        yield (f"PCMREC over 16 KB, SCREEN {s}", "place " + {(False, True, True, True, True, False, False, False, False): "$03FF8-$04007",
               (False, True, True, False, False, False, True, True, False): "$03FF8-$03FFF, $00000-$00007"}.get(tuple(r), str(r)))


def pointer(c):
    c("3E08 CD5F00")
    quiet(c)
    for a, v in ((0, 0x11), (1, 0x22), (0xC000, 0x33), (0xC001, 0x44)):
        c("21", a)(f"3E{v:02X} CD7701")
    cpu(c, 2)
    c("F3 AF D399 3E8E D399 AF D399 AF D399 DB98")
    poke(c, RES)
    c("3E80")("21", 0xC000)("01", 1)("11", 0)("CD8601 F3 DB98")
    poke(c, RES + 1)
    cpu(c, 0)
    c("AF CD5F00")


def pointer_text(b):
    yield "PCMPLY from video memory at $0C000, the VDP's address behind it", {0x22: "as before the call", 0x44: "behind the data"}.get(b[1], hex(b[1]))


def direct(c):
    quiet(c)
    cpu(c, 2)
    c("F3 AF")
    poke(c, RES)
    c("3E06 D3E4 3E40 D3E5 3E01")
    poke(c, RES)
    c("CD8301")
    poke(c, RES + 1)
    c("3AB1FC")
    poke(c, RES + 2)


def direct_text(b):
    yield "register 6 written while the R800 runs", "goes on behind the OUT" if b[0] else "?", f"GETCPU {b[1]}", f"$FCB1 {b[2]:02X}"


def speed(c):
    quiet(c)
    k = 0
    for m in (0, 1, 2):
        for e, pre, _ in ENTRIES:
            cpu(c, m)
            c("F3 3EC8 32F0C0 D3E6")
            top = c.here
            c(pre)("CD", e)("F3 21F0C0 35 C2", top)("DBE6 6F DBE7 67 22")
            c.b += w(RES + 2 * k)
            k += 1


def speed_text(b):
    n = len(ENTRIES)
    t = [b[2 * i] | b[2 * i + 1] << 8 for i in range(3 * n)]
    for i, (_, _, name) in enumerate(ENTRIES):
        z, rom, ram = t[i], t[n + i], t[2 * n + i]
        yield (f"200 calls of {name}", "mode 1 faster than the Z80" if rom < z else "mode 1 slower than the Z80",
               "mode 2 " + ("as mode 1" if abs(ram - rom) <= 16 else "faster than mode 1" if ram < rom else "slower than mode 1"))


def bare(c):
    pass


def bare_text(b):
    yield "a cartridge with only an INIT", f"GETCPU at the prompt {b[0]}", f"port $F4 {b[1]:02X}"


RUNS = {"area": (area, area_text, 200), "interrupts": (interrupts, interrupts_text, 40), "refused": (refused, refused_text, 40), "border": (border, border_text, 18),
        "pointer": (pointer, pointer_text, 2), "direct": (direct, direct_text, 3), "speed": (speed, speed_text, 6 * len(ENTRIES)), "bare": (bare, bare_text, 2)}


def regs(r):
    f, a = r[2], r[3]
    return f"interrupts {'on' if r[0] & 4 else 'off'}, carry {f & 1}, A={a}, BC={r[5]:02X}{r[4]:02X}, HL={r[9]:02X}{r[8]:02X}, DE={r[7]:02X}{r[6]:02X}"


def cart(body):
    c = Code(0x4010)
    if body is not bare:
        c("F3")("ED73", 0xCFFE)
        body(c)
        c("F3 AF CD8001 F3")("ED7B", 0xCFFE)("FB")
    c("C9")
    return (b"AB" + w(0x4010) + bytes(12) + c.b).ljust(0x4000, b"\xff") + b"\xff" * 0x4000


def one(job):
    machine, name = job
    body, text, n = RUNS[name]
    typed = [f'FORI=0TO{n - 1}:PRINTRIGHT$("0"+HEX$(PEEK(&HC000+I)),2);:NEXT:PRINT"#"']
    if name == "bare":                                              # a routine of our own asks GETCPU at the prompt
        typed = ['A$="CD83013200C0C9"', 'FORI=0TO6:POKE&HC0E0+I,VAL("&H"+MID$(A$,I*2+1,2)):NEXT',
                 "DEFUSR=&HC0E0:X=USR(0):POKE&HC001,INP(&HF4)"] + typed
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "c.rom")
        with open(path, "wb") as f:
            f.write(cart(body))
        s = msxrun.session(machine, typed, args=["-cart", path], silent=4, before=SHIFT, limit=60)
    shown = "".join("".join(x.split()) for x in s.screens[-1]) if s.screens else ""
    i = shown.rfind("#")
    try:
        return [": ".join((line[0], "; ".join(line[1:]))) for line in text(bytes.fromhex(shown[i - 2 * n:i]))]
    except (ValueError, IndexError):
        return [name + ": nothing: " + shown[-200:]]


def main(argv):
    record = argv[0] == "--record"
    machines = REFS if record else argv[1:] or OURS
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(one, [(m, n) for m in machines for n in RUNS]))
    lines = {m: sum(got[i * len(RUNS):(i + 1) * len(RUNS)], []) for i, m in enumerate(machines)}
    if record:
        if lines[REFS[0]] != lines[REFS[1]]:
            for a, b in zip(lines[REFS[0]], lines[REFS[1]]):
                if a != b:
                    print("the two originals differ:", a, "|", b)
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 evidence/turbor_calls_probe.py --record\n# the same on " + " and ".join(REFS) + "\n" + "\n".join(lines[REFS[0]]) + "\n")
        print(open(OUT).read())
        return 0
    want = [x for x in open(OUT).read().splitlines() if not x.startswith("#")]
    bad = 0
    for m, have in lines.items():
        for a, b in zip(want, have + ["missing"] * len(want)):
            name = a.split(": ")[0]
            if a != b and name not in KNOWN:
                bad += 1
                print(f"FAIL {m}: {b}\n     the originals: {a}")
            elif a == b and name in KNOWN:
                bad += 1
                print(f"FAIL {m}: {name} is as on the originals now: take it out of KNOWN")
        print(f"{m}: {len(want)} answers, {len(KNOWN)} known to differ, {bad} wrong")
    return bool(bad)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("--record", "--check"):
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
