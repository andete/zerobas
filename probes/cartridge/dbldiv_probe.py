#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Three BASIC entries that disk ROMs call for `GET #1,I`: DECDIV ($289F), INT behind its test of the type ($30D1), and FRMQNT behind its FRMEVL ($5432).

CLEAN-ROOM: a BASIC program hands numbers to a routine of ours in RAM through USR; the routine puts them in DAC and ARG, calls the entry, and
copies the answer to RAM: DAC, VALTYP and the registers. The flags in are those GETYPR gives for the type. Results only; nothing is read while the routine of the ROM runs. That the disk ROMs of
five makers call these was seen on a trial copy of our own main ROM, which shows on the screen the address that is asked for.

  python3 probes/cartridge/dbldiv_probe.py --record     the originals -> evidence/dbldiv_probe.out
  python3 probes/cartridge/dbldiv_probe.py --check [OURS ...]
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "dbldiv_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_MSX1_JP_DISK", "zerobas_MSX2_EU", "zerobas_MSX2P_JP", "zerobas_MSXTR_JP_DISK"]
PAIRS = ["1,256", "3,256", "256,256", "300,256", "65535,256", "65536,65536", "1D6,65536", "1.7,1", "2.5,1", "-2.5,1", "-1,256", "0,5", "7,2", "22,7", "1,3",
         "2,3", "12345678901234,1", "1D20,3", "1D-20,3", "9.9999999999999,1", "-3,1", "-1D-20,1", "1,0"]
SINGLES = ["1.7", "-1.7", "0", "123456", "-.5", "30000.5"]
QUANTS = ["0", "1", "2.7", "255.5", "32767", "32768", "65535", "65535.9", "65536", "-1", "-1.5", "-32768", "-32769", "1D20"]


def program():
    # a USR argument is in DAC when the routine starts: C000 keeps it at C100, C010 at C108
    code = {0xC000: "21F6F7 1100C1 010800 EDB0 C9", 0xC010: "21F6F7 1108C1 010800 EDB0 C9"}
    # DAC and ARG from C100, VALTYP from C118, F from C119, DE = $1111, HL = $2222; call;
    # AF BC DE HL at C130, DAC at C120, VALTYP at C12A; then VALTYP := 2, the USR argument's
    for at, entry in ((0xC020, "9F28"), (0xC080, "D130"), (0xC0E0 + 0x120, "3254")):
        code[at] = ("2100C1 11F6F7 010800 EDB0 1147F8 0E08 EDB0 3A18C1 3263F6 2A18C1 2E00 65 3A19C1 6F E5 F1 111111 212222 CD" + entry +
                    " 2236C1 ED5334C1 ED4332C1 F5 E1 2230C1 21F6F7 1120C1 010800 EDB0 3A63F6 322AC1 3E02 3263F6 C9")
    lines = ["10 DEFINT I-N"]
    n = 20
    for at, text in code.items():
        h = text.replace(" ", "")
        lines.append(f'{n} A$="{h}":FOR I=0 TO {len(h) // 2 - 1}:POKE &H{at:X}+I,VAL("&H"+MID$(A$,2*I+1,2)):NEXT')
        n += 10
    show = 'FOR I=0 TO W:LPRINT RIGHT$("0"+HEX$(PEEK(&HC120+I)),2);:NEXT:LPRINT PEEK(&HC12A);'
    lines += ["100 DEFUSR0=&HC000:DEFUSR1=&HC010:DEFUSR2=&HC020:DEFUSR3=&HC080:DEFUSR4=&HC200:ON ERROR GOTO 400",
              f'110 W=7:FOR K=1 TO {len(PAIRS)}:READ X#,Y#:X#=USR0(X#):Y#=USR1(Y#):LPRINT X#;Y#;',
              '120 POKE &HC118,8:POKE &HC119,0:J=USR2(0):LPRINT "DIV ";:GOSUB 390',
              '130 POKE &HC118,8:POKE &HC119,0:J=USR3(0):LPRINT " INT ";:GOSUB 390:LPRINT:NEXT',
              f'140 W=3:FOR K=1 TO {len(SINGLES)}:READ X!:X!=USR0(X!):LPRINT X!;:POKE &HC118,4:POKE &HC119,1:J=USR3(0):LPRINT " INT ";:GOSUB 390:LPRINT:NEXT',
              f'150 FOR K=1 TO {len(QUANTS)}:READ X#:GOSUB 160:X!=X#:X!=USR0(X!):T=4:GOSUB 170:NEXT:FOR I=-2 TO 2:N=I*10000:N=USR0(N):X#=N:T=2:GOSUB 170:NEXT:LPRINT "THE END":END',
              '160 X#=USR0(X#):T=8',
              '170 LPRINT T;X#;:POKE &HC118,T:POKE &HC119,0:J=USR4(0):LPRINT "TO ";HEX$(PEEK(&HC134)+256!*PEEK(&HC135));" HL ";HEX$(PEEK(&HC136)+256!*PEEK(&HC137))',
              '180 RETURN', "390 " + show + ":RETURN", '400 LPRINT "ERROR";ERR:IF K0=0 AND ERL=120 THEN RESUME 130 ELSE RESUME 180']
    data = PAIRS + SINGLES + QUANTS
    for i in range(0, len(data), 6):
        lines.append(f"{500 + i} DATA " + ",".join(data[i:i + 6]))
    lines.sort(key=lambda t: int(t.split()[0]))
    return "\r\n".join(lines) + "\r\n"


def same(lines):
    """The lines with INT's result as its value: an original gives -1 as an integer at times, for a number between -1 and 0."""
    def value(m):
        b = bytes.fromhex(m[1])
        if m[2] == "2":
            return f"INT {int.from_bytes(b[2:4], 'little') - 65536 * (b[3] >> 7)}"
        n = (b[0] & 127) - 64 if b[0] else 0
        return f"INT {'-' if b[0] > 127 else ''}{int((b[1:].hex() + '0' * 80)[:n] or 0)}"
    return [re.sub(r"INT ([0-9A-F]{8,16}) (\d)", value, t) for t in lines]


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    got = basrun.run(program(), machines, {}, 60)
    got = {m: list(got[m].printer) or ["(nothing)"] for m in machines}
    short = {m: v[-3:] for m, v in got.items() if v[-1].strip() != "THE END"}
    if short:
        print("no complete answer:", short)
        if record:
            return 1
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/dbldiv_probe.py --record\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
        print(len({tuple(v) for v in got.values()}), "different answers of", len(got))
        return 0
    want = [same(x.rstrip("\n").split("\n")[1:]) for x in open(OUT).read().split("== ")[1:]]
    bad = 0
    for m in machines:
        ok = same(got[m]) in want
        bad += not ok
        if not ok:
            print("BAD", m)
            print("\n".join(f"{a}\n   not {b}" for a, b in zip(same(got[m]), want[0]) if a != b))
    print(f"dbldiv: {len(machines) - bad} of {len(machines)} as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
