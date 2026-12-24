#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Do the places of the main ROM that the sub-ROM's statements use do the same on every machine, MSX1 too?

CLEAN-ROOM: black box. A small program of our own in RAM calls each address with known input and stores the registers, VALTYP
and DAC it gets back; only those are read. No ROM byte is read and no instruction of a ROM is followed. Each run has its
own copy of the machine's saved clock memory.

usage: mainentry_probe.py [--only TEXT] [MACHINE ...]
"""
import concurrent.futures as cf, os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib", "probes")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
MACHINES = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F1XD", "Sony_HB-F900",
            "Panasonic_FS-A1WX", "Panasonic_FS-A1WSX", "Panasonic_FS-A1ST", "Panasonic_FS-A1GT"]
# name, address, A, HL, VALTYP, DAC, text at $D0C0, what should come back
T = 0xD0C0
CASES = [
    ("integer 1+2", 0x520F, 0, T, 2, "", "12F11300", lambda r: r["DE"] == 3 and r["HL"] == T + 3),
    ("integer -5", 0x520F, 0, T, 2, "", "F21600", lambda r: r["DE"] == 0xFFFB and r["HL"] == T + 2),
    ("byte 1+2", 0x521C, 0, T, 2, "", "12F11300", lambda r: r["DE"] == 3 and r["AF"] >> 8 == 3 and r["HL"] == T + 3),
    ("address -1", 0x542F, 0, T, 2, "", "F21200", lambda r: r["DE"] == 0xFFFF and r["HL"] == T + 2),
    ("DAC address, integer", 0x5439, 0, 0, 2, "0000341200000000", "", lambda r: r["HL"] == 0x1234),
    ("DAC address, single", 0x5439, 0, 0, 4, "4540000000000000", "", lambda r: r["HL"] == 40000),
    ("DAC address, double", 0x5439, 0, 0, 8, "4565535000000000", "", lambda r: r["HL"] == 65535),
    ("value from byte", 0x4FCF, 77, 0, 8, "", "", lambda r: r["VT"] == 2 and r["DAC"][4:8] == "4D00"),
    ("value from byte 200", 0x4FCF, 200, 0, 8, "", "", lambda r: r["VT"] == 2 and r["DAC"][4:8] == "C800"),
    ("value from word", 0x3236, 0, 64000, 2, "", "", lambda r: r["VT"] == 4 and r["DAC"][:8] == "45640000"),
    ("value from word 2048", 0x3236, 0, 2048, 2, "", "", lambda r: r["VT"] == 4 and r["DAC"][:8] == "44204800"),
    ("next character, a digit 0", 0x4666, 0, T - 1, 2, "", "3000", lambda r: r["AF"] >> 8 == 0x30 and r["AF"] & 0x41 == 1),
    ("next character, a digit 9", 0x4666, 0, T - 1, 2, "", "203900", lambda r: r["AF"] >> 8 == 0x39 and r["AF"] & 0x41 == 1),
    ("next character, a colon", 0x4666, 0, T - 1, 2, "", "3A00", lambda r: r["AF"] >> 8 == 0x3A and r["AF"] & 0x41 == 0x40),
    ("next character, a letter", 0x4666, 0, T - 1, 2, "", "4100", lambda r: r["AF"] >> 8 == 0x41 and r["AF"] & 0x41 == 0),
    ("next character, a 0 token", 0x4666, 0, T - 1, 2, "", "1100", lambda r: r["AF"] & 0x40 == 0),
    ("next character, the end", 0x4666, 0, T - 1, 2, "", "00", lambda r: r["AF"] >> 8 == 0 and r["AF"] & 0x41 == 0x40),
    ("a string passes", 0x3058, 0, 0, 3, "", "", lambda r: r["VT"] == 3),
]
# a coordinate: the last point is (100,50), the point to come (4369,8738); what else comes back is that pair and this one
for a_ in (0x579C, 0x57AB):
    for n_, t_, x_, y_, k_ in (("(10,20),", "280F0A2C0F14292C", 10, 20, 7), ("(10,20) at the end", "280F0A2C0F142900", 10, 20, 7), ("STEP(10,20)", "DC280F0A2C0F142900", 110, 70, 8),
                               ("STEP(-120,-60)", "DC28F20F782CF20F3C2900", -20, -10, 10), ("(-5,300)", "28F2162C1C2C012900", -5, 300, 8), ("( 1 , 2 )", "282012202C2013202900", 1, 2, 9),
                               ("-(10,20), $57AB refuses it, $579C gives the last point", "F2280F0A2C0F142900", 100, 50, 0), ("@(10,20), $57AB refuses it", "40280F0A2C0F142900", 10, 20, 8)):
        CASES.append((f"coordinate {n_}", a_, int(t_[:2], 16), T, 2, "", t_, lambda r, x_=x_, y_=y_, k_=k_: r["BC"] == x_ & 0xFFFF and r["DE"] == y_ & 0xFFFF and r["HL"] == T + k_))

# a whole array by its name, as COPY has it: SUBFLG ($F6A5) = 1. BC = its number of dimensions, 5 bytes into the array, DE = the
# bytes from there on. F%(1) is at ARYTAB: type and name 3, length 2, dimensions 1, size 2, two values 4 = 12 bytes; QQ%(5) follows
REFUSED = lambda r: False
AR = lambda r: int(r["GX"][:4], 16)
for n_, t_, ok_ in (("QQ% at the end", "51512500", lambda r: r["BC"] == AR(r) + 12 + 5 and r["DE"] == 15 and r["HL"] == T + 3), ("QQ% TO", "515125D900", lambda r: r["BC"] == AR(r) + 12 + 5 and r["DE"] == 15 and r["HL"] == T + 3),
                    ("QQ%(2)", "51512528132900", lambda r: r["BC"] == AR(r) + 12 + 5 and r["DE"] == 15 and r["HL"] == T + 3), ("F%", "462500", lambda r: r["BC"] == AR(r) + 5 and r["DE"] == 7 and r["HL"] == T + 2),
                    ("ZZ%, which is not there", "5A5A2500", REFUSED), ("QQ$, which is not there", "51512400", REFUSED), ("a number", "1200", REFUSED)):
    CASES.append((f"whole array {n_}", 0x5EA4, int(t_[:2], 16), T, 2, "", t_, ok_))


def code(a, reg_a, hl):
    """A, HL := the input; call; AF, BC, DE, HL to $D100, VALTYP to $D108, DAC to $D109, GXPOS to GRPACY to $D112; $D111 := $A5; VALTYP := 2"""
    w = lambda v: bytes([v & 255, v >> 8])
    return (b"\x3e" + bytes([reg_a]) + b"\x21" + w(hl) + b"\xcd" + w(a) + b"\x22\x06\xd1" + b"\xed\x53\x04\xd1" + b"\xed\x43\x02\xd1" + b"\xf5\xe1\x22\x00\xd1"
            + b"\x3a\x63\xf6\x32\x08\xd1" + b"\x21\xf6\xf7\x11\x09\xd1\x01\x08\x00\xed\xb0" + b"\x21\xb3\xfc\x11\x12\xd1\x01\x08\x00\xed\xb0" + b"\x3e\xa5\x32\x11\xd1" + b"\x3e\x02\x32\x63\xf6\xc9")


def run(job):
    machine, k = job
    _, a, ra, hl, vt, dac, text, _ = CASES[k]
    td = tempfile.mkdtemp(); out = os.path.join(td, "o")
    # the entry code sets VALTYP and DAC itself, as USR() has just filled them
    setup = b"\x3e" + bytes([vt]) + b"\x32\x63\xf6" + b"\x21\xb0\xd0\x11\xf6\xf7\x01\x08\x00\xed\xb0"
    arr = CASES[k][0].startswith("whole array")
    body = code(a, ra, hl)
    if arr: setup += b"\x3e\x01\x32\xa5\xf6"; body = body.replace(b"\x21\xb3\xfc", b"\x21\xc4\xf6")
    prog = (setup + body).hex(); pd = (dac or "00" * 8); pt = text or "00"
    tcl = f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 60 exit
proc wr {{a h}} {{ foreach {{x y}} [split $h {{}}] {{ poke $a 0x$x$y; incr a }} }}
proc ty {{s}} {{ set p [peek16 0xF3F8]; foreach c [split $s {{}}] {{ poke $p [scan $c %c]; incr p; if {{$p>=0xFC18}} {{set p 0xFBF0}} }}; poke 0xF3F8 [expr {{$p&255}}]; poke 0xF3F9 [expr {{$p>>8}}] }}
after time 17 {{ ty "\\r" }}
after time 24 {{ wr 0xD000 {prog}; wr 0xD0B0 {pd}; wr 0xD0C0 {pt}; poke 0xD111 0; wr 0xFCB3 1111222264003200; ty "DEFUSR=&HD000\\r" }}
after time 26 {{ ty "{"DIM F%(1),QQ%(5):" if arr else ""}A=USR(0)\\r" }}
after time 29 {{ set o [open {{{out}}} w]; for {{set j 0xD100}} {{$j<0xD11A}} {{incr j}} {{ puts -nonewline $o [format %02X [peek $j]] }}; close $o; exit }}
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(tcl)
    home = td + "/home"; os.mkdir(home); user = os.path.expanduser("~/.openMSX")
    os.symlink(os.environ.get("OPENMSX_USER_DATA") or user + "/share", home + "/share")
    if os.path.isdir(f"{user}/persistent/{machine}"): shutil.copytree(f"{user}/persistent/{machine}", f"{home}/persistent/{machine}")
    env = {k_: v for k_, v in os.environ.items() if k_ != "OPENMSX_USER_DATA"}
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", f]), env=dict(env, OPENMSX_HOME=home), capture_output=True, text=True, timeout=90)
    h = open(out).read() if os.path.exists(out) else ""
    if len(h) != 52: return None
    b = bytes.fromhex(h); g = lambda i: b[i] | b[i + 1] << 8
    return dict(AF=g(0), BC=g(2), DE=g(4), HL=g(6), VT=b[8], DAC=h[18:34], GX=" ".join(f"{g(i):04X}" for i in (18, 20, 22, 24)), back=b[17] == 0xA5)


def main():
    a = sys.argv[1:]; only = ""
    if a[:1] == ["--only"]: only, a = a[1], a[2:]
    CASES[:] = [c for c in CASES if only in c[0]]; ms = a or MACHINES
    print("# command: python3 evidence/mainentry_probe.py" + "".join(" " + m for m in sys.argv[1:]))
    jobs = [(m, k) for m in ms for k in range(len(CASES))]
    with cf.ThreadPoolExecutor(8) as p: R = dict(zip(jobs, p.map(run, jobs)))
    for k, c in enumerate(CASES):
        print(f"\n${c[1]:04X} {c[0]}")
        for m in ms:
            r = R[(m, k)]
            if not r: print(f"   {m:22} no reading"); continue
            v = ("refused" if f"${c[1]:04X} refuses" in c[0] or c[7] is REFUSED else "did not come back") if not r["back"] else "as expected" if c[7](r) else "OTHER"
            print(f"   {m:22} {v:18}" + (f"AF {r['AF']:04X} BC {r['BC']:04X} DE {r['DE']:04X} HL {r['HL']:04X} VALTYP {r['VT']:02X} DAC {r['DAC']}" + (f" GXPOS to GRPACY {r['GX']}" if "coord" in c[0] else f" ARYTAB and STREND {r['GX'][:9]}" if "array" in c[0] else "") if r["back"] else ""))


if __name__ == "__main__": main()
