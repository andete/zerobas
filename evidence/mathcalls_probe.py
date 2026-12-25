# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which published math-pack entries an operation or a function passes through, in order.

    python3 evidence/mathcalls_probe.py [MACHINE...]

CLEAN-ROOM: lines are typed. The entries are those of the MSX2 Technical Handbook, Appendix 2 (math pack). Logged from the crunching of the line to
the next time a line is read: the name of each entry reached. The numbers are not logged: inside a function they are the constants of the
reference's ROM. No ROM byte is read. A stretch that repeats is written once, with how often.
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402

E = {0x268C: "DECSUB", 0x269A: "DECADD", 0x26FA: "DECNRM", 0x273C: "DECROU", 0x27E6: "DECMUL", 0x289F: "DECDIV", 0x2993: "COS", 0x29AC: "SIN",
     0x29FB: "TAN", 0x2A14: "ATN", 0x2A72: "LOG", 0x2AFF: "SQR", 0x2B4A: "EXP", 0x2BDF: "RND", 0x2C4D: "MAF", 0x2C50: "MAM", 0x2C53: "MOV8DH",
     0x2C59: "MFA", 0x2C5C: "MFM", 0x2C67: "MMF", 0x2C6A: "MOV8HD", 0x2C6F: "XTF", 0x2CC7: "PHA", 0x2CCC: "PHF", 0x2CDC: "PPA", 0x2CE1: "PPF",
     0x2E71: "SIGN", 0x2E82: "ABSFN", 0x2E8D: "NEG", 0x2E97: "SGN", 0x2EB1: "PUSHF", 0x2EBE: "MOVFM", 0x2EC1: "MOVFR", 0x2ECC: "MOVRF",
     0x2ED6: "MOVRMI", 0x2EDF: "MOVRM", 0x2EE8: "MOVMF", 0x2EEB: "MOVE", 0x2EEF: "VMOVAM", 0x2EF2: "MOVVFM", 0x2EF3: "VMOVE", 0x2F05: "VMOVFA",
     0x2F08: "VMOVFM", 0x2F0D: "VMOVAF", 0x2F10: "VMOVMF", 0x2F21: "FCOMP", 0x2F4D: "ICOMP", 0x2F5C: "XDCOMP", 0x2F8A: "FRCINT", 0x2FB2: "FRCSNG",
     0x303A: "FRCDBL", 0x30BE: "FIXER", 0x30CF: "INT", 0x314A: "UMULT", 0x3167: "ISUB", 0x3172: "IADD", 0x3193: "IMULT", 0x31E6: "IDIV",
     0x323A: "IMOD", 0x324E: "FADD", 0x3257: "FSUB", 0x325C: "FMULT", 0x3265: "FDIV", 0x3299: "FIN", 0x3425: "FOUT", 0x37C8: "SNGEXP",
     0x37D7: "DBLEXP", 0x383F: "INTEXP"}
SETUP = "D=1.2345678901234:E=9.8765432109876:S!=1.5:I%=7:J%=3"
CASES = ["X=D+E", "X=D-E", "X=D*E", "X=D/E", "X=D+S!", "X=S!+S!", "X=S!*S!", "X=I%+J%", "X=I%-J%", "X=I%*J%", "X=I%/J%", "X=I%\\J%", "X=I%MODJ%",
         "X=I%+D", "X=30000+I%*1000", "X=300*200", "X=-D", "X=-I%", "X=ABS(-D)", "X=SGN(D)", "X=INT(D)", "X=FIX(D)", "X=INT(-D)", "X=CINT(D)",
         "X=CSNG(D)", "X=CDBL(S!)", "X=D>E", "X=I%>J%", "X=S!>D", "X=D OR 1", "X=VAL(\"12\")", "X=VAL(\"1.5\")", "X=SQR(2)", "X=SIN(1)", "X=SIN(10)",
         "X=COS(1)", "X=TAN(1)", "X=ATN(.5)", "X=ATN(5)", "X=LOG(2)", "X=EXP(1)", "X=RND(1)", "X=RND(-1)", "X=2^3", "X=2^.5", "X=D^2", "X=D^20",
         "S!=D", "I%=D", "X%=D*E"]
TCL = """set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false
set f [open {%s} w]; fconfigure $f -buffering line; set on 0
proc hit {n} {if {$::on} {puts $::f "H $n"}}
debug set_bp 0xFF20 {} {set on 1}
debug set_bp 0xFF07 {} {if {$on} {puts $f "R"}; set on 0}
"""


def run(m):
    d = tempfile.mkdtemp()
    out, tcl = os.path.join(d, "o"), os.path.join(d, "t.tcl")
    s = [TCL % out, omsx_repl.key_proc()] + ["debug set_bp %#x {} {hit %s}" % x for x in E.items()]
    t = 8.0 if m.startswith("zerobas") else 24.0
    for a in range(0, len(SETUP), 30):
        s.append('after time %g {__key "%s"}' % (t, SETUP[a:a + 30]))
        t += 1.5
    s.append('after time %g {__key "\\r"}' % t)
    t += 1.5
    for i, x in enumerate(CASES):
        s.append("after time %g {puts $f {C %d}}" % (t, i))
        s.append('after time %g {__key "%s\\r"}' % (t + .1, x.replace("\\", "\\\\").replace('"', '\\"')))
        t += 2.5
    s.append("after time %g {close $f; exit}" % t)
    with open(tcl, "w") as f:
        f.write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", tcl]), capture_output=True, timeout=600)
    g, k = {}, None
    for x in open(out):
        if x[0] == "C":
            k = int(x[2:])
            g[k] = []
        elif k is not None:
            g[k].append(x.split())
    return [tidy(g.get(i, [])) for i in range(len(CASES))]


def tidy(ev):
    t = " ".join(e[1] for e in ev if e[0] == "H") + " "
    return re.sub(r"((?:\S+ ){1,24}?)\1+", lambda q: f"({q[1].strip()})x{len(q[0]) // len(q[1])} ", t).strip()


if __name__ == "__main__":
    ms = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(run, ms))
    print("# command: python3 evidence/mathcalls_probe.py " + " ".join(ms))
    print("# set first: " + SETUP)
    for i, n in enumerate(CASES):
        print(f"{n}\n    {got[0][i]}")
        for m, g in zip(ms[1:], got[1:]):
            if g[i] != got[0][i]:
                print(f"    {m}: {g[i]}")
    print("# the same on all: " + str(sum(all(g[i] == got[0][i] for g in got) for i in range(len(CASES)))) + f" of {len(CASES)}")
