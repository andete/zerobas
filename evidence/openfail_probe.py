"""D-OPENFAILCLOSE: an OPEN that fails on a write-protected disk must leave its file closed.

Before: the block kept its mode, so a KILL / second OPEN of the name answered "File still open" /
"File already open". Each case: ON ERROR catches the OPEN's error, then the next statement's error is
printed too. (NAME on a write-protected disk is its own bug, D-NAMEWP, so it is not a row here.) The disk is a read-only copy of the fixture (errkeep2_probe.ro_image).

    python3 -u scratchpad/openfail_probe.py
"""
import os, re, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "scratchpad"))
import omsx_repl, errkeep2_probe as ek


def prog(open_, then):
    return ["NEW", "10 ON ERROR GOTO 90", "20 " + open_, '30 PRINT"[OK]":END',
            '90 PRINT"[";ERR;"]";:RESUME 100', "100 ON ERROR GOTO 120", "110 " + then + ':PRINT"[OK2]":END',
            '120 PRINT"[";ERR;"]":END', "RUN"]


CASES = {
    "out_kill": prog('OPEN "Y.TXT" FOR OUTPUT AS #1', 'KILL "Y.TXT"'),
    "out_out": prog('OPEN "Y.TXT" FOR OUTPUT AS #1', 'OPEN "Y.TXT" FOR OUTPUT AS #2'),
    "out_copy": prog('OPEN "HI.TXT" FOR OUTPUT AS #1', 'OPEN "HI.TXT" FOR INPUT AS #2:CLOSE'),
    "rnd_kill": prog('OPEN "Y.DAT" AS #1 LEN=16', 'KILL "Y.DAT"'),
}
MACHINES = (("National_CF-3300", True), ("C-BIOS_MSX1_EU_REPACK_DISK", False),
            ("REF_VG_8020_NMS_1200", True), ("ZB_FOREIGN_VG_8020", True))


def main():
    got = {}
    for m, ref in MACHINES:
        for k, p in CASES.items():
            raw = omsx_repl.run_cases(m, [("direct", ["MAXFILES=2"] + p)], batch=False,
                                      reset=("", "SCREEN 0", "CLS") if ref else ("CLS",),
                                      boot=14.0 if ref else 8.0, capture="screen",
                                      diska=ek.ro_image(), step=8.0, cap_gap=20.0)[0] or ""
            got[(m, k)] = " ".join(" ".join(re.findall(r"\[[^\]\"]*\]", raw)[-2:]).split()) or "NO READING"
    print("case      " + "".join(f"{m[:26]:>28}" for m, _ in MACHINES))
    bad = 0
    for k in CASES:
        row = [got[(m, k)] for m, _ in MACHINES]
        same = len(set(row)) == 1 and "NO READING" not in row
        bad += not same
        print(f"{'  ' if same else '✗ '}{k:8}" + "".join(f"{x:>28}" for x in row))
    print(f"OPENFAILCLOSE: {'PASS' if not bad else f'FAIL ({bad} of {len(CASES)})'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
