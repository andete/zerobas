# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""MS-BASIC's entries the disk ROM calls, modelled for the disk unit tests (no emulator, no BASIC).

The disk ROM calls MS-BASIC's own entries where a real MS-compatible disk ROM does (the NMS 1200;
todo/open/D-DISKMSENT.md). The disk tests run the disk ROM alone, with nothing in page 0 and nothing
behind CALBAS, so each entry is modelled here by the contract measured on the reference
(scratchpad/AE_nmscalbas_ref.out):

  direct:  $2F99 MAKINT, $2F08 / $2F10 / $2EF3 the moves by VALTYP, $325C single x BC:DE to a double,
           $3042 to a double, $269A DAC += ARG
  CALBAS:  $46FF unsigned HL to a single, $6627 STRINI, $4253 relink (recorded in m.relinked: BASIC's
           own walk is not this ROM's to test)

A CALBAS to any other address fails loudly: a test that needs one installs its own trap (FRMQNT's in
test_hk_dpbload.bload). Floats are MSX BCD: sign | (exponent + 64), then two digits a byte.

Clean-room: the contracts are the black-box measurements cited above; the float layout is the MSX2
Technical Handbook's.
"""

from decimal import Decimal, getcontext

getcontext().prec = 40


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
        else:
            raise AssertionError("unmodelled CALBAS %04X" % ix)

    for a, fn in ((0x2F99, makint), (0x2F08, movfm), (0x2F10, movmf), (0x2EF3, vmove),
                  (0x325C, smul), (0x3042, todbl), (0x269A, dadd)):
        m.trap(a, fn)
    m.trap("CALBAS", calbas)
