# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; published BDOS functions are called through $F37D on files the program makes itself. What is printed is the answer, our own
# file block and sums over our own buffer; bytes that no write of ours filled are never read.
"""bdos -- the file calls of MSX-DOS 1 from BASIC in random order, on three file blocks at once: gen(seed, n) -> a BASIC program's text.

`fn:A` is a call and its answer; [extent, S1, S2, count / size / record, R0-R3] the file block's bytes from +12, +16 and +32, printed when they changed; `n s` after a read the bytes and a sum over
them. At the end of a test every file is read whole from the directory and removed.
Left out: a block written over a whole sector of which a part was read or written before. The originals keep the old part in their buffer, and it comes back in the file."""
import random
import re

LINES, LIMIT = 10, 1200
NAMES = ["A       DAT", "AB      DAT", "B1      DAT", "LONGNAMEDAT"]
MASKS = NAMES + ["A???????DAT", "????????DAT", "?1      DAT", "??      DAT", "LONG????DAT", "????????XYZ"]
# C from $D0F0, DE from $D0F2, HL from $D0F4; CALL $F37D; A, HL, DE, BC to $D0F6 on; EI; RET
CALL = "3AF0D0 4F " + "ED 5B F2D0 " + "2AF4D0 CD7DF3 32F6D0 22F8D0 " + "ED 53 FAD0 " + "ED 43 FCD0 " + "FB C9"
FILL = "2100D2 3AF1D0 57 010008 72 14 14 14 23 7D B7 2001 14 0B 78 B1 20F1 C9"      # 2 KB from $D200 on: k, k + 3, ...
SUM = "ED4BF4D0 210000 1100D2 78 B1 2811 D5 54 5D 29 19 D1 1A 13 C5 4F 0600 09 C1 0B 18EB 22F8D0 FB C9"


class Fcb:
    def __init__(self):
        self.name, self.size, self.pos, self.r, self.rec, self.dirty = None, 0, 0, 0, 0, False


class T:
    def __init__(self, r, check):
        self.r, self.check = r, check
        self.f = [Fcb(), Fcb(), Fcb()]
        self.dir = {}                   # name: size, as closed
        self.k = 0
        self.part = False               # a part of a sector is in the buffer

    def free(self, name):
        """no block holds this name with something to write"""
        return not any(f.name == name and f.dirty for f in self.f)

    def drop(self, name, but=None):
        for f in self.f:
            if f.name == name and f is not but:
                f.name = None

    def fill(self):
        self.k = (self.k + self.r.randrange(1, 90)) % 256
        return f"POKE &HD0F1,{self.k}:X=USR1(0)"

    def bits(self, at, value, n):
        return ":".join(f"POKE B+{at + i},{value >> 8 * i & 255}" for i in range(n))

    def step(self):
        out = self.make()
        if self.check and out[0][0] == "B" and "HD1C0" not in out[0]:
            f = self.f[(int(out[0][4:8], 16) - 0xD100) // 64]
            if f.name:
                out = out + [f'IF PEEK(B+16)+256!*PEEK(B+17)<>{f.size} OR (PEEK(B+33)+256!*PEEK(B+34)<>{f.r} AND {f.rec}>0) THEN LPRINT"!!";']
        return out

    def make(self):
        r = self.r
        i = r.randrange(3)
        f = self.f[i]
        b = f"B=&H{0xD100 + 64 * i:X}:D=B:"
        if f.name is None or r.random() < .06 and not f.dirty:
            name = r.choice(NAMES)
            if not self.free(name) or r.random() < .1:
                return self.other()
            fn = 15 if name in self.dir and r.random() < .7 else 22 if r.random() < .9 else 15
            self.drop(name, f)
            new = r.random() < .5
            out = [f'{b}N$="{name}":GOSUB 540:F={fn}:GOSUB 510']
            if fn == 22 or name in self.dir:
                f.name, f.size, f.pos, f.r, f.rec, f.dirty = name, 0 if fn == 22 else self.dir[name], 0, 0, 0, False
                if fn == 22:
                    self.dir[name] = 0
                if new:                     # a program that sets the record size at once
                    f.rec = r.choice([1, 2, 50, 128, 200, 256, 512])
                    out.append(self.bits(14, f.rec, 2))
            else:
                f.name = None
            return out
        k = r.random()
        if k < .1:
            self.dir[f.name] = f.size
            f.dirty = False
            if r.random() < .5:
                f.name = None
            return [f"{b}F=16:GOSUB 510"]
        if k < .18:
            return self.other()
        if k < .26:                         # the place for the calls in sequence
            f.pos = r.choice([0, f.size // 128 * 128, r.randrange(0, f.size + 1) // 128 * 128])
            return [f"{b}POKE B+12,{f.pos // 128 // 128}:POKE B+32,{f.pos // 128 % 128}"]
        if k < .54 or .57 <= k < .72:        # +14 is the high half of the extent there: a record size left in it would put the record far away
            f.rec = 0
            b += "POKE B+14,0:"
            self.part = self.part or not .57 <= k < .6
        if k < .4:
            if f.pos > f.size:
                f.pos = 0
                return [f"{b}POKE B+12,0:POKE B+32,0"]
            f.size, f.pos, f.dirty = max(f.size, f.pos + 128), f.pos + 128, True
            return [f"{b}{self.fill()}:F=21:GOSUB 510"]
        if k < .54:
            n = max(0, min(128, f.size - f.pos))
            out = [f"{b}{self.fill()}:F=20:GOSUB 510:L={n or 2048}:GOSUB 530"]
            f.pos += 128 if n else 0
            return out
        if k < .6:
            f.r = (self.dir[f.name] + 127) // 128 if k < .57 else f.pos // 128      # the size in the directory
            return [f"{b}F={35 if k < .57 else 36}:GOSUB 510"]
        if k < .72:                         # one record at R
            write = k < .66
            f.r = r.randrange(0, f.size // 128 + (1 if write else 2))
            out = [f"{b}{self.bits(33, f.r, 4)}"]
            n = 128 if write else max(0, min(128, f.size - f.r * 128))
            f.pos = f.r * 128
            if write:
                f.size, f.dirty = max(f.size, f.pos + 128), True
                return out + [f"{b}{self.fill()}:F={r.choice([34, 34, 40])}:GOSUB 510"]
            return out + [f"{b}{self.fill()}:F=33:GOSUB 510:L={n or 2048}:GOSUB 530"]
        # blocks of records
        out = []
        if not f.rec or r.random() < .5:
            f.rec = r.choice([1, 2, 3, 50, 128, 200, 256, 512])
            f.r = f.size // f.rec + 1       # chosen anew below
        out.append(b + self.bits(14, f.rec, 2))     # always: with a record size of 0 the call would take 128, and more memory than our buffer
        write = r.random() < .55
        if f.r * f.rec > f.size or r.random() < .4:
            f.r = r.choice([0, f.size // f.rec, r.randrange(0, f.size // f.rec + 1)])
            out.append(b + self.bits(33, f.r, 4))
        most = 2048 // f.rec
        n = r.choice([1, 2, most, r.randrange(1, most + 1), r.randrange(1, most + 1)])
        at = f.r * f.rec
        if write and self.part and (at + n * f.rec) // 512 > (at + 511) // 512:
            f.rec, n = 128, r.randrange(1, 4)
            f.r = r.choice([at // 128, f.size // 512 * 4])
            at = f.r * 128
            n = min(n, (at + 511) // 512 * 4 + 3 - f.r)
            out = [b + self.bits(14, 128, 2), b + self.bits(33, f.r, 4)]
        self.part = self.part or at % 512 > 0 or n * f.rec % 512 > 0 or not write and at + n * f.rec > f.size
        if write:
            if r.random() < .12 and at <= f.size:                   # no records: the size becomes R * the record size
                f.size, f.dirty = at, True
                return out + [f"{b}H=0:F=38:GOSUB 510"]
            f.size, f.r, f.dirty = max(f.size, at + n * f.rec), f.r + n, True
            return out + [f"{b}{self.fill()}:H={n}:F=38:GOSUB 510:LPRINT PEEK(&HD0F8)+256*PEEK(&HD0F9);"]
        got = max(0, min(n * f.rec, f.size - at))
        f.r += (got + f.rec - 1) // f.rec
        return out + [f"{b}{self.fill()}:H={n}:F=39:GOSUB 510:LPRINT PEEK(&HD0F8)+256*PEEK(&HD0F9);:L={got or 2048}:GOSUB 530"]

    def other(self):
        """calls that need no open file, with a block of their own"""
        r = self.r
        k = r.random()
        b = "B=&HD1C0:D=B:"
        if k < .5:
            return [f'{b}N$="{r.choice(MASKS)}":GOSUB 540:F=17:GOSUB 550'] + ["F=18:GOSUB 550"] * r.randrange(0, 4)
        if k < .7:
            name = r.choice(MASKS)
            hit = [x for x in NAMES if all(p in ("?", q) for p, q in zip(name, x))]
            if not all(self.free(x) for x in hit):
                return ["F=25:D=0:GOSUB 500:LPRINT F;A;"]
            for x in hit:
                self.drop(x)
                self.dir.pop(x, None)
            return [f'{b}N$="{name}":GOSUB 540:F=19:GOSUB 500:LPRINT F;":";A;']
        if k < .9:
            old, new = r.sample(NAMES, 2)
            if not self.free(old) or not self.free(new):
                return ["F=27:D=0:E=0:GOSUB 500:LPRINT F;A;PEEK(&HD0F8)+256*PEEK(&HD0F9);PEEK(&HD0FA)+256*PEEK(&HD0FB);PEEK(&HD0FC)+256*PEEK(&HD0FD);"]
            if old in self.dir and new not in self.dir:
                self.drop(old)
                self.dir[new] = self.dir.pop(old)
            return [f'{b}N$="{old}":GOSUB 540:N$="{new}":GOSUB 545:F=23:GOSUB 500:LPRINT F;":";A;']
        return ["F=25:D=0:GOSUB 500:LPRINT F;A;"]


def pokes(line, at, code):
    code = code.replace(" ", "")
    return f'{line} A$="{code}":FOR I=0 TO {len(code) // 2 - 1}:POKE &H{at:X}+I,VAL("&H"+MID$(A$,I*2+1,2)):NEXT'


def unsafe(answers):
    """what the answers of gen(seed, check=True) on ours say against running the seed on an original: a write refused, or a file of another size, or another R, than the generator counts
    with. A gap could then be read, or more memory written than our buffer."""
    text = "\n".join(answers.values())
    return re.findall(r"\b(?:21|34|38|40) : (?!0 )\d+", text) + re.findall(r".{40}!!", text) or ("" if len(answers) == LINES else "not every test ran")


def gen(seed, n=LINES, check=False):
    r = random.Random(seed * 49979687)
    out = ["10 CLEAR 600,&HCFFF:DEFINT A-Z:DIM C(2,14):DEFUSR=&HD000:DEFUSR1=&HD030:DEFUSR2=&HD050", pokes(20, 0xD000, CALL), pokes(21, 0xD030, FILL), pokes(22, 0xD050, SUM),
           '30 DATA "' + '","'.join(NAMES) + '"']
    subs = []
    for i in range(n):
        at = 10000 + 100 * i
        out.append(f'{100 + i} LPRINT"{100 + i}:";:GOSUB 590:GOSUB {at}:GOSUB 560:LPRINT')
        t, body = T(r, check), []
        while len(body) < r.randrange(14, 30):
            body += t.step()
        body += [f"B=&H{0xD100 + 64 * j:X}:D=B:F=16:GOSUB 510" for j, f in enumerate(t.f) if f.dirty]
        subs += [f"{at + k} {x}" for k, x in enumerate(body + ["RETURN"])]
    out.append(f"{100 + n} END")
    out += ["500 POKE &HD0F0,F:POKE &HD0F2,D AND 255:POKE &HD0F3,(D AND &HFF00)\\256 AND 255:POKE &HD0F4,H AND 255:POKE &HD0F5,H\\256:X=USR(0):A=PEEK(&HD0F6):RETURN",
            '510 GOSUB 500:LPRINT F;":";A;:J=(B-&HD100)\\64:K=0:FOR I=0 TO 12:W=J*64+12+I-(I>7)*12:X=PEEK(&HD100+W):IF X<>C(J,I) THEN C(J,I)=X:K=1',
            '512 NEXT:IF K THEN LPRINT"[";:FOR I=0 TO 12:LPRINT C(J,I);:NEXT:LPRINT"]";',
            "514 RETURN",
            "530 POKE &HD0F4,L AND 255:POKE &HD0F5,L\\256:X=USR2(0):LPRINT L;PEEK(&HD0F8)+256!*PEEK(&HD0F9);:RETURN",
            "540 FOR I=0 TO 39:POKE B+I,0:NEXT:FOR I=1 TO 11:POKE B+I,ASC(MID$(N$,I,1)):NEXT:RETURN",
            "545 FOR I=1 TO 11:POKE B+16+I,ASC(MID$(N$,I,1)):NEXT:RETURN",
            '550 GOSUB 500:LPRINT F;":";A;:IF A=0 THEN FOR I=1 TO 12:LPRINT CHR$(PEEK(&HD200+I)-(I=12)*48);:NEXT:LPRINT PEEK(&HD21D)+256!*PEEK(&HD21E);PEEK(&HD21F);',
            "552 RETURN",
            '560 LPRINT"=";:RESTORE 30:FOR Z=1 TO 4:READ N$:B=&HD1C0:D=B:GOSUB 540:F=15:GOSUB 500:IF A THEN 566 ELSE LPRINT N$;PEEK(&HD1D0)+256!*PEEK(&HD1D1);PEEK(&HD1D2);',
            "562 POKE B+14,1:POKE B+15,0:F=39:H=2048:GOSUB 500:L=PEEK(&HD0F8)+256*PEEK(&HD0F9):IF L>0 THEN GOSUB 530:GOTO 562",
            "564 F=16:GOSUB 500",
            '566 NEXT:N$="????????DAT":GOSUB 540:F=19:GOSUB 500:RETURN',
            "590 F=26:D=&HD200:GOSUB 500:FOR J=0 TO 2:FOR I=0 TO 14:C(J,I)=0:NEXT:NEXT:FOR I=0 TO 255:POKE &HD100+I,0:NEXT:RETURN"]
    return "\r\n".join(sorted(out + subs, key=lambda x: int(x.split(" ")[0]))) + "\r\n"
