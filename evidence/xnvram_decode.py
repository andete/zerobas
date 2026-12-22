#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xnvram.asm (the sub-ROM's NRDVRM and NWRVRM) or xnvmain.asm (the main ROM's): per entry, mode
and ACPAGE the 17-bit VRAM address the byte went to or came from, for HL $0000, $1234, $C123 and $FFFF; then the writes' A and F, what changed
and the interrupt state, as sets over the entry's cases.
    python3 evidence/xnvram_decode.py RUNFILE [--side ref|ours]"""
import re
import sys

ENTRIES = ["NRDVRM", "NWRVRM"]
MODES = ["0/40", "0/80", "1", "2", "3", "4", "5", "6", "7", "8"]
PAGES = [0, 1, 2, 3, 5, 0xFF]


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1)) + bytes(0x3000)       # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        k = 0
        for e, name in enumerate(ENTRIES):
            step = 1 if e % 2 else 2                        # the VDP's address is past the byte: a read has fetched ahead
            seen = set()
            for mode in MODES:
                for page in PAGES:
                    out = []
                    for _ in range(4):
                        r = b[3 + 8 * k: 11 + 8 * k]
                        k += 1
                        low = (r[1] | r[2] << 8) - step
                        bank = r[0]
                        if low < 0 and mode in "45678" or low < 0 and mode == "0/80":
                            bank -= 1                       # past 16 KB the VDP counts R#14 up in these modes
                        out.append(f"{((bank & 7) << 14 | low & 0x3FFF):05X}")
                        seen.add(f"A={r[3]:02X} F={r[4]:02X} chg={r[5] & 7} IFF={r[5] >> 7} copy={r[6]:02X}")
                    print(f"  {name} SCREEN {mode} ACPAGE {page:02X}: {' '.join(out)}")
            print(f"  {name}: {'; '.join(sorted(seen))}")


if __name__ == "__main__":
    main()
