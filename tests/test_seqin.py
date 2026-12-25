# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: the disk ROM's INPUT-channel reader -- H.INDS (ms_inds), H.BAKU (ms_baku),
H.EOF / H.LOF / H.LOC (ms_eof, ms_lof, ms_loc) -- no emulator.

The channel is a file block opened by msn_open (mode 1) over a FAT12 model; its
read-ahead is the block's 256 B record (+9, the position at +6, the held byte at +3),
refilled through RDBLK's own k47b2_seek / k47b2_nextbyte. Each handler is entered in
BASIC's frame (hook_frame of test_hk_dpbload: BC, DE, HL as BASIC pushed them come back).
The text rules were measured on the CF-3300 (evidence/ipe_run*.out, inpnum_run2/3.out):

  R1  Ctrl-Z ($1A) is a SOFT end, never consumed; EOF() is -1 when it is next;
  R2  INPUT# / LINE INPUT# swallow the LF after a CR -- INPUT$ does not;
  numeric INPUT # item: leading blanks / CR / LF skipped, the item ends at a blank,
      comma or CR, then blanks are eaten and ONE comma, or ONE CR with its LF -- any
      other byte is the NEXT item's and stays.
      The item and line reader is main's (file_item, basic/fileitem.asm, one for every device). Their rows run the
      real routines in a main-ROM Machine (MainParser) whose H.INDS and H.BAKU cells are
      trapped into this rig's handlers, so both sides are real Z80 code across the refill.

The rows that can break are the ones at a record boundary, and a BASIC-level round
trip rarely puts a CR, an LF or a numeric item exactly there: a CR as byte 255 with its
LF as byte 256 (the look-ahead after the CR is what refills), a number straddling
255/256, a file that is an exact multiple of 256 (the refill that must NOT happen at the
end), and a read that fails mid-file (the code must be pending, not swallowed as an
end). The disk is a Python model laid down by the FAT, never by the ROM.

H.LOF / H.LOC answer from the block's FCB row (+16..18 / +33..35) as a double in DAC;
their rows are at the end.

Clean-room: our own routines (disk/kernel-chanout.asm, disk/fat.asm, disk/kernel.asm,
basic/fat-prim-body.inc), public FAT geometry.
"""

import os
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main, carry  # noqa: E402
import test_hk_dpbload as D  # noqa: E402  (the FAT12 model, the hook exits and the disk build)

CHAN = 1
BLOCK = D.BLOCK0 + 0x110        # channel 1's 265 B block
BLOCK2 = BLOCK + 0x110          # channel 2's
BC_, DE_, HL_ = 0x1111, 0x2222, 0x3333      # the words BASIC pushed under a hook's frame
MAIN_ROM, MAIN_SYM = tp("seqin_main.rom"), tp("seqin_main.sym")
H_INDS, H_BAKU = 0xFE8A, 0xFEAD


def build():
    D.build()
    assemble_main(MAIN_ROM, MAIN_SYM)


class Rig:
    """One INPUT channel (file #1), just opened by NULO's handler, over `data`."""

    def __init__(self, data, fail_at=None):
        self.disk = D.Disk()
        self.disk.add_file("S.DAT", data)
        self.m = m = D.machine(self.disk)
        s = self.s = m.sym
        self.reads = []
        m.poke_w(D.FILTAB_AT + 2 * CHAN, BLOCK)
        m.poke_w(D.FILTAB_AT + 4, BLOCK2)
        orig = m.traps[s["read_sector"]]

        def counting(mm):
            self.reads.append(mm.cpu.de)
            orig(mm)
        m.traps[s["read_sector"]] = counting
        m.poke(s["FILNAM"], D.name83("S.DAT"))
        self.opened = D.hook(m, "msn_open", hl=BLOCK, a=1, e=1, b=0)
        self.reads.clear()
        if fail_at is not None:
            self.disk.fail_read.add(fail_at)
        self.row = m.call("ms_row", hl=BLOCK).ix        # the channel's FCB row
        m.out.clear()

    def frame(self, label, **regs):
        out = D.hook_frame(self.m, label, words=(BC_, DE_, HL_), **regs)
        cpu = self.m.cpu
        assert (cpu.bc, cpu.de, cpu.hl) == (BC_, DE_, HL_) or label in ("ms_eof", "ms_loc", "ms_lof", "ms_baku"), \
            f"{label} returned BC/DE/HL {cpu.bc:04X} {cpu.de:04X} {cpu.hl:04X}, not BASIC's words"
        return out

    def inds(self, hl=None):
        """H.INDS: (the byte, CF = the end)."""
        self.frame("ms_inds", hl=BLOCK if hl is None else hl)
        cpu = self.m.cpu
        return cpu.a, carry(cpu)

    def baku(self, byte, s0=0x1234):
        """H.BAKU with C = byte; the hook's return word after it ($6E41)."""
        D.hook_frame(self.m, "ms_baku", words=(), ret=s0, hl=BLOCK, c=byte)
        return self.m.mem[D.FRAME_AT + 6] | self.m.mem[D.FRAME_AT + 7] << 8

    def peek(self):
        """The next byte, not taken (main's din_call: H.INDS, then H.BAKU gives it back)."""
        b, end = self.inds()
        if not end:
            self.baku(b)
        return b, end

    def read_all(self, limit=5000):
        out = []
        for _ in range(limit):
            b, end = self.inds()
            if end:
                return bytes(out)
            out.append(b)
        raise RuntimeError("no end after %d bytes" % limit)

    def eof(self):
        self.frame("ms_eof", hl=BLOCK)
        m = self.m
        assert m.mem[m.sym["FACTYP"]] == 2
        return m.mem[m.sym["FAC"] + 2] | m.mem[m.sym["FAC"] + 3] << 8 == 0xFFFF

    def value(self, label, block):
        """H.LOF / H.LOC: the double in DAC as an integer."""
        self.frame(label, hl=block)
        m = self.m
        f = m.peek(m.sym["FAC"], 8)
        assert m.mem[m.sym["FACTYP"]] == 8
        if f[0] == 0:
            return 0
        digits = int("".join("%02x" % b for b in f[1:]))
        return digits // 10 ** (14 - ((f[0] & 0x7F) - 0x40))

    def datareads(self):
        return [r for r in self.reads if r >= D.FIRSTDATA]


class MainParser:
    """Main's item and line readers over a disk Rig: PTRFIL = the file's block,
    din_call's H.INDS and H.BAKU cells trapped into the rig's handlers, BASIC's stack words as din_call
    pushed them."""
    def __init__(self, rig):
        self.rig = rig
        m = self.m = Machine(MAIN_ROM, MAIN_SYM, rom_base=MAIN_BASE)
        q = self.q = m.sym
        m.poke_w(q["FILTAB"], 0xBF00)
        m.poke_w(0xBF00 + 2 * CHAN, BLOCK)
        m.poke_w(q["PTRFIL"], BLOCK)
        self.past_end = False

        def past_end(mm):
            self.past_end = True
        m.trap("gp_past_eof", past_end)

        def words(mm, at, n):
            return [mm.mem[at + 2 * k] | mm.mem[at + 2 * k + 1] << 8 for k in range(n)]

        def inds(mm):               # s0 = the return, s1..s3 = BC, DE, HL; the handler drops s0..s3
            c = mm.cpu
            bc, de, hl = words(mm, c.sp + 2, 3)
            D.hook_frame(rig.m, "ms_inds", words=(bc, de, hl), hl=c.hl)
            r = rig.m.cpu
            c.a, c.bc, c.de, c.hl = r.a, r.bc, r.de, r.hl
            c.f = (c.f & ~1) | (r.f & 1)
            c.sp += 8

        def baku(mm):               # returns 8 bytes past its return address
            c = mm.cpu
            new = rig.baku(c.c, s0=words(mm, c.sp, 1)[0])
            mm.poke_w(c.sp, new)

        m.trap(H_INDS, inds)
        m.trap(H_BAKU, baku)

    def item(self, stop=" "):
        """(Input past end, the item): `stop` is what ends it, a blank for a number, a comma for a string, a 0 for a line."""
        self.past_end = False
        self.m.call("file_item", c=ord(stop))
        text = bytes(self.m.peek(self.q["BUF"], 256))
        return self.past_end, text[:text.index(0)]

    def line(self):
        return self.item("\0")[1]


def lines(data):
    """The model of LINE INPUT # on a disk file: up to the first Ctrl-Z, a line ends at a CR (its LF
    taken); a lone LF stays in the line."""
    data = data.split(b"\x1a", 1)[0]
    out, cur, i = [], bytearray(), 0
    while i < len(data):
        if data[i] == 0x0D:
            out.append(bytes(cur))
            cur = bytearray()
            i += 2 if data[i + 1:i + 2] == b"\n" else 1
            continue
        cur.append(data[i])
        i += 1
    return out + ([bytes(cur)] if cur else [])


def run():
    build()
    fails = 0

    def report(label, ok, detail=""):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {label:60}" + ("" if ok else f"   {detail}"))

    # --- the open: a block held, the first byte not yet fetched --------------
    r = Rig(b"AB")
    report("msn_open: the open ends without an exit, the block live",
           r.opened == {} and r.m.mem[BLOCK] == 1, f"{r.opened} mode {r.m.mem[BLOCK]}")

    # --- R2: the line rule (main's reader), INPUT$'s raw read of the same bytes --
    data = b"AB\r\nCD"
    p = MainParser(Rig(data))
    got = [p.line(), p.line()]
    report("LINE INPUT #: CR eats its LF (R2)", got == lines(data), repr(got))
    r = Rig(data)
    got = r.read_all()
    report("INPUT$ (H.INDS raw): the CR-LF pair is data", got == data, repr(got))
    data = b"A\nB\r\rC"
    p = MainParser(Rig(data))
    got = [p.line() for _ in range(3)]
    report("LINE INPUT #: a lone LF stays in the line, CR CR is an empty line",
           got == lines(data) == [b"A\nB", b"", b"C"], repr(got))

    # --- an empty file ------------------------------------------------------
    r = Rig(b"")
    b, end = r.inds()
    report("empty file: the end at once, no data sector read", end and b == 0x1A and r.datareads() == [],
           f"end={end} byte={b:#x} reads={r.reads}")
    report("... EOF() true", r.eof())

    # --- a CR at the record boundary: byte 255 CR, byte 256 LF --------------
    # (a line in front, since 255 characters fill an item and leave the CR to the next: evidence/inputtyped_probe.out)
    data = b"w" * 99 + b"\r\n" + b"x" * 154 + b"\r\n" + b"YZ"
    p = MainParser(Rig(data))
    got = [p.line(), p.line(), p.line()]
    report("CR at record byte 255, LF at 256: swallowed across the refill", got == lines(data),
           f"{[len(g) for g in got]} tail {got[-1][-4:]!r}")

    # --- every byte of a multi-cluster file, raw ----------------------------
    data = bytes((i * 37 + 11) & 0xFF for i in range(3000)).replace(b"\x1a", b"\x1b")
    r = Rig(data)
    got = r.read_all()
    bad = next((i for i in range(min(len(got), len(data))) if got[i] != data[i]), None)
    report("3000 B over 3 clusters, raw: every byte, in order", got == data, f"len {len(got)}, first diff at {bad}")
    rr = int.from_bytes(r.m.peek(r.row + 33, 3), "little")
    report("... the random record ends at the size", rr == len(data), f"RR={rr}")

    # --- an exact multiple of 256: the last refill delivers 256, then the end -
    data = bytes(b"Q" * 512)
    r = Rig(data)
    got = r.read_all()
    report("512 B file: 512 bytes, then the end", got == data, f"len {len(got)}")
    # --- the end is answered without a seek (din_fill's RR = size test) -----
    # A 300 B file, not the 512 one above: k47b2_seek reads a sector only when the offset is
    # inside one, so at 512 it reads nothing either way and the row could not tell the test
    # from its absence.
    r = Rig(bytes(b"Q" * 300))
    r.read_all()
    n_reads = len(r.reads)
    end = r.eof()                          # EOF() at the end
    report("300 B file: EOF() at the end reads no sector (RR = size)", end and len(r.reads) == n_reads,
           f"end={end} reads {n_reads}->{len(r.reads)}")
    r.disk.fail_read.add(D.FIRSTDATA)      # the drive empties after the last byte
    b, end = r.inds()
    report("... and a read there is a plain end, no DSKIO code (not 70)",
           end and r.m.mem[r.s["DISKOP_ERR"]] == 0, f"end={end} DISKOP_ERR={r.m.mem[r.s['DISKOP_ERR']]}")

    # --- R1: Ctrl-Z is a soft end, never consumed ---------------------------
    r = Rig(b"AB\x1aCD")
    got = r.read_all()
    report("Ctrl-Z: INPUT stops before it (R1)", got == b"AB", repr(got))
    report("... EOF() is true with it next", r.eof())
    b, end = r.inds()
    pos = r.m.mem[BLOCK + 6]
    report("... and a second read still meets it (not consumed)", end and pos == 2, f"end={end} position={pos}")

    # --- EOF() consumes nothing ---------------------------------------------
    r = Rig(b"HELLO")
    e1 = r.eof()
    b2, end2 = r.inds()
    report("EOF() at the start: false, and the first byte still follows", not e1 and not end2 and b2 == ord("H"),
           f"{e1} {end2} {b2!r}")

    # --- the numeric item, across a refill ----------------------------------
    data = b" " * 253 + b"12345 \r\n7,8"
    r = Rig(data)
    p = MainParser(r)
    end, item = p.item()
    report("numeric item straddling bytes 253..257: one item", not end and item == b"12345", f"end={end} {item!r}")
    b, end = r.inds()
    report("... its blank, CR and LF eaten: the next byte is the next item's", not end and b == ord("7"), f"end={end} {b!r}")
    r = Rig(b" 1  2 ")
    p = MainParser(r)
    end, item = p.item()
    rest = r.read_all()
    report("` 1  2 `: the item is 1, and `2 ` is left (inpnum_run2)", item == b"1" and rest == b"2 ", f"{item!r} {rest!r}")
    r = Rig(b"1   ,2")
    p = MainParser(r)
    p.item()
    end, item = p.item()
    report("`1   ,2`: one comma eaten with the blanks; the next item is 2", item == b"2" and not end, f"{item!r} end={end}")
    r = Rig(b" 1 \r\n")
    p = MainParser(r)
    p.item()
    report("` 1 CR LF`: nothing left after the last number (EOF -1)", r.eof())
    # Measured on the CF-3300 (evidence/AE_bfiles_bl.out): "blanks only" is not the end. The lead-in
    # skips " " CR, the LF turns blank-skipping off, and the last blank ends an EMPTY item and stays
    # unread (X = 0, EOF 0).
    r = Rig(b" \r\n ")
    p = MainParser(r)
    end, item = p.item()
    report("blanks only ` CR LF `: an empty item (0), not the end", not end and item == b"", f"end={end}")
    report("... and the blank after the LF is still unread (EOF 0)", not r.eof())
    # " " CR LF: the end reached after skipping is an empty item too (the CF: X = 0, EOF -1), not Input past end
    r = Rig(b" \r\n")
    p = MainParser(r)
    end, item = p.item()
    report("` CR LF` then the end: an empty item (0), not an error", not end and item == b"", f"end={end}")
    report("... and then EOF is -1", r.eof())

    # --- the string field ---------------------------------------------------
    # Measured on the CF-3300 (evidence/inpquote_run.out): leading blanks / LFs shed; an unquoted field
    # ends at a comma or a CR (with its LF); a quoted one keeps CR / LF; after the closing quote the blanks and ONE
    # comma or CR LF go with it, anything else is the NEXT read's.
    def fields(data, n):
        r = Rig(data)
        p = MainParser(r)
        got = [p.item(",") for _ in range(n)]
        return got, r.read_all()
    got, rest = fields(b"  AB C,D\r\nE", 2)
    report("string: leading blanks shed, a comma then a CR LF end the fields",
           [g[1] for g in got] == [b"AB C", b"D"] and rest == b"E", f"{got} {rest!r}")
    got, rest = fields(b"\"A,B\r\nC\"  ,X", 1)
    report("string: a quoted field keeps the comma, the CR and the LF", got[0][1] == b"A,B\r\nC" and rest == b"X",
           f"{got} {rest!r}")
    got, rest = fields(b"\"AB\"CD,EF", 1)
    report("string: after the closing quote CD stays for the next read", got[0][1] == b"AB" and rest == b"CD,EF",
           f"{got} {rest!r}")
    got, rest = fields(b" " * 250 + b"\"" + b"Q" * 10 + b"\"\r\nZ", 1)
    report("string: a quoted field across the refill, its CR LF eaten", got[0][1] == b"Q" * 10 and rest == b"Z",
           f"{got} {rest!r}")
    got, rest = fields(b"\"AB", 1)
    report("string: an unclosed quote reads to the end", got[0] == (False, b"AB"), f"{got}")

    got, rest = fields(b"AB", 2)
    report("string: at the end with nothing read: Input past end", got == [(False, b"AB"), (True, b"")], f"{got}")
    # 255 characters fill an item, whatever its kind; the rest is the next one's (evidence/inputtyped_probe.out)
    for stop in ",\0 ":
        p = MainParser(Rig(b"7" * 300 + b"\r\n5"))
        got = [len(p.item(stop)[1]) for _ in range(3)]
        report(f"300 characters, ended by {stop!r}: 255, 45, 1", got == [255, 45, 1], f"{got}")

    # H.INDS itself: the bytes raw -- a CR's LF is NOT swallowed (main's reader owns that rule)
    r = Rig(b"A\r\nB")
    got = [r.inds()[0] for _ in range(4)]
    report("H.INDS: the bytes raw, CR and LF both returned", got == [0x41, 0x0D, 0x0A, 0x42], repr(got))
    b, end = r.inds()
    report("... and CF at the end", end, f"end={end}")
    # H.BAKU: the byte given back is the next one, and the return word becomes MS-BASIC's $6E41
    # (the NMS 1200's: whatever the caller; 8 bytes past BASIC's own call site)
    r = Rig(b"AB")
    b, _ = r.inds()
    new = r.baku(b, s0=0x1234)
    again, _ = r.inds()
    report("H.BAKU: the byte comes back at the next H.INDS, the return word is $6E41",
           again == b and new == 0x6E41, f"{again:#x} {new:#x}")

    # --- a failed read is its own error, not an end -------------------------
    data = bytes(b"z" * 700)
    r = Rig(data, fail_at=D.FIRSTDATA + 1)       # the second sector

    class Raised(Exception):
        pass

    def err_exit(mm):
        raise Raised(mm.cpu.a)
    r.m.trap("hk_err_exit", err_exit)
    got, code = [], None
    try:
        while len(got) < 1000:
            got.append(r.inds()[0])
    except Raised as e:
        code = e.args[0]
    report("a failed read at byte 512: the bytes before it", bytes(got) == data[:512], f"len {len(got)}")
    report("... then its error (70), raised", code == 70, f"code={code}")

    # --- H.LOF / H.LOC answer from the block's FCB row ----------------------
    # +16..18 (LOF) and +33..35 (LOC) as a double in DAC; the row is the block's own (two
    # channels, different values); a pure read -- no sector, the row and record untouched.
    for size, rr in ((26, 0x0100), (300, 256), (0xC8F300, 0x0457), (0, 0), (0xFFFFFF, 0xFFFFFF)):
        r = Rig(b"")
        row = r.row
        r.m.poke(row + 16, size.to_bytes(4, "little"))
        r.m.poke(row + 33, rr.to_bytes(3, "little"))
        row2 = r.m.call("ms_row", hl=BLOCK2).ix        # a second channel, with its own values
        r.m.poke(row2 + 16, (12345).to_bytes(4, "little"))
        r.m.poke(row2 + 33, (777).to_bytes(3, "little"))
        before = bytes(r.m.peek(row, 37)) + bytes(r.m.peek(BLOCK, 265))
        r.reads.clear()
        vals = (r.value("ms_lof", BLOCK), r.value("ms_loc", BLOCK))
        after = bytes(r.m.peek(row, 37)) + bytes(r.m.peek(BLOCK, 265))
        report(f"H.LOF / H.LOC (size {size}, RR {rr}): the row's +16 and +33", vals == (size, rr), f"got {vals}")
        report("... a pure read: no sector, row and record unchanged", not r.reads and after == before,
               f"reads={r.reads}")
        two = (r.value("ms_lof", BLOCK2), r.value("ms_loc", BLOCK2))
        report("... the block picks the row: #2 answers its own 12345 / 777", two == (12345, 777), f"got {two}")

    print()
    print("ALL PASS -- the INPUT reader keeps its text rules across every refill"
          if not fails else f"{fails} CHECK(S) FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(run())
