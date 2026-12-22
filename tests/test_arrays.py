# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the variables and the arrays (basic/varfind.asm, basic/files.asm, basic/input.asm, basic/vars.asm).

A model of the table in plain Python runs beside the real routines: random sequences of making a variable,
using an array element, DIM and ERASE, with the subscripts parsed from tokenised text. After every step the
RAM from VARTAB to STREND must equal the model's bytes, and an error must be the model's and change nothing.
The layout is the one measured on a VG-8020 (evidence/vartab_run.out), whose table the live gate
`make vartab-acceptance` compares; this test covers many more shapes, and the limits.
Clean-room: our own routines; no reference ROM is read.
"""
import os
import random
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main, carry  # noqa: E402

ROM, SYM = tp("zb_arrays.rom"), tp("zb_arrays.sym")
BASE, TEXT = 0x9002, 0x8100
NAMES = [(65, 0), (65, 66), (66, 0), (65, 49), (90, 57)]
TYPES = (2, 3, 4, 8)


class Model:
    """The table as lists; bytes() is what RAM must hold."""
    def __init__(self):
        self.vars, self.arys = [], []        # [key, value bytes], [key, sizes, element bytes]

    def bytes(self):
        out = b"".join(bytes([t, b, c]) + v for (b, c, t), v in self.vars)
        return out + b"".join(self.ary(a) for a in self.arys)

    @staticmethod
    def ary(a):
        (b, c, t), sizes, data = a
        body = bytes([len(sizes)]) + b"".join(s.to_bytes(2, "little") for s in reversed(sizes)) + data
        return bytes([t, b, c]) + len(body).to_bytes(2, "little") + body

    def var(self, key):
        """-> (address, error)."""
        if key not in [k for k, _ in self.vars]:
            self.vars.append([key, bytearray(key[2])])
        at = BASE
        for k, v in self.vars:
            if k == key:
                return at
            at += 3 + len(v)

    def element(self, key, subs, dim):
        """-> (address or None, error)."""
        if any(s < 0 for s in subs):
            return None, 5
        found = [a for a in self.arys if a[0] == key]
        if not found:
            sizes = [s + 1 for s in subs] if dim else [11] * len(subs)
            n = key[2]
            for s in reversed(sizes):
                n *= s
                if n > 0xFFFF:
                    return None, 9
            if len(self.bytes()) + 6 + 2 * len(sizes) + n > 0x5000:
                return None, 7
            found = [[key, sizes, bytearray(n)]]
            self.arys.append(found[0])
        elif dim:
            return None, 10
        if dim:
            return None, 0
        _, sizes, _ = found[0]
        if len(sizes) != len(subs) or any(s >= n for s, n in zip(subs, sizes)):
            return None, 9
        place = 0
        for s, n in reversed(list(zip(subs, sizes))):
            place = place * n + s
        at = BASE + sum(3 + len(v) for _, v in self.vars)
        for a in self.arys:
            if a is found[0]:
                return at + 6 + 2 * len(sizes) + place * key[2], 0
            at += len(self.ary(a))


def number(n):
    """A subscript as the tokeniser leaves it."""
    sign, n = (b"\xF2" if n < 0 else b""), abs(n)
    return sign + (bytes([0x11 + n]) if n < 10 else bytes([0x0F, n]) if n < 256
                   else b"\x1C" + n.to_bytes(2, "little"))


def main():
    assemble_main(ROM, SYM)
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    s, fails = m.sym, 0
    m.trap_raise_now()

    def word(a):
        return m.mem[a] | m.mem[a + 1] << 8

    def check(label, ok, detail=""):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {label}{': ' + detail if detail else ''}")

    def step(rng, model):
        """One random operation on both; -> a description of the first difference, or None."""
        key = rng.choice(NAMES) + (rng.choice(TYPES),)
        b, c, t = key
        m.raised = 0
        op = rng.choice(("var", "use", "use", "dim", "erase"))
        if op == "var":
            want, err = model.var(key), 0
            cpu = m.call("var_alloc_or_find", b=b, c=c, a=t)
            got = cpu.hl
            ok = carry(cpu) and m.call("var_find_typed", b=b, c=c, a=t).hl == want
        elif op == "erase":
            hit = [a for a in model.arys if a[0] == key]
            err = 0 if hit else 5
            for a in hit:
                model.arys.remove(a)
            m.call("ary_erase", b=b, c=c, a=t)
            want = got = None
            ok = True
        else:
            subs = [rng.choice((-1, 0, 1, 2, 3, 5, 10, 11)) if rng.random() < .3 else rng.randrange(4)
                    for _ in range(rng.choice((1, 1, 1, 2, 2, 3, 4)))]
            if rng.random() < .05:
                subs[0] = rng.choice((300, 9000, 32767))
            want, err = model.element(key, subs, op == "dim")
            text = b"(" + b",".join(number(x) for x in subs) + b")"
            m.poke(TEXT, text + b"\x00")
            cpu = m.call("ary_parse_call", b=b, c=c, d=t, e=int(op == "dim"), hl=TEXT)
            got = cpu.de if want is not None else None
            ok = err or cpu.hl == TEXT + len(text)
            op += repr(subs)
        if m.raised != err or got != want or not ok:
            return f"{op} {key}: error {m.raised} want {err}, at {got} want {want}"
        ram = bytes(m.mem[BASE:word(s["STREND"])])
        if ram != model.bytes():
            return f"{op} {key}: the table differs"
        if word(s["ARYTAB"]) != BASE + sum(3 + len(v) for _, v in model.vars):
            return f"{op} {key}: ARYTAB"
        # give the stored values content, so a wrong move shows
        if want is not None and rng.random() < .8:
            val = bytes(rng.randrange(1, 256) for _ in range(t))
            at = want + 3 if op == "var" else want
            m.poke(at, val)
            whole = bytearray(model.bytes())
            whole[at - BASE:at - BASE + t] = val
            reload(model, whole)
        return None

    def reload(model, whole):
        """Put the bytes of the whole table back into the model's lists."""
        at = 0
        for v in model.vars:
            v[1][:] = whole[at + 3:at + 3 + len(v[1])]
            at += 3 + len(v[1])
        for a in model.arys:
            head = 6 + 2 * len(a[1])
            a[2][:] = whole[at + head:at + head + len(a[2])]
            at += head + len(a[2])

    for seed in range(12):
        rng, model, bad, errs = random.Random(seed), Model(), None, 0
        m.empty_vars(BASE)
        for n in range(60):
            bad = step(rng, model)
            errs += bool(m.raised)
            if bad:
                break
        check(f"random run {seed}", not bad, bad or f"60 steps, {errs} of them errors, {len(model.vars)} variables, "
              f"{len(model.arys)} arrays, {len(model.bytes())} bytes")

    # the limit: the table may grow to STK_ALLOC_RESERVE under the stack and not one byte further
    m.empty_vars(BASE)
    lo = None
    for end in range(0xF380 - 200, 0xF380):
        m.raised = 0
        m.poke_w(s["VARTAB"], end), m.poke_w(s["ARYTAB"], end), m.poke_w(s["STREND"], end)
        m.call("var_alloc_or_find", b=65, c=0, a=8)
        if m.raised:
            lo = end
            break
    check("no room is Out of memory, and nothing has changed",
          lo and m.raised == 7 and word(s["STREND"]) == word(s["ARYTAB"]) == lo,
          f"refused from {lo:#06x}, {0xF380 - lo} bytes under the caller's stack")

    # a formal of the running FN call hides the variable of the same name and type, and only that one
    m.empty_vars(BASE)
    m.raised = 0
    for t in (4, 8):
        m.call("var_alloc_or_find", b=88, c=0, a=t)
    area = s["FN_PAREA"]
    m.poke(area, bytes([3, 90, 0, 0, 0, 0]) + bytes([8, 88, 0]) + bytes(8))
    m.poke(s["FN_FEND"], (area + 17) & 0xFF)
    hid = m.call("var_find_typed", b=88, c=0, a=8).hl
    own = m.call("var_find_typed", b=88, c=0, a=4).hl
    m.poke(s["FN_FEND"], area & 0xFF)
    after = m.call("var_find_typed", b=88, c=0, a=8).hl
    check("an FN formal hides its own name and type only, while the call runs",
          (hid, own, after) == (area + 6, BASE, BASE + 7), f"{hid:#06x} {own:#06x} {after:#06x}")
    print("ALL PASS -- variables and arrays" if not fails else f"{fails} CASE(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
