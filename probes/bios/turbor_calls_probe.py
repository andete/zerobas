"""What a caller of the turbo R's CHGCPU, PCMPLY and PCMREC meets: silence, short areas, a full call's interrupts, video memory, refusals.

CLEAN-ROOM: our own cartridge calls published entries and stores registers, the timer's port, published cells and its own RAM and video memory.
Nothing of a ROM is read.

  python3 probes/bios/turbor_calls_probe.py --record     the originals -> evidence/turbor_calls_probe.out
  python3 probes/bios/turbor_calls_probe.py --check [OURS ...]
"""
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
sys.path.insert(0, HERE)
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402
from chgcpuframe_probe import Code, SHIFT, w  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "turbor_calls_probe.out")
REFS = ["Panasonic_FS-A1GT", "Panasonic_FS-A1ST"]
OURS = ["zerobas_MSXTR_JP"]
RES = 0xC000
BUF = 0x8000
KNOWN = {"STOP while PCMREC waits for a threshold": "DE", "refused on the Z80": "DE", "refused on the R800": "DE", "PCMREC over 16 KB, SCREEN 1": "place",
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


LABELS = {}                                                         # of the pass before: cart() makes the code twice


def twice(c):
    """The Z80 lays a frame and writes register 6, the R800 comes out of the frame and writes it back; the Z80 lays a second frame and writes again."""
    def at(name):
        LABELS[name] = c.here

    def out(v):
        c(f"3E06 D3E4 3E{v:02X} D3E5")

    def frame(back, top):
        c("31", top)("21", LABELS.get(back, 0))
        c("E5" * 12)
        c("ED73", 0xFFFD)

    def log(k):
        c(f"CD8301 C6{16 * k:02X}")
        poke(c, RES + k)

    quiet(c)
    cpu(c, 0)
    c("F3")
    fill(c, RES, 5, 0)
    frame("first", 0xD100)
    out(0x40)
    c("F331", 0xD400)                                               # the Z80 behind its first OUT
    log(1)
    frame("second", 0xD200)
    out(0x40)
    c("F331", 0xD400)                                               # the Z80 behind its second OUT
    log(4)
    c("18", )
    c.b += bytes([LABELS.get("end", c.here + 1) - (c.here + 1) & 255])
    at("first")                                                     # the R800, out of the first frame
    c("F331", 0xD300)
    log(0)
    out(0x60)
    c("F331", 0xD300)                                               # the R800 behind its OUT
    log(2)
    cpu(c, 0)                                                       # leaves the R800 inside CHGCPU, as the machine wants it
    c("18FE")
    at("second")
    c("F331", 0xD300)
    log(3)
    cpu(c, 0)
    c("18FE")
    at("end")


def twice_text(b):
    yield ("a second switch by register 6", *(f"{who} {'reached, GETCPU ' + str(v & 1) if v else 'not reached'}" for who, v in zip(
        ("the first frame", "the Z80 behind its OUT", "the R800 behind its OUT", "the second frame", "the Z80 behind its second OUT"), b)))


def stopped(c):
    """STOP pressed (STOPKEY) while the call waits for a threshold, and in the middle of 65600 samples from and to video memory."""
    c("3E08 CD5F00")
    quiet(c)
    for k, (a, hl, n, de, call) in enumerate(((0x08, BUF, 64, 0x5678, 0x0189), (0x83, 0x4000, 64, 0x0100, 0x0189), (0x83, 0x4000, 64, 0x0100, 0x0186))):
        cpu(c, 2)
        c("F3")
        poke(c, 0xC0F1)                                             # the key goes down a moment later
        c(f"3E{a:02X}")("21", hl)("01", n)("11", de)("CD", call)
        store(c, RES + 10 * k)
        cpu(c, 0)
        c("F3 0E14")("21", 0)("2B7CB520FB0D20F5")                   # until the key is up
    c("AF CD5F00")


STOPKEY = ("proc tc_key {} {after time 0.3 {keymatrixdown 7 16}; after time 0.7 {keymatrixup 7 16}}\n"
           "debug set_watchpoint write_mem 0xC0F1 {[machine_info time] > 4} {tc_key}\n")


def stopped_text(b):
    r = b[:10]
    yield "STOP while PCMREC waits for a threshold", regs(r)
    for k, what in ((1, "PCMREC"), (2, "PCMPLY")):
        r = b[10 * k:]
        left, at = r[7] << 16 | r[5] << 8 | r[4], (r[6] & 1) << 16 | r[9] << 8 | r[8]
        yield (f"STOP in {what} of 65600 bytes of video memory", f"interrupts {'on' if r[0] & 4 else 'off'}, carry {r[2] & 1}, A={r[3]}",
               "D and BC " + ("what was left" if 0 < left < 65600 and at - 0x4000 == 65600 - left else f"{left}") + ", E and HL "
               + ("the next address" if 0x4000 < at < 0x14040 else hex(at)))


def recording(c):
    """JIFFY over a recording of a second, the VDP's interrupt on"""
    cpu(c, 2)
    c("F3")("21", 0)("229EFC")
    c("FB 3E00")("21", BUF)("01", 0x3C00)("11", 0)("CD8901 F3 3A9EFC")
    poke(c, RES)


def recording_text(b):
    yield "PCMREC of 15360 bytes, interrupts on", "JIFFY moved " + ("0 or 1" if b[0] < 2 else str(b[0]))


def midi(c):
    """The MIDI timer at 5 ms with its interrupt on, the VDP's off: H.MDTM's handler destroys all registers, and writes port $EA or not. After 200 calls it
    switches the timer's interrupt off. H.KEYI counts too."""
    quiet(c)
    cpu(c, 0)
    c("F3")
    for k, ack in enumerate((True, False)):
        handler = bytes.fromhex("21F0C034 7EFEC8 2004 3E10D3E9" + ("D3EA" if ack else "FEC82002D3EA")
                                + "21EFBE 11EFBE 01EFBE DD21EFBE FD21EFBE D9 21EFBE 11EFBE 01EFBE D9 3EFF C9".replace(" ", ""))
        for at, code in ((0xC100, handler), (0xC180, bytes.fromhex("E5 21F1C0 34 E1 C9")), (0xFF93, b"\xc3" + w(0xC100)), (0xFD9A, b"\xc3" + w(0xC180))):
            for i, x in enumerate(code):
                c(f"3E{x:02X}")
                poke(c, at + i)
        c("AF 32F0C0 32F1C0")
        for port, v in ((0xE9, 0), (0xE9, 0), (0xE9, 0), (0xE9, 0x40), (0xE9, 0x4E), (0xEF, 0xB4), (0xEE, 0x20), (0xEE, 0x4E), (0xE9, 0x12), (0xEA, 0)):
            c(f"3E{v:02X} D3{port:02X} 0614 10FE")
        c("DD21", 0x2626)("FD21", 0x2525)("11", 0x2929)("01", 9000)
        c("FB 00 00 00 00 0B 78 B1 20F7 F3")                        # some 60 ms
        c("ED53", RES + 8 * k + 2)("DD22", RES + 8 * k + 4)("FD22", RES + 8 * k + 6)
        c("3AF0C0")
        poke(c, RES + 8 * k)
        c("3AF1C0")
        poke(c, RES + 8 * k + 1)
        c("3E10 D3E9 D3EA 3EC9 3293FF 329AFD")


def midi_text(b):
    for k, what in enumerate(("writes port $EA", "leaves port $EA alone")):
        r = b[8 * k:]
        yield (f"H.MDTM on the FS-A1GT, 5 ms, a handler that destroys the registers and {what}", "200 calls in 60 ms" if r[0] == 200 else "a call every 5 ms" if 10 <= r[0] <= 40 else str(r[0]),
               "H.KEYI as often" if abs(r[1] - r[0]) < 2 else f"H.KEYI {r[1]}", "the program's registers " + ("kept" if r[2:8] == bytes((0x29, 0x29, 0x26, 0x26, 0x25, 0x25)) else "lost"))


def bare(c):
    pass


def bare_text(b):
    yield "a cartridge with only an INIT", f"GETCPU at the prompt {b[0]}", f"port $F4 {b[1]:02X}"


RUNS = {"area": (area, area_text, 200), "interrupts": (interrupts, interrupts_text, 40), "refused": (refused, refused_text, 40), "border": (border, border_text, 18),
        "pointer": (pointer, pointer_text, 2), "direct": (direct, direct_text, 3), "speed": (speed, speed_text, 6 * len(ENTRIES)), "bare": (bare, bare_text, 2),
        "twice": (twice, twice_text, 5), "stopped": (stopped, stopped_text, 30), "recording": (recording, recording_text, 1), "midi": (midi, midi_text, 16)}
NO_MIDI = "Panasonic_FS-A1ST"                                       # that model has none


def regs(r):
    f, a = r[2], r[3]
    return f"interrupts {'on' if r[0] & 4 else 'off'}, carry {f & 1}, A={a}, BC={r[5]:02X}{r[4]:02X}, HL={r[9]:02X}{r[8]:02X}, DE={r[7]:02X}{r[6]:02X}"


def cart(body):
    if body is twice and not LABELS:
        LABELS["end"] = 0x4010
        cart(body)                                                  # the first pass is for the labels
    c = Code(0x4010)
    if body is not bare:
        c("F3")("ED73", 0xCFFE)
        body(c)
        c("F3 AF CD8001 F3")("ED7B", 0xCFFE)("FB")
    c("C9")
    return (b"AB" + w(0x4010) + bytes(12) + c.b).ljust(0x4000, b"\xff") + b"\xff" * 0x4000


def one(job):
    machine, name = job
    if machine == NO_MIDI and name == "midi":
        return one((REFS[0], name))
    body, text, n = RUNS[name]
    typed = [f'FORI=0TO{n - 1}:PRINTRIGHT$("0"+HEX$(PEEK(&HC000+I)),2);:NEXT:PRINT"#"']
    if name == "bare":                                              # a routine of our own asks GETCPU at the prompt
        typed = ['A$="CD83013200C0C9"', 'FORI=0TO6:POKE&HC0E0+I,VAL("&H"+MID$(A$,I*2+1,2)):NEXT',
                 "DEFUSR=&HC0E0:X=USR(0):POKE&HC001,INP(&HF4)"] + typed
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "c.rom")
        with open(path, "wb") as f:
            f.write(cart(body))
        s = msxrun.session(machine, typed, args=["-cart", path], silent=4, before=SHIFT + STOPKEY * (name == "stopped"), limit=60)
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
            f.write("# command: python3 probes/bios/turbor_calls_probe.py --record\n# the same on " + " and ".join(REFS) + "\n" + "\n".join(lines[REFS[0]]) + "\n")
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
