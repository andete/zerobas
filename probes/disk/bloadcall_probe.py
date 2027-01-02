"""BLOAD and BSAVE called by machine code, on the originals and on ours.

CLEAN-ROOM: a routine of our own in RAM calls the address of the statement ($6EC6 BLOAD, $6E92 BSAVE, the call in front of the return words of
evidence/AE_pardret_ref.out), with HL at the statement's text, as a disk game does through CALBAS. When it comes back the routine notes that it
did, the text pointer against the text's end, and whether the stack is where it was. The text stands in our own RAM or in BASIC's line buffer.

  python3 probes/disk/bloadcall_probe.py --record     the originals -> evidence/bloadcall_probe.out
  python3 probes/disk/bloadcall_probe.py --check [OURS ...]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import basrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "bloadcall_probe.out")
REFS = ["National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Sony_HB-F900", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK",
        "zerobas_MSX2_EU+zerobas-dos2+zerobas-disk"]
BLOAD, BSAVE = "C66E", "926E"
ROWS = [(BLOAD, "D.BIN", ""), (BLOAD, "D.BIN", ",&H100"), (BLOAD, "R.BIN", ",R"), (BLOAD, "D.BIN", ",S"), (BSAVE, "E.BIN", ",&HD100,&HD10F"),
        (BSAVE, "F.BIN", ",0,15,S"), (BLOAD, "D.BIN", ":REM")]


def program():
    lines = ["10 CLEAR 500,&HBFFF:DEFINT I-N"]
    # C000: text pointer in HL from C0F0, SP kept at C0F2, call through CALBAS; then C0F4 := HL, C0F6 := SP, C0F8 := 1; VALTYP is the argument's
    code = ("ED73F2C0 2AF0C0 DD210000 CD5901 22F4C0 ED73F6C0 3E01 32F8C0 3E02 3263F6 FB C9").replace(" ", "")
    lines += [f'20 A$="{code}":FOR I=0 TO {len(code) // 2 - 1}:POKE &HC000+I,VAL("&H"+MID$(A$,2*I+1,2)):NEXT',
              '30 FOR I=0 TO 15:POKE &HD100+I,I+1:NEXT:POKE &HD120,&H3E:POKE &HD121,77:POKE &HD122,&H32:POKE &HD123,&HF9:POKE &HD124,&HC0:POKE &HD125,&HC9',
              '40 BSAVE"D.BIN",&HD100,&HD10F:BSAVE"R.BIN",&HD120,&HD125:DEFUSR=&HC000',
              "50 FOR W=0 TO 1:RESTORE:FOR K=1 TO %d:READ L,H,N$,O$" % len(ROWS),
              '60 T$=CHR$(34)+N$+CHR$(34)+O$:P!=&HC200+65536!:IF W=1 THEN P!=&HF55E+65536!',
              '70 FOR I=0 TO 15:POKE &HD100+I,0:POKE &HD200+I,0:NEXT:POKE &HC0F8,0:POKE &HC0F9,0:POKE &HC009,L:POKE &HC00A,H:POKE &HC0F0,P!-256!*INT(P!/256!):POKE &HC0F1,INT(P!/256!)',
              "80 GOSUB 200:J=USR(0)",
              '90 E!=PEEK(&HC0F4)+256!*PEEK(&HC0F5)-P!-LEN(T$):S=PEEK(&HC0F6)-PEEK(&HC0F2):GOTO 110',
              '100 LPRINT W;T$;" did not come back":RETURN',
              '110 LPRINT W;HEX$(L);" ";N$;O$;" back";PEEK(&HC0F8);"text";E!;"stack";S;"ran";PEEK(&HC0F9);"loaded";PEEK(&HD100);PEEK(&HD200)',
              '120 NEXT K,W:LPRINT "THE END":END',
              "200 FOR I=1 TO LEN(T$):POKE P!-65536!+I-1,ASC(MID$(T$,I,1)):NEXT:POKE P!-65536!+LEN(T$),0:RETURN"]
    for i, (e, n, o) in enumerate(ROWS):
        lines.append(f'{300 + i} DATA &H{e[:2]},&H{e[2:]},{n},"{o}"')
    return "\r\n".join(lines) + "\r\n"


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    got = basrun.run(program(), machines, {}, 50)
    got = {m: list(got[m].printer) or ["(nothing)"] for m in machines}
    if any(v[-1].strip() != "THE END" for v in got.values()):
        print("no complete answer:", {m: v[-3:] for m, v in got.items()})
        if record:
            return 1
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/disk/bloadcall_probe.py --record\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
        print(len({tuple(v) for v in got.values()}), "different answers of", len(got))
        return 0
    want = [x.rstrip("\n").split("\n")[1:] for x in open(OUT).read().split("== ")[1:]]
    bad = 0
    for m in machines:
        ok = got[m] in want
        bad += not ok
        if not ok:
            print("BAD", m)
            print("\n".join(x for x in got[m] if x not in want[0]))
    print(f"bloadcall: {len(machines) - bad} of {len(machines)} as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
