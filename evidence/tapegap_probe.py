#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What TAPIN ($00E4) returns when a silence or a long leader comes in the middle of the bytes. The tapes are made here: a leader, the
bytes 11 and 22, the gap, and four more bytes. A program of our own calls TAPION once and TAPIN six times.

    python3 evidence/tapegap_probe.py > evidence/tapegap_probe.out
    python3 evidence/tapegap_probe.py --check           ours against the recorded answers

Each answer is the time since the call of TAPION, in tenths of a second, and the byte. The VG-8020 never gives an error: it waits. A
silence whose level differs from the last half's counts as an edge and one long half, so as a start bit, and what follows is read as a
byte. The value of a byte that the silence cuts off (`??`) is left out of the comparison: it depends on how long a reader waits for each bit.

CLEAN-ROOM: calls of the published entries $00E1, $00E4 and $00E7 by a program of our own, and the registers they return.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

REF, OURS = "Philips_VG_8020", ("zerobas_MSX1_EU", "zerobas_MSX2_EU")
RATE = 43200
HIGH, LOW, MIDDLE = 228, 28, 128
BYTES = 6
# call $00E1; jr c,end; ld b,BYTES; next: push bc; call $00E4; pop bc; D00B: push af; out ($2E),a; pop af; jr c,end; djnz next;
# nop; nop; end D016: call $00E7; ei; ret
CODE = [0xCD, 0xE1, 0, 0x38, 0x12, 0x06, BYTES, 0xC5, 0xCD, 0xE4, 0, 0xC1, 0xF5, 0xD3, 0x2E, 0xF1, 0x38, 4, 0x10, 0xF3, 0, 0,
        0xCD, 0xE7, 0, 0xFB, 0xC9]


class Tape:
    """A 1200 baud signal; `first` is the level of the very first half."""

    def __init__(self, first):
        self.level, self.data = LOW + HIGH - first, bytearray()
        self.hold(MIDDLE, 1)

    def hold(self, level, seconds):
        self.data += bytes([level]) * int(RATE * seconds)

    def tone(self, hertz, cycles):
        for _ in range(2 * cycles):
            self.level = LOW + HIGH - self.level
            self.data += bytes([self.level]) * (RATE // hertz // 2)

    def bit(self, one):
        self.tone(2400 if one else 1200, 2 if one else 1)

    def bytes(self, *values):
        for v in values:
            for one in [0] + [v >> i & 1 for i in range(8)] + [1, 1]:
                self.bit(one)


def tape(first, gap, more=(0x33, 0x44, 0x55, 0x66)):
    t = Tape(first)
    t.tone(2400, 7200)
    t.bytes(0x11, 0x22)
    gap(t)
    t.bytes(*more)
    t.tone(2400, 200)
    t.hold(MIDDLE, 1)
    return bytes(t.data)


def silence(level, leader=True, bits=0):
    def gap(t):
        for one in [0, 1, 1, 0, 0][:bits]:
            t.bit(one)
        t.hold(level, 2)
        if leader:
            t.tone(2400, 7200)
    return gap


CASES = {
    "no gap": tape(LOW, lambda t: None),
    "2 s high, a leader": tape(LOW, silence(HIGH)),
    "2 s low, a leader": tape(LOW, silence(LOW)),
    "2 s high, a leader; upside down": tape(HIGH, silence(HIGH)),
    "2 s low, a leader; upside down": tape(HIGH, silence(LOW)),
    "2 s high, no leader": tape(LOW, silence(HIGH, leader=False)),
    "2 s low after 4 bits, a leader": tape(LOW, silence(LOW, bits=5)),
    "a leader of 20 s": tape(LOW, lambda t: t.tone(2400, 48000)),
}


def read(tmp, machine, n):
    base = os.path.join(tmp, f"{machine}_{n}")
    with open(base + ".tcl", "w") as f:
        f.write(f"""set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
set got {{}}; set start 0
proc done {{how}} {{ global got; set f [open {{{base}.out}} w]; puts $f "$got $how"; close $f; exit }}
after time 7 {{
    set a 0xD000
    foreach v {{{' '.join(map(str, CODE))}}} {{ debug write memory $a $v; incr a }}
    debug set_bp 0x00E1 {{}} {{ set start [machine_info time] }}
    debug set_bp 0xD00B {{}} {{ lappend got [format "%.1f:%s" [expr {{[machine_info time] - $start}}] [expr {{[reg F] & 1 ? "error" : [format %02X [reg A]]}}]] }}
    debug set_bp 0xD016 {{}} {{ done "" }}
}}
after time 8 {{ cassetteplayer insert {{{tmp}/{n}.wav}}; type "DEFUSR=&HD000:A=USR(0)\\r" }}
after time 45 {{ done "still waiting" }}
""")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", base + ".tcl"]), capture_output=True, timeout=100)
    got = open(base + ".out").read().split()
    if "after 4 bits" in list(CASES)[n] and len(got) > 2:
        got[2] = got[2].split(":")[0] + ":??"
    return " ".join(got)


def main():
    check = "--check" in sys.argv
    machines = OURS if check else (REF,) + OURS
    with tempfile.TemporaryDirectory(prefix="tapegap_") as tmp, concurrent.futures.ThreadPoolExecutor(5) as pool:
        for n, data in enumerate(CASES.values()):
            with wave.open(os.path.join(tmp, f"{n}.wav"), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(1)
                w.setframerate(RATE)
                w.writeframes(data)
        jobs = [(m, n) for m in machines for n in range(len(CASES))]
        got = dict(zip(jobs, pool.map(lambda j: read(tmp, *j), jobs)))
    if check:
        for line in open(os.path.join(HERE, "tapegap_probe.out")):
            if line.startswith(REF):
                name, answer = line[len(REF):].strip().split(" | ")
                got[REF, list(CASES).index(name.strip())] = answer
    else:
        print("# command: python3 evidence/tapegap_probe.py")
        for n, name in enumerate(CASES):
            print(f"{REF} {name:32} | {got[REF, n]}")
    bad = 0
    for m in OURS:
        unlike = [n for n in range(len(CASES)) if got[m, n] != got[REF, n]]
        bad += len(unlike)
        print(f"{m} {len(CASES) - len(unlike)} of {len(CASES)} tapes as the {REF}")
        for n in unlike:
            print(f"    {list(CASES)[n]:32} | {got[m, n]}")
    print("PASS" if not bad else f"FAIL: {bad} different")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
