#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: runs our own cartridge; what is read back is what it wrote.
"""The turbo R's interrupt handler and the built-in MSX-MIDI (evidence/xmidi.asm).

    python3 evidence/xmidi.py measure   the FS-A1GT (evidence/AE_xmidi.out)
    python3 evidence/xmidi.py ours      C-BIOS's turbo R machine
    python3 evidence/xmidi.py check     the same against the recorded FS-A1GT: which hooks come, at what
                                        stack depth and with what in A"""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [os.path.join(ROOT, d) for d in ("probes/lib", "probes/bios", "tools")]
os.environ["ZEROBAS_REFCACHE"] = "0"
import probe_tmp                                      # noqa: E402,F401
import tempfile                                       # noqa: E402
import biosl_run as br                                # noqa: E402

CASES = ("VDP", "timer", "timer, VDP", "timer without its interrupt, VDP", "MIDI IN", "MIDI IN, timer, VDP", "MIDI IN without its interrupt, VDP")


def run(machine):
    with tempfile.TemporaryDirectory(prefix="xmidi_") as td:
        data = os.path.join(td, "in.mid")
        with open(data, "wb") as f:
            f.write(bytes(range(0x90, 0x90 + 100)) * 100)
        st = br.settings(open(os.path.join(ROOT, "evidence/xmidi.asm")).read())
        # openMSX drops what it has read while the receiver is off, so the reader is plugged in when a MIDI IN case begins (the
        # probe counts its cases in DONE). The runner takes a connector and a device: the feeder is set up in the connector's place
        st["plug"] = [("[set midi-in-readfilename {%s}; set ::fed 0; proc feed {} { set c [debug read memory 0xC000]; "
                       "if {$c >= 5 && $c <= 7 && $c != $::fed} { catch {unplug MSX-MIDI-in}; plug MSX-MIDI-in midi-in-reader; "
                       "set ::fed $c }; after time 0.02 feed }; after time 1 feed; set ::conn printerport]" % data, "simpl")]
        g = br.run(machine, br.build("evidence/xmidi.asm", td), st, td)
    if not g or not g.get("CAP"):
        return [f"NO READING (DONE {g and g.get('DONE')})"]
    b = bytes.fromhex(g["CAP"])
    out = [f"$002D-$002F: {b[0]:02X} {b[1]:02X} {b[2]:02X}"]
    for k, name in enumerate(CASES):
        r = b[4 + 256 * k:260 + 256 * k]
        log = [r[5 + 5 * i:10 + 5 * i] for i in range(min(r[4], 48))]
        order = "".join(chr(e[0]) for e in log)
        depth = {}                      # the shallowest: an interrupt can come before the last one has returned
        for e in log:
            depth[chr(e[0])] = min(depth.get(chr(e[0]), 65535), e[2] | e[3] << 8)
        out.append(f"[{k}] {name}: H.KEYI {r[0]} H.MDIN {r[1]} H.MDTM {r[2]} H.TIMI {r[3]}; order {order}; depth "
                   + " ".join(f"{c}{d}" for c, d in sorted(depth.items())) + "; first " + " ".join(f"{chr(e[0])}:{e[1]:02X}/{e[4]:02X}" for e in log))
    return out


def facts(lines):
    """what a program can rely on: the version bytes, which hooks came, at what stack depth, and with what in A (KEYI, MDIN, MDTM)"""
    out = []
    for ln in lines:
        if ln.startswith("["):
            came = re.findall(r"H\.(\w+) (\d+)", ln)
            handed = sorted({f"{c}/{a}" for c, a in re.findall(r"([KIT]):\w\w/(\w\w)", ln)})
            ln = ln.split(":")[0] + ": " + " ".join(n for n, c in came if c != "0") + " depth" + ln.split("depth")[1].split(";")[0] + " A " + " ".join(handed)
        out.append(ln)
    return out


def complete(lines):
    """whether each hook that came is in its case's log, and not only from inside another interrupt. MIDI IN is fed in real time: on a
    busy host its bytes can fill the log before that. A handler that is really deeper is so in every measurement, and still differs"""
    letter = {"KEYI": "K", "MDIN": "I", "MDTM": "T", "TIMI": "V"}
    for ln in lines:
        if ln.startswith("["):
            order = re.search(r"order (\w*)", ln)[1]
            depths = {int(d) for d in re.findall(r"[KITV](\d+)", ln.split("depth")[1].split(";")[0])}
            if len(depths) > 1 or any(letter[n] not in order for n, c in re.findall(r"H\.(\w+) (\d+)", ln) if c != "0"):
                return False
    return True


def main():
    what = sys.argv[1]
    machine = "Panasonic_FS-A1GT" if what == "measure" else "zerobas_CBIOS_MSXTR_JP_DISK"
    got = run(machine)
    for _again in range(8):             # each case by itself: its first complete log stays
        if complete(got):
            break
        print("  a log was full before every hook was in it by itself: measured again")
        more = run(machine)
        got = [q if not complete([p]) else p for p, q in zip(got, more)] if len(got) == len(more) else more
    if what != "check":
        print(f"# command: python3 evidence/xmidi.py {what}\n# {machine}\n" + "\n".join(got))
        return 0
    ref = facts(open(os.path.join(ROOT, "evidence", "AE_xmidi.out")).read().splitlines()[2:])
    bad = [(p, q) for p, q in zip(ref, facts(got)) if p != q]
    n = len(bad) + abs(len(ref) - len(got))
    print(f"  DIFF ({n} line(s)):" if n else f"  SAME ({len(CASES)} cases)")
    for p, q in bad:
        print(f"    ref  {p}\n    ours {q}")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
