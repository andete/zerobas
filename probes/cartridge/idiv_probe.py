#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""idiv_probe.py -- the math pack's IDIV ($31E6) and IMOD ($323A): what a call gives back.

    python3 probes/cartridge/idiv_probe.py [MACHINE...]           the answers of the references
    python3 probes/cartridge/idiv_probe.py --check MACHINE...     those machines against the VG-8020's recorded answers
    python3 probes/cartridge/idiv_probe.py --mod ...              IMOD instead of IDIV, recorded in imod_probe.out

The MSX2 Technical Handbook publishes IDIV, HL = DE divided by HL, and IMOD, HL = the remainder. A machine-code routine of our own calls it with these pairs, once with BASIC in
page 1 and once with RAM there, as a cartridge that owns page 1 would, and keeps HL, DE, VALTYP ($F663) and the eight bytes of DAC ($F7F6) as
they are after the return; VALTYP is 8 before each call. DAC is shown only when VALTYP says the result went there.
CLEAN-ROOM: only the published entry's result is read; the reference's code is neither read nor followed.
"""
import os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402,F401
MOD = "--mod" in sys.argv
NAME, ENTRY, OP = ("IMOD", 0x323A, "MOD") if MOD else ("IDIV", 0x31E6, "\\")
OUT = os.path.join(ROOT, "evidence", "imod_probe.out" if MOD else "idiv_probe.out")
REFS = ["Philips_VG_8020", "Philips_NMS_8250", "National_CF-3300", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"] if MOD else ["Philips_VG_8020", "Philips_NMS_8250"]
PAIRS = [(13, 5), (13, 13), (13, 14), (5, 13), (0, 5), (0, -5), (7, 1), (7, -1), (-7, 1), (-7, -1), (7, 2), (-7, 2), (7, -2), (-7, -2), (100, 10),
         (32767, 2), (32767, 32767), (32767, -1), (1, 32767), (-32768, 1), (-32768, 2), (-32768, -2), (-32768, 32767), (32767, -32768),
         (-32768, -32768), (1, -32768), (1000, 3), (-1000, 7), (255, 256), (-32768, -1)]


def code():
    """At $C000: per pair HL and DE from the table, VALTYP=8, CALL ENTRY, store HL, VALTYP, DAC, DE. DI outside the call is not needed."""
    t, r = 0xC200, 0xC400
    a = [0xDD, 0x21, t & 255, t >> 8, 0xFD, 0x21, r & 255, r >> 8, 0x06, len(PAIRS)]          # ld ix,t / ld iy,r / ld b,n
    loop = len(a)
    a += [0xC5, 0xDD, 0xE5, 0xFD, 0xE5, 0x3E, 8, 0x32, 0x63, 0xF6,                            # push bc,ix,iy / VALTYP=8
          0xDD, 0x5E, 0, 0xDD, 0x56, 1, 0xDD, 0x6E, 2, 0xDD, 0x66, 3, 0xCD, ENTRY & 255, ENTRY >> 8,       # DE, HL / call ENTRY
          0xFD, 0xE1, 0xFD, 0x73, 11, 0xFD, 0x72, 12, 0xFD, 0x75, 0, 0xFD, 0x74, 1, 0x3A, 0x63, 0xF6, 0xFD, 0x77, 2,          # pop iy / DE / HL / VALTYP
          0xFD, 0xE5, 0xD1, 0x13, 0x13, 0x13, 0x21, 0xF6, 0xF7, 0x01, 8, 0, 0xED, 0xB0,       # DAC to iy+3
          0x11, 16, 0, 0xFD, 0x19, 0xDD, 0xE1, 0x11, 4, 0, 0xDD, 0x19, 0xC1]                  # iy+=16 / pop ix / ix+=4 / pop bc
    a += [0x05, 0xC2, (0xC000 + loop) & 255, 0xC0, 0x18, 0xFE]                                # dec b / jp nz / jr $
    tab = [x for d, h in PAIRS for v in (d, h) for x in (v & 255, (v >> 8) & 255)]
    return a, tab


def run(machine):
    td = tempfile.mkdtemp(prefix="idiv_")
    out, tcl = td + "/o", td + "/s.tcl"
    a, tab = code()
    end = 0xC000 + len(a) - 2
    with open(tcl, "w") as f:
        f.write(f"""set throttle off
set ::pass 0
proc __poke {{a l}} {{ foreach b $l {{ debug write memory $a $b; incr a }} }}
proc __go {{}} {{
  if {{$::pass}} {{ set s [debug read ioports 0xA8]; debug write ioports 0xA8 [expr {{($s & 0xF3) | ((($s >> 6) & 3) << 2)}}] }}
  __poke 0xC000 {{{' '.join(map(str, a))}}}
  __poke 0xC200 {{{' '.join(map(str, tab))}}}
  for {{set i 0}} {{$i < {16 * len(PAIRS)}}} {{incr i}} {{ debug write memory [expr {{0xC400 + $i}}] 0 }}
  reg SP 0xE000; reg PC 0xC000
}}
proc __done {{}} {{
  set f [open {{{out}}} a]
  for {{set i 0}} {{$i < {len(PAIRS)}}} {{incr i}} {{
    set l {{}}; for {{set j 0}} {{$j < 13}} {{incr j}} {{ lappend l [debug read memory [expr {{0xC400 + 16 * $i + $j}}]] }}; puts $f "$::pass $l" }}
  close $f
  if {{$::pass}} exit
  set ::pass 1; __go
}}
debug set_bp {end} {{}} __done
after time 16 __go
after time 24 exit
""")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-command",
                   "set renderer none", "-script", tcl]), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=100)
    rows = []
    for k, ln in enumerate(open(out) if os.path.exists(out) else ()):
        v = [int(x) for x in ln.split()]
        d, h = PAIRS[k % len(PAIRS)]
        hl = v[1] + 256 * v[2]
        hl -= 65536 * (hl > 32767)
        de = v[12] + 256 * v[13]
        de -= 65536 * (de > 32767)
        res = f"HL={hl} DE={de} type 2" if v[3] == 2 else f"type {v[3]} DAC=" + " ".join("%02X" % x for x in v[4:4 + v[3]])
        rows.append(f"{'page 1 RAM  ' if v[0] else 'page 1 BASIC'} {d} {OP} {h}: {res}")
    return rows


def main():
    args = [a for a in sys.argv[1:] if a != "--mod"]
    if args[:1] == ["--check"]:
        want = [x.rstrip("\n") for x in open(OUT) if x.startswith("page 1")]
        bad = 0
        for m in args[1:]:
            got = run(m)
            diff = [(w, g) for w, g in zip(want, got + ["nothing"] * (len(want) - len(got))) if w != g]
            for w, g in diff:
                print(f"  DIFF {m}: reference {w}\n       ours {g}")
            print(f"{m}: {len(want)} rows, {len(diff)} different")
            bad += len(diff)
        print("RESULT:", "PASS" if not bad else "FAIL")
        return bool(bad)
    all_ = {m: run(m) for m in args or REFS}
    first = next(iter(all_))
    print(f"# command: python3 probes/cartridge/idiv_probe.py{' --mod' if MOD else ''}\n# {NAME}, ${ENTRY:04X}:", ", ".join(all_))
    for m, r in all_.items():
        print(f"# {m}: {len(r)} rows, {'the same' if r == all_[first] else 'NOT the same'} as {first}")
    print("\n".join(all_[first]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
