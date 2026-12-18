#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box. Breakpoints at the address the published BREAKV ($F325) chain holds (read at run time) and
# at our own ROM's break; they report registers, stack words, slot registers and IFF. A read-watchpoint on the system
# work area (F000h..FFFFh) after the handler's entry logs the address, the value and the PC of each data read; reads
# at PC..PC+3 are instruction fetches and are skipped, so no code byte is logged. Microsoft's MSXDOS.SYS / COMMAND.COM run as they are.
# command: python3 -u evidence/breakctx_probe.py > evidence/AE_breakctx.out
"""D-CTLCBREAKV: every Ctrl-C path under MSX-DOS, CF-3300 against ours.

Contexts, typed into the reference DOS disk's session:
  promptc  Ctrl-C at A> after a partial line (BDOS 0Ah, BUFIN)
  typec    Ctrl-C while TYPE prints a 6 KB file (console output's check)
  k1c      Ctrl-C at our K1.COM's BDOS 01h (CONIN)
  k8c      Ctrl-C at our K8.COM's BDOS 08h (INNOE)
  pausec   Ctrl-C at PAUSE in a batch (BDOS 01h), then pausey: Y
SESSION=2: a two-line batch (PAUSE, DIR HELLO.TXT), Ctrl-C at PAUSE, answer N, then a key: what the handler's
return leads to; Ctrl-C typed with no delay after TYPE of a 6 KB file; Ctrl-C while OUTP.COM (ours: ld e,'A' /
ld c,2 / call 5 / jr back) prints through BDOS 02h, and while OUTPL.COM prints "LINE" CR LF through BDOS 09h.
Each Ctrl-C comes 4 s into the output.
On the CF-3300 a one-shot breakpoint at the handler's return address (the stack word at entry, with SP one word
up) reports RETURNED if the handler ever returns to the ROM.
SESSION=3: a batch K1 / KA / TYPE BIG.TXT / DIR HELLO.TXT; Ctrl-C then N at each of the first three: what CONIN
returns after the handler's return, what the line input does with "ab" typed before it (then "cd" RETURN), whether
TYPE goes on.
For the CF-3300: each entry into the handler H = word(word(F325h)), its state, the session step, and the first READS
reads of F000h..FFFFh after it (address, value, PC). For ours: the same state at our own break (cc_break's
`jp $0000`, BRK_AT) where the handler would be entered. Then each step's screen.

Ours, stand-ins for a fix (Tcl at our break, no ROM bytes): STANDIN=1 enters the handler through ENASLT ($0024)
with page 1's RAM slot; with VIAF36B=1 through $F36B / $F368 instead, as bdd_call enters the disk-error handler.
RETAT="0x.... ..." adds breakpoints at return points in the handler (registers and stack only).
TARGET=1 logs the PC where the handler's call that returns to D78C arrives (a condition on SP and the stack word).
CALLS=1 logs, after each entry, the calls made to $0005, $F37D, $F1C9 and the inter-slot entries $000C / $001C / $0024 / $0030 (registers and the return word only).
HBP=1 logs ours at the handler's entry as the CF-3300 is logged (for a build that calls the handler).
RETPAD=1 puts $0000 under the handler's address. READS=n sets how many reads are logged after each entry.

    python3 -u evidence/breakctx_probe.py
"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib"), os.path.dirname(__file__)]
import disk_probe_dosctl as CTL  # noqa: E402
import probe_tmp  # noqa: E402
from dosctlc_probe import kprog  # noqa: E402
DS = CTL.DS

READS = int(os.environ.get("READS", "80"))
SIDES = os.environ.get("SIDES", "CF ZB").split()
BIG = b"".join(b"LINE %04d OF A FILE LONG ENOUGH TO BE STOPPED WHILE IT SCROLLS\r\n" % i for i in range(100)) + b"\x1a"


def ka_prog():
    """ld de,0200h / ld a,10h / ld (de),a / ld c,0Ah / call 5 / ld a,(0201h) / push af / ld de,msg / ld c,9 /
    call 5 / pop af / push af / rrca x4 / call hex / pop af / call hex / ret / nop / hex: and 0Fh / add a,90h / daa /
    adc a,40h / daa / ld e,a / ld c,2 / jp 5 / msg: CR LF "GOT $" (org 0100h; hex at 0126h, msg at 0134h). GOT nn is
    the line's length."""
    code = bytes([0x11, 0x00, 0x02, 0x3E, 0x10, 0x12, 0x0E, 0x0A, 0xCD, 0x05, 0x00, 0x3A, 0x01, 0x02, 0xF5,
                  0x11, 0x34, 0x01, 0x0E, 0x09, 0xCD, 0x05, 0x00, 0xF1, 0xF5, 0x0F, 0x0F, 0x0F, 0x0F,
                  0xCD, 0x26, 0x01, 0xF1, 0xCD, 0x26, 0x01, 0xC9, 0x00,
                  0xE6, 0x0F, 0xC6, 0x90, 0x27, 0xCE, 0x40, 0x27, 0x5F, 0x0E, 0x02, 0xC3, 0x05, 0x00])
    assert len(code) == 0x34
    return code + b"\r\nGOT $"


def brk_at():
    for ln in open(os.path.join(REPO, "build", "disk.sym")):
        m = re.match(r"cc_break\s+EQU\s+0?([0-9A-F]+)H", ln)
        if m:
            return int(m.group(1), 16) + 6          # ld hl,cc_ctlc (3) / call fmt_pr (3) / jp $0000
    raise SystemExit("no cc_break in build/disk.sym")


DS.SESSION = [
    ("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4),
    ("partial", "~DIR", 2), ("promptc", "^C", 4),
    ("typebig", "TYPE BIG.TXT", 1), ("typec", "^C", 6),
    ("k1", "K1", 3), ("k1c", "^C", 5),
    ("k8", "K8", 3), ("k8c", "^C", 5),
    ("mkbat", "COPY CON P.BAT", 3), ("batline", "PAUSE", 2), ("batend", "^Z", 2), ("batdone", "", 4),
    ("pause", "P", 5), ("pausec", "^C", 5), ("pausey", "Y", 5),
]
CTL.NOPROMPT = {"partial", "typebig", "k1", "k8", "mkbat", "batline", "batend", "pause", "pausec"}
# SESSION=3: after the handler returns (N), what each interrupted call does: K1's CONIN (what it returns), KA's
# line input (with "ab" typed before the Ctrl-C), TYPE's output; then a last line shows the batch went on.
if os.environ.get("SESSION") == "3":
    DS.SESSION = [
        ("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4),
        ("mkbat", "COPY CON R.BAT", 3), ("b1", "K1", 2), ("b2", "KA", 2), ("b3", "TYPE BIG.TXT", 2),
        ("b4", "DIR HELLO.TXT", 2), ("batend", "^Z", 2), ("batdone", "", 4),
        ("run", "R", 6), ("k1c", "^C", 5), ("k1n", "N", 6),
        ("kaab", "~ab", 3), ("kac", "^C", 5), ("kan", "N", 5), ("kacd", "~cd", 3), ("kaend", "", 5),
        ("typec", "^C", 5), ("typen", "N", 25),
    ]
    CTL.NOPROMPT = {t for t, _, _ in DS.SESSION if t not in ("boot", "date", "mode", "batdone", "typen")}
# SESSION=4: Ctrl-C during BDOS 02h output first, then during 09h (ours does not stop 09h: it comes last).
if os.environ.get("SESSION") == "4":
    DS.SESSION = [
        ("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4),
        ("outp", "OUTP", 4), ("outpc", "^C", 6),
        ("outpl", "OUTPL", 4), ("outplc", "^C", 6),
    ]
    CTL.NOPROMPT = {"outp", "outpl", "outplc"}
# SESSION=2: what follows the handler's return (N), and Ctrl-C during output, typed early.
if os.environ.get("SESSION") == "2":
    DS.SESSION = [
        ("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4),
        ("mkbat", "COPY CON Q.BAT", 3), ("batline", "PAUSE", 2), ("batline2", "DIR HELLO.TXT", 2),
        ("batend", "^Z", 2), ("batdone", "", 4),
        ("pause", "Q", 5), ("pausec", "^C", 5), ("pausen", "N", 8),
        ("typebig", "TYPE BIG.TXT", 4), ("typec", "^C", 6),
        ("outpl", "OUTPL", 4), ("outplc", "^C", 6),
        ("outp", "OUTP", 4), ("outpc", "^C", 6),
    ]
    CTL.NOPROMPT = {"mkbat", "batline", "batline2", "batend", "pause", "pausec", "typebig", "outpl", "outp"}

COMMON = r"""
proc __w16 {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {($a + 1) & 0xFFFF}]]} }
proc __log {s} { set f [open {LOG} a]; puts $f $s; close $f }
proc __state {what} {
  set sp [reg SP]
  set w ""
  for {set k 0} {$k < 6} {incr k} { append w [format "%04X " [__w16 [expr {$sp + 2 * $k}]]] }
  __log [format "%s step=%s PC=%04X SP=%04X stack: %s AF=%04X BC=%04X DE=%04X HL=%04X IX=%04X IY=%04X A8=%02X SSL=%02X IFF=%d" \
    $what [lindex $::cur 0] [reg PC] $sp $w [reg AF] [reg BC] [reg DE] [reg HL] [reg IX] [reg IY] \
    [debug read ioports 0xA8] [expr {[debug read memory 0xFFFF] ^ 255}] [reg iff]]
}
"""
ARM_TCL = r"""
set ::__n 0
set ::__wp ""
proc __rd {} {
  set d [expr {($::wp_last_address - [reg PC]) & 0xFFFF}]
  if {$d < 4} return
  incr ::__n
  __log [format "  R %04X=%02X pc=%04X sp=%04X" $::wp_last_address [debug read memory $::wp_last_address] [reg PC] [reg SP]]
  if {$::__n >= READS} { debug remove_watchpoint $::__wp; set ::__wp "" }
}
proc __call {} {
  if {$::__cn >= 12} return
  incr ::__cn
  __log [format "  CALL %04X BC=%04X F=%02X SSL=%02X IFF=%d" [reg PC] [reg BC] [expr {[reg AF] & 255}] [expr {[debug read memory 0xFFFF] ^ 255}] [reg iff]]
  __log [format "  CALL %04X C=%02X DE=%04X A=%02X HL=%04X IX=%04X IY=%04X SP=%04X ret=%04X" [reg PC] [expr {[reg BC] & 255}] [reg DE] [expr {[reg AF] >> 8}] [reg HL] [reg IX] [reg IY] [reg SP] [__w16 [reg SP]]]
}
proc __arm {} {
  if {$::__wp ne ""} { debug remove_watchpoint $::__wp }
  set ::__n 0
  set ::__wp [debug set_watchpoint read_mem {0xF000 0xFFFF} {} __rd]
}
"""
CF_TCL = r"""
after time 30 {
  set h [__w16 [__w16 0xF325]]
  __log [format "BREAKV=%04X handler=%04X" [__w16 0xF325] $h]
  debug set_bp $h {} {
    if {TWEAK == 1} { reg A 3 }
    if {TWEAK == 2} { debug write memory [expr {[reg SP] + 2}] 0; debug write memory [expr {[reg SP] + 3}] 0 }
    if {TWEAK == 3} { reg DE 0x0043 }
    if {TWEAK == 5} { reg AF 0x0342; reg BC 0x4501 }
    if {TWEAK == 6} { reg AF 0x0342 }
    if {TWEAK == 7} { reg BC 0x4501 }
    if {TWEAK == 4} {
      set sp [reg SP]
      debug write memory [expr {$sp + 2}] [debug read memory $sp]
      debug write memory [expr {$sp + 3}] [debug read memory [expr {$sp + 1}]]
      reg SP [expr {$sp + 2}]
    }
    __state H; __arm
    if {CALLS && ![info exists ::__cb]} {
      set ::__cn 0
      set ::__cb [list [debug set_bp 0x0005 {} {__call}] [debug set_bp 0xF37D {} {__call}] [debug set_bp 0xF1C9 {} {__call}] [debug set_bp 0x000C {} {__call}] [debug set_bp 0x001C {} {__call}] [debug set_bp 0x0024 {} {__call}] [debug set_bp 0x0030 {} {__call}]]
      if {TARGET} { set ::__tc [debug set_condition {[expr {[reg SP] == 0xDBFE && [__w16 0xDBFE] == 0xD78C}]} { __state TARGET; debug remove_condition $::__tc }] }
      foreach a {RETAT} { lappend ::__cb [debug set_bp $a {} {__state AT}] }
      if {OWNPC} { foreach a {0xF1D3 0xF1D9 0xF1DE 0xF1E4} { lappend ::__cb [debug set_bp $a {} {__call}] } }
    }
    set ::__cn 0
    set ::__rsp [expr {[reg SP] + 2}]
    set ::__ra [__w16 [reg SP]]
    set ::__rid [debug set_bp $::__ra {[expr {[reg SP] == $::__rsp}]} { __state RETURNED; debug remove_bp $::__rid }]
  }
}
"""
ZB_TCL = r"""
debug set_bp BRK {[expr {([debug read ioports 0xA8] & 0x0C) == 0x0C && (([debug read memory 0xFFFF] ^ 255) & 0x0C) == 0x04}]} {
  __state OURBREAK
  if {STANDIN} {
    set h [__w16 [__w16 0xF325]]
    if {RETPAD} {
      set sp [expr {[reg SP] - 2}]
      debug write memory $sp 0
      debug write memory [expr {$sp + 1}] 0
      reg SP $sp
      if {![info exists ::__rbp]} { set ::__rbp [debug set_bp 0x0000 {[expr {[reg SP] > 0xD000}]} {__state RET0000}] }
    }
    if {VIAF36B} {
      set sp [expr {[reg SP] - 4}]
      debug write memory $sp [expr {$h & 255}]
      debug write memory [expr {$sp + 1}] [expr {$h >> 8}]
      debug write memory [expr {$sp + 2}] 0x68
      debug write memory [expr {$sp + 3}] 0xF3
      reg SP $sp
      reg HL $h
      reg PC 0xF36B
      if {![info exists ::__rbp2]} { set ::__rbp2 [debug set_bp 0xF368 {[expr {[reg SP] > 0xD000 && [reg SP] < 0xDC02}]} {__state RETF368}] }
    } else {
      set sp [expr {[reg SP] - 2}]
      debug write memory $sp [expr {$h & 255}]
      debug write memory [expr {$sp + 1}] [expr {$h >> 8}]
      reg SP $sp
      reg A [debug read memory 0xF342]
      reg H 0x40
      reg PC 0x0024
    }
    if {![info exists ::__hbp]} { set ::__hbp [debug set_bp $h {} {__state H; __arm}] }
  }
}
"""


def run(side, machine):
    log = probe_tmp.tmp(f"breakctx_{machine}.txt")
    if os.path.exists(log):
        os.unlink(log)
    body = COMMON + ARM_TCL.replace("READS", str(READS)) + (
        CF_TCL.replace("TWEAK", os.environ.get("TWEAK", "0")).replace("CALLS", "1" if os.environ.get("CALLS") else "0").replace("RETAT", os.environ.get("RETAT", "")).replace("TARGET", "1" if os.environ.get("TARGET") else "0").replace("OWNPC", "1" if side == "ZB" and os.environ.get("CALLS") else "0") if side == "CF" or os.environ.get("HBP") else
        ZB_TCL.replace("BRK", "0x%04X" % brk_at()).replace("STANDIN", "1" if os.environ.get("STANDIN") else "0")
        .replace("RETPAD", "1" if os.environ.get("RETPAD") else "0")
        .replace("TWEAK", os.environ.get("TWEAK", "0")).replace("VIAF36B", "1" if os.environ.get("VIAF36B") else "0"))
    orig = DS.tcl
    DS.tcl = lambda out: body.replace("{LOG}", "{" + log + "}") + orig(out)
    try:
        screens, _ = CTL.run(machine)
    finally:
        DS.tcl = orig
    return screens, (open(log).read().splitlines() if os.path.exists(log) else [])


_add = DS.fat12_add


def fat12_add(img, name, ext, data):
    _add(img, name, ext, data)
    if name == "P1TEST":
        for fn in (1, 8):
            _add(img, f"K{fn}", "COM", kprog(fn))
        _add(img, "BIG", "TXT", BIG)
        _add(img, "KA", "COM", ka_prog())
        _add(img, "OUTP", "COM", bytes([0x1E, 0x41, 0x0E, 0x02, 0xCD, 0x05, 0x00, 0x18, 0xF7]))
        # OUTPL.COM: ld de,msg / ld c,9 / call 5 / jr back / msg: "LINE" CR LF "$"
        _add(img, "OUTPL", "COM", bytes([0x11, 0x0A, 0x01, 0x0E, 0x09, 0xCD, 0x05, 0x00, 0x18, 0xF6]) + b"LINE\r\n$")


DS.fat12_add = fat12_add


def main():
    if not os.path.isfile(DS.DOS):
        print(f"INSTRUMENT FAULT: no MSX-DOS 1 system disk at {DS.DOS}")
        return 2
    for side, m in CTL.MACHINES:
        if side not in SIDES:
            continue
        screens, log = run(side, m)
        print(f"=== {side} {m}")
        for ln in log:
            print("   " + ln)
        for tag in [t for t, _, _ in DS.SESSION if t.endswith(("c", "y", "n", "key"))]:
            s = screens.get(tag)
            rows = [r.strip() for r in (s[1] if s else []) if r.strip()][-int(os.environ.get("ROWS", "3")):]
            print(f"   SCREEN {tag}: " + " / ".join(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
