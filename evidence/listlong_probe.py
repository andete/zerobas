# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What LIST prints for a line that grows past its buffer, and for characters above $7F in DATA, REM and strings.

    python3 evidence/listlong_probe.py [MACHINE...]

CLEAN-ROOM: a program line is typed, or its body is poked over a REM's, and LIST's characters are read at H.CHPU ($FDA4). No ROM byte is read.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402

# Only tokens that BASIC itself stores: an unassigned one would make LIST print what stands beside the reference's own table.
# a body as hexadecimal bytes, poked at the first line's text (TXTTAB + 4)
CASES = {
    "120 PRINTs": "91" * 120, "A and 120 PRINTs": "41" + "91" * 120, "50 PRINTs": "91" * 50, "51 PRINTs": "91" * 51, "52 PRINTs": "91" * 52,
    "A and 51 PRINTs": "41" + "91" * 51, "254 letters": "41" * 254, "255 letters": "41" * 255, "256 letters": "41" * 256, "260 letters": "41" * 260,
    "250 letters and a number": "41" * 250 + "EF1C3930", "250 letters and 1.5": "41" * 250 + "EF1D41150000", "252 letters and &HFFFF": "41" * 252 + "0CFFFF",
    "250 letters and LEFT$": "41" * 250 + "FF81", "250 letters and ELSE": "41" * 250 + "3AA1", "254 letters and a quote": "41" * 254 + "22" + "41" * 6,
    "DATA with a quoted colon and $91": "8422413A91223A91", "DATA with $91": "8420913A91", "DATA, a quote left open": "8422413A91", "REM with $91": "8F209122913A91",
    "'with $91": "3A8FE69122913A91", "a string with $91": "9122912291", "a string left open": "91229191", "$A1 on its own": "41A141", ": and REM": "413A8F20", "$8F $E6 on their own": "8FE641",
    "$CF $D8 $E2": "41CF41D841E241", "$01 to $0A": "4101024103080A41",
    "&O and &H": "0B0F000C0F000B00000C0000", "$0B $FFFF, $0C $FFFF": "0BFFFF0CFFFF", "$0E 0, 65535": "890E00002C0EFFFF",
    "$0F 0, 255": "0F002C0FFF", "$1C 0, 32767, 65535": "1C00002C1CFF7F2C1CFFFF", "singles": "1D411000002C1D461234562C1D471234562C1D4F1234562C1D401500002C1D3F1500002C1D00000000",
    "doubles": "1F41100000000000002C1F46123456789012342C1F4E123456789012342C1F4F123456789012342C1F00000000000000002C1F3F10000000000000",
    "a number behind a name": "41114112", "a keyword behind a name": "4191428941",
}
TCL = """set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false
set f [open {%s} w]; set on 0
debug set_bp 0xFDA4 {} {if {$on} {puts -nonewline $f [format "%%02X" [reg a]]}}
proc w {a} {expr {[peek $a]+256*[peek [expr {$a+1}]]}}
proc put {h} {set a [expr {[w 0xF676]+4}]; foreach {x y} [split $h {}] {poke $a [expr 0x$x$y]; incr a}; poke $a 0; incr a
  set l [w 0xF676]; poke $l [expr {$a&255}]; poke [expr {$l+1}] [expr {$a>>8}]; poke $a 0; poke [expr {$a+1}] 0}
"""


def run(m):
    d = tempfile.mkdtemp()
    out, tcl = os.path.join(d, "o"), os.path.join(d, "t.tcl")
    s = [TCL % out, omsx_repl.key_proc()]
    t = 8.0 if m.startswith("zerobas") else 24.0
    s.append('after time %g {__key "10 REM\\r"}' % t)
    for i, h in enumerate(CASES.values()):
        t += 3.0
        s.append('after time %g {put %s; puts $f {}; set on 1; __key "LIST\\r"}' % (t, h))
        s.append("after time %g {set on 0}" % (t + 2.9))
    s.append("after time %g {puts $f {}; close $f; exit}" % (t + 3))
    with open(tcl, "w") as f:
        f.write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", tcl]), capture_output=True, timeout=600)
    with open(out) as f:
        return [show(bytes.fromhex(x.strip())) for x in f.read().split("\n")[1:len(CASES) + 1]]


def show(b):
    """The listed line behind `10 `, without the prompt; a long one as its length and its end."""
    i = b.find(b"\r10 ") + 1 if b"\r10 " in b else -1
    j = b.find(b"\r\nOk", i)
    x = b[i + 3:j] if i >= 0 else b
    t = "".join(chr(c) if 32 <= c < 127 else f"<{c:02X}>" for c in x)
    return t if len(x) < 90 else f"{len(x)} characters, the last {t[-24:]!r}"


if __name__ == "__main__":
    ms = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(run, ms))
    print("# command: python3 evidence/listlong_probe.py " + " ".join(ms))
    for i, n in enumerate(CASES):
        print(f"{n}: {got[0][i]}")
        for m, g in zip(ms[1:], got[1:]):
            if g[i] != got[0][i]:
                print(f"    {m}: {g[i]}")
