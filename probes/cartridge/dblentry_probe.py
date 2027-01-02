"""The math pack's DECSUB ($268C) and XDCOMP ($2F5C), as machine code calls them, on the originals and on ours.

CLEAN-ROOM: published entries (MSX2 Technical Handbook, appendix 2). A BASIC program hands two doubles to a routine of ours in RAM through
USR; the routine puts them in DAC and ARG, calls the entry, and copies the answer to RAM: DAC and VALTYP after DECSUB, the registers A and F
(Z, S and carry) after XDCOMP. Results only; nothing is read while the routine of the ROM runs.

  python3 probes/cartridge/dblentry_probe.py --record     the originals -> evidence/dblentry_probe.out
  python3 probes/cartridge/dblentry_probe.py --check [OURS ...]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "dblentry_probe.out")
NAME = "dblentry"
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP_DISK"]
PAIRS = ["1,1", "1,2", "2,1", "0,0", "0,5", "5,0", "0,-5", "-5,0", "-1,-1", "-1,-2", "-2,-1", "1,-1", "-1,1", "48792,32768", "32768,65536", "65536,48792",
         "1.5,1.25", ".1,.3", "1D20,1", "1,1D20", "1D-20,1", "1D62,-1D62", "12345678901234,12345678901233", "9.9999999999999,1D-13",
         "2,5D-14", "2,4D-14", "2,6D-14", "-2,-5D-14", "1000,.00000000005", "3.1415926535898,2.7182818284590", "10,9.9999999999999"]


def program():
    # a USR argument is in DAC when the routine starts: C000 keeps it at C100, C010 at C108
    code = {0xC000: "21F6F7 1100C1 010800 EDB0 C9", 0xC010: "21F6F7 1108C1 010800 EDB0 C9"}
    for at, entry in ((0xC020, "8C26"), (0xC060, "5C2F")):
        # DAC and ARG from C100 / VALTYP := 8 / call / A, F at C128, DAC at C120, VALTYP at C12A / VALTYP := 2, the USR argument's
        code[at] = ("2100C1 11F6F7 010800 EDB0 1147F8 0E08 EDB0 3E08 3263F6 CD" + entry +
                    " F5 21F6F7 1120C1 010800 EDB0 E1 2228C1 3A63F6 322AC1 3E02 3263F6 C9")
    lines = ["10 DEFINT I-N"]
    n = 20
    for at, text in code.items():
        h = text.replace(" ", "")
        lines.append(f'{n} A$="{h}":FOR I=0 TO {len(h) // 2 - 1}:POKE &H{at:X}+I,VAL("&H"+MID$(A$,2*I+1,2)):NEXT')
        n += 10
    lines += ["100 DEFUSR0=&HC000:DEFUSR1=&HC010:DEFUSR2=&HC020:DEFUSR3=&HC060",
              f"110 FOR K=1 TO {len(PAIRS)}:READ X#,Y#:X#=USR0(X#):Y#=USR1(Y#)",
              "120 J=USR2(0):LPRINT X#;Y#;\"SUB \";:FOR I=0 TO 7:LPRINT RIGHT$(\"0\"+HEX$(PEEK(&HC120+I)),2);:NEXT:LPRINT PEEK(&HC12A);",
              "130 J=USR3(0):LPRINT \"CMP\";PEEK(&HC129);HEX$(PEEK(&HC128) AND &HC1):NEXT:LPRINT \"THE END\""]
    for i in range(0, len(PAIRS), 6):
        lines.append(f"{200 + i} DATA " + ",".join(PAIRS[i:i + 6]))
    return "\r\n".join(lines) + "\r\n"


def answers(machines):
    got = basrun.run(program(), machines, {}, 60)
    return {m: list(got[m].printer) for m in machines}


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    got = answers(machines)
    short = [m for m in machines if not got[m] or got[m][-1].strip() != "THE END"]
    if short:
        print("no complete answer:", {m: got[m][-3:] for m in short})
        return 1
    if record:
        with open(OUT, "w") as f:
            f.write(f"# command: python3 probes/cartridge/{NAME}_probe.py --record\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
        print(len({tuple(v) for v in got.values()}), "different answers of", len(got))
        return 0
    want = [x.rstrip("\n").split("\n")[1:] for x in open(OUT).read().split("== ")[1:]]
    bad = 0
    for m in machines:
        off = [x for i, x in enumerate(got[m]) if x not in {w[i] for w in want}]
        bad += bool(off)
        for x in off:
            print("BAD", m, x)
    print(f"{NAME}: {len(machines) - bad} of {len(machines)} as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
