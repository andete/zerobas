"""A 720 KB .dsk as a DMK image (double density, 80 tracks, 2 sides, 9 sectors of 512 B), with optional faults.

DMK: a 16-byte header (write protect, tracks, track length LE, flags: bit 4 single-sided), then per track (side 0 and
side 1 of each cylinder in turn) a 128-byte table of IDAM pointers (offset of the ID's $FE from the track start,
bit 15 = double density) and the track's decoded MFM bytes. CRCs are CRC-CCITT (init $FFFF) from the three $A1s on.

fault: {(cyl, side, sector): kind} -- "crc" (the data CRC wrong), "nf" (the sector's ID renumbered to 15: not found),
"cyl" (the ID's cylinder byte + 1: the head finds IDs of another track).
Our own format writer, from the published DMK layout and the WD2793's documented MFM track format.
"""
TRACK = 6250


def crc16(data, crc=0xFFFF):
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def track(cyl, side, sectors, fault):
    t = bytearray(b"\x4e" * 80 + b"\x00" * 12 + b"\xc2\xc2\xc2\xfc" + b"\x4e" * 50)
    idams = []
    for r in range(1, 10):
        f = fault.get((cyl, side, r))
        c, rr = (cyl + 1 if f == "cyl" else cyl), (15 if f == "nf" else r)
        t += b"\x00" * 12
        idams.append(len(t) + 3)
        idf = bytes([0xA1, 0xA1, 0xA1, 0xFE, c, side, rr, 2])
        t += idf + crc16(idf).to_bytes(2, "big") + b"\x4e" * 22 + b"\x00" * 12
        dat = bytes([0xA1, 0xA1, 0xA1, 0xFB]) + sectors[r - 1]
        crc = crc16(dat) ^ (0x5A5A if f == "crc" else 0)
        t += dat + crc.to_bytes(2, "big") + b"\x4e" * 84
    assert len(t) <= TRACK
    t += b"\x4e" * (TRACK - len(t))
    table = bytearray(128)
    for i, off in enumerate(idams):
        table[2 * i:2 * i + 2] = ((off + 128) | 0x8000).to_bytes(2, "little")
    return bytes(table) + bytes(t)


def dsk_to_dmk(dsk, fault=None, cyls=80, sides=2):
    fault = fault or {}
    out = bytearray([0x00, cyls]) + (TRACK + 128).to_bytes(2, "little") + bytes([0 if sides == 2 else 0x10]) + bytes(11)
    for c in range(cyls):
        for s in range(sides):
            base = (c * sides + s) * 9 * 512
            out += track(c, s, [dsk[base + i * 512: base + (i + 1) * 512] for i in range(9)], fault)
    return bytes(out)
