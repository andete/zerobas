# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""settings2 -- settings.py for the MSX2s: modes to 8, WIDTH to 80, SCREEN's interlace, SET, COLOR= and the bytes SET leaves in the clock chip."""
import settings

LINES, LIMIT = 16, 1200
MSX2 = True        # not for the MSX1s


class T(settings.T):
    modes = (0, 0, 1, 2, 3, 4, 5, 6, 7, 8)
    widths = (40, 39, 80, 80, 41, 79, 32, 20, 1, 0, 81, 255)
    bases, regs = 39, tuple(range(8)) + tuple(range(9, 21)) + (24,)

    def screen(self):
        return "SCREEN " + self.opt(self.modes * 3 + (9, -1), (0, 1, 2, 3, 4), (0, 1, 1, 5), (1, 2, 3, 0), (0, 1, 7), (0, 1, 2, 3, 4))

    def extra(self):
        k = self.r.randrange(12)
        if k < 3:
            return "SET ADJUST(%d,%d)" % (self.c(0, 7, -7, 3, -2, 8, -8), self.c(0, 7, -7, 8, -8, 9))
        if k == 3:
            return "SET BEEP " + self.opt((1, 2, 3, 4, 0, 5), (1, 2, 3, 4, 5))
        if k == 4:
            return "SET TITLE " + self.opt(('"ab"', '"zerobas"', '""', '"abcdefghi"'), (1, 2, 3, 4, 5))
        if k in (5, 6):
            return "SET SCREEN"
        if k < 9:
            return "SET PAGE " + self.opt((0, 1, 2, 3, 4), (0, 1, 2, 3, 4))
        if k == 9:
            return self.c("COLOR=NEW", "COLOR=RESTORE", "COLOR=(1,2,3,4)", "COLOR=(16,0,0,0)", "COLOR")
        return "VDP(%d)=%d" % (self.c(19, 24, 14), self.c(0, 16, 3))

    def tail(self):
        return ["820 LPRINT\"P\";PEEK(&HFAF5);PEEK(&HFAF6);PEEK(&HFB02);\"K\";:N=INP(&HB5)",
                "822 FOR K=2 TO 3:OUT &HB4,13:Q=INP(&HB5)AND 15:OUT &HB5,(Q AND 12)OR K:FOR I=1 TO 10:OUT &HB4,I:LPRINT INP(&HB5)AND 15;:NEXT:OUT &HB4,13:OUT &HB5,Q:NEXT"]

    def statement(self):
        return self.extra() if self.r.random() < .25 else super().statement()


def gen(seed, n=LINES):
    return settings.gen(seed, n, T)
