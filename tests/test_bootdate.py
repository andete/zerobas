#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Host test for D-BOOTDATE (disk/fat.asm boot_date .. bd_field, and the marks in
disk/kernel-basent.asm basent_body / basent_pending / w50a9_stub).

A boot code that cannot open MSXDOS.SYS jumps to $4022; both disk references
then ask `Enter date (M-D-Y):` before BASIC starts (the EU VG-8020 + NMS 1200's
form is followed). The PARSE rows are the measured answers (TODO.md D-BOOTDATE,
evidence/bootdate_run.out): what each typed line set, or `Invalid date`.
Rows marked OWN are own choices the references were not asked about.

The question itself runs with dnb_line (MSX-DOS's line editor) / CHPUT / INITXT trapped (INITXT must NOT be called since 2026-12-04: the
prompt asks in the host's start-up screen, cleared with CHR$(12)): keys in, the
printed bytes and DATE_DAYS out. The marks: $4022 asks only when MSX-DOS never
started (the mark is not DOS_SIG), MSX-DOS's $50A9 call sets DOS_SIG, and disk
INIT's BASENT branch leaves DOS_SIG after A>BASIC and clears it after a question.
"""

import datetime
import os
import subprocess
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine  # noqa: E402

DISK_BASE = 0x4000
ROM = tp("zb_bootdate_ut.rom")
SYM = tp("zb_bootdate_ut.sym")
EPOCH = datetime.date(1980, 1, 1)
BOOT_DAYS = 1461                       # 1984-01-01, the date from boot
INVALID = None

# typed line -> the date it set on the VG-8020 + NMS 1200, or INVALID
PARSE_ROWS = [
    ("1-2-90", (1990, 1, 2)), ("1/2/90", (1990, 1, 2)), ("1.2.90", (1990, 1, 2)),
    ("1-2-1990", (1990, 1, 2)), ("1-2-80", (1980, 1, 2)), ("1-2-79", (2079, 1, 2)),
    ("3-4-5", (2005, 3, 4)), ("1-2", (1984, 1, 2)), ("2-29-92", (1992, 2, 29)),
    ("12-31-99", (1999, 12, 31)),
    ("13-2-90", INVALID), ("2-29-91", INVALID), ("0-1-90", INVALID),
    ("1-0-90", INVALID), ("1--90", INVALID), ("XYZ", INVALID), (" 1-2-90", INVALID),
]
# OWN: not measured on a reference
OWN_ROWS = [
    ("1-2-90X", INVALID), ("1-2-", INVALID), ("1-2X", INVALID), ("1", INVALID),
    ("1-2-100", INVALID), ("1-2-2100", INVALID), ("1-2-99999", INVALID),
    ("300-2-90", INVALID), ("01-02-1990", (1990, 1, 2)),
]

DOS_SIG = ord("D") | ord("S") << 8
DOS_TRY = ord("D") | ord("T") << 8
MARK_BS = ord("B") | ord("S") << 8     # $4022 from MSX-DOS
MARK_BT = ord("B") | ord("T") << 8     # from a boot loader
MARK_BB = ord("B") | ord("B") << 8     # D-BASENTRUN: $4022 from a running program


def build():
    src = os.path.join(ROOT, "disk", "disk.asm")
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "disk"), "--bin", src, ROM, SYM],
                   check=True, capture_output=True)


def days_of(ymd):
    return (datetime.date(*ymd) - EPOCH).days


def run():
    build()
    m = Machine(ROM, SYM, rom_base=DISK_BASE)
    days_at = m.addr("DATE_DAYS")
    line_at = m.addr("BD_LINE")
    req_at = m.addr("BASENT_REQ")
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    def days():
        return m.mem[days_at] | m.mem[days_at + 1] << 8

    def mark():
        return m.mem[req_at] | m.mem[req_at + 1] << 8

    def put_line(mach, text):
        """dnb_line's answer: the count (CR and LF included) before the line, CR LF after it"""
        mach.poke(line_at - 1, bytes([len(text) + 2]) + text.encode("latin1") + b"\r\n")

    # --- the parser: every measured answer, then the own-choice rows ---------
    for tag, rows in (("", PARSE_ROWS), ("OWN ", OWN_ROWS)):
        for text, want in rows:
            m.poke_w(days_at, BOOT_DAYS)
            put_line(m, text)
            cpu = m.call("bd_parse", de=0)
            got = days()
            if want is INVALID:
                ok = cpu.a != 0 and got == BOOT_DAYS
                exp = "Invalid date, the date kept"
            else:
                ok = cpu.a == 0 and got == days_of(want)
                exp = "%04d-%02d-%02d" % want
            shown = EPOCH + datetime.timedelta(days=got)
            check(ok, f"{tag}{text!r:12s} -> A={cpu.a:02X} {shown} (want {exp})")

    # --- the question: keys in, the screen bytes and the date out -----------
    def ask(keys, start_mark=MARK_BT, autoexec=False):
        m.poke_w(days_at, BOOT_DAYS)
        # AUTOEXEC.BAS's lookup (auto_find -> hk_srcfind): CF = 1 not found, 0 found
        def srcfind(mach):
            mach.cpu.f = (mach.cpu.f & ~1) | (0 if autoexec else 1)
        m.trap("hk_srcfind", srcfind)
        queue = list(keys)
        out = m.capture_chput()
        initxt = m.record("BIOS_INITXT")

        # dnb_line: one line per call, up to its RETURN; E = 0. The editor itself is not under test here.
        lines = "".join(queue).split("\r")[:-1] if queue else []
        queue[:] = []
        def line(mach):
            if not lines:
                raise RuntimeError("the question asked for a line past the script")
            put_line(mach, lines.pop(0))
            mach.cpu.de = 0
        m.trap("dnb_line", line)
        m.call("basent_resume", hl=start_mark)
        return bytes(out).decode("latin1"), len(initxt), lines

    # 2026-12-04 (Joost: "ask in the host start-up screen"): the prompt clears with CHR$(12) through CHPUT and
    # keeps the mode the host's start-up routine left -- INITXT is never called (it forced SCREEN 0 / 37).
    cls = "\x0c"
    prompt = "\r\nEnter date (M-D-Y):"       # CR LF first: the VG-8020's top row stays blank
    scr, nini, left = ask("1-2-90\r")
    check(scr == cls + prompt and nini == 0 and days() == days_of((1990, 1, 2))
          and mark() & 255 == 0 and not left,
          f"BT + '1-2-90': screen {scr!r}, INITXT x{nini}, mark {mark():04X} "
          "(want the prompt (the editor echoes), 1990-01-02, the mark cleared)")
    scr, nini, left = ask("\r")
    check(scr == cls + prompt and nini == 0 and days() == BOOT_DAYS and mark() & 255 == 0,
          f"BT + RETURN: screen {scr!r}, date kept {days() == BOOT_DAYS}")
    scr, nini, left = ask("13-2-90\r\r")
    check(scr == cls + prompt + "\nInvalid date" + prompt
          and days() == BOOT_DAYS and nini == 0,
          f"BT + '13-2-90', RETURN: screen {scr!r} (want Invalid date right under the line -- the "
          "editor ends it with a CR -- and the prompt again, the screen cleared once, no INITXT)")
    scr, nini, left = ask("1" * 30 + "\r\r")
    check(scr == cls + prompt + "\nInvalid date" + prompt and days() == BOOT_DAYS,
          f"BT + 30 digits: screen {scr!r} (want Invalid date)")
    m.poke(m.addr("DISK_FCB_NAME"), b"\0" * 11)
    m.poke_w(req_at, MARK_BT)
    scr, nini, left = ask("", autoexec=True)
    fcb = bytes(m.mem[m.addr("DISK_FCB_NAME"):m.addr("DISK_FCB_NAME") + 11])
    check(scr == "" and nini == 0 and mark() & 255 == 0 and days() == BOOT_DAYS
          and fcb == b"\0" * 11,
          f"BT + an AUTOEXEC.BAS on the disk: screen {scr!r}, INITXT x{nini}, mark "
          f"{mark():04X}, line buffer {fcb!r} (want it left alone, and no question -- both references, any "
          "size -- and the mark cleared)")
    m.poke_w(req_at, MARK_BS)
    scr, nini, left = ask("", start_mark=MARK_BS)
    check(scr == "" and nini == 0 and mark() == DOS_SIG,
          f"BS (MSX-DOS's BASIC): screen {scr!r}, mark {mark():04X} (want no question, "
          "DOS_SIG)")

    # --- the marks -----------------------------------------------------------
    m.poke_w(req_at, MARK_BB)
    scr, nini, left = ask("", start_mark=MARK_BB, autoexec=True)
    check(scr == "" and nini == 0 and mark() == MARK_BB and days() == BOOT_DAYS,
          f"BB (a running program's $4022): screen {scr!r}, mark {mark():04X} (want no "
          "question, the mark kept for the AUTOEXEC.BAS check, which skips it once)")

    for val, want_z in ((MARK_BS, True), (MARK_BT, True), (MARK_BB, True), (DOS_SIG, False),
                        (DOS_TRY, False), (0, False)):
        m.poke_w(req_at, val)
        cpu = m.call("basent_pending")
        # set_ramad tells a program's restart by A = 'B'
        check(bool(cpu.f & 0x40) == want_z and cpu.hl == val and (cpu.a == ord('B')) == (val == MARK_BB),
              f"basent_pending, mark {val:04X}: Z={bool(cpu.f & 0x40)} HL={cpu.hl:04X} A={cpu.a:02X}")
    # stop at the trampoline's copy: its first byte wipes the hooks, bt_keep's
    # copy keeps them: only after MSX-DOS do they go (evidence/basent_hooks.out, basent_boothook.out)
    sb = m.addr("SECTOR_BUF")
    keep_at = sb + m.addr("bt_keep") - m.addr("basent_tramp")
    entered = []
    m.trap(sb, lambda mach: entered.append("wipe"))
    m.trap(keep_at, lambda mach: entered.append("keep"))
    for val, want, how in ((DOS_SIG, MARK_BS, "wipe"), (DOS_TRY, MARK_BT, "keep"),
                           (0, MARK_BB, "keep"), (0x1234, MARK_BB, "keep"),
                           (DOS_SIG & 0xFF00, MARK_BB, "keep")):    # Disk BASIC's start leaves 0 in the first byte
        m.poke_w(req_at, val)
        entered.clear()
        m.call("basent_body")
        check(mark() == want and entered == [how],
              f"$4022 with mark {val:04X}: mark {mark():04X}, hooks {entered} "
              f"(want {want:04X}, {how})")
    # what was typed behind MSX-DOS's BASIC goes along behind the copy, a 0 after it; a length byte of $FF
    # (a boot loader's $0080 can hold anything) copies 256 bytes and no more
    tail = sb + m.addr("basent_tramp_end") - m.addr("basent_tramp")
    for start, text in ((DOS_SIG, b"\x0a HELLO.BAS"), (DOS_SIG, b"\x00"), (DOS_TRY, b"\xff" + bytes(range(1, 256)))):
        for i in range(600):
            m.mem[tail + i] = 0xEE
        for i, b in enumerate(text + b"\r"):
            m.mem[0x80 + i] = b
        m.poke_w(req_at, start)
        m.call("basent_body")
        got = bytes(m.mem[tail + i] for i in range(600))
        check(got == (text + b"\x00").ljust(600, b"\xee"),
              f"the text behind BASIC, {len(text)} bytes: goes along with a 0 behind it and nothing after")
    # --- D-BASENTRUN's other half: the boot code's FIRST call (Cy = 0) runs under
    # DOS_TRY too, so a boot loader falling back to $4022 from it is asked the date
    # (facdemo5) -- and boot_back clears the mark when the code returned ------------
    inside = []
    m.trap("BOOT_ENTRY", lambda mach: inside.append((mark(), mach.cpu.f & 1)))
    m.poke_w(req_at, 0x1234)
    m.call("boot_call0")
    m.trap("page0_ram_out", lambda mach: None)
    m.call("boot_back")
    check(inside == [(DOS_TRY, 0)] and mark() == 0,
          f"boot_call0: inside {[(hex(a), c) for a, c in inside]}, after {mark():04X} "
          "(want DOS_TRY with Cy = 0 inside, 0 after)")
    m.poke_w(req_at, DOS_TRY)
    cpu = m.call("w50a9_stub")
    check(mark() == DOS_SIG and cpu.a == 0 and (cpu.f & 0xFF) == 0x42
          and cpu.de == 0xF1AA and cpu.hl == 0xF359,
          f"$50A9: mark {mark():04X} (want DOS_SIG), AF={cpu.a:02X}{cpu.f & 0xFF:02X} "
          f"DE={cpu.de:04X} HL={cpu.hl:04X} (the $50A9 contract unchanged)")

    print()
    print("ALL PASS — the boot-fallback date question answers as the VG-8020 does"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
