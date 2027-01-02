"""The math pack's FRCINT ($2F8A), as machine code calls it, on the originals and on ours.

CLEAN-ROOM: a published entry (MSX2 Technical Handbook, appendix 2). A BASIC program hands a number to a routine of ours in RAM through USR; the
routine calls the entry with that number in DAC and its type in VALTYP, and keeps the answer: HL, DAC+2 and VALTYP. A number outside -32768 to
32767 gives an error, whose code is kept. Results only.

  python3 probes/cartridge/frcint_probe.py --record     the originals -> evidence/frcint_probe.out
  python3 probes/cartridge/frcint_probe.py --check [OURS ...]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "lib")]
import basrun  # noqa: E402
import dblentry_probe  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "frcint_probe.out")
VALUES = ["0%", "7%", "-7%", "32767%", "-32768", "0!", "1.5!", "-1.5!", ".999999!", "-.999999!", "32767.9!", "32768!", "-32768!", "-32768.9!", "-32769!",
          "0#", "1.5#", "-1.5#", ".99999999999999#", "32767.999999999#", "32768#", "-32768.99999999#", "-32769#", "1D-20", "1D20", "100#", "255.5#"]


def program():
    code = "21F6F7 1130C1 010800 EDB0 CD8A2F 2220C1 2AF8F7 2222C1 3A63F6 3224C1 3E02 3263F6 C9".replace(" ", "")
    lines = ["10 DEFINT I-N:ON ERROR GOTO 200",
             f'20 A$="{code}":FOR I=0 TO {len(code) // 2 - 1}:POKE &HC000+I,VAL("&H"+MID$(A$,2*I+1,2)):NEXT:DEFUSR=&HC000:GOTO 1000']
    n = 1000
    for v in VALUES:
        lines.append(f'{n} LPRINT "{v} ";:J=USR({v}):GOSUB 100')
        n += 10
    lines += [f'{n} LPRINT "THE END":END',
              '100 LPRINT HEX$(PEEK(&HC121)*256!+PEEK(&HC120));" ";HEX$(PEEK(&HC123)*256!+PEEK(&HC122));PEEK(&HC124):RETURN',
              '200 LPRINT "error";ERR:RESUME NEXT']
    # after an error the line's GOSUB would print the answer before: the error's line goes on at the next number instead
    lines[-1] = '200 LPRINT "error";ERR:RESUME 210'
    lines += ["210 ON (ERL-990)/10 GOTO " + ",".join(str(1000 + 10 * i + 10) for i in range(len(VALUES)))]
    return "\r\n".join(sorted(lines, key=lambda x: int(x.split()[0]))) + "\r\n"


if __name__ == "__main__":
    dblentry_probe.program, dblentry_probe.OUT = program, OUT
    dblentry_probe.NAME = "frcint"
    sys.exit(dblentry_probe.main())
