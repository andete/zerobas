#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long a COPY at MSX-DOS's A> takes, in emulated seconds, on each machine. It drives the session with
disk_probe_dossession's own Tcl (boot, the date prompt, MODE 40 -- the driver the gate trusts), with its snapshots
stamped by machine time and the per-row wait raised for a long copy. Screen / RAM only.
    python3 -u scratchpad/copytime_probe.py SRC [MACHINE ...]
(The first version typed into the date prompt at a fixed time and waited forever on the CF-3300; its own prompt
detector then saw nothing on either machine -- 2026-11-27. Reusing the gated driver instead.)
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "disk"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import disk_probe_dossession as D  # noqa: E402
import omsx_preflight  # noqa: E402

src = sys.argv[1]
machines = sys.argv[2:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
# D-COPYMOTOR: CMD replaces the COPY line (the step keeps its name); INJECT=<file>:<NAME11> puts a file on the disk first
CMD = os.environ.get("CMD") or f"COPY {src} BIG.ROM"
D.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4), ("copy", CMD, 1)]
for m in machines:
    td = tempfile.mkdtemp()
    dsk = os.path.join(td, "d.dsk")
    subprocess.run(["cp", os.path.expanduser("~/Documents/msx/msx/disks/test.dsk"), dsk], check=True)
    if os.environ.get("INJECT"):
        from disk_probe_closefail import inject  # noqa: E402
        ipath, iname = os.environ["INJECT"].rsplit(":", 1)
        inject(dsk, iname, open(ipath, "rb").read())
    out = os.path.join(td, "o.txt")
    tcl = D.tcl(out)
    # FDC command traffic (D-COPYSLOW): every write to the WD2793's command register (any of its mirrors in $7F80-$7FBF -- the National
    # decode repeats the 8 registers there -- memory-mapped in the interface's page 1 -- hardware traffic, no PC, no ROM byte), counted by command class while the copy runs
    fdc = os.path.join(td, "fdc.txt")
    tcl = tcl.replace("set throttle off", "set throttle off\nset ::fdc [dict create]\nset ::fdcsec [dict create]\nset ::seq {}\nset ::counting 0\nset ::slt {}\n"
        "proc ::slotrow {} {set r {}; foreach p {0 1 2 3} {lappend r \"p$p=[join [get_selected_slot $p] -]\"}; "
        "lappend r \"PC=[format %04X [reg PC]]\" \"HL=[format %04X [reg HL]]\" \"DE=[format %04X [reg DE]]\"; join $r { }}\n"
        "debug set_watchpoint write_mem {0x7F80 0x7FBF} {$::counting} {if {($::wp_last_address & 7) == 0} {"
        "set c [expr {$::wp_last_value >> 4}]; dict incr ::fdc $c; "
        "dict incr ::fdcsec \"$c:[peek 0x7FB9]:[peek 0x7FBA]\"; "
        "lappend ::seq \"[format %.3f [machine_info time]]:$c:[peek 0x7FB9]:[peek 0x7FBA]\"; "
        "lappend ::slt \"[format %.3f [machine_info time]] 7F c=$c [::slotrow]\"}}\n"
        "debug set_watchpoint write_mem {0xBF80 0xBFBF} {$::counting} {if {($::wp_last_address & 7) == 0} {"
        "set c [expr {$::wp_last_value >> 4}]; dict incr ::fdc [expr {$c + 100}]; "
        "dict incr ::fdcsec \"p2/$c:[peek 0xBFB9]:[peek 0xBFBA]\"; "
        "lappend ::seq \"[format %.3f [machine_info time]]:$c:[peek 0xBFB9]:[peek 0xBFBA]\"; "
        "lappend ::slt \"[format %.3f [machine_info time]] BF c=$c [::slotrow]\"}}\n"
        # D-COPYMOTOR: a Philips-style interface (the NMS 1200) has its command register at $xFF8; watched in pages 0-2
        + "".join(f"debug set_watchpoint write_mem 0x{b:X}FF8 {{$::counting}} {{"
                  f"set c [expr {{$::wp_last_value >> 4}}]; dict incr ::fdc \"P{b:X}/$c\"; "
                  f"lappend ::slt \"[format %.3f [machine_info time]] P{b:X} c=$c [::slotrow]\"}}\n" for b in (0x3, 0x7, 0xB)) +
        # D-COPYMOTOR: a probe program's case markers (OUT ($2E),n) in the slot log
        "debug set_watchpoint write_io 0x2E {$::counting} {lappend ::slt \"[format %.3f [machine_info time]] MARK c=$::wp_last_value\"}\n"
        # D-COPYMOTOR: the drive latch ($7FBC, the motor bit) in the same sequence, as M<value>
        "debug set_watchpoint write_mem 0x7FBC {$::counting} {"
        "lappend ::seq \"[format %.3f [machine_info time]]:M[format %02X $::wp_last_value]:0:0\"}", 1)
    # D-COPYMOTOR: EXECMAP=1 maps, from power-on, which addresses of $EF95-$F1C8 are fetched as code (the read is at PC .. PC+3)
    # and which are written -- addresses only, never a value -- each also for the copy alone (::counting)
    if os.environ.get("EXECMAP"):
        tcl = tcl.replace("set throttle off", "set throttle off\nset ::xr [dict create]\nset ::xrc [dict create]\n"
            "set ::xw [dict create]\nset ::xwc [dict create]\n"
            "debug set_watchpoint read_mem {0xEF95 0xF1C8} {} {set d [expr {$::wp_last_address - [reg PC]}]; "
            "if {$d >= 0 && $d <= 3} {dict set ::xr $::wp_last_address 1; if {$::counting} {dict set ::xrc $::wp_last_address 1}}}\n"
            "debug set_watchpoint write_mem {0xEF95 0xF1C8} {} {dict set ::xw $::wp_last_address 1; "
            "if {$::counting} {dict set ::xwc $::wp_last_address 1}}\n", 1)
        a2 = "  close $f }"
        assert tcl.count(a2) == 1, "snap's close (execmap)"
        tcl = tcl.replace(a2, '  if {$tag eq "copy"} {puts $f "XR [dict keys $::xr]"; puts $f "XRC [dict keys $::xrc]";'
                              ' puts $f "XW [dict keys $::xw]"; puts $f "XWC [dict keys $::xwc]"}\n' + a2)
    if os.environ.get("MKOUT"):
        a3 = "  close $f }"
        assert tcl.count(a3) == 1, "snap's close (mkout)"
        tcl = tcl.replace(a3, '  if {$tag eq "copy"} {' + (os.environ.get("MKPROC") or ('::pdump' if os.environ.get("PMAP") else '::mkdump'))
                              + ' $::env(MKOUT)}\n' + a3)
    # count from the MODE 40 step's snapshot to the COPY step's, which also writes the counts
    a = "  close $f }"
    assert tcl.count(a) == 1, "snap's close"
    tcl = tcl.replace(a, "  if {$tag eq \"mode\"} {set ::counting 1}\n"
                         "  if {$tag eq \"copy\"} {set ::counting 0; puts $f \"FDC $::fdc\"; puts $f \"FDCSEC $::fdcsec\"; puts $f \"FDCSEQ $::seq\"; foreach x $::slt {puts $f \"SLT $x\"}}\n" + a)
    for a, b in (('puts $f "$tag W=$w', 'puts $f "$tag T=[format %.2f [machine_info time]] W=$w'),
                 ("$::tries > 240", "$::tries > 12000")):
        assert tcl.count(a) == 1, a
        tcl = tcl.replace(a, b)
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                                           "set renderer none; set sound_driver null", "-script", sf]
                                          # D-COPYMOTOR: EXTRA_TCL=<file> runs another script beside the driver
                                          + (["-script", os.environ["EXTRA_TCL"]] if os.environ.get("EXTRA_TCL") else [])),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2400)
    t = {}
    for ln in (open(out).read().splitlines() if os.path.exists(out) else []):
        p = ln.split()
        if len(p) > 1 and p[1].startswith("T="):
            t[p[0]] = float(p[1][2:])
    took = f"{t['copy'] - t['mode']:.1f} s" if "copy" in t and "mode" in t else f"NO READING {sorted(t)}"
    fdcline = next((ln for ln in open(out).read().splitlines() if ln.startswith("FDC ")), "FDC -")
    names = {0: "restore", 1: "seek", 2: "step", 3: "step", 4: "stepin", 5: "stepin", 6: "stepout", 7: "stepout",
             8: "read", 9: "readM", 10: "write", 11: "writeM", 12: "readaddr", 13: "irq", 14: "readtrk", 15: "writetrk"}
    kv = fdcline.split()[1:]
    took += "  FDC " + " ".join(f"{names.get(int(kv[i]), kv[i]) if kv[i].isdigit() else kv[i]}={kv[i + 1]}"
                               for i in range(0, len(kv) - 1, 2))
    big = [e for e in D.disk_listing(bytearray(open(dsk, "rb").read())) if e.startswith(("BIG.", src))]
    print(f"{m:36s} COPY {src}: {took}   " + " | ".join(big))
    sec = next((ln for ln in open(out).read().splitlines() if ln.startswith("FDCSEC ")), "FDCSEC")
    kv = sec.split()[1:]
    rows = sorted(((int(kv[i + 1]), kv[i]) for i in range(0, len(kv) - 1, 2)), reverse=True)
    if os.environ.get("FDCSEC"):
        sm = {}
        for n, k in rows:
            cmd, trk, sec = k.split(":")
            cls = cmd.split("/")[-1]
            kind = {"8": "read", "10": "write"}.get(cls)
            if not kind:
                continue
            where = ("FAT" if trk == "0" and 2 <= int(sec) <= 7 else "track0-other" if trk == "0" else "data")
            sm[(kind, where)] = sm.get((kind, where), 0) + n
        print("   by area (both mirrors): " + ", ".join(f"{k} {w}={v}" for (k, w), v in sorted(sm.items())))
    # D-COPYSLOW step 3 S0 / M1 (2026-12-01): FDCSEQ=1 prints the commands IN ORDER, collapsed into runs of
    # (kind, area) -- data, FAT (track 0, sectors 2-7), track 0 other -- so the write-back points show
    if os.environ.get("FDCSEQ"):
        seq = next((ln for ln in open(out).read().splitlines() if ln.startswith("FDCSEQ ")), "FDCSEQ").split()[1:]
        runs = []
        for e in seq:
            t, c, trk, sc = e.split(":")
            if c.startswith("M"):
                continue
            c = int(c)
            kind = {8: "R", 9: "R", 10: "W", 11: "W"}.get(c)
            if not kind:
                continue
            area = ("FAT" if trk == "0" and 2 <= int(sc) <= 7 else "T0" if trk == "0" else "D")
            key = (kind, area)
            if runs and runs[-1][0] == key:
                runs[-1][1] += 1
                runs[-1][3] = t
                runs[-1][4].append(sc if area != "D" else "")
            else:
                runs.append([key, 1, t, t, [sc if area != "D" else ""]])
        print("   in order (kind area xN @t0-t1 [sectors]):")
        for (kind, area), n, t0, t1, secs in runs:
            ss = ",".join(x for x in secs if x)
            print(f"     {kind} {area:3s} x{n:<4d} @{t0}-{t1}" + (f" [{ss}]" if ss else ""))
    # D-COPYMOTOR: FDCRAW=<file> writes every command and drive-latch write, in order, with its machine time
    if os.environ.get("FDCRAW"):
        seq = next((ln for ln in open(out).read().splitlines() if ln.startswith("FDCSEQ ")), "FDCSEQ").split()[1:]
        with open(os.environ["FDCRAW"] + "." + m, "w") as fr:
            fr.write("\n".join(seq) + "\n")
    # D-COPYMOTOR: SLOTLOG=<file> writes, per FDC command write, the window used (7F / BF), the slot selected in each page
    # (slot state only) and HL / DE
    if os.environ.get("SLOTLOG"):
        with open(os.environ["SLOTLOG"] + "." + m, "w") as fr:
            fr.write("".join(ln[4:] + "\n" for ln in open(out).read().splitlines() if ln.startswith("SLT ")))
    # D-COPYMOTOR: EXECMAP=<file> writes the four address sets as ranges
    if os.environ.get("EXECMAP"):
        def rng(xs):
            xs = sorted(xs); out = []
            for x in xs:
                if out and x == out[-1][1] + 1:
                    out[-1][1] = x
                else:
                    out.append([x, x])
            return " ".join(f"${a:04X}-${b:04X}" if a != b else f"${a:04X}" for a, b in out)
        with open(os.environ["EXECMAP"] + "." + m, "w") as fr:
            for ln in open(out).read().splitlines():
                if ln.split(" ", 1)[0] in ("XR", "XRC", "XW", "XWC"):
                    k, _, v = ln.partition(" ")
                    fr.write(f"{k:4s} {rng(int(x) for x in v.split())}\n")
