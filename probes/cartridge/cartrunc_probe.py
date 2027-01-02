"""H.RUNC and H.STKE when a cartridge holds a BASIC program: the calls, and the program's pointers at each, on the originals and on ours.

CLEAN-ROOM: our own cartridge puts a routine of ours in RAM at $E000 and a jump to it in H.RUNC ($FECB) and H.STKE ($FEDA). At each call it
adds a letter and the published cells TXTTAB, VARTAB, ARYTAB and STREND to a list at $E100, which the cartridge's own BASIC program
prints (or a typed one, for a cartridge without a program). A program too long for one cartridge page is copied to RAM by the cartridge's
INIT, and H.RUNC is where it moves VARTAB behind it: the variant "moved" does that.

  python3 probes/cartridge/cartrunc_probe.py --record     the originals -> evidence/cartrunc_probe.out
  python3 probes/cartridge/cartrunc_probe.py --check [OURS ...]
"""
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "cartrunc_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP"]


# SHIFT at power-on keeps a built-in disk ROM out: it takes H.RUNC for itself
SHIFT = "after time 0.5 { keymatrixdown 6 1 }\nafter time 12 { keymatrixup 6 1 }\n"


def h(x):
    return bytes.fromhex(x.replace(" ", ""))


# RUNC: push af / ld a,'R' / jr +3   STKE: push af / ld a,'S'   then: push hl,de,bc / ld de,($E0FE) / ld (de),a / inc de /
# ld hl,$F676 / ldi / ldi / ld hl,$F6C2 / ld bc,6 / ldir / ld ($E0FE),de / pop bc,de,hl,af / @ / ret
LOG = h("F5 3E52 1803 F5 3E53 E5D5C5 ED5BFEE0 12 13 2176F6 EDA0 EDA0 21C2F6 010600 EDB0 ED53FEE0 C1D1E1")
MOVE = h("2100D0 22C2F6")             # ld hl,$D000 / ld (VARTAB),hl
# the program that prints the list, a tokenised line each
#   10 CLS:E!=PEEK(&HE0FE)+256!*PEEK(&HE0FF)
#   20 FORI=0TOE!-57601!STEP9
#   30 PRINT"@";CHR$(PEEK(&HE100+I));
#   40 FORJ=1TO7STEP2:PRINT" ";
#   50 K=I+J:A!=PEEK(&HE101+K)
#   55 PRINTHEX$(A!*256+PEEK(&HE100+K));
#   60 NEXT:PRINT:NEXT
PROGRAM = [
    (10, h("9f3a4521efff97280cfee029f11d43256000f3ff97280cffe029")),
    (20, h("8249ef11d94521f21d45576010dc1a")),
    (30, h("912240223bff9628ff97280c00e1f14929293b")),
    (40, h("824aef12d918dc133a912220223b")),
    (50, h("4bef49f14a3a4121efff97280c01e1f14b29")),
    (55, h("91ff9b284121f31c0001f1ff97280c00e1f14b29293b")),
    (60, h("833a913a83")),
    (70, h("89200e4600")),
]


def cart(program, moved):
    """The cartridge: header, INIT, the routine for RAM, the BASIC program (tokenised by the caller)."""
    body = LOG + (MOVE if moved else b"") + h("F1 C9")
    if moved:                            # the pushed HL is back already: keep it
        body = LOG + h("E5") + MOVE + h("E1 F1 C9")
    init = h("21 0081 11 00E0 01") + len(body).to_bytes(2, "little") + h(
        "EDB0 2100E1 22FEE0 3EC3 32CBFE 32DAFE 2100E0 22CCFE 2105E0 22DBFE C9")
    text = 0x8200 if program else 0
    rom = (b"AB" + bytes([0x10, 0x80]) + bytes(4) + text.to_bytes(2, "little") + bytes(6) + init).ljust(0x100, b"\0") + body
    rom = rom.ljust(0x200, b"\0") + b"\0"
    at = 0x8201
    for number, line in program:
        at += len(line) + 5
        rom += at.to_bytes(2, "little") + number.to_bytes(2, "little") + line + b"\0"
    return b"\xff" * 0x4000 + (rom + b"\0\0").ljust(0x4000, b"\xff")    # 32 KB, so that openMSX puts it at $4000-$BFFF


TYPED = ['10 CLS:E!=PEEK(&HE0FE)+256!*PEEK(&HE0FF)', '20 FORI=0TOE!-57601!STEP9', '30 PRINT"@";CHR$(PEEK(&HE100+I));', '40 FORJ=1TO7STEP2:PRINT" ";', '50 K=I+J:A!=PEEK(&HE101+K)', '55 PRINTHEX$(A!*256+PEEK(&HE100+K));', '60 NEXT:PRINT:NEXT']


def one(machine):
    """The calls up to the first prompt, per variant."""
    out = []
    for name, prog, moved in (("no program", [], False), ("a program", PROGRAM, False), ("a program, VARTAB moved", PROGRAM, True)):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "c.rom")
            with open(path, "wb") as f:
                f.write(cart(prog, moved))
            # without a program: the hooks are a RET again before the lines are typed
            # a cartridge's program waits at its end, so what it printed is in the message about the time limit
            s = msxrun.session(machine, [""] if prog else ["", "POKE&HFECB,201:POKE&HFEDA,201"] + TYPED + ["RUN"],
                               args=["-cart", path], silent=4, before=SHIFT, limit=45 if prog else 60)
        shown = s.messages.split("the screen:")[-1].split("\n") if prog else s.screens[-1]
        got = [x.strip() for x in shown if x.strip()[:1] == "@"] or ["-nothing"]
        out += [f"{name}: " + " | ".join(x[1:] for x in got)]
    return out


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(5) as ex:
        got = dict(zip(machines, ex.map(one, machines)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/cartrunc_probe.py --record\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
        print(open(OUT).read())
        return 0
    want = {tuple(x.rstrip("\n").split("\n")[1:]) for x in open(OUT).read().split("== ")[1:]}
    bad = [m for m in machines if tuple(got[m]) not in want]
    for m in bad:
        print("BAD", m, *got[m], sep="\n  ")
    print(f"cartrunc: {len(machines) - len(bad)} of {len(machines)} as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
