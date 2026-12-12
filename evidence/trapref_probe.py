#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Where the reference keeps the STRIG / SPRITE / INTERVAL / STOP traps' per-frame state, black box.

The question: zerobas polls these traps from H.TIMI ($FD9F); hooks are for extensions, so the poll moves into the
BIOS's timer interrupt, as the KEY trap already did. Before writing that, measure what the VG-8020 does on the
published cells: H.KEYI / H.TIMI after boot, TRPTBL ($FC4C, 3 B per entry), ONGSBF ($FBD8), INTVAL / INTCNT
($FCA0 / $FCA2). Work-area RAM only: a snapshot when the program sets $D003, and every write to those cells
(emulated time, address, value written). No ROM byte, no PC.

    python3 -u scratchpad/trapref_probe.py [CASE ...] [--machine M] [--watch N]
"""
import os
import sys
import tempfile

os.environ["ZEROBAS_REFCACHE"] = "0"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "basic"))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import basic_probe_key_trap as kt          # noqa: E402  (run(): boot, KEYBUF entry, matrix events)

SPANS = (("HKEYI", 0xFD9A, 5), ("HTIMI", 0xFD9F, 5), ("TRPTBL", 0xFC4C, 78), ("ONGSBF", 0xFBD8, 1),
         ("INTVAL", 0xFCA0, 2), ("INTCNT", 0xFCA2, 2), ("INTFLG", 0xFC9B, 1), ("KEYBUF", 0xFBF0, 8), ("D0", 0xD000, 4))
WATCHED = ((0xFC4C, 0xFC99), (0xFBD8, 0xFBD8), (0xFCA0, 0xFCA3), (0xFC9B, 0xFC9B), (0xF3F8, 0xF3F8))   # + INTFLG, PUTPNT

DONE = "POKE &HD003,1"
PARK = "90 GOTO 90"
SPACE = (8, 0x01)
CTRL, STOPK = (6, 0x02), (7, 0x10)


def press(rc, at, dur=0.2):
    r, b = rc
    return [(at, f"keymatrixdown {r} {hex(b)}"), (at + dur, f"keymatrixup {r} {hex(b)}")]


SPRITES = ["10 SCREEN 2:SPRITE$(0)=STRING$(8,255)",
           "12 PUT SPRITE 0,(100,100),15,0:PUT SPRITE 1,(104,100),15,0"]

CASES = {
    # the hooks as BASIC leaves them, nothing armed
    "boot": (["10 " + DONE, PARK], []),
    # INTERVAL: armed at 30 frames, never fires before the snapshot? (handler counts in D001)
    "interval": (["10 ON INTERVAL=30 GOSUB 100:POKE &HD001,0", "20 INTERVAL ON",
                  "30 FOR I=1 TO 3000:NEXT:" + DONE, PARK, "100 POKE &HD001,PEEK(&HD001)+1:RETURN"], []),
    # INTERVAL STOP: does the count still run, and is the event latched?
    "ivl_stop": (["10 ON INTERVAL=30 GOSUB 100:POKE &HD001,0", "20 INTERVAL STOP",
                  "30 FOR I=1 TO 3000:NEXT:" + DONE, PARK, "100 POKE &HD001,PEEK(&HD001)+1:RETURN"], []),
    # STRIG(0) (the space bar), pressed once while the loop runs
    "strig": (["10 ON STRIG GOSUB 100:POKE &HD001,0", "20 STRIG(0) ON",
               "30 FOR I=1 TO 6000:NEXT:" + DONE, PARK, "100 POKE &HD001,PEEK(&HD001)+1:RETURN"],
              press(SPACE, 1.5)),
    # SPRITE: two overlapping sprites, armed; the handler disarms so the log stays short
    "sprite": (SPRITES + ["20 ON SPRITE GOSUB 100:POKE &HD001,0", "25 SPRITE ON",
                          "30 FOR I=1 TO 1500:NEXT:" + DONE, PARK,
                          "100 SPRITE OFF:POKE &HD001,PEEK(&HD001)+1:RETURN"], []),
    # STOP: CTRL+STOP held once
    "stop": (["10 ON STOP GOSUB 100:POKE &HD001,0", "20 STOP ON",
              "30 FOR I=1 TO 6000:NEXT:" + DONE, PARK, "100 POKE &HD001,PEEK(&HD001)+1:RETURN"],
             [(1.3, f"keymatrixdown {CTRL[0]} {hex(CTRL[1])}")] + press(STOPK, 1.5)
             + [(1.9, f"keymatrixup {CTRL[0]} {hex(CTRL[1])}")]),
    # CTRL+STOP with no STOP trap: the baseline for INTFLG / KEYBUF (the program breaks)
    "stop_none": (["30 FOR I=1 TO 6000:NEXT:" + DONE, PARK],
                  [(1.3, f"keymatrixdown {CTRL[0]} {hex(CTRL[1])}")] + press(STOPK, 1.5)
                  + [(1.9, f"keymatrixup {CTRL[0]} {hex(CTRL[1])}")]),
    # STOP ON then STOP STOP (entry 03, as in the handler): does CTRL+STOP break, or latch for the later STOP ON?
    # D002 := 1 past the press (no break); the handler counts in D001
    "stop_stopped": (["10 ON STOP GOSUB 100:POKE &HD001,0", "20 STOP ON:STOP STOP",
                      "30 FOR I=1 TO 6000:NEXT:POKE &HD002,1:STOP ON:FOR I=1 TO 300:NEXT:" + DONE, PARK,
                      "100 POKE &HD001,PEEK(&HD001)+1:RETURN"],
                     [(1.3, f"keymatrixdown {CTRL[0]} {hex(CTRL[1])}")] + press(STOPK, 1.5)
                     + [(1.9, f"keymatrixup {CTRL[0]} {hex(CTRL[1])}")]),
    # --- round 2: what zerobas's edge shadow (entry bit 6) stands for ---
    # CTRL+STOP held 2.5 s, a short handler: how often does the interrupt set the event?
    "stop_hold": (["10 ON STOP GOSUB 100:POKE &HD001,0", "20 STOP ON",
                   "30 FOR I=1 TO 9000:NEXT:" + DONE, PARK, "100 POKE &HD001,PEEK(&HD001)+1:RETURN"],
                  [(1.3, f"keymatrixdown {CTRL[0]} {hex(CTRL[1])}"), (1.5, f"keymatrixdown {STOPK[0]} {hex(STOPK[1])}"),
                   (4.0, f"keymatrixup {STOPK[0]} {hex(STOPK[1])}"), (4.2, f"keymatrixup {CTRL[0]} {hex(CTRL[1])}")]),
    # the space bar held from before STRIG(0) ON until well after: an event at ON, or only at the next press?
    "strig_preheld": (["10 ON STRIG GOSUB 100:POKE &HD001,0", "20 FOR I=1 TO 1500:NEXT:STRIG(0) ON",
                       "30 FOR I=1 TO 6000:NEXT:" + DONE, PARK, "100 POKE &HD001,PEEK(&HD001)+1:RETURN"],
                      [(-3.0, f"keymatrixdown {SPACE[0]} {hex(SPACE[1])}"), (3.0, f"keymatrixup {SPACE[0]} {hex(SPACE[1])}")]),
    # a second press while the handler runs (entry 03): which bits does the interrupt set?
    "strig_inside": (["10 ON STRIG GOSUB 100:POKE &HD001,0", "20 STRIG(0) ON",
                      "30 FOR I=1 TO 9000:NEXT:" + DONE, PARK,
                      "100 POKE &HD001,PEEK(&HD001)+1:FOR J=1 TO 2500:NEXT:RETURN"],
                     press(SPACE, 1.5) + press(SPACE, 2.6)),
    # INTERVAL ON, then STOP for longer than the period, then ON: remembered, and how many?
    "ivl_stop_on": (["10 ON INTERVAL=20 GOSUB 100:POKE &HD001,0", "20 INTERVAL ON:FOR I=1 TO 300:NEXT",
                     "25 INTERVAL STOP:POKE &HD002,PEEK(&HD001):FOR I=1 TO 1500:NEXT:INTERVAL ON",
                     "30 FOR I=1 TO 200:NEXT:" + DONE, PARK, "100 POKE &HD001,PEEK(&HD001)+1:RETURN"], []),
    # INTERVAL ON then OFF then ON: forgotten?
    "ivl_off_on": (["10 ON INTERVAL=20 GOSUB 100:POKE &HD001,0", "20 INTERVAL ON:FOR I=1 TO 300:NEXT",
                    "25 INTERVAL OFF:POKE &HD002,PEEK(&HD001):FOR I=1 TO 1500:NEXT:INTERVAL ON",
                    "30 FOR I=1 TO 200:NEXT:" + DONE, PARK, "100 POKE &HD001,PEEK(&HD001)+1:RETURN"], []),
    # a collision that stays: the handler does not turn SPRITE off; how often is it raised?
    "sprite_stay": (SPRITES + ["20 ON SPRITE GOSUB 100:POKE &HD001,0", "25 SPRITE ON",
                               "30 FOR I=1 TO 300:NEXT:SPRITE OFF:" + DONE, PARK,
                               "100 POKE &HD001,PEEK(&HD001)+1:RETURN"], []),
}


def run(machine, lines, events):
    fd, path = tempfile.mkstemp(suffix=".txt", prefix="trapref_")
    os.close(fd)
    os.unlink(path)
    wpath = path + ".w"
    reads = " ".join(f'binary scan [debug read_block memory 0x{a:04X} {n}] H* h; puts $f "{nm}=$h";'
                     for nm, a, n in SPANS)
    cap = f"proc __cap {{}} {{ set f [open {{{path}}} w]; {reads} close $f; exit }}"
    wps = " ".join(f"debug set_watchpoint write_mem {{0x{lo:04X} 0x{hi:04X}}} {{}} {{__w}};" for lo, hi in WATCHED)
    watch = ("set ::__wf {%s}; proc __w {} { set a $::wp_last_address; set f [open $::__wf a];"
             " puts $f \"[format %%.4f [machine_info time]] [format %%04X $a] [format %%02X [debug read memory $a]]\";"
             " close $f }; %s") % (wpath, wps)
    # kt.run's event times count from RUN + one step (4 s); the watch goes in just after RUN itself
    # the sentinels first: zerobas's power-on RAM can hold a non-zero $D003, which would end the run at once
    lines = ["5 POKE &HD001,0:POKE &HD002,0:POKE &HD003,0"] + list(lines)
    kt.run(machine, lines, [(0.0, cap), (-3.9, watch)] + list(events))
    log = [w for w in open(wpath).read().split("\n") if w.strip()] if os.path.exists(wpath) else []
    if os.path.exists(wpath):
        os.unlink(wpath)
    if not os.path.exists(path):
        return None, log
    out = {}
    for line in open(path):
        k, _, v = line.strip().partition("=")
        out[k] = v
    os.unlink(path)
    return out, log


def show(case, m, r, log, nwatch):
    if r is None:
        print(f"{case:9s} {m[:14]:14s} NO READING", flush=True)
        return
    tr = bytes.fromhex(r["TRPTBL"])
    ents = " ".join(f"{i}:{tr[3*i]:02X}/{tr[3*i+1] | tr[3*i+2] << 8:04X}" for i in range(26)
                    if tr[3*i] or tr[3*i+1] or tr[3*i+2])
    print(f"{case:9s} {m[:14]:14s} H.KEYI={r['HKEYI']} H.TIMI={r['HTIMI']} ONGSBF={r['ONGSBF']} "
          f"INTVAL={r['INTVAL']} INTCNT={r['INTCNT']} INTFLG={r['INTFLG']} KEYBUF={r['KEYBUF']} D0={r['D0']} TRPTBL[{ents or '-'}]", flush=True)
    by = {}
    for w in log:
        by.setdefault(w.split()[1], []).append(w)
    print(f"          writes: " + ", ".join(f"{a}x{len(v)}" for a, v in sorted(by.items())), flush=True)
    # INTCNT is written every frame: show its writes only in a frame where another watched cell is written,
    # plus the first two frames
    # BASIC writes INTFLG := 0 all the time; only a non-zero INTFLG write is news
    log = [w for w in log if not w.endswith(" FC9B 00")]
    # an INTCNT write within 1 ms before an event write puts that event inside the interrupt
    busy = [float(w.split()[0]) for w in log if w.split()[1] not in ("FCA2", "FCA3")]
    shown = [w for i, w in enumerate(log) if i < 4 or any(-0.001 <= b - float(w.split()[0]) <= 0.001 for b in busy)]
    for w in shown[:nwatch]:
        print("            ", w, flush=True)
    if len(shown) > nwatch:
        print(f"             ... {len(shown) - nwatch} more shown-class writes", flush=True)


def main(argv):
    m = argv[argv.index("--machine") + 1] if "--machine" in argv else kt.REF_MACHINE
    nwatch = int(argv[argv.index("--watch") + 1]) if "--watch" in argv else 24
    names = [a for a in argv if a in CASES] or list(CASES)
    print(f"# trapref_probe.py {' '.join(argv)}  (work-area RAM only; writes = time addr value)", flush=True)
    for c in names:
        lines, ev = CASES[c]
        r, log = run(m, lines, ev)
        show(c, m, r, log, nwatch)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
