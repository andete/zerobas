#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-MOTORTIMI: which RAM the NMS 1200 uses for its motor-off count and for its copy of the old H.TIMI. Black box.

Work-area RAM and the FDC latch only, never a ROM byte, never a PC:
  - during boot, a snapshot of $C000-$FFFF every frame; the H.TIMI copy is a 5-byte run of $C9 (the empty
    hook's bytes) that appears outside the hook table in the frame the disk ROM claims H.TIMI ($FD9F);
  - after one FILES, a snapshot of $C000-$FFFF every frame, and every write to the drive latch $7FFD; the count is
    a cell that steps down once a frame and reaches 0 when the motor bit (latch bit 7) goes off.

    python3 -u evidence/motorram_probe.py [--machine M] [--ext E] [--60] [--window] [--cmd TEXT]   (E: a disk interface plugged into M;
    --60: M runs at 60 Hz, a count may drop by 2 between snapshots; --window: log every write to $7F80-$7FFF,
    for an interface whose drive latch is not known)
"""
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402

BOOT = 28.0
FRAMES = 320          # after FILES: ~6.4 s at 50 Hz


MARK = '--mark' in sys.argv


CMD = sys.argv[sys.argv.index("--cmd") + 1] if "--cmd" in sys.argv else "FILES"   # what is typed (a disk read)
CMD = CMD.replace("$", "\\$")   # typed inside a Tcl string: `$` is not a variable there
WINDOW = "{0x7F80 0x7FFF}" if "--window" in sys.argv else None   # every write to the disk interface's window
STEPS = (1, 2) if "--60" in sys.argv else (1,)
EXT = sys.argv[sys.argv.index("--ext") + 1] if "--ext" in sys.argv else None


def run(machine):
    LATCH = WINDOW or ('0x7FFD' if 'NMS' in machine + str(EXT) else '0x7FBC')
    dsk = probe_tmp.tmp(f"motorram_{machine}.dsk")
    with open(os.path.join(REPO, "disk", "test720.dsk"), "rb") as f, open(dsk, "wb") as g:
        g.write(f.read())
    wlog, snap = probe_tmp.tmp("motorram_writes.txt"), probe_tmp.tmp("motorram_snap.txt")
    tcl = probe_tmp.tmp("motorram.tcl")
    lines = [
        "set throttle off", f"set ::latch {LATCH}",
        omsx_repl.key_proc(),
        'proc __inj {s} { append s "\\r"; __key $s }',
        f"set ::wf [open {{{wlog}}} w]",
        f"set ::sf [open {{{snap}}} w]",
        'proc __w {tag} { set a $::wp_last_address; puts $::wf "$tag [format %.5f [machine_info time]] '
        '[format %04X $a] [format %02X $::wp_last_value]" }',
        "set ::n 0",
        'proc __boot {} { binary scan [debug read_block memory 0xC000 16384] H* h;'
        ' puts $::sf "B [format %.5f [machine_info time]] $h";'
        f' if {{[machine_info time] < {BOOT}}} {{ after time 0.02 __boot }} }}',
        "after time 0.02 __boot",
        *(["after time 1.5 { debug write_block memory 0xFD9F [binary format H* c39afdbbcc] }"] if MARK else []),
        'after time 20.0 { type "\\r" }',
        'proc __snap {} { binary scan [debug read_block memory 0xC000 16384] H* h;'
        ' puts $::sf "A [format %.5f [machine_info time]] $h"; incr ::n;'
        f' if {{$::n < {FRAMES}}} {{ after time 0.02 __snap }} else {{ close $::sf; close $::wf; exit }} }}',
        f"after time {BOOT} {{"
        " debug set_watchpoint write_mem $::latch {} {__w L}; type \"" + CMD + "\\r\"; after time 0.02 __snap }",
    ]
    open(tcl, "w").write("\n".join(lines) + "\n")
    cmd = ["openmsx", "-machine", machine] + (["-ext", EXT] if EXT else []) + ["-diska", dsk, "-command", "set renderer none; set sound_driver null",
           "-script", tcl]
    subprocess.run(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1800)
    return open(wlog).read().split("\n"), open(snap).read().split("\n")


def main(argv):
    m = argv[argv.index("--machine") + 1] if "--machine" in argv else "REF_VG_8020_NMS_1200"
    wl, sl = run(m)
    print(f"# motorram_probe.py on {m}{' + ' + EXT if EXT else ''} (work-area RAM and the drive latch only)")
    boot, snaps = [], []
    for line in sl:
        if line.strip():
            k, t, h = line.split()
            (boot if k == "B" else snaps).append((float(t), bytes.fromhex(h)))
    H = 0xFD9F - 0xC000
    print(f"boot frames: {len(boot)}")
    for i in range(1, len(boot)):
        p, c = boot[i - 1][1], boot[i][1]
        if p[H:H + 5] != c[H:H + 5]:
            print(f"  {boot[i][0]:.4f} H.TIMI {p[H:H+5].hex()} -> {c[H:H+5].hex()}")
            new = [a for a in range(0, 16384 - 4) if c[a:a + 5] == b"\xc9" * 5 and p[a:a + 5] != b"\xc9" * 5
                   and not (0xFD9A - 0xC000 <= a < 0xFFCA - 0xC000)]
            print("    new C9x5 runs outside the hook table that frame: " + " ".join(f"${0xC000+a:04X}" for a in new))
            mk = [0xC000 + j for j in range(16384 - 3) if c[j:j + 4] == bytes.fromhex("c39afdbb")]
            print("    marker in this frame at: " + " ".join(f"${m:04X}" for m in mk))
            print(f"    $F320..$F33F before: {p[0x3320:0x3340].hex(' ')}")
            print(f"                 after:  {c[0x3320:0x3340].hex(' ')}")
            chg = [a for a in range(16384) if p[a] != c[a] and not (0xFD9A - 0xC000 <= a < 0xFFCA - 0xC000)]
            print(f"    other cells changed that frame: {len(chg)}; first 40: " + " ".join(f"{0xC000+a:04X}={c[a]:02X}" for a in chg[:40]))
    print('  screen: ' + ' '.join(w for w in wl if w.startswith('S '))[:400])
    fin = snaps[-1][1]
    hits = [0xC000 + i for i in range(16384 - 3) if fin[i:i + 4] == bytes.fromhex("c39afdbb")]
    print("marker C3 9A FD BB found at: " + " ".join(f"${h - 1:04X} (byte before: {fin[h - 0xC000 - 1]:02X})" for h in hits))
    latch = [w.split() for w in wl if w.startswith("L ")]
    offs = [l for l in latch if not int(l[3], 16) & (0x80 if 'NMS' in m else 0x08)]
    on_bit = 0x80 if 'NMS' in m else 0x08
    ons = [l for l in latch if int(l[3], 16) & on_bit]
    print('  latch values seen: ' + ' '.join(sorted({l[3] for l in latch})))
    if WINDOW:
        for l in latch:
            print(f"  write {l[1]} ${l[2]} := {l[3]}")
    print(f"drive latch writes after FILES: {len(latch)}; motor on: {len(ons)}, last on {ons[-1][1] if ons else '-'}")
    first_off = next((l for l in offs if ons and float(l[1]) > float(ons[-1][1])), None)
    print(f"  first motor-off write after the last motor-on: {' '.join(first_off[1:]) if first_off else '-'}")
    # cells that step down by 1 per snapshot (1 or 2 at 60 Hz: a frame is 16.7 ms, a snapshot 20 ms) for at least
    # 60 snapshots in a row
    cand = []
    for off in range(16384):
        run_len, best, end_t, end_v = 0, 0, None, None
        for i in range(1, len(snaps)):
            if (snaps[i - 1][1][off] - snaps[i][1][off]) & 0xFF in STEPS:
                run_len += 1
                if run_len > best:
                    best, end_t, end_v = run_len, snaps[i][0], snaps[i][1][off]
            else:
                run_len = 0
        if best >= 60:
            cand.append((0xC000 + off, best, end_t, end_v))
    print("cells counting down 1 per frame (>= 60 snapshots): addr, snapshots, time of the run's last step, value then")
    for a, b, t, v in cand:
        print(f"    ${a:04X}  {b:4d}  {t:.4f}  {v:02X}")
    for a in [c[0] for c in cand if c[0] != 0xFCA2] or [0xF1C1]:
        tr, last = [], None
        for t, b in snaps:
            v = b[a - 0xC000]
            if v != last:
                tr.append(f"{t:.3f}={v:02X}")
                last = v
        print(f"${a:04X} changes: " + " ".join(tr[:12]) + " ... " + " ".join(tr[-4:]))
    print("$F1B8..$F1C8 after FILES, last snapshot: " + snaps[-1][1][0x31B8:0x31C9].hex(" "))
    if first_off:
        toff = float(first_off[1])
        k = min(range(len(snaps)), key=lambda i: abs(snaps[i][0] - toff))
        lo = max(0, k - 60)
        print(f"cells falling over the second before the motor-off ({toff:.3f}) and 0 within a frame of it:")
        for off in range(16384):
            seq = [snaps[i][1][off] for i in range(lo, min(len(snaps), k + 2))]
            if seq[0] > seq[-1] and all(a >= b for a, b in zip(seq, seq[1:])) and 0 in seq[-3:]:
                tr, last = [], None
                for t, b in snaps:
                    if b[off] != last:
                        tr.append(f"{t:.3f}={b[off]:02X}"); last = b[off]
                print(f"    ${0xC000+off:04X}: " + " ".join(tr[:6]) + " ... " + " ".join(tr[-4:]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
