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
        self.m.poke_w(self.m.sym["DOS_DTAPTR"], DTA)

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
                want = bytes(6) + (DATE).to_bytes(2, "little") + bytes(2) + bytes([code, 0x2B]) + bytes(6)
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

    # writes to CON print up to the ^Z; the other devices take the data
    text = b"HI there\x1aXYZ" + bytes(128)
    for code, dev in ((0xFF, "CON"), (0xBF, "CON after ^Z"), (0xFD, "NUL"), (0xFB, "PRN")):
        for entry, count, want_hl in (("wrblk_body", 5, 5), ("wrblk_body", 40, 40), ("wrblk_body", 0, 0),
                                      ("wrseq_body", None, None), ("wrrnd_body", None, None),
                                      ("wrz_ent", None, None)):
            r = Run()
            f = bytearray(fcb_bytes("X"))
            f[24] = code
            r.fcb(bytes(f))
            r.m.poke(DTA, text)
            regs = {"hl": count} if count is not None else {}
            cpu = r.call(entry, **regs)
            n = 128 if count is None else count
            want = text[:min(n, text.index(0x1A))].decode() if code in (0xFF, 0xBF) else ""
            ok = cpu.a == 0 and not r.disk and r.text() == want
            if want_hl is not None:
                ok = ok and cpu.hl == want_hl
            check(ok, f"{entry} {dev} count {count}: A {cpu.a:02X} HL {cpu.hl:04X}, printed {r.text()!r}, "
                      f"disk {r.disk}")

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

    print()
    print("ALL PASS — device names in FCB calls answer as the CF-3300's" if not fails
          else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
