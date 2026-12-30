# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""trapped -- ON KEY, STOP, SPRITE, STRIG and INTERVAL GOSUB, several due at once, with ON, OFF and STOP anywhere: gen(seed, n) -> a BASIC program's text.

No key is pressed and no time passes: ERROR 200 makes the events. Its handler does for each letter of E$ what the interrupt does when it sees the event:
in the published table TRPTBL ($FC4C) it sets the event's bit where the trap is on, and it counts it in ONGSBF ($FBD8). No trap is served inside that handler,
so all of them are due at its RESUME NEXT. A is KEY(1), K is STOP, L SPRITE, M STRIG(0), R INTERVAL. The handlers have several statements, so that one
trap interrupts another's; they switch traps on and off, make new events, raise errors, and end with RETURN, RETURN with a line, or GOTO.
"""
import layout

LINES, LIMIT = 15, 300
TRAPS = [("KEY(1)", 0), ("KEY(2)", 1), ("KEY(3)", 2), ("STOP ", 10), ("SPRITE ", 11), ("STRIG(0)", 12), ("STRIG(1)", 13), ("INTERVAL ", 17)]


class T:
    def __init__(s, r, at, after):
        s.r, s.at, s.after, s.k = r, at, after, 0
        s.used = r.sample(TRAPS, r.randrange(1, 6))

    def c(s, *a):
        return s.r.choice(a)

    def mark(s):
        s.k += 1
        return f'N=N+1:IF N>40 THEN 9001 ELSE LPRINT"{chr(96 + s.k) if s.k < 27 else chr(38 + s.k) if s.k < 53 else "?"}";'

    def events(s):
        got = "".join(chr(65 + n) for _, n in s.r.sample(s.used, s.r.randrange(1, len(s.used) + 1)))
        return f'E$="{got}":ERROR 200'

    def on(s):
        """ON ... GOSUB for the kinds in use; # is the line of a handler"""
        out = []
        for word, args in (("KEY", 3), ("STOP", 1), ("SPRITE", 1), ("STRIG", 2), ("INTERVAL", 1)):
            if any(name.startswith(word) for name, _ in s.used):
                out.append(f"ON {word}{'=30000' if word == 'INTERVAL' else ''} GOSUB " + ",".join("#" if args == 1 or s.r.random() < .9 else "" for _ in range(args)).rstrip(","))
        return [x if x[-1] == "#" else x + " #" for x in out]

    def switch(s, *words):
        return s.r.choice(s.used)[0] + s.c(*words)

    def state(s):
        return f"LPRINT PEEK(&H{0xFC4C + 3 * s.r.choice(s.used)[1]:X});PEEK(&HFBD8);"

    def simple(s):
        k = s.r.randrange(20)
        if k < 8:
            return s.mark()
        if k < 11:
            return s.events()
        if k < 15:
            return s.switch("ON", "ON", "OFF", "STOP")
        if k == 15:
            return s.c(*s.on())
        if k == 16:
            return s.state()
        return s.c("ERROR 99", "FOR I=1 TO 2:" + s.mark() + ":NEXT", "GOSUB 8900", "X=X+1:LPRINT X;", "IF N>9 THEN LPRINT\"t\"; ELSE LPRINT\"f\";", "REM", ":")

    def lines(s):
        r = s.r
        head = [f"CLEAR 300:ON ERROR GOTO 9000:N=0:X=0:W%={s.after - 100}", ":".join(s.on())]
        if r.random() < .9:
            head.append(":".join(name + s.c("ON", "ON", "ON", "STOP") for name, _ in s.used))
        body = [":".join(s.simple() for _ in range(r.randrange(1, 5))) for _ in range(r.randrange(3, 8))]
        body.insert(r.randrange(len(body)), s.events() + ":" + s.mark() + ":" + s.mark())
        out = head + body + [":".join(name + "OFF" for name, _ in s.used) + ":" + s.mark(), f"GOTO {s.after}"]
        main, subs = len(out), []
        for _ in range(5):
            subs.append(s.at + len(out))
            out.append(":".join([s.mark(), *(s.simple() for _ in range(r.randrange(0, 4))), s.mark()]))
            if r.random() < .4:
                out.append(":".join(s.simple() for _ in range(r.randrange(1, 4))))
            out.append(s.c("RETURN", "RETURN", "RETURN", "RETURN", s.mark() + ":RETURN", f"RETURN {s.at + r.randrange(3, main)}", f"GOTO {s.at + main - 2}"))
        done = []
        for i, x in enumerate(out):
            while "#" in x:
                x = x.replace("#", str(r.choice(subs)), 1)
            done.append((s.at + i, x))
        return done


TAIL = ['8900 LPRINT"s";:LPRINT"u";:RETURN',
        '9000 IF ERR=200 THEN 9010 ELSE N=N+1:LPRINT"E";ERR;ERL;:IF N<40 THEN RESUME NEXT ELSE RESUME 9001',
        "9010 FOR Z%=1 TO LEN(E$):A%=3*ASC(MID$(E$,Z%))-195:U%=PEEK(&HFC4C+A%):IF (U% AND 5)<>1 THEN 9012",
        "9011 POKE &HFC4C+A%,U% OR 4:IF U%=1 THEN POKE &HFBD8,PEEK(&HFBD8)+1",
        "9012 NEXT:RESUME NEXT"]


def gen(seed, n=LINES):
    return layout.program(seed, n, lambda *a: T(*a).lines(), ["9 GOTO 100"], TAIL + [layout.stop(n)], 23)


if __name__ == "__main__":
    print(gen(1, 5).replace("\r", ""))
