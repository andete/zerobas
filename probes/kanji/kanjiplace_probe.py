"""The kanji mode draws its letters the same wherever CLEAR puts its work area: 256 bytes in steps of 32. python3 probes/kanji/kanjiplace_probe.py [MACHINE...]
CLEAN-ROOM: only our own machines, their own letters in video memory, as one sum per place."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "probes", "lib"))
import basrun
from concurrent.futures import ThreadPoolExecutor

PROGRAM = """10 CLEAR 200,&H%X
20 CALL KANJI0:PRINT CHR$(12);"ABDEFHPRTZ#7=~":PRINT:PRINT "bdpqk"
30 S=0:FOR I=0 TO 6143:S=S+VPEEK(I)*(1+I MOD 7):NEXT
40 CALL ANK:SCREEN 0:LPRINT "sum";S
"""


def ask(job):
    machine, top = job
    return [x for x in basrun.run(PROGRAM % top, [machine], limit=200)[machine].printer if x.startswith("sum")]


if __name__ == "__main__":
    bad = 0
    machines = sys.argv[1:] or ["zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
    assert all(m.startswith("zerobas_") for m in machines)
    for m in machines:
        with ThreadPoolExecutor(8) as ex:
            got = list(ex.map(ask, [(m, 0xD000 + 32 * k) for k in range(8)]))
        ok = all(len(x) == 1 for x in got) and len({x[0] for x in got}) == 1
        bad += not ok
        print(f"{m}: the letters at 8 places of the work area are {'the same' if ok else 'DIFFERENT: ' + str(got)}")
    sys.exit(1 if bad else 0)
