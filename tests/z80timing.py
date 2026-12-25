# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long a Z80 instruction takes, for the tests that count a routine's time.

CLEAN-ROOM: from the Zilog Z80 CPU User Manual."""


# Own table (Zilog Z80 CPU User Manual timings). Conditional instructions are
# scored from where the PC went. M1 cycles are counted too: an MSX inserts one
# wait state per M1, so `t + m1` is the MSX figure.
_BASE = [
    4, 10, 7, 6, 4, 4, 7, 4, 4, 11, 7, 6, 4, 4, 7, 4,
    8, 10, 7, 6, 4, 4, 7, 4, 12, 11, 7, 6, 4, 4, 7, 4,
    7, 10, 16, 6, 4, 4, 7, 4, 7, 11, 16, 6, 4, 4, 7, 4,
    7, 10, 13, 6, 11, 11, 10, 4, 7, 11, 13, 6, 4, 4, 7, 4,
] + [0] * 128 + [
    5, 10, 10, 10, 10, 11, 7, 11, 5, 10, 10, 0, 10, 17, 7, 11,
    5, 10, 10, 11, 10, 11, 7, 11, 5, 4, 10, 11, 10, 0, 7, 11,
    5, 10, 10, 19, 10, 11, 7, 11, 5, 4, 10, 4, 10, 0, 7, 11,
    5, 10, 10, 4, 10, 11, 7, 11, 5, 6, 10, 4, 10, 0, 7, 11,
]
for _op in range(0x40, 0xC0):
    _BASE[_op] = 7 if (_op & 7) == 6 or (0x70 <= _op <= 0x77 and _op != 0x76) else 4
_JR_CC = {0x20, 0x28, 0x30, 0x38}
_RET_CC = {0xC0, 0xC8, 0xD0, 0xD8, 0xE0, 0xE8, 0xF0, 0xF8}
_CALL_CC = {0xC4, 0xCC, 0xD4, 0xDC, 0xE4, 0xEC, 0xF4, 0xFC}
_IX_FIXED = {0x21: 14, 0x22: 20, 0x2A: 20, 0x23: 10, 0x2B: 10, 0x09: 15,
             0x19: 15, 0x29: 15, 0x39: 15, 0x34: 23, 0x35: 23, 0x36: 19,
             0xE1: 14, 0xE5: 15, 0xE3: 23, 0xE9: 8, 0xF9: 10}


def timing(mem, pc, new_pc):
    """(T-states, M1 cycles) of the instruction at pc, given where it went."""
    op = mem[pc]
    if op == 0xCB:
        op2 = mem[(pc + 1) & 0xFFFF]
        if (op2 & 7) == 6:
            return (12 if 0x40 <= op2 <= 0x7F else 15), 2
        return 8, 2
    if op == 0xED:
        op2 = mem[(pc + 1) & 0xFFFF]
        if 0x40 <= op2 <= 0x7F:
            k = op2 & 7
            if k == 7:
                return (18 if op2 in (0x67, 0x6F) else 9), 2
            return (12, 12, 15, 20, 8, 14, 8)[k], 2
        if op2 in (0xA0, 0xA1, 0xA2, 0xA3, 0xA8, 0xA9, 0xAA, 0xAB):
            return 16, 2
        if op2 in (0xB0, 0xB1, 0xB2, 0xB3, 0xB8, 0xB9, 0xBA, 0xBB):
            return (21 if new_pc == pc else 16), 2
        return 8, 2
    if op in (0xDD, 0xFD):
        op2 = mem[(pc + 1) & 0xFFFF]
        if op2 == 0xCB:
            op4 = mem[(pc + 3) & 0xFFFF]
            return (20 if 0x40 <= op4 <= 0x7F else 23), 2
        if op2 in _IX_FIXED:
            return _IX_FIXED[op2], 2
        if 0x40 <= op2 <= 0xBF and op2 != 0x76 and (
                (op2 & 7) == 6 or (0x70 <= op2 <= 0x77)):
            return 19, 2
        return _BASE[op2] + 4, 2
    if op in _JR_CC:
        return (12 if new_pc != (pc + 2) & 0xFFFF else 7), 1
    if op == 0x10:
        return (13 if new_pc != (pc + 2) & 0xFFFF else 8), 1
    if op in _RET_CC:
        return (11 if new_pc != (pc + 1) & 0xFFFF else 5), 1
    if op in _CALL_CC:
        return (17 if new_pc != (pc + 3) & 0xFFFF else 10), 1
    return _BASE[op], 1


class VDP:
    """The TMS9918 port pair, as far as a VRAM read/write path uses it: the
    two-write address latch (2nd byte bit 6 = write mode, bit 7 = register),
    the read-ahead buffer (filled at address-set-for-read and after each data
    read), auto-increment, and a status read resetting the latch."""

    def __init__(self, vram):
        self.v, self.latch, self.first, self.addr, self.buf = vram, 0, True, 0, 0

    def out(self, port, val):
        port &= 0xFF
        if port == VDP_ADDR:
            if self.first:
                self.latch, self.first = val, False
                return
            self.first = True
            if val & 0x80:
                return                                  # register write: ignored
            self.addr = ((val & 0x3F) << 8) | self.latch
            if not val & 0x40:                          # read setup: pre-fetch
                self.buf = self.v[self.addr]
                self.addr = (self.addr + 1) & 0x3FFF
        elif port == VDP_DATA:
            self.first = True
            self.v[self.addr] = val
            self.buf = val
            self.addr = (self.addr + 1) & 0x3FFF

    def inp(self, port):
        port &= 0xFF
        self.first = True
        if port == VDP_DATA:
            r = self.buf
            self.buf = self.v[self.addr]
            self.addr = (self.addr + 1) & 0x3FFF
            return r
        return 0x00                                     # status
