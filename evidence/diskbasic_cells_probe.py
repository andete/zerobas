#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Where do the disk ROMs keep the names, the record length and the state of Disk BASIC's statements?

CLEAN-ROOM: a BASIC program of our own runs one statement at a time and marks each with a POKE to $C000. Logged: the ADDRESSES a disk ROM
writes in $F1C9-$F37F and $F39A-$FD98 (address and the writer's slot: no value, no program counter). Read at each mark, all RAM: the name blocks
in BASIC's line buffer, and file #1's 9-byte header with the 37-byte block it points at.

python3 evidence/diskbasic_cells_probe.py [MACHINE[+EXT]...] > evidence/diskbasic_cells_ref.out
--bin in front: BSAVE and BLOAD with each option and LFILES to a printer, with the published cells they fill (evidence/diskbasic_bin_ref.out):
SAVEND $F87D, FLBMEM $FCAE, RUNBNF $FCBE, SAVENT $FCBF, and what is written to PRTFLG $F416, with the writer's slot.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(R, p) for p in ("probes/lib", "tools", "probes/dos2")]
from dos2calls import fat12_add, omsx_preflight as op, omsx_repl  # noqa: E402

MACHINES = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
STEPS = ["FORI=1TO1500:NEXT", 'OPEN"R.DAT"AS#1LEN=32', "FIELD#1,8ASA$,8ASB$", 'LSETA$="AB"', 'RSETB$="CD"', "PUT#1,3", "GET#1,2", "CLOSE#1",
         'OPEN"R.DAT"AS#1LEN=48', "CLOSE#1", 'FILES"*.DAT"', 'BSAVE"B.BIN",&HC100,&HC120,&HC108', 'BLOAD"B.BIN"', 'COPY"S?.TXT"TO"D?.TXT"',
         'NAME"D1.TXT"AS"E1.TXT"', 'KILL"E1.TXT"']
CELLS = ((0xF87D, 2), (0xFCAE, 1), (0xFCBE, 1), (0xFCBF, 2))
if "--bin" in sys.argv:
    sys.argv.remove("--bin")
    # each statement with the four cells set to $AA before it, so what it leaves alone shows
    SET = "FORI=0TO1:POKE&HF87D+I,170:POKE&HFCBF+I,170:NEXT:POKE&HFCAE,170:POKE&HFCBE,170"
    STEPS = [SET, 'BSAVE"B.BIN",&HC100,&HC120,&HC108', SET, 'BSAVE"C.BIN",&HC100,&HC120', SET, 'BSAVE"V.BIN",&H1000,&H104F,S', SET, 'BLOAD"B.BIN"', SET, 'BLOAD"B.BIN",&H100',
             SET, 'BLOAD"V.BIN",S', "POKE&HC108,201:" + 'BSAVE"B.BIN",&HC100,&HC120,&HC108:' + SET, 'BLOAD"B.BIN",R', "LFILES", 'FILES"*.TXT"', "LPRINT 5"]
    BIN = True
else:
    BIN = False
PROG = ["10 ONERRORGOTO900"] + [f"{20 + 10 * i} POKE&HC000,{i + 1}:{s}" for i, s in enumerate(STEPS)] + \
       [f"800 POKE&HC000,{len(STEPS) + 1}:END", "900 POKE&HC001,ERR:POKE&HC000,99:END"]

TCL = r"""
set save_settings_on_exit false
set renderer none
set sound_driver null
set throttle off
set ::n 0
set ::seen [dict create]
set ::dated 0
set ::prt {}
set ::o [open {@D@/o} w]
fconfigure $::o -buffering line -encoding utf-8
proc slotof {pg} { lassign [get_selected_slot $pg] ps ss; if {$ss eq "X"} {return $ps}; return "$ps-$ss" }
proc on_w {} {
  if {$::n < 1 || ([reg pc] >> 14) != 1} return
  set s [slotof 1]
  if {$s in {0 0-0}} return
  dict set ::seen $::wp_last_address 1
}
proc hexs {a n} { if {$a < 0x8000 || $a + $n > 0xFD98} {return "-"}; binary encode hex [debug read_block memory $a $n] }
proc mark {} {
  set v $::wp_last_value
  if {$::n > 0} {
    puts $::o "S $::n [dict keys $::seen]"
    puts $::o "C $::n [hexs 0xF87D 2] [hexs 0xFCAE 1] [hexs 0xFCBE 1] [hexs 0xFCBF 2] prt=$::prt"
    set ::prt {}
    foreach a {0xF568 0xF58D 0xF5B2 0xF5D7 0xF5FC} { puts $::o "N $::n [format %04X $a] [hexs $a 12]" }
    set t [peek16 0xF860]
    if {$t >= 0x8000 && $t < 0xF380} {
      set b [peek16 [expr {$t + 2}]]
      set h [hexs $b 9]
      if {$h ne "-"} { puts $::o "F $::n $h [hexs [peek16 [expr {$b + 1}]] 37]" }
    }
  }
  set ::seen [dict create]
  set ::n $v
  if {$v == 99} { puts $::o "E error [peek 0xC001]" }
  if {$v >= @LAST@} { puts $::o "END"; close $::o; exit }
}
@KEY@
proc look {} {
  if {[catch {get_screen} s]} { set s "" }
  if {[string first "Ok" $s] >= 0} {
    debug set_watchpoint write_mem 0xC000 {} mark
    debug set_watchpoint write_mem {0xF1C9 0xF37F} {} on_w
    debug set_watchpoint write_mem {0xF39A 0xFD98} {} on_w
    if {@BIN@} { close [open @D@/prn w]; set ::printerlogfilename @D@/prn; plug printerport logger; debug set_watchpoint write_mem 0xF416 {} { lappend ::prt "[format %02X $::wp_last_value]@[slotof [expr {[reg pc] >> 14}]]" } }
    __key "RUN\"T.BAS\"\r"
    after time 150 { catch {puts $::o "X [get_screen]"}; exit }
    return
  }
  if {[machine_info time] > 90} { puts $::o "X $s"; exit }
  if {!$::dated && [regexp -nocase {date|日付} $s]} { set ::dated 1; __key "\r" }
  after time 1 { if {[catch look e]} { puts $::o "X $e"; exit } }
}
after time 3 { if {[catch look e]} { puts $::o "X $e"; exit } }
"""


def ranges(a):
    out = []
    for x in sorted(a):
        if out and out[-1][1] == x - 1:
            out[-1][1] = x
        else:
            out.append([x, x])
    return " ".join(f"{p:04X}" if p == q else f"{p:04X}-{q:04X}" for p, q in out) or "none"


def name(h):
    b = bytes.fromhex(h) if h != "-" else b""
    return f"{b[0]:02X} " + "".join(chr(c) if 32 <= c < 127 else "." for c in b[1:]) if b else "-"


def run(spec):
    m, *ext = spec.split("+")
    with tempfile.TemporaryDirectory(prefix="dbc_") as d:
        img = bytearray(open(os.path.join(R, "disk/empty720.dsk"), "rb").read())
        fat12_add(img, "T", "BAS", ("\r\n".join(PROG) + "\r\n\x1a").encode())
        fat12_add(img, "S1", "TXT", b"HELLO\r\n\x1a")
        open(d + "/a.dsk", "wb").write(img)
        t = TCL.replace("@D@", d).replace("@KEY@", omsx_repl.key_proc()).replace("@BIN@", str(int(BIN))).replace("@LAST@", str(len(STEPS) + 1))
        open(d + "/t", "w").write(t)
        cmd = [op.find_omsx(), "-machine", m] + [x for e in ext for x in ("-ext", e)] + ["-diska", d + "/a.dsk", "-script", d + "/t"]
        try:
            p = subprocess.run(op.guarded(cmd), capture_output=True, timeout=110, text=True)
            err = p.stderr
        except subprocess.TimeoutExpired:
            err = "(timeout)"
        raw = open(d + "/o", encoding="utf-8", errors="replace").read() if os.path.exists(d + "/o") else ""
    out = [f"## {spec}"]
    if "\nEND" not in raw:
        out.append("  NOT FINISHED " + " / ".join(x.strip() for x in (raw[-500:] + err[-300:]).split("\n") if x.strip()))
    idle = set()
    for ln in raw.split("\n"):
        f = ln.split()
        if not f:
            continue
        if f[0] == "S":
            w = {int(x) for x in f[2:]}
            n = int(f[1])
            idle = w if n == 1 else idle
            out.append(f"  {STEPS[n - 1] if n <= len(STEPS) else '?'}")
            out.append(f"      disk ROM writes: {ranges(w - idle if n > 1 else w)}")
        elif BIN and f[0] == "C" and not STEPS[int(f[1]) - 1].startswith("FORI") and "NEXT" not in STEPS[int(f[1]) - 1]:
            out.append("      SAVEND %s  FLBMEM %s  RUNBNF %s  SAVENT %s  PRTFLG %s" % (*f[2:6], " ".join(f[6:])[4:] or "-"))
        elif not BIN and f[0] == "N" and STEPS[int(f[1]) - 1][:4] in ("OPEN", "COPY", "NAME", "KILL", "FILE", "BSAV", "BLOA"):
            out.append(f"      {f[2]}: {name(f[3])}")
        elif not BIN and f[0] == "F" and int(f[1]) in range(2, 11):
            out.append(f"      file: {f[2]}  block: {f[3] if len(f) > 3 else '-'}")
        elif f[0] == "E":
            out.append("  ERROR " + ln)
    return "\n".join(out)


if __name__ == "__main__":
    print("# command: python3 evidence/diskbasic_cells_probe.py " + "--bin " * BIN + " ".join(sys.argv[1:]))
    print("# Machines emulated in openMSX. F58D etc.: the 12 bytes there after the statement, the first in hex. file / block: file #1's header and FCB.")
    with ThreadPoolExecutor(6) as p:
        print("\n".join(p.map(run, sys.argv[1:] or MACHINES)))
