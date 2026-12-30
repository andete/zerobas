# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""tables2 -- tables.py for the MSX2s: the tables of SCREEN 0 to 8, WIDTH to 80, SET."""
import settings2
import tables

LINES, LIMIT = 16, 1200
MSX2 = True        # not for the MSX1s


class T(tables.T, settings2.T):
    modes, widths, bases, regs = settings2.T.modes, settings2.T.widths, settings2.T.bases, settings2.T.regs

    def step(self, n):
        return tables.STEP[n] if n < 20 else self.c(1024, 2048, 8192, 512)


def gen(seed, n=LINES):
    return tables.gen(seed, n, T)
