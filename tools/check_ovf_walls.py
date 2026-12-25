#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""The overflow ROM wall readout, gated (docs/spec-ovfwall-readout.md).

    python3 tools/check_ovf_walls.py build/overflow.rom build/overflow.sym

check_reloc.py prints the two main walls from __MEAS_LOW_END / __MEAS_PAGE1_END
and requires its .sym argument: an optional sym is how a wall readout silently
stops printing while the gate still exits 0. The overflow ROM has its own
page-end labels (__MEAS_OVF_P0_END, __MEAS_OVF_P1_END), so its wall figures come
from the build, not from a hand scan.

The model: the zero-byte labels are the measurement; the trailing-$FF scan is a
one-sided cross-check. The overflow ROM pads with $FF, so a scan cannot separate pad
from content that happens to end in $FF; it can only over-report. Everything
after a label is pad, therefore

    scan >= label,  always, for a matched .rom/.sym pair

and `scan - label` is the size of the error a hand scan would make. It is
printed, not hidden. `scan < label` is impossible for a matched pair, so check 5
firing means the .sym and the .rom came from different builds.

Check 2 is the positive control. Checks 1/3/4/5 all pass on 32768 bytes of $FF
with the real overflow.sym: right size, labels in range, every byte after each label
is $FF. The readout would then print correct free figures for a ROM with no ROM
in it. A gate whose answer is "nothing is there" cannot tell a correct answer
from a dead subject, so the run needs something that must be present: the "ZB"
overflow ROM marker at $0000 and the deliberately-not-"AB" "S1" marker at $4000, both
stated in prose in overflow/overflow.asm. Both fail on an all-$FF, an all-$00 and a
truncated image. It is check_reloc.py's "AB"-at-$4000 pin, one ROM over.

Exit codes: 1 = the subject regressed (check 4: a wall overran its page). 2 = the
instrument was not functioning and nothing below it was measured (checks
1/2/3/5). The distinction is only visible when this tool is invoked directly:
`make` exits 2 for any failed recipe, so a runner shelling out to
`make basic-reloc` cannot tell rc 1 from rc 2.
"""
from __future__ import annotations

import re
import sys

P0_BASE, P0_TOP = 0x0000, 0x4000
P1_BASE, P1_TOP = 0x4000, 0x8000
ROM_SIZE = 0x8000
PAD = 0xFF

# The two structural anchors, pinned by address in the header of overflow/overflow.asm:
# "ZB" is the overflow ROM's marker (not the MSX2 SUB-ROM's "CD"); "S1" is a
# page-1 marker chosen not to be "AB" so the cartridge scan skips it.
ANCHORS = ((P0_BASE, b"ZB"), (P1_BASE, b"S1"))

PAGES = (
    ("sub page 0", "__MEAS_OVF_P0_END", P0_BASE, P0_TOP,
     "$0000-$3FFF, the callable-from-main island"),
    ("sub page 1", "__MEAS_OVF_P1_END", P1_BASE, P1_TOP,
     "$4000-$7FFF, the BIOS-visible island"),
)


def load_syms(path):
    syms = {}
    pat = re.compile(r"^(\S+)\s+EQU\s+([0-9A-Fa-f]+)H", re.IGNORECASE)
    with open(path) as fh:
        for line in fh:
            m = pat.match(line.strip())
            if m:
                syms[m.group(1)] = int(m.group(2), 16)
    return syms


def tail_run(image, base, top):
    """Trailing-$FF run length in [base, top): the hand scan, kept only to report
    its over-report."""
    i = top
    while i > base and image[i - 1] == PAD:
        i -= 1
    return top - i


def main(argv) -> int:
    if len(argv) != 3:
        sys.exit(__doc__)
    image = open(argv[1], "rb").read()
    bad = []                      # instrument faults -> rc 2
    regressed = []                # subject regressions -> rc 1

    # 1 -- the image is the ROM it claims to be
    if len(image) != ROM_SIZE:
        bad.append(f"{argv[1]} is {len(image)} B, not {ROM_SIZE} "
                   f"($0000-$7FFF) -- nothing below this was measured")
        for e in bad:
            print("FAIL:", e, file=sys.stderr)
        return 2

    # 2 -- the positive control (see the module docstring)
    for addr, want in ANCHORS:
        got = image[addr:addr + len(want)]
        if got != want:
            bad.append(f"{want.decode()} anchor missing at {addr:#06x}: {got!r} "
                       f"-- this image is not a live overflow ROM, and the free-space "
                       f"figures below would be CORRECT for a dead one")

    # 3 -- both labels present (check_reloc.py requires its sym argument, same reason)
    syms = load_syms(argv[2])
    missing = [n for _, n, _, _, _ in PAGES if n not in syms]
    if missing:
        bad.append(f"{argv[2]} defines no {', '.join(missing)} -- the overflow ROM WALL "
                   f"READOUT would print nothing, which is how a wall measurement "
                   f"becomes a hand-carried number again")

    if bad:
        for e in bad:
            print("FAIL:", e, file=sys.stderr)
        return 2

    rows = []
    for title, label, base, top, where in PAGES:
        end = syms[label]
        # 4 -- the label is inside its own page: an overrun puts it past `top`, a
        # swapped pair below `base`.
        if not base <= end <= top:
            regressed.append(
                f"{label} @ {end:#06x} is outside {title} "
                f"({base:#06x}-{top:#06x}) -- the page overran, or the labels are "
                f"swapped. Free space is not a number here")
            continue
        # 5 -- everything from the label to the page end must be pad. This is the
        # only check that can catch a .sym from another build.
        first_bad = next((i for i in range(end, top) if image[i] != PAD), None)
        if first_bad is not None:
            bad.append(
                f"{title}: {label} @ {end:#06x} claims the pad starts there, but "
                f"{argv[1]} has {image[first_bad]:#04x} at {first_bad:#06x} -- "
                f"{argv[2]} and {argv[1]} are NOT from the same build")
            continue
        rows.append((title, label, end, top - end, tail_run(image, base, top), where))

    if regressed:
        for e in regressed:
            print("FAIL:", e, file=sys.stderr)
        return 1
    if bad:
        for e in bad:
            print("FAIL:", e, file=sys.stderr)
        return 2

    print(f"OK: overflow ROM {len(image)} B, {ANCHORS[0][1].decode()!r} @ $0000, "
          f"{ANCHORS[1][1].decode()!r} @ $4000, both wall "
          f"labels inside their page and both pads verified")
    for title, label, end, free, scan, where in rows:
        print(f"    measure: {title} free       = {free} B "
              f"({where}, {label} @ {end:#06x})")
        if free < 256:      # a filling ROM must announce itself (as tools/check_disk_walls.py)
            print(f"⚠️  LOW ROOM: {title} has {free} B free (< 256) -- carve before adding (re-run `make basic-reloc`)")
        # Guarded on `>`, not `!=`: with check 5 neutered, `!=` printed a negative
        # over-report ("-279 B too many") as a confident sentence that reads like
        # a measurement. `scan < free` is impossible for a matched pair, so if it
        # is reached the instrument is broken and must say so.
        if scan > free:
            print(f"             ⚠️ a trailing-$FF scan reads {scan} B here, "
                  f"{scan - free} B too many: the content ends in {scan - free} "
                  f"$FF byte(s). The LABEL is the measurement")
        elif scan < free:
            print(f"FAIL: {title}: trailing-$FF scan reads {scan} B but {label} "
                  f"claims {free} B free. A scan can only ever OVER-report, so "
                  f"this is impossible for a matched pair -- check 5 should have "
                  f"caught it first and did not: THE INSTRUMENT IS BROKEN",
                  file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
