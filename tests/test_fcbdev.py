# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the MSX-DOS device names (CON, AUX, NUL, LST, PRN) in FCB calls, no emulator.

The rows are the CF-3300's, read as a black box (evidence/DEVNX_run1.out, evidence/DEVNX2_run1.out):
FOPEN and FMAKE of a device name open it whatever the extension, with no disk access and no file made:
A 0, +20..21 the date, +24 $F8 + the device, +25 $2B, the rest of +14..31 zero. A record write to a
device FCB answers A 0 (WRBLK: HL = the count); CON prints the DTA up to a ^Z. FCLOSE answers 0 with
no disk access, also after CON's read cleared +24's $40 ($BF).

Every disk door (mount, find, the sector driver, the directory write-back) is trapped: a device row
that reaches one fails. A file name goes on to them as before.
"""

import os
import subprocess
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine  # noqa: E402

DISK_BASE = 0x4000
ROM = tp("zb_fcbdev_ut.rom")
SYM = tp("zb_fcbdev_ut.sym")
FCB = 0xC000
DTA = 0x9000
DATE = 0x5A21
DIR_LAST_SEED = 0x2B                   # the carried directory index a device open copies to +25 (DLOC)
DEVICES = {"CON": 0xFF, "AUX": 0xFE, "NUL": 0xFD, "LST": 0xFC, "PRN": 0xFB}
DISK_DOORS = ("fat_mount", "mnt_find", "mnt_if", "dskio", "read_sector", "write_sector",
              "cr_chkdir_f", "fat_dir_create", "wrblk_fcbstate", "rrnd_position")


def build():
    src = os.path.join(ROOT, "disk", "disk.asm")
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", src, ROM, SYM],
                   check=True, capture_output=True)


def fcb_bytes(name, ext="   ", drive=0, fill=0x55):
    body = bytes([drive]) + name.ljust(8).encode() + ext.encode()
    return body + bytes([fill]) * (37 - len(body))


class Run:
    def __init__(self):
        self.m = Machine(ROM, SYM, rom_base=DISK_BASE)
        self.disk = []
        self.out = []
        for door in DISK_DOORS:
            if door in self.m.sym:
                self.m.trap(door, self._door(door))
        self.m.trap("date_fat_word", self._date)
        self.m.trap("conout_body", lambda mm: self.out.append(mm.cpu.e))
        self.m.trap("conout_echo", lambda mm: self.out.append(mm.cpu.e))  # an echo: the same screen
        self.prn = []
        self.m.trap("lstout_body", lambda mm: self.prn.append(mm.cpu.e))
        self.m.poke_w(self.m.sym["DOS_DTAPTR"], DTA)
        self.m.poke(self.m.sym["DIR_LAST"], DIR_LAST_SEED)

    def _door(self, name):
        def hit(mm):
            self.disk.append(name)
            mm.abort_call()
        return hit

    @staticmethod
    def _date(mm):
        mm.cpu.de = DATE

    def fcb(self, data):
        self.m.poke(FCB, data)

    def call(self, entry, **regs):
        self.m.call(entry, de=FCB, **regs)
        return self.m.cpu

    def text(self):
        return bytes(self.out).decode("latin-1")


def run():
    build()
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    # FOPEN / FMAKE of each device, with and without an extension and a drive
    for entry in ("fopen_fill_body", "bdos_create_body"):
        for dev, code in DEVICES.items():
            for ext, drive in (("   ", 0), ("TXT", 2)):
                r = Run()
                r.fcb(fcb_bytes(dev, ext, drive))
                cpu = r.call(entry, hl=0x1234)
                f = r.m.peek(FCB, 37)
                want = bytes(6) + (DATE).to_bytes(2, "little") + bytes(2) + bytes([code, DIR_LAST_SEED]) + bytes(6)
                ok = (cpu.a == 0 and not r.disk and f[14:32] == want
                      and f[1:12] == (dev.ljust(8) + ext).encode())
                check(ok, f"{entry} {dev}.{ext.strip() or '-'} drive {drive}: A {cpu.a:02X}, disk {r.disk}, "
                          f"+14..31 {f[14:32].hex()}")
                if entry == "fopen_fill_body":
                    check(cpu.hl == 0, f"  HL 0: {cpu.hl:04X}")

    # names that are not devices go on to the disk
    for name in ("CONX", "CO", "NULL", "PRNT"):
        for entry in ("fopen_fill_body", "bdos_create_body"):
            r = Run()
            r.fcb(fcb_bytes(name))
            r.call(entry)
            check(bool(r.disk), f"{entry} {name}: a file name reaches the disk ({r.disk})")

    # writes to CON print up to the ^Z, PRN sends the same to the printer, NUL takes the data. A record write
    # sends 128 bytes and answers HL 0; WRBLK sends count x the record size (0 is 128, written back to +14; a
    # product of 0 is 65536) and answers the count. The record fields move as a file's: WRSEQ CR + 1 (127
    # rolls into EX), WRRND / WRZER CR / EX from RR and +14 := 0, WRBLK RR += the count (evidence/DEVREC_fcb.out).
    text = b"HI there\x1aXYZ" + bytes(128)
    for code, dev in ((0xFF, "CON"), (0xBF, "CON after ^Z"), (0xFD, "NUL"), (0xFB, "PRN")):
        for entry, count, rs in (("wrblk_body", 5, 1), ("wrblk_body", 3, 2), ("wrblk_body", 40, 1),
                                 ("wrblk_body", 1, 0), ("wrblk_body", 0, 5), ("wrblk_body", 0x3000, 0x18),
                                 ("wrseq_body", None, 5), ("wrrnd_body", None, 5), ("wrz_ent", None, 5)):
            r = Run()
            f = bytearray(fcb_bytes("X"))
            f[24] = code
            f[12] = 0x02                            # EX 2
            f[14:16] = rs.to_bytes(2, "little")
            f[32] = 0x7F                            # CR 127
            f[33:36] = bytes([0x85, 0x01, 0x00])    # RR $185
            r.fcb(bytes(f))
            r.m.poke(DTA, text)
            regs = {"hl": count} if count is not None else {}
            cpu = r.call(entry, **regs)
            g = r.m.peek(FCB, 37)
            if count is None:
                n, want_hl = 128, 0
            else:
                n, want_hl = (count * (rs or 128)) & 0xFFFF or 0x10000, count
            sent = text[:min(n, text.index(0x1A))].decode()
            want_out = sent if code in (0xFF, 0xBF) else ""
            want_prn = sent if code == 0xFB else ""
            if entry == "wrseq_body":
                want_f = (0x03, rs, 0x00, 0x000185)         # R = 2 * 128 + 127, + 1
            elif entry == "wrblk_body":
                want_f = (0x02, rs or 128, 0x7F, (0x185 + count) & 0xFFFFFF)
            else:
                want_f = (0x03, rs & 0xFF00, 0x05, 0x000185)  # RR $185: EX 3, CR 5
            got_f = (g[12], g[14] | g[15] << 8, g[32], g[33] | g[34] << 8 | g[35] << 16)
            prn = bytes(r.prn).decode("latin-1")
            ok = (cpu.a == 0 and not r.disk and r.text() == want_out and prn == want_prn and cpu.hl == want_hl
                  and got_f == want_f)
            check(ok, f"{entry} {dev} count {count} size {rs}: A {cpu.a:02X} HL {cpu.hl:04X}, printed "
                      f"{r.text()!r}, printer {prn!r}, EX/RS/CR/RR {[hex(v) for v in got_f]}, disk {r.disk}")

    # a file FCB still goes to the disk
    for entry in ("wrblk_body", "wrseq_body", "wrrnd_body"):
        r = Run()
        f = bytearray(fcb_bytes("FILE", "TXT"))
        f[24] = 0x40
        r.fcb(bytes(f))
        r.call(entry, hl=1)
        check(bool(r.disk) and not r.out, f"{entry} on a file: reaches the disk ({r.disk})")

    # FCLOSE: a device answers 0 with no disk access; a written file is written back
    for code in (0xFF, 0xBF, 0xFD, 0x40):
        r = Run()
        f = bytearray(fcb_bytes("CON"))
        f[24] = code
        r.fcb(bytes(f))
        cpu = r.call("bdos_close")
        check(cpu.a == 0 and not r.disk, f"bdos_close +24 {code:02X}: A {cpu.a:02X}, disk {r.disk}")
    r = Run()
    f = bytearray(fcb_bytes("FILE"))
    f[24] = 0x00
    r.fcb(bytes(f))
    r.call("bdos_close")
    check(r.disk == ["cr_chkdir_f"], f"bdos_close of a written file writes its entry ({r.disk})")

    # RDBLK from CON: whole typed lines, each delivered with CR LF, until the count; a ^Z first on a line is
    # the last byte (counted) and clears +24's $40; then CON is at its end. DEVNX2's row: 10 asked, "AB" and
    # "^Z" typed -> A 1, HL 5, 41 42 0D 0A 1A.
    def con_read(lines, count, rs=1, code=0xFF, again=False):
        r = Run()
        f = bytearray(fcb_bytes("CON"))
        f[24] = code
        f[14:16] = rs.to_bytes(2, "little")
        f[33:36] = bytes(3)
        r.fcb(bytes(f))
        r.m.poke(DTA, bytes([0xEE]) * 64)
        mbuf = r.m.sym["FAT_MBUF"]
        typed = list(lines)
        maxes = []

        def line(mm):
            maxes.append(mm.mem[mbuf])
            t = typed.pop(0).encode("latin-1") if typed else None
            if t is None:
                r.disk.append("no more keys")
                mm.abort_call()
                return
            mm.mem[mbuf + 1] = len(t)
            mm.mem[mbuf + 2:mbuf + 2 + len(t)] = t
            mm.mem[mbuf + 2 + len(t)] = 0x0D
        r.m.trap("conin_line_body", line)
        cpu = r.call("k47b2_body", hl=count)
        res = [(cpu.a, cpu.hl, r.m.peek(DTA, 12), r.m.peek(FCB + 24, 1)[0], r.m.peek(FCB + 33, 3))]
        if again:
            cpu = r.call("k47b2_body", hl=count)
            res.append((cpu.a, cpu.hl))
        return r, res, maxes

    for lines, count, want_a, want_dta in (
            (["AB", "\x1a"], 10, 1, b"AB\r\n\x1a"),
            (["AB", "CD", "\x1a"], 20, 1, b"AB\r\nCD\r\n\x1a"),
            (["A\x1aB", "\x1a"], 10, 1, b"A\x1aB\r\n\x1a"),
            (["ABCD"], 3, 0, b"ABC"),
            (["AB"], 4, 0, b"AB\r\n"),
            (["\x1a"], 10, 1, b"\x1a")):
        r, res, maxes = con_read(lines, count, again=(want_a == 1))
        a, hl, dta, b24, rr = res[0]
        n = len(want_dta)
        ok = (a == want_a and hl == n and dta[:n] == want_dta and dta[n] == 0xEE and not r.disk
              and rr == n.to_bytes(3, "little") and b24 == (0xBF if want_a else 0xFF)
              and all(x == 125 for x in maxes))
        check(ok, f"RDBLK CON {lines!r} count {count}: A {a:02X} HL {hl} DTA {dta[:n + 1].hex()} +24 {b24:02X} "
                  f"RR {rr.hex()} max {maxes} {r.disk}")
        lfs = want_dta.count(b"\n") + (want_a == 1)
        check(r.text() == "\n" * lfs,
              f"  an LF echoed for each LF delivered and after the ^Z line, none for a read that stops at the CR: "
              f"{r.text()!r}")
        if want_a == 1:
            check(res[1] == (1, 0), f"  the next CON read is at its end: A {res[1][0]:02X} HL {res[1][1]}")
    for code in (0xFD, 0xBF, 0xFB):
        r, res, maxes = con_read(["AB"], 3, code=code)
        a, hl, dta, b24, rr = res[0]
        check(a == 1 and hl == 0 and not maxes and not r.disk and dta[0] == 0xEE,
              f"RDBLK +24 {code:02X}: at its end, nothing read: A {a:02X} HL {hl} lines {len(maxes)} {r.disk}")

    # SFIRST finds a device name (DEVNX3, evidence/DEVNX3_run1.out): A 0, the DTA = 01, the name with a blank
    # extension, +13 the device code, +25..26 the date, the rest 0; the search FCB untouched; no disk access.
    for name, ext, drive, code in (("CON", "   ", 0, 0xFF), ("NUL", "   ", 0, 0xFD), ("CON", "TXT", 0, 0xFF),
                                   ("PRN", "   ", 1, 0xFB), ("AUX", "   ", 0, 0xFE), ("LST", "   ", 0, 0xFC)):
        r = Run()
        f = fcb_bytes(name, ext, drive, fill=0)
        r.fcb(f)
        r.m.poke(DTA, bytes([0xEE]) * 40)
        cpu = r.call("sfirst_body")
        want = (bytes([1]) + name.encode() + b" " * 8 + bytes([0, code]) + bytes(11)
                + DATE.to_bytes(2, "little") + bytes(6) + bytes([0xEE]) * 7)
        got = r.m.peek(DTA, 40)
        check(cpu.a == 0 and got == want and r.m.peek(FCB, 37) == f and not r.disk,
              f"SFIRST {name}.{ext.strip() or '-'} drive {drive}: A {cpu.a:02X}, DTA {got[:33].hex()}, "
              f"FCB kept {r.m.peek(FCB, 37) == f}, disk {r.disk}")
    for name in ("CO?", "CONX", "FILE"):
        r = Run()
        r.fcb(fcb_bytes(name, fill=0))
        r.call("sfirst_body")
        check(bool(r.disk), f"SFIRST {name}: not a device, the disk is searched ({r.disk})")

    print()
    print("ALL PASS — device names in FCB calls answer as the CF-3300's" if not fails
          else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
