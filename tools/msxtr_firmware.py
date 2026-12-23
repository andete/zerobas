#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The turbo R staging machine's firmware image, as the turbo R's hardware has it: one ROM chip of 8 KB blocks.

    python3 tools/msxtr_firmware.py MAIN.rom SUB.rom OUT.rom

Blocks 40-43 are the main ROM (slot 0-0) and 56-57 the sub-ROM (slot 3-1, page 0); 58-59 are the ROM behind it in page 1, which is
empty here. In DRAM mode the hardware shows the last 64 KB of RAM in the place of blocks 40-43 and 56-59."""
import sys

SIZE, BLOCK = 0x80000, 0x2000


def main():
    main_rom, sub_rom = (open(p, "rb").read() for p in sys.argv[1:3])
    if len(main_rom) != 4 * BLOCK or len(sub_rom) != 2 * BLOCK:
        sys.exit(f"msxtr_firmware: main ROM {len(main_rom)} bytes, sub-ROM {len(sub_rom)}: want 32768 and 16384")
    image = bytearray(b"\xFF" * SIZE)
    image[40 * BLOCK:44 * BLOCK] = main_rom
    image[56 * BLOCK:58 * BLOCK] = sub_rom
    open(sys.argv[3], "wb").write(image)


if __name__ == "__main__":
    main()
