# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""MS-BASIC's entries the disk ROM calls, modelled for the disk unit tests (no emulator, no BASIC).

The disk ROM calls MS-BASIC's own entries where a real MS-compatible disk ROM does (the NMS 1200;
todo/open/D-DISKMSENT.md). The disk tests run the disk ROM alone, with nothing in page 0 and nothing
behind CALBAS, so each entry is modelled here by the contract measured on the reference
(evidence/AE_nmscalbas_ref.out):

  direct:  $2F99 MAKINT, $2F08 / $2F10 / $2EF3 the moves by VALTYP, $325C single x BC:DE to a double,
           $3042 to a double, $269A DAC += ARG
  CALBAS:  $46FF unsigned HL to a single, $6627 STRINI, $4253 relink (recorded in m.relinked: BASIC's
           own walk is not this ROM's to test), $6A6D the block of file A, $4AFF FINPRT, $7328 a new line;
           $6AFA opens and $6B24 closes a file, which run the ROM's own H.NULO and H.NTFL parts
  by RET:  $4AFF and then $6EF4, the end of a BLOAD, with BASIC in page 1 through RDPRIM

A CALBAS to any other address fails loudly: a test that needs one installs its own trap (FRMQNT's in
test_hk_dpbload.bload). Floats are MSX BCD: sign | (exponent + 64), then two digits a byte.

Clean-room: the contracts are the black-box measurements cited above; the float layout is the MSX2
Technical Handbook's.
"""

from decimal import Decimal, getcontext

getcontext().prec = 40


CALLF_RET = 0xEEE0      # the word a handler returns to: inside the inter-slot call

def bcd_decode(b):
    if b[0] & 0x7F == 0:
        return Decimal(0)
    digits = "".join(f"{x:02X}" for x in b[1:])
    v = Decimal("0." + digits) * (Decimal(10) ** ((b[0] & 0x7F) - 64))
    return -v if b[0] & 0x80 else v


def bcd_encode(v, nbytes):
    """v as an MSX BCD float of nbytes (4: 6 digits, 8: 14), truncated."""
    if v == 0:
        return bytes(nbytes)
    sign = 0x80 if v < 0 else 0
    v = abs(v)
    s = format(v, "f")
    ip, _, fp = s.partition(".")
    ip = ip.lstrip("0")
    if ip:
        exp, digits = len(ip), ip + fp
    else:
        z = len(fp) - len(fp.lstrip("0"))
        exp, digits = -z, fp.lstrip("0")
    nd = 2 * (nbytes - 1)
    digits = (digits + "0" * nd)[:nd]
    return bytes([sign | (exp + 64)]) + bytes.fromhex(digits)


def install(m):
    s = m.sym
    dac, valtyp, arg = s["FAC"], s["FACTYP"], s["ARG"]
    m.relinked = []

    def vt():
        return m.mem[valtyp]

    def dac_at():
        return dac + 2 if vt() < 4 else dac

    def move(src, dst):
        n = vt()
        m.mem[dst:dst + n] = m.mem[src:src + n]
        m.cpu.hl, m.cpu.de = (dst + n) & 0xFFFF, (src + n) & 0xFFFF
        m.cpu.b, m.cpu.a = 0, m.mem[dst + n - 1]

    def makint(mm):                           # $2F99: DAC+2 := HL, VALTYP := A := 2
        mm.poke_w(dac + 2, mm.cpu.hl)
        mm.mem[valtyp] = 2
        mm.cpu.a = 2

    def movfm(mm):                            # $2F08: (HL) to "DAC"
        move(mm.cpu.hl, dac_at())

    def movmf(mm):                            # $2F10: "DAC" to (HL)
        move(dac_at(), mm.cpu.hl)

    def vmove(mm):                            # $2EF3: (DE) to (HL)
        move(mm.cpu.de, mm.cpu.hl)

    def smul(mm):                             # $325C: DAC (single) x BC:DE (single) -> double
        c = mm.cpu
        op = bytes([c.c, c.b, c.e, c.d]) + bytes(4)
        mm.mem[arg:arg + 8] = op
        r = bcd_decode(bytes(mm.mem[dac:dac + 4])) * bcd_decode(op[:4])
        mm.mem[dac:dac + 8] = bcd_encode(r, 8)
        mm.mem[valtyp] = 8

    def todbl(mm):                            # $3042: DAC+4..7 := 0, VALTYP := A := 8
        mm.mem[dac + 4:dac + 8] = bytes(4)
        mm.mem[valtyp] = 8
        mm.cpu.a = 8

    def dadd(mm):                             # $269A: DAC += ARG, doubles
        r = bcd_decode(bytes(mm.mem[dac:dac + 8])) + bcd_decode(bytes(mm.mem[arg:arg + 8]))
        mm.mem[dac:dac + 8] = bcd_encode(r, 8)

    def word(a):
        return m.mem[a] | m.mem[a + 1] << 8

    def nested(mm, label, frame=False, **regs):
        """A part of the disk ROM called from inside BASIC's entry, on the stack below. The registers come back as they were; an
        error in it ends the call around it too. frame: a channel hook, which drops the words BASIC has pushed."""
        cpu = mm.cpu
        kept = {k: getattr(cpu, k) for k in ("sp", "hl", "de", "bc", "ix", "iy", "a", "f")}
        out = mm.__dict__.setdefault("out", {})
        out.clear()
        if frame:
            sp = cpu.sp - 0x60
            for k, w in enumerate((0xFFFF, 0, 0, 0xEEEE, cpu.bc, cpu.de, cpu.hl)):
                mm.poke_w(sp + 2 * k, w)
            for k, v in regs.items():
                setattr(cpu, k, v)
            cpu.sp = sp
            mm._call_sp0.append(sp + 0x40)
            try:
                mm._call_run(cpu, sp + 0x40, label, 2_000_000)
            finally:
                mm._call_sp0.pop()
        else:
            mm.call(label, keep_sp=True, **regs)
        for k, v in kept.items():
            setattr(cpu, k, v)
        if out:
            mm.abort_call()
        return not out

    def close(mm):                            # file 0: H.GETP, H.NTFL, then the block is free
        block = word(word(s["FILTAB"]))
        if mm.mem[block] and nested(mm, "ms_ntfl", frame=True, hl=block, a=mm.mem[block]):
            mm.mem[block] = 0
        mm.poke_w(s["PTRFIL"], 0)

    def bload_end(mm):                        # $6EF4: A = 0, the text on the stack above NEWSTT
        assert mm.cpu.a == 0
        close(mm)
        mm.out.update(end="stmt", hl=mm.cpu.pop())
        mm.abort_call()

    def finprt(mm):                           # $4AFF: A = 0, no file in use
        mm.cpu.a = 0
        mm.poke_w(s["PTRFIL"], 0)

    def calbas(mm):
        ix = mm.cpu.ix
        if ix == 0x46FF:                      # unsigned HL -> single, VALTYP 4
            mm.mem[dac:dac + 4] = bcd_encode(Decimal(mm.cpu.hl), 4)
            mm.mem[valtyp] = 4
        elif ix == 0x6627:                    # STRINI: A bytes below FRETOP, DSCTMP = [A, body]
            n = mm.cpu.a
            top = (mm.mem[s["FRETOP"]] | mm.mem[s["FRETOP"] + 1] << 8) - n
            mm.poke_w(s["FRETOP"], top)
            body = top + 1                    # the reference's convention: FRETOP one below the body
            mm.mem[s["DSCTMP"]] = n
            mm.poke_w(s["DSCTMP"] + 1, body)
            mm.cpu.de, mm.cpu.hl, mm.cpu.a = body, s["DSCTMP"], n
        elif ix == 0x4253:                    # relink from DE: recorded, not walked
            m.relinked.append(mm.cpu.de)
        elif ix == 0x6A6D:                    # HL = the block of file A, A = its mode, Z: not open
            mm.cpu.hl = word(word(s["FILTAB"]) + 2 * mm.cpu.a)
            mm.cpu.a = mm.mem[mm.cpu.hl]
            mm.cpu.f = mm.cpu.f & ~0x41 | (0 if mm.cpu.a else 0x40)
        elif ix == 0x6AFA:                    # file A opened: D = the device, E = the mode
            assert mm.cpu.a == 0, "only file 0 is opened here"
            block = word(word(s["FILTAB"]))
            nested(mm, "msn_open", hl=block, a=mm.cpu.e, e=mm.cpu.e, b=mm.cpu.d)
        elif ix == 0x6B24:                    # file A closed; A and BC are not kept
            assert mm.cpu.a == 0, "only file 0 is closed here"
            close(mm)
            mm.cpu.a, mm.cpu.bc = 0x55, 0x5555
        elif ix == 0x4AFF:
            finprt(mm)
        elif ix == 0x7328:
            pass
        else:
            raise AssertionError("unmodelled CALBAS %04X" % ix)

    for a, fn in ((0x2F99, makint), (0x2F08, movfm), (0x2F10, movmf), (0x2EF3, vmove),
                  (0x325C, smul), (0x3042, todbl), (0x269A, dadd)):
        m.trap(a, fn)
    m.trap("CALBAS", calbas)
    m.basic_entry = calbas

    def rdprim(mm):                           # RDPRIM: page 1 is BASIC's, and on to what the stack holds
        while (mm.mem[mm.cpu.sp] | mm.mem[mm.cpu.sp + 1] << 8) in in_basic:
            in_basic[mm.cpu.pop()](mm)

    # BASIC's own addresses in page 1. They are answered from here only: at any other time the disk ROM is in page 1, with
    # code of its own at the same addresses.
    in_basic = {0x4AFF: finprt, 0x6EF4: bload_end}
    m.trap(0xF380, rdprim)

    def callf_ret(mm):                        # a handler has returned: the CALLF drops the slots it kept, and returns to the word after
        mm.cpu.pop()                          # them: 0 is the hook's own RET here, else what the disk ROM has put there
        if not mm.mem[mm.cpu.sp] | mm.mem[mm.cpu.sp + 1]:
            mm.cpu.pop()
        rdprim(mm)

    m.trap(CALLF_RET, callf_ret)
