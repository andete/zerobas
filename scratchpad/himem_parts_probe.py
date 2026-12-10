"""Why does the NMS 1200 claim 2 B less RAM than the CF-3300 (HIMEM $DE79 vs $DE77)?

Dumps, at the BASIC prompt after a data-disk boot, the disk system's published work area $F341-$F37F and every
non-zero SLTWRK word ($FD09, 2 B per slot x page) -- work-area RAM only, through PEEK. Pointers in it name what
each disk ROM put below HIMEM; diffing them between machines places the 2 B.

    python3 -u scratchpad/himem_parts_probe.py [machine ...]
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl

LINES = [
    'FOR A=&HF341 TO &HF37F STEP 8:PRINT "@";HEX$(A);:FOR I=0 TO 7:PRINT RIGHT$("0"+HEX$(PEEK(A+I)),2);:NEXT:PRINT:NEXT',
    'FOR A=&HFD09 TO &HFD87 STEP 2:W=PEEK(A)+256*PEEK(A+1):PRINT MID$("S"+HEX$(A)+"="+HEX$(W)+" ",1,-(W<>0)*20);:NEXT:PRINT',
    'PRINT "H";HEX$(PEEK(&HFC4A)+256*PEEK(&HFC4B))',
]
for m in sys.argv[1:] or ("REF_VG_8020_NMS_1200", "National_CF-3300", "ZB_FOREIGN_VG_8020"):
    r = omsx_repl.run_cases(m, [("direct", LINES)], batch=False, reset=("", "SCREEN 0:WIDTH 40", "CLS"),
                            boot=14.0, step=3.0, diska=os.path.join(REPO, "disk", "test720.dsk"))[0] or ""
    rows = [r[i:i + 40].rstrip() for i in range(0, len(r), 40)]
    print(f"== {m}")
    for x in rows:
        if x.lstrip().startswith(("@", "S", "H")) and not x.lstrip().startswith("SCREEN"):
            print("  " + x.strip())
