#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What SET and GET DATE / GET TIME do on MSX2 and up: the string or the error, the clock chip's memory, the registers and pages.

CLEAN-ROOM: black box. Lines are typed at the prompt. The state is read at the OUT 46,0 behind the statement, or at the
hook H.ERRO in RAM when it is refused: published work-area cells, the variable, the VDP's registers and the clock chip's
52 nibbles (block 0 the time, 1 the alarm, 2 and 3 the settings). Each run has its own copy of the machine's saved clock
memory, and what a line changed there is put back. No ROM byte is read and no instruction of a ROM is followed.

usage: setstmt2_probe.py [--only TEXT] [MACHINE ...]
       setstmt2_probe.py --check MACHINE     that machine against the reference answers in setstmt2_probe.out; exit 1 on a difference.
       A European C-BIOS writes a date as day/month/year, the NMS 8250 as month/day/year, the others as year/month/day. So for
       such a machine the first two parts of each date are swapped, going in and coming out, and the NMS 8250's answer counts.
"""
import concurrent.futures as cf, os, re, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("tools", "probes/lib", "probes")]
import probe_tmp, omsx_preflight  # noqa: E401,F401
MACHINES = ["Philips_NMS_8250", "Sony_HB-F900", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "zerobas_MSX2_EU"]
PARTS = 6
TESTS = [
    'SET ADJUST(0,0)', 'SET ADJUST(1,2)', 'SET ADJUST(-7,8)', 'SET ADJUST(8,-7)', 'SET ADJUST(7,7)', 'SET ADJUST(-8,0)',
    'SET ADJUST(9,0)', 'SET ADJUST(0,-8)', 'SET ADJUST(0,9)', 'SET ADJUST(1)', 'SET ADJUST(1,)', 'SET ADJUST(1,2,3)',
    'SET ADJUST(,1)', 'SET ADJUST(1.6,-1.6)', 'SET ADJUST("A",1)', 'SET ADJUST(70000,1)', 'SET ADJUST', 'SET ADJUST 1,2',
    'SET ADJUST(1,2', 'SET ADJUST(1,2)X', 'SET ADJUST(1,2),A', 'SCREEN 5:SET ADJUST(3,4)', 'SET BEEP 1,1', 'SET BEEP 4,4',
    'SET BEEP 2,3', 'SET BEEP 1', 'SET BEEP 2,', 'SET BEEP ,3', 'SET BEEP 0,1', 'SET BEEP 5,1',
    'SET BEEP 1,0', 'SET BEEP 1,5', 'SET BEEP 1,2,3', 'SET BEEP 1.6,2.6', 'SET BEEP "A"', 'SET BEEP ',
    'SET BEEP ,', 'SET BEEP 256,1', 'SET BEEP 3,4X', 'SET DATE "31/12/99"', 'SET DATE "01/02/03"', 'SET DATE "99/12/31"',
    'SET DATE "12/31/99"', 'SET DATE "29/02/84"', 'SET DATE "29/02/85"', 'SET DATE "30/02/85"', 'SET DATE "31/04/85"', 'SET DATE "00/01/85"',
    'SET DATE "32/01/85"', 'SET DATE "01/00/85"', 'SET DATE "01/13/85"', 'SET DATE "1/2/3"', 'SET DATE "01/02/3"', 'SET DATE "01-02-03"',
    'SET DATE "01/02/0A"', 'SET DATE "01/02/03 "', 'SET DATE " 01/02/03"', 'SET DATE ""', 'SET DATE "01/02/80"', 'SET DATE "01/02/79"',
    'SET DATE 1', 'SET DATE "01/02/03",A', 'SET DATE "01/02/03",', 'SET DATE "01/02/03",B', 'SET DATE "01/02/03",A,1', 'SET DATE "01/02/03",1',
    'SET DATE "01/02/03"X', 'SET DATE "01/02/03" ,A', 'SET DATE ', 'SET TIME "23:59:58"', 'SET TIME "00:00:00"', 'SET TIME "24:00:00"',
    'SET TIME "12:60:00"', 'SET TIME "12:00:60"', 'SET TIME "1:2:3"', 'SET TIME "01:02"', 'SET TIME "01/02/03"', 'SET TIME "01:02:0A"',
    'SET TIME "01:02:03 "', 'SET TIME ""', 'SET TIME 1', 'SET TIME "01:02:03",A', 'SET TIME "01:02:03",', 'SET TIME "01:02:03",B',
    'SET TIME "13:14:15",A', 'SET TIME ', 'SET TIME A$', 'A$="01:02:03":SET TIME A$', 'GET DATE A$', 'GET DATE A$,A',
    'GET DATE A$,B', 'GET DATE A$,', 'GET DATE A$,A,1', 'GET DATE A', 'GET DATE ', 'GET DATE "A"',
    'GET DATE A$X', 'GET DATE A$(1)', 'GET DATE 1', 'GET DATE ,A', 'GET DATE A$ ,A', 'GET TIME A$',
    'GET TIME A$,A', 'GET TIME A$,B', 'GET TIME A$,', 'GET TIME A', 'GET TIME ', 'GET TIME A$X',
    'GET TIME A$,1', 'SET TIME "13:14:15",A:GET TIME A$,A', 'SET DATE "05/06/07",A:GET DATE A$,A', 'SET DATE "05/06/07":GET DATE A$', 'SET DATE "07/06/05":GET DATE A$', 'SET TIME "23:14:15":GET TIME A$',
    'SET TIME "00:14:15":GET TIME A$', 'SET PAGE 1,1', 'SET PAGE 0,0', 'SET PAGE 1', 'SET PAGE 2,', 'SET PAGE ,1',
    'SET PAGE 4,0', 'SET PAGE 0,4', 'SET PAGE 256,0', 'SET PAGE ', 'SET PAGE 1,2,3', 'SCREEN 5:SET PAGE 1,0',
    'SCREEN 5:SET PAGE 0,1', 'SCREEN 5:SET PAGE 3,3', 'SCREEN 5:SET PAGE 1', 'SCREEN 5:SET PAGE 2,', 'SCREEN 5:SET PAGE ,1', 'SCREEN 5:SET PAGE ,3',
    'SCREEN 5:SET PAGE 4,0', 'SCREEN 5:SET PAGE 0,4', 'SCREEN 5:SET PAGE 1,2,3', 'SCREEN 5:SET PAGE 1X', 'SCREEN 5:SET PAGE ', 'SCREEN 5:SET PAGE -1,0',
    'SCREEN 5:SET PAGE 256,0', 'SCREEN 5:SET PAGE ,', 'SCREEN 5:SET PAGE "A"', 'SCREEN 7:SET PAGE 1,1', 'SCREEN 7:SET PAGE 2,0', 'SCREEN 7:SET PAGE 0,2',
    'SCREEN 8:SET PAGE 1,1', 'SCREEN 8:SET PAGE 2,0', 'SCREEN 2:SET PAGE 1,1', 'SCREEN 6:SET PAGE 3,2', 'SCREEN 4:SET PAGE 1,1', 'WIDTH 80:SET PAGE 1,1',
    'SET SCREEN', 'SET SCREEN 1', 'SET SCREENX', 'SCREEN 1:SET SCREEN', 'SCREEN 5:SET SCREEN', 'WIDTH 80:SET SCREEN',
    'COLOR 1,2,3:SET SCREEN', 'KEY ON:SET SCREEN', 'SCREEN ,,0:SET SCREEN', 'SCREEN ,,,2:SET SCREEN', 'SCREEN ,,,,1:SET SCREEN', 'SCREEN ,,,,,1:SET SCREEN',
    'WIDTH 32:SET SCREEN', 'SET TITLE "ABC"', 'SET TITLE "ABCDEF",1', 'SET TITLE "ABCDEFG",4', 'SET TITLE "ABC",0', 'SET TITLE "ABC",5',
    'SET TITLE ""', 'SET TITLE "",3', 'SET TITLE ,2', 'SET TITLE "ABC",', 'SET TITLE ', 'SET TITLE 1',
    'SET TITLE "ABC",1,2', 'SET TITLE "ABC"X', 'SET TITLE CHR$(1)', 'SET TITLE "aé"', 'SET PROMPT "abc"', 'SET PROMPT "ABCDEF"',
    'SET PROMPT "ABCDEFG"', 'SET PROMPT ""', 'SET PROMPT 1', 'SET PROMPT ', 'SET PROMPT "A",1', 'SET PASSWORD "abc"',
    'SET PASSWORD "ABCDEF"', 'SET PASSWORD ""', 'SET PASSWORD 1', 'SET PASSWORD ', 'SET PASSWORD "A",1', 'SET PASSWORD "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"',
    'SET VIDEO 0', 'SET VIDEO 1', 'SET VIDEO 2', 'SET VIDEO 3', 'SET VIDEO 4', 'SET VIDEO 0,1',
    'SET VIDEO 0,0,1', 'SET VIDEO 0,0,0,1', 'SET VIDEO 0,0,0,0,1', 'SET VIDEO 0,0,0,0,0,1', 'SET VIDEO 0,0,0,0,0,0,1', 'SET VIDEO 0,0,0,0,0,0,0,1',
    'SET VIDEO ,1', 'SET VIDEO 1,', 'SET VIDEO ', 'SET VIDEO 256', 'SET VIDEO ,,,,,,1', 'SET VIDEO 0,2',
    'SET VIDEO 0,0,2', 'SCREEN 5:SET SCROLL 8', 'SCREEN 5:SET SCROLL 8,16', 'SCREEN 5:SET SCROLL 8,16,1', 'SCREEN 5:SET SCROLL 8,16,1,1', 'SCREEN 5:SET SCROLL 511',
    'SCREEN 5:SET SCROLL 512', 'SCREEN 5:SET SCROLL -1', 'SCREEN 5:SET SCROLL ,16', 'SCREEN 5:SET SCROLL ,,1', 'SCREEN 5:SET SCROLL ,,,1', 'SCREEN 5:SET SCROLL ',
    'SCREEN 5:SET SCROLL 8,', 'SCREEN 5:SET SCROLL 8,256', 'SCREEN 5:SET SCROLL 8,16,2', 'SCREEN 5:SET SCROLL 8,16,1,2', 'SCREEN 5:SET SCROLL 8,16,1,1,1', 'SET SCROLL 8',
    'SET', 'SET X', 'SET FOO', 'SET ADJUS', 'SET DAT', 'SET PAGE1',
    'GET FOO', 'GET', 'GET ADJUST', 'SET 1', 'SET DATE "02/29/84"', 'SET DATE "02/29/85"',
    'SET DATE "02/30/84"', 'SET DATE "04/31/85"', 'SET DATE "06/30/85"', 'SET DATE "84/02/29"', 'SET DATE "85/02/29"', 'SET DATE "85/04/31"',
    'SET DATE "85/02/30"', 'SET DATE "85/12/31"', 'SET DATE "85/00/00"', 'SET DATE "00/00/85"', 'SET DATE "99/13/01"', 'SET DATE "12/32/85"',
    'SET DATE "13/01/85"', 'SET DATE "79/01/01"', 'SET DATE "80/01/01"', 'SET PASSWORD "A"', 'SET PASSWORD "B"', 'SET PASSWORD "C"',
    'SET PASSWORD "D"', 'SET PASSWORD "a"', 'SET PASSWORD "1"', 'SET PASSWORD " "', 'SET PASSWORD "@"', 'SET PASSWORD "AA"',
    'SET PASSWORD "AB"', 'SET PASSWORD "BA"', 'SET PASSWORD "AAA"', 'SET PASSWORD "ABC"', 'SET PASSWORD "AAAA"', 'SET PASSWORD "AAAAAAAAAAAAAAAA"',
    'SET PASSWORD CHR$(255)', 'SET PASSWORD CHR$(0)', 'SET PASSWORD CHR$(1)', 'SET PASSWORD CHR$(2)', 'SET PASSWORD CHR$(128)', 'SET PASSWORD CHR$(1)+CHR$(0)',
    'SET VIDEO 1,1,1,1,1,1,1', 'SET VIDEO 2,1', 'SET VIDEO 3,1,1', 'SET VIDEO ,,1', 'SET VIDEO ,,,1', 'SET VIDEO ,,,,1',
    'SET VIDEO ,,,,,1', 'SET VIDEO ,,,,1.6', 'SET VIDEO 0,,1', 'SET DATE "0A-02-03"', 'SET DATE "99-99-99"', 'SET DATE "A1/02/03"',
    'SET DATE "01/02/:0"', 'SET DATE "99/99/99",B', 'SET DATE "99/99/99"X', 'SET TIME "99:99:99",B', 'SET TIME "24:00:00",A', 'SET ADJUST(9',
    'SET ADJUST(9,A$)', 'SET ADJUST(1,9)X', 'SET ADJUST(1,9', 'SET BEEP 4,5', 'SET BEEP 4,', 'SET BEEP 4X',
    'SET BEEP 4,2,3', 'SET BEEP ,4', 'SET AD JUST(1,1)', 'SET DATE "01/02/03", A', 'SET  PA GE 1', 'SCREEN 5:SET PAGE 1 ,2',
    'SCREEN 5:SET PAGE ,1X', 'SCREEN 5:SET PAGE 1,4', 'SCREEN 5:SET PAGE 3,X$', 'SCREEN ,,,,,2:SET SCREEN', 'SCREEN ,,,,,3:SET SCREEN', 'WIDTH 80:SCREEN 1:SET SCREEN',
    'GET D', 'D=1:GET D', 'GET DX', 'GET DATA', 'GET DAT A$', 'GET TIM',
    'E=1:GET E', 'SET TITLE "ABC"+CHR$(0)+"D"', 'SET TITLE "ABC" ,3', 'SET TITLE 1,2', 'SET TITLE "A",A$', 'SET VIDEO 1X',
    'SET VIDEO ,X$', 'SET VIDEO 0,1,X$', 'SET PASSWORD A$', 'SET PROMPT A$+A$', 'A$="":GET TIME A$', 'GET TIME B$',
    'GET TIME A$(20)', 'DEFSTR Z:GET TIME Z:A$=Z', 'SET ADJUST(-7.4,8.4)', 'SET TIME 12:34:56',
]
CELLS = [("SCR", 0xFCAF, 1), ("PAGE", 0xFAF5, 2), ("NAME", 0xF922, 8), ("COL", 0xF3E9, 3), ("LIN", 0xF3B0, 1), ("AVC", 0xFAF7, 1), ("MODE", 0xFAFC, 1), ("ACPT", 0xF955, 2)]
SETUP = re.compile(r"((?:SCREEN \d(?:,2)?|WIDTH 80):)?(.*)")            # a mode set first is not part of what is measured


def run(machine, only, part, again=None):
    idx = again or [i for i, s in enumerate(TESTS) if not only or only in s][part::PARTS]
    td = tempfile.mkdtemp(); out = os.path.join(td, "o")
    pre = "SCREEN 0:WIDTH 37:KEY OFF:COLOR 15,4,7:CLEAR:A$=CHR$(33):"
    lines = " ".join((pre + (SETUP.fullmatch(TESTS[i])[1] or "") + "OUT 46,1:" + SETUP.fullmatch(TESTS[i])[2] + ":OUT 46,0:SCREEN 0:WIDTH 37").encode("latin-1").hex() for i in idx)
    cells = " ".join(f"{{{n} {a} {k}}}" for n, a, k in CELLS)
    tcl = f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 240 exit
set L {{{lines}}}; set I {{{" ".join(map(str, idx))}}}; set o [open {{{out}}} w]; set i -1; set on 0; set vram {{}}; set buf {{}}
proc h2 {{a k}} {{ set r ""; for {{set j 0}} {{$j<$k}} {{incr j}} {{append r [format %02X [peek [expr {{$a+$j}}]]]}}; return $r }}
proc dbg {{n a k}} {{ set r ""; for {{set j $a}} {{$j<$k}} {{incr j}} {{append r [format %02X [debug read $n $j]]}}; return $r }}
proc snap {{w}} {{ set ::on 0; set r "[lindex $::I $::i]|$w"
  foreach c {{{cells}}} {{ append r " [lindex $c 0]=[h2 [lindex $c 1] [lindex $c 2]]" }}
  append r " SAV=[h2 0xF3DF 8][h2 0xFFE7 16]"
  append r " VDP=[dbg {{VDP regs}} 0 28]"; append r " PAL=[dbg {{VDP palette}} 0 32]"
  set d [expr {{[peek16 0xF6C2]+3}}]; set t ""; set p [peek16 [expr {{$d+1}}]]; if {{$p>=0x8000}} {{for {{set j 0}} {{$j<[peek $d]}} {{incr j}} {{append t [format %02X [peek [expr {{$p+$j}}]]]}}}}
  append r " A$=[peek $d]/$t"; io 0xB4 13; set m [format %X [expr {{[debug read ioports 0xB5]&15}}]]; set t ""; foreach c [split [debug read_block {{Real time clock SRAM}} 0 52] {{}}] {{append t [format %X [expr {{[scan $c %c]&15}}]]}}
  append r " B0=[string range $t 0 12] B1=[string range $t 13 25] B2=[string range $t 26 38] B3=[string range $t 39 51] M=$m F7=$::f7"; puts $::o $r; back }}
proc io {{p v}} {{ debug write ioports $p $v }}
# every line starts from the same clock memory: 15 June 1985, 12:34:50, not counting, no alarm, a 24-hour clock
proc clock {{}} {{ set b 0; foreach w {{0543214516050 0000000000110 A000520470102 0000000000000}} {{ io 0xB4 13; io 0xB5 $b
  for {{set j 0}} {{$j<13}} {{incr j}} {{ io 0xB4 $j; io 0xB5 [expr 0x[string index $w $j]] }}; incr b }}; io 0xB4 13; io 0xB5 0; set ::f7 "" }}
proc keep {{}} {{ set ::av [peek 0xFAF7]; set ::k1 [debug read_block memory 0xF3B3 52]; set ::k2 [debug read_block memory 0xFFE7 23]; set ::k3 [debug read_block {{VDP regs}} 0 28]; set ::k4 [debug read_block {{Real time clock SRAM}} 26 26] }}
debug set_watchpoint write_io 0xF7 {{}} {{ append ::f7 [format %02X $::wp_last_value] }}
set f7 {{}}
proc back {{}} {{ debug write_block memory 0xF3B3 $::k1; debug write_block memory 0xFFE7 $::k2; debug write_block {{Real time clock SRAM}} 26 $::k4; poke 0xFAF5 0; poke 0xFAF6 0; poke 0xFAF7 $::av; io 0xF7 $::av; debug write_block {{VDP regs}} 0 $::k3 }}
proc feed {{}} {{
  if {{[llength $::buf] && [peek16 0xF3F8]==[peek16 0xF3FA]}} {{
    set p [peek16 0xF3F8]
    foreach c [lrange $::buf 0 29] {{ poke $p $c; incr p; if {{$p>=0xFC18}} {{set p 0xFBF0}} }}
    set ::buf [lrange $::buf 30 end]; poke 0xF3F8 [expr {{$p&255}}]; poke 0xF3F9 [expr {{$p>>8}}]
  }}
  after time 0.03 feed
}}
proc next {{}} {{ if {{$::on}} {{snap "none"}}; incr ::i; if {{$::i>=[llength $::L]}} {{ close $::o; exit }}
  foreach {{a b}} [split [lindex $::L $::i]0D {{}}] {{ lappend ::buf [expr 0x$a$b] }}; after time 4.5 next }}
proc mark {{}} {{ if {{$::wp_last_value==1}} {{set ::on 1; keep; clock; clock}} elseif {{$::on}} {{snap ok}} }}
debug set_watchpoint write_io 46 {{}} mark
debug set_bp 0xFFB1 {{$::on}} {{snap "ERR[expr {{[reg de]&255}}]"}}
after time 30 {{ feed; next }}
'''
    f = os.path.join(td, "s.tcl"); open(f, "w").write(tcl)
    home = td + "/home"; os.mkdir(home); user = os.path.expanduser("~/.openMSX")
    os.symlink(os.environ.get("OPENMSX_USER_DATA") or user + "/share", home + "/share")
    if os.path.isdir(f"{user}/persistent/{machine}"): shutil.copytree(f"{user}/persistent/{machine}", f"{home}/persistent/{machine}")
    env = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", f]), env=dict(env, OPENMSX_HOME=home), capture_output=True, text=True, timeout=260)
    res = {}
    for l in open(out).read().split("\n") if os.path.exists(out) else []:
        if "|" in l: k, v = l.split("|", 1); res[int(k)] = v
    lost = [i for i in idx if i not in res]
    if lost and again: print("#", machine, "incomplete", len(res), "of", len(idx), r.stderr[-300:])
    elif lost: res.update(run(machine, only, part, lost))       # a typed line that got lost is asked once more, in a run of its own
    return res


def prompts(machine):
    """the prompt under a typed A=1: after SET PROMPT "Yes?", then after SET TITLE "Hi", which takes its place"""
    td = tempfile.mkdtemp(); out = os.path.join(td, "o"); f = os.path.join(td, "s.tcl")
    open(f, "w").write(f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off; after realtime 60 exit
proc ty {{s}} {{ set p [peek16 0xF3F8]; foreach c [split $s {{}}] {{ poke $p [scan $c %c]; incr p; if {{$p>=0xFC18}} {{set p 0xFBF0}} }}; poke 0xF3F8 [expr {{$p&255}}]; poke 0xF3F9 [expr {{$p>>8}}] }}
proc row {{}} {{ set r [split [get_screen] "\\n"]; set i 0; foreach l $r {{ incr i; if {{[string trim $l] eq "A=1"}} {{ puts $::o [string trim [lindex $r $i]] }} }} }}
set o [open {{{out}}} w]
after time 17 {{ ty "SCREEN 0:WIDTH 37\\r" }}; after time 19 {{ ty "SET PROMPT \\"Yes?\\"\\r" }}; after time 21 {{ ty "A=1\\r" }}
after time 23 {{ row; ty "SET TITLE \\"Hi\\":CLS\\r" }}; after time 25 {{ ty "A=1\\r" }}; after time 27 {{ row; close $o; exit }}
''')
    home = td + "/home"; os.mkdir(home); user = os.path.expanduser("~/.openMSX")
    os.symlink(os.environ.get("OPENMSX_USER_DATA") or user + "/share", home + "/share")
    if os.path.isdir(f"{user}/persistent/{machine}"): shutil.copytree(f"{user}/persistent/{machine}", f"{home}/persistent/{machine}")
    env = {k: v for k, v in os.environ.items() if k != "OPENMSX_USER_DATA"}
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", f]), env=dict(env, OPENMSX_HOME=home), capture_output=True, text=True, timeout=90)
    return open(out).read().split("\n")[:-1] if os.path.exists(out) else []


DATE = re.compile(r"(\w\w)/(\w\w)/(..)")


def fields(d):
    """what is compared, by name"""
    r = {k: v for k, v in d.items() if k in ("state", "SCR", "PAGE", "AVC", "B0", "B1", "B2", "B3", "F7")}; s, v = d["SAV"], d["VDP"]
    n, t = d["A$"].split("/"); r["A$"] = (int(n), bytes.fromhex(t).decode("latin-1"))
    r["clock on, alarm on"] = int(d["M"], 16) >> 2
    r.update((f"copy {i}", s[2 * i:2 * i + 2]) for i in (8, 18)); r["R#18"] = v[36:38]
    r["copy 9"] = int(s[18:20], 16) & 0xFD                 # without the 50 Hz bit
    return r


def state(words, base=None):
    if words == ["missing"]: return None
    d = dict(base or {})
    for w in words:
        if "=" in w: k, v = w.split("=", 1); d[k] = v
        elif w != "same": d["state"] = w
    return d


def check(m):
    global TESTS
    want = {}; bad = n = 0; lines = TESTS; swap = lambda t: DATE.sub(r"\2/\1/\3", t)
    for b in open(os.path.join(ROOT, "evidence", "setstmt2_probe.out")).read().split("\n\n")[1:]:
        L = b.strip("\n").split("\n"); one = state(L[1].split(" ")[4:]); want[L[0]] = [fields(x) for x in [one] + [state(l.split()[1:], one) for l in L[2:5]] if x]
    TESTS = [swap(t) if "DATE" in t else t for t in lines]
    with cf.ThreadPoolExecutor(PARTS) as p: got = {k: v for r in p.map(lambda k: run(m, None, k), range(PARTS)) for k, v in r.items()}
    for i, s in enumerate(lines):
        n += 1; o = fields(state(got[i].split(" "))) if i in got else {"state": "missing"}
        if "DATE" in s and "A$" in o: o["A$"] = (o["A$"][0], swap(o["A$"][1]))
        refs = want[s][:1] if "DATE" in s else want[s][:2] if "SCROLL" in s else want[s]
        d = {k: v for k, v in o.items() if v not in [r.get(k) for r in refs]}
        if len(refs) < len(want[s]):                        # those machines have an adjustment and interlace of their own
            for k in ("copy 9", "copy 18", "R#18"): d.pop(k, 0)
        if d: bad += 1; print(f"DIFFERS {s}: " + ", ".join(f"{k} {v}, the references {sorted({str(r.get(k)) for r in refs})}" for k, v in d.items()))
    p = prompts(m); n += 1                                  # zerobas's own prompt is ZB, the references' Ok
    if p != ["Yes?", "ZB"]: bad += 1; print(f"DIFFERS the prompt: {p}, the references {open(os.path.join(ROOT, 'evidence', 'setstmt2_probe.out')).read().split(chr(10))[2]}")
    print(f"RESULT: {n} lines on {m}, {bad} differ from the NMS 8250, the HB-F900, the FS-A1WSX and the FS-A1GT")
    return 1 if bad else 0


def main():
    a = sys.argv[1:]; only = None
    if a[:1] == ["--check"]: sys.exit(check(a[1]))
    if a[:1] == ["--only"]: only, a = a[1], a[2:]
    ms = a or MACHINES
    print("# command: python3 evidence/setstmt2_probe.py" + "".join(" " + x for x in sys.argv[1:]))
    print("# state at the end of the statement or at its error; the first machine in full, the others where they differ")
    if not only: print("# the prompt after SET PROMPT \"Yes?\", and after SET TITLE \"Hi\": " + ", ".join(f"{m} {' '.join(prompts(m))}" for m in ms))
    with cf.ThreadPoolExecutor(7) as p: P = list(p.map(lambda x: run(x[0], only, x[1]), [(m, k) for m in ms for k in range(PARTS)]))
    R = [{k: v for r in P[i * PARTS:(i + 1) * PARTS] for k, v in r.items()} for i in range(len(ms))]
    for i, s in enumerate(TESTS):
        if i not in R[0]: continue
        print("\n" + s); base = R[0][i].split(" "); print(f"   {ms[0][-9:]:9} {' '.join(base)}")
        for m, r in zip(ms[1:], R[1:]):
            q = r.get(i, "missing").split(" "); d = [x for x, y in zip(q, base) if x != y] if len(q) == len(base) else q
            print(f"   {m[-9:]:9} {' '.join(d) if d else 'same'}")


if __name__ == "__main__": main()
