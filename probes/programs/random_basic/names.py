# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers, on a disk of our own files; recorded are error numbers, lines read and lists of file names.
"""names -- file names of any characters in OPEN, KILL, NAME, COPY, LFILES: gen(seed, n) -> a BASIC program's text. A test makes three files on an empty disk, runs one or two statements
and lists the disk. COPY's target is in capitals (docs/known-differences.md). Accented letters (129 to 185) and a first character 229 stay out: the originals do not agree about them (disk/docs/overview/differences.md, disk/docs/overview/fcb.md)."""
import random

LINES, LIMIT = 30, 900
HIGH = [*range(153, 160), *range(186, 229), *range(230, 256)]


def capitals(s):
    return "".join(x.upper() if x < "\x7f" else x for x in s)


def gen(seed, n=LINES):
    r = random.Random(seed * 32416187)
    c = lambda *a: r.choice(a)  # noqa: E731
    out = ["10 CLEAR 2000:MAXFILES=2:ON ERROR GOTO 900"]

    def word(k, wild):
        s = ""
        for _ in range(k):
            s += r.choice("ABCXYZ019") if r.random() < .75 else r.choice([lambda: chr(r.choice(HIGH)), lambda: r.choice("abz"), lambda: r.choice("!#$%&'()-@^_`{}~"), lambda: r.choice(' +;=<>[]\\|/"' if wild else "-")])()
        return s

    def plain():
        return word(r.randrange(1, 9), False) + c("", "." + word(r.randrange(1, 4), False), "." + word(3, False))

    def odd(files):
        s = r.choice(files) if r.random() < .7 else word(r.randrange(0, 12), True) + c("", ".", "." + word(r.randrange(0, 5), True))
        for _ in range(c(0, 0, 1, 1, 2, 3)):
            k = r.randrange(len(s) + 1)
            s = c(lambda: s[:k] + c("?", "*", " ", ".", "a", "?") + s[k:], lambda: s[:k] + "?" + s[k + 1:], lambda: s[:k] + "*" + s[k + 1:], lambda: s[:k] + "*", lambda: s.lower(), lambda: s + c("  ", ".", "X"),
                  lambda: c("A:", "a:", " ", "@:", "::", "H:", "1:", "AB:", ":") + s)()
        return s

    def q(s):
        return "+".join(["CHR$(34)" if p == '"' else f'"{p}"' for p in [s] if '"' not in p] or [f'"{p}"' if p else '""' for p in [s.replace('"', "'")]])

    for i in range(n):
        b = 100 + 10 * i
        files = list(dict.fromkeys(plain() for _ in range(3)))
        out.append(f"{b} LPRINT\"{b}:\":GOSUB 800:" + ":".join(f"F$={q(f)}:GOSUB 810" for f in files))
        for k in range(1, r.randrange(2, 5)):
            a, z = odd(files), odd(files)
            while capitals(a).replace("A:", "") == capitals(z).replace("A:", ""):
                z = "N" + z
            out.append(f"{b + k} " + c(f"OPEN{q(a)}FOR INPUT AS#1:LINE INPUT#1,X$:LPRINT X$:CLOSE", f"OPEN{q(a)}FOR OUTPUT AS#1:PRINT#1,\"new\":CLOSE", f"OPEN{q(a)}FOR APPEND AS#1:PRINT#1,\"more\":CLOSE", f"KILL{q(a)}", f"KILL{q(a)}",
                                       f"NAME{q(a)}AS{q(z)}", f"NAME{q(a)}AS{q(z)}", f"COPY{q(a)}TO{q(capitals(z))}", f"COPY{q(a)}TO{q(capitals(z))}", f"LFILES{q(a)}", f"LFILES{q(a)}", f"FIELD#1,1AS X$:OPEN{q(a)}AS#1LEN=1:LPRINT LOF(1):CLOSE"))
        out.append(f"{b + 9} LFILES:LPRINT")
    out += [f"{100 + 10 * n} END", '800 CLOSE:KILL"*.*":RETURN', '810 OPEN F$FOR OUTPUT AS#1:PRINT#1,F$:CLOSE:RETURN', '900 LPRINT"E";ERR;:CLOSE:RESUME NEXT']
    return "\r\n".join(sorted(out, key=lambda x: int(x.split(" ")[0]))) + "\r\n"
