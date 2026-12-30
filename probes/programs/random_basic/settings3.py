# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""settings3 -- settings2.py for the MSX2+ and the turbo R: also SCREEN 10 to 12 and SET SCROLL."""
import settings
import settings2

LINES, LIMIT = 16, 1200
MSX2P = True        # for the MSX2+ and the turbo R


class T(settings2.T):
    modes = (0, 1, 2, 4, 5, 7, 8, 8, 10, 10, 11, 12, 12)
    regs = settings2.T.regs + (26, 27, 28)

    def extra(self):
        if self.r.random() < .35:
            return "SET SCROLL " + self.opt((0, 1, 7, 8, 100, 255, 256, 511, 512, -1), (0, 5, 212, 255, 256), (0, 1, 2), (0, 1, 2))
        return super().extra()


def gen(seed, n=LINES):
    return settings.gen(seed, n, T)
