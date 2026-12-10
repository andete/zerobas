"""FRE(0) is 2 lower on the VG-8020 + zerobas's disk ROM than on the VG-8020 + NMS 1200: where do the 2 B go?

Prints BASIC's published memory cells after boot on both (work-area RAM only, through PEEK): HIMEM, MEMSIZ,
STKTOP, FILTAB, NULBUF, MAXFIL, and the FILTAB words (each file's block) and the blocks' first bytes.

    python3 -u scratchpad/fre2_probe.py
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl

W = lambda a: f'HEX$(PEEK({a})+256*PEEK({a}+1))'
LINES = [
    f'PRINT "HIMEM";{W("&HFC4A")};" MEMSIZ";{W("&HF672")};" STKTOP";{W("&HF674")}',
    f'PRINT "FILTAB";{W("&HF860")};" NULBUF";{W("&HF862")};" MAXFIL";PEEK(&HF85F)',
    f'A=PEEK(&HF860)+256*PEEK(&HF861):FOR I=0 TO 2:PRINT HEX$(PEEK(A+2*I)+256*PEEK(A+2*I+1));" ";:NEXT:PRINT',
    f'PRINT "FRE";FRE(0);" TXTTAB";{W("&HF676")}',
]
for m in sys.argv[1:] or ("REF_VG_8020_NMS_1200", "ZB_FOREIGN_VG_8020"):
    r = omsx_repl.run_cases(m, [("direct", LINES)], batch=False, reset=("", "SCREEN 0:WIDTH 40", "CLS"), boot=14.0, step=1.5,
                            diska=os.path.join(REPO, "disk", "test720.dsk"))[0] or ""
    rows = [r[i:i + 40].rstrip() for i in range(0, len(r), 40)]
    print(f"== {m}")
    for x in rows:
        if x.strip() and not x.lstrip().startswith(("PRINT", "A=", "Ok", "color")):
            print("  " + x)
