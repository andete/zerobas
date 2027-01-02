"""The start-up line a disk ROM leaves for BASIC ($4173), and the memory's layout after $7D31, on the originals and on ours.

CLEAN-ROOM: our own cartridge puts a routine of ours in RAM at $E800 and a jump to it in H.RUNC ($FECB). It does what a disk ROM does at a cold
start: it lowers HIMEM to $E000, sets CURLIN to $FFFF, calls $7D31 for the version line, leaves a line at BUF + 10 and jumps to $4173 with
HL = BUF + 9. The line is longer than RUN"AUTOEXEC.BAS, as the MSX-DOS 2 cartridge's is. It prints the published cells MEMSIZ, STKTOP,
FILTAB and NULBUF: $7D31 leaves them alone, for a disk ROM has made its own layout by then.

--check does one thing more, with our own disk ROM: its stack may have run through that table and file 0's block, so rubbish is put there right
before its hand-over (lr_abs), and LOAD has to work all the same.

  python3 probes/cartridge/handoverline_probe.py --record     the originals -> evidence/handoverline_probe.out
  python3 probes/cartridge/handoverline_probe.py --check [OURS ...]
"""
import os
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import probe_tmp  # noqa: E402,F401
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "handoverline_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP"]
# SHIFT at power-on keeps a built-in disk ROM out: it takes H.RUNC for itself
SHIFT = "after time 0.5 { keymatrixdown 6 1 }\nafter time 12 { keymatrixup 6 1 }\n"
LINE = (b'PRINT"@";:FORI=&HF672TO&HF675:PRINTHEX$(PEEK(I));" ";:NEXT:'
        b'FORI=&HF860TO&HF863:PRINTHEX$(PEEK(I));" ";:NEXT:PRINT"the end of a long line"\0')



def h(x):
    return bytes.fromhex(x.replace(" ", ""))


def cart():
    """The cartridge: header, INIT (it copies the routine and claims the hook), the routine, the line."""
    # ld a,$C9 / ld ($FECB),a / ld sp,$EFF0 / ld hl,$E000 / ld (HIMEM),hl / ld hl,$FFFF / ld (CURLIN),hl / call $7D31
    body = h("3EC9 32CBFE 31F0EF 2100E0 224AFC 21FFFF 221CF4 CD317D")
    n = len(LINE).to_bytes(2, "little")
    body += h("2100E9 1168F5 01") + n + h("EDB0 ED7B74F6 2167F5 AF C37341")     # the line to BUF + 10 / ld sp,(STKTOP) / ld hl,BUF + 9 / xor a / jp $4173
    # ld hl,$8100 / ld de,$E800 / ld bc,$300 / ldir / H.RUNC := jp $E800 / ret
    init = h("210081 1100E8 010003 EDB0 3EC3 32CBFE 2100E8 22CCFE C9")
    rom = (b"AB" + h("1080") + bytes(12) + init).ljust(0x100, b"\0") + body.ljust(0x100, b"\0") + LINE
    return b"\xff" * 0x4000 + rom.ljust(0x4000, b"\xff")            # 32 KB, so that openMSX puts it at $4000-$BFFF


def one(machine):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "c.rom")
        with open(path, "wb") as f:
            f.write(cart())
        s = msxrun.session(machine, [""], args=["-cart", path], silent=4, before=SHIFT, limit=30)
    # a row that is full loses the blank at its end: compare without blanks
    shown = "".join("".join(s.screens[-1]).split()) if s.screens else ""
    return [shown.split("@")[1].split("Ok")[0]] if "@" in shown else ["nothing"]


def own_disk_rom():
    """LOAD after a start of our disk ROM with rubbish in the table of the files' buffers and in file 0's first byte."""
    with open(os.path.join(HERE, "..", "..", "build", "disk.sym")) as f:
        at = re.search(r"(?m)^lr_abs\s+EQU 0?([0-9A-F]+)H", f.read())[1]
    spoil = ("debug set_bp 0x" + at + " {[pc_in_slot 3 1]} { set t [expr {[debug read memory 0xF860] + 256 * [debug read memory 0xF861]}]\n"
             "for {set i 0} {$i < 5} {incr i} { debug write memory [expr {$t + $i}] 255 }; mr_note spoiled }\n")
    s = msxrun.session("zerobas_MSX1_EU_DISK", ['LOAD"P.BAS"', "RUN"], disks={"a": msxrun.disk({"P.BAS": '10 PRINT "LOADED"\r\n'})},
                       before=spoil, silent=4, limit=40)
    return "spoiled" in s.notes and bool(s.screens) and any(x.strip() == "LOADED" for x in s.screens[-1])


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(5) as ex:
        got = dict(zip(machines, ex.map(one, machines)))
    if record:
        if ["nothing"] in got.values():
            print("not recorded:", got)
            return 1
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/handoverline_probe.py --record\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
        print(open(OUT).read())
        return 0
    want = {tuple(x.rstrip("\n").split("\n")[1:]) for x in open(OUT).read().split("== ")[1:]}
    bad = [m for m in machines if tuple(got[m]) not in want]
    for m in bad:
        print("BAD", m, *got[m], sep="\n  ")
    own = own_disk_rom()
    print(f"handoverline: {len(machines) - len(bad)} of {len(machines)} as the originals; LOAD with our disk ROM {'works' if own else 'FAILS'}")
    return 1 if bad or not own else 0


if __name__ == "__main__":
    sys.exit(main())
