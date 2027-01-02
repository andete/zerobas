"""A jump to $7D17, BASIC's start-up from H.RUNC on, as a disk ROM makes it: what is left of the memory cells, on the originals and on ours.

CLEAN-ROOM: our own cartridge puts a routine of ours in RAM at $E800 and a jump to it in H.RUNC ($FECB). The first time the hook is called the
routine puts bytes that are not 0 in the program area, moves BOTTOM up, HIMEM, MEMSIZ, STKTOP and FRETOP down, clears CNSDFG and jumps to $7D17.
After that the hook only counts. At the prompt a typed line prints the count, the first bytes of the program area and the published cells.

  python3 probes/cartridge/startentry_probe.py --record     the originals -> evidence/startentry_probe.out
  python3 probes/cartridge/startentry_probe.py --check [OURS ...]
"""
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "startentry_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX1_JP", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP"]
# SHIFT at power-on keeps a built-in disk ROM out: it takes H.RUNC for itself
SHIFT = "after time 0.5 { keymatrixdown 6 1 }\nafter time 12 { keymatrixup 6 1 }\n"
TYPED = ['PRINT"@";PEEK(&HE900);:FORI=&H8310TO&H8312:PRINTPEEK(I);:NEXT:FORI=&HF672TO&HF677:PRINTHEX$(PEEK(I));" ";:NEXT',
         'FORI=&HFC48TO&HFC4B:PRINTHEX$(PEEK(I));" ";:NEXT:PRINTHEX$(PEEK(&HF6C2));" ";HEX$(PEEK(&HF6C3));"@"']


def h(x):
    return bytes.fromhex(x.replace(" ", ""))


def cart():
    # ld hl,$E900 / inc (hl) / ld a,(hl) / dec a / ret nz / ld hl,$7777 / ld ($8310),hl / ld ($8311),hl / ld hl,$8310 / ld (BOTTOM),hl
    body = h("2100E9 34 7E 3D C0 217777 221083 221183 211083 2248FC")
    # HIMEM $E800, MEMSIZ and FRETOP $E600, STKTOP $E500 / xor a / ld (CNSDFG),a / ld sp,hl / jp $7D17
    body += h("2100E8 224AFC 2100E6 2272F6 229BF6 2100E5 2274F6 AF 32DEF3 F9 C3177D")
    # xor a / ld ($E900),a / ld hl,$8100 / ld de,$E800 / ld bc,$100 / ldir / H.RUNC := jp $E800 / ret
    init = h("AF 3200E9 210081 1100E8 010001 EDB0 3EC3 32CBFE 2100E8 22CCFE C9")
    rom = (b"AB" + h("1080") + bytes(12) + init).ljust(0x100, b"\0") + body.ljust(0x100, b"\0")
    return b"\xff" * 0x4000 + rom.ljust(0x4000, b"\xff")            # 32 KB, so that openMSX puts it at $4000-$BFFF


def one(machine):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "c.rom")
        with open(path, "wb") as f:
            f.write(cart())
        s = msxrun.session(machine, TYPED, args=["-cart", path], silent=4, before=SHIFT, limit=40)
    shown = " ".join(x.strip() for x in s.screens[-1]) if s.screens else ""
    parts = shown.split("@")
    # the typed lines hold an @ too: the answers are what stands behind each line's end
    return " ".join(p.split("Ok")[0].strip() for p in (parts[2], parts[-2].split('"', 1)[-1])) if len(parts) > 4 else "nothing: " + shown[-200:]


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(6) as pool:
        got = dict(zip(machines, pool.map(one, machines)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/startentry_probe.py --record\n")
            f.write("# H.RUNC's calls, three bytes of the program area, MEMSIZ STKTOP TXTTAB BOTTOM HIMEM VARTAB\n")
            f.writelines(f"{m}: {a}\n" for m, a in got.items())
        print(open(OUT).read())
        return 0
    with open(OUT) as f:
        want = {x.split(": ", 1)[1].strip() for x in f if x[:1] != "#"}
    bad = [m for m, a in got.items() if a not in want]
    for m in bad:
        print(f"{m}: {got[m]!r}, the originals {sorted(want)}")
    print(f"{len(got) - len(bad)} of {len(got)} machines as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
