"""Where the files' buffers are when H.RUNC is called for the first time, after a cartridge has lowered HIMEM, on the originals and on ours.

CLEAN-ROOM: our own cartridge lowers the published HIMEM ($FC4A) by $200 in its INIT and puts a routine of ours in RAM
behind the published hook H.RUNC ($FECB). Both copy the published cells HIMEM, MEMSIZ, STKTOP, SAVSTK, MAXFIL, FILTAB,
NULBUF and the table's two words to $C100 and $C140; a BASIC program prints them, and the same cells as they are then.

Two more cartridges lower MEMSIZ and STKTOP by $300 instead, one in its INIT and one at H.RUNC. FRETOP's high byte tells where strings go then.

  python3 probes/cartridge/runclayout_probe.py --record     the originals -> evidence/runclayout_probe.out
  python3 probes/cartridge/runclayout_probe.py --check [OURS ...]
"""
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "runclayout_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP"]
# SHIFT at power-on keeps a built-in disk ROM out: it takes H.RUNC for itself
SHIFT = "after time 0.5 { keymatrixdown 6 1 }\nafter time 12 { keymatrixup 6 1 }\n"


def h(x):
    return bytes.fromhex(x.replace(" ", ""))


# ld hl,(MEMSIZ) / dec h, 3 times / ld (MEMSIZ),hl / the same with STKTOP
OWN = h("2A72F6 252525 2272F6 2A74F6 252525 2274F6")
KINDS = ("HIMEM", "own layout in INIT", "own layout at H.RUNC")


def cart(kind):
    ldi = "EDA0"
    # snap ($C250): HIMEM / MEMSIZ, STKTOP / SAVSTK / MAXFIL, FILTAB, NULBUF / the table -> DE
    snap = h("214AFC" + ldi * 2 + "2172F6" + ldi * 4 + "21B1F6" + ldi * 2 + "215FF8" + ldi * 5 + "2A60F8" + ldi * 4 + "C9")
    # at H.RUNC ($C200): keep all / ld de,$C140 / call snap / the hook back to RET / all back / ret
    own = OWN if kind == 2 else b""
    hook = (h("F5C5D5E5") + own + h("1140C1 CD50C2 3EC9 32CBFE E1D1C1F1 C9")).ljust(0x50, b"\0")
    # INIT: the routines to $C200 / ld hl,(HIMEM) / dec h / dec h / ld (HIMEM),hl / snap to $C100 / H.RUNC := jp $C200 / ret
    init = h("210081 1100C2 010001 EDB0") + (h("2A4AFC 2525 224AFC") if kind == 0 else OWN if kind == 1 else b"") + h("1100C1 CD50C2 3EC3 32CBFE 2100C2 22CCFE C9")
    rom = (b"AB" + h("1080") + bytes(12) + init).ljust(0x100, b"\0") + hook + snap
    return b"\xff" * 0x4000 + rom.ljust(0x4000, b"\xff")


PEEKS = ["", "SCREEN0:WIDTH40:CLS", "5 F=PEEK(&HF69C)",
         '10 FORJ=0TO1:?"@";:FORI=0TO16:?RIGHT$("0"+HEX$(PEEK(&HC100+64*J+I)),2);:NEXT:?:NEXT',
         '20 ?"@";:A=&HFC4A:N=2:GOSUB90', '30 A=&HF672:N=4:GOSUB90', '40 A=&HF6B1:N=2:GOSUB90', '50 A=&HF85F:N=5:GOSUB90:?HEX$(F):END',
         '90 FORI=0TON-1:?RIGHT$("0"+HEX$(PEEK(A+I)),2);:NEXT:RETURN', "CLS:RUN"]


def words(x):
    """The cells by name, from their bytes in hex."""
    b = bytes.fromhex(x)
    w = lambda i: "%04X" % int.from_bytes(b[i:i + 2], "little")  # noqa: E731
    s = f"HIMEM {w(0)} MEMSIZ {w(2)} STKTOP {w(4)} SAVSTK {w(6)} MAXFIL {b[8]} FILTAB {w(9)} NULBUF {w(11)}"
    return s + (f" table {w(13)} {w(15)}" if len(b) > 14 else f" FRETOP {b[13]:02X}..")


def one(job):
    machine, kind = job
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "c.rom")
        with open(path, "wb") as f:
            f.write(cart(kind))
        s = msxrun.session(machine, PEEKS, args=["-cart", path], silent=4, before=SHIFT, limit=60)
    shown = [x.strip()[1:] for x in s.screens[-1] if x.strip()[:1] == "@"] if s.screens else []
    if len(shown) != 3:
        return ["nothing"]
    return [KINDS[kind]] + [f"  {n}: {words(x)}" for n, x in zip(("INIT", "H.RUNC", "prompt"), shown)]


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(5) as ex:
        rows = list(ex.map(one, [(m, k) for m in machines for k in range(3)]))
    got = {m: rows[3 * i] + rows[3 * i + 1] + rows[3 * i + 2] for i, m in enumerate(machines)}
    if record:
        if ["nothing"] in rows:
            print("not recorded:", got)
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/runclayout_probe.py --record\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
        print(open(OUT).read())
        return 0
    want = {tuple(x.rstrip("\n").split("\n")[1:]) for x in open(OUT).read().split("== ")[1:]}
    bad = [m for m in machines if tuple(got[m]) not in want]
    for m in bad:
        print("BAD", m, *got[m], sep="\n  ")
    print(f"runclayout: {len(machines) - len(bad)} of {len(machines)} as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
