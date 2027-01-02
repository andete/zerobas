# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: BLOAD from disk (bsv_go and bld_go, disk/kernel-binio.asm) -- no emulator.

Also the FAT12 disk model and the hook-exit harness the LOAD and SAVE tests build on
(Disk, machine, open_block, hook, load).

bsv_go is entered as the name's parse returns into it: HL on the text after the name,
FILNAM holding the name, the drive and BSV_VERB as H.PARD left them. It reads the addresses
itself (FRMQNT through CALBAS, modelled here), opens file 0 through bin_open / msn_open,
moves the bytes and ends through BASIC's own end of the statement; an error leaves through hk_err_exit with
its code in A. Both exits are trapped. The disk is a FAT12 model served by trapping
read_sector; fat_mount, ff_name, the chain walk and the byte reader run for real.

Covered: the load ([$FE][start][end][exec], then start..end into RAM across sectors and
clusters, SAVENT = exec after, the statement ending on the text past
the arguments); the offset added to start, end and exec, wrapping at 16 bits; `,S`
through WRTVRM, RAM untouched; a stale DISKOP_ERR cleared by the open; errors 53 (no
file), 61 (no $FE marker, an empty file too, file closed) and the pending code 70 with no disk; a file that
ends early (header or data) ends the statement with what it had, silently; a read
failing mid-file ends it there with 70 left pending; BLOAD never writes a sector.
A store aimed at page 1 lands in the flat model's ROM image (on the machine it is a ROM
write and goes nowhere), so that case is not a row here.

Clean-room: our own routines (disk/kernel-binio.asm, basic/fatio-body.inc,
basic/fat-prim-body.inc) and the public FAT12 / BSAVE layouts.
"""

import os
import subprocess
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import Machine, trap_sector_io  # noqa: E402
import msbasic_model  # noqa: E402

DISK_BASE = 0x4000
SECSIZE = 512
DISK_ROM, DISK_SYM = tp("hkbload_disk.rom"), tp("hkbload_disk.sym")
RESERVED, NFATS, SPF = 1, 2, 3
FIRSTROOT = RESERVED + NFATS * SPF          # 7
ROOTSECS = 7                                # 112 entries x 32 / 512
FIRSTDATA = FIRSTROOT + ROOTSECS            # 14
SPC = 2
TOTSEC = 1440
WRTVRM = 0x004D
LDIRVM = 0x005C
FILTAB_AT = 0xD300      # BASIC's file pointer table, above STKTOP; its first word is file 0's block
BLOCK0 = 0xD310
STKTOP = 0xD000
TEXT = 0x9F00           # the statement text


def build():
    subprocess.run(["pasmo", "-I", "disk", "--bin", "disk/disk.asm", DISK_ROM, DISK_SYM],
                   check=True, capture_output=True, cwd=ROOT)


def name83(s):
    base, _, ext = s.upper().partition(".")
    return (base.ljust(8) + ext.ljust(3)).encode()


def boot_sector():
    b = bytearray(SECSIZE)
    b[11:13] = SECSIZE.to_bytes(2, "little")
    b[13] = SPC
    b[14:16] = RESERVED.to_bytes(2, "little")
    b[16] = NFATS
    b[17:19] = (112).to_bytes(2, "little")
    b[19:21] = TOTSEC.to_bytes(2, "little")
    b[21] = 0xF9
    b[22:24] = SPF.to_bytes(2, "little")
    return b


class Disk:
    """A FAT12 720 KB volume as a sector dict; files are laid out contiguously."""

    def __init__(self, fail_read=(), writable=False, free=None, wprot=False):
        """writable: sector writes are served (else one is a failure); free: only that many
        clusters are unused; wprot: every write fails with 68."""
        self.sec = {0: boot_sector()}
        self.fail_read = set(fail_read)
        self.writable, self.wprot, self.writes = writable, wprot, []
        self.fat = bytearray(SPF * SECSIZE)
        self.fat[0:3] = b"\xF9\xFF\xFF"
        self.next_clus = 2
        self.nfiles = 0
        if free is not None:
            for c in range(2 + free, (TOTSEC - FIRSTDATA) // SPC + 2):
                self.set_fat(c, 0xFFF)
        self.sync_fat()

    def set_fat(self, c, v):
        o = c * 3 // 2
        if c & 1:
            self.fat[o] = (self.fat[o] & 0x0F) | ((v << 4) & 0xF0)
            self.fat[o + 1] = (v >> 4) & 0xFF
        else:
            self.fat[o] = v & 0xFF
            self.fat[o + 1] = (self.fat[o + 1] & 0xF0) | ((v >> 8) & 0x0F)

    def sync_fat(self):
        for k in range(NFATS):
            for i in range(SPF):
                self.sec[RESERVED + k * SPF + i] = bytearray(
                    self.fat[i * SECSIZE:(i + 1) * SECSIZE])

    def get_fat(self, c):
        o = c * 3 // 2
        w = self.fat[o] | self.fat[o + 1] << 8
        return (w >> 4) if c & 1 else (w & 0xFFF)

    def dir_entry(self, nm):
        want = name83(nm)
        for i in range(ROOTSECS * 16):
            s, o = FIRSTROOT + i // 16, (i % 16) * 32
            e = bytes(self.sec.get(s, bytearray(SECSIZE))[o:o + 32])
            if e[:11] == want:
                return e
        return None

    def read_file(self, nm):
        """(bytes, (entry, chain)) of the file as the model's FAT and directory now hold it."""
        self.fat = bytearray(b"".join(bytes(self.sec.get(RESERVED + i, bytearray(SECSIZE)))
                                      for i in range(SPF)))
        e = self.dir_entry(nm)
        if e is None:
            return None, None
        clus = e[26] | e[27] << 8
        size = int.from_bytes(e[28:32], "little")
        data, chain = bytearray(), []
        while 2 <= clus < 0xFF8 and len(data) < size:
            chain.append(clus)
            for k in range(SPC):
                data += self.sec.get(FIRSTDATA + (clus - 2) * SPC + k, bytearray(SECSIZE))
            clus = self.get_fat(clus)
        return bytes(data[:size]), (e, chain)

    def add_file(self, nm, data, size=None):
        """Store `data` in a fresh cluster chain; `size` (default len) is the
        directory size -- a smaller one models a file that ENDS early."""
        csize = SPC * SECSIZE
        nclus = max(1, -(-len(data) // csize)) if data else 0
        first = self.next_clus if nclus else 0
        for k in range(nclus):
            c = self.next_clus + k
            self.set_fat(c, c + 1 if k < nclus - 1 else 0xFFF)
            chunk = data[k * csize:(k + 1) * csize].ljust(csize, b"\x00")
            for s in range(SPC):
                self.sec[FIRSTDATA + (c - 2) * SPC + s] = bytearray(
                    chunk[s * SECSIZE:(s + 1) * SECSIZE])
        self.next_clus += nclus
        self.sync_fat()
        e = bytearray(32)
        e[0:11] = name83(nm)
        e[11] = 0x20
        e[26:28] = first.to_bytes(2, "little")
        e[28:32] = (len(data) if size is None else size).to_bytes(4, "little")
        i = self.nfiles
        self.nfiles += 1
        s, o = FIRSTROOT + i // 16, (i % 16) * 32
        sec = self.sec.setdefault(s, bytearray(SECSIZE))
        sec[o:o + 32] = e


def header(start, end, exec_):
    return bytes([0xFE]) + b"".join(v.to_bytes(2, "little") for v in (start, end, exec_))


FAILS = []


def check(cond, what):
    print(("PASS  " if cond else "FAIL  ") + what)
    if not cond:
        FAILS.append(what)


def machine(disk):
    """The disk ROM over `disk`, with the hook exits trapped: m.out holds the last exit,
    {"end": "stmt", "hl": the text} for the end of the statement or {"end": "err", "a": the code} for
    hk_err_exit. Both abandon the call, as the jump into BASIC would."""
    m = Machine(DISK_ROM, DISK_SYM, rom_base=DISK_BASE)
    s = m.sym
    m.out = {}

    def read_sector(mm):
        sec = mm.cpu.de
        if sec in disk.fail_read:
            mm.poke(s["DISKOP_ERR"], 70)
            mm.cpu.f |= 0x01
            return
        mm.poke(mm.cpu.hl, bytes(disk.sec.get(sec, bytearray(SECSIZE))))
        mm.poke(s["DISKOP_ERR"], 0)
        mm.cpu.f &= ~0x01

    def write_sector(mm):
        if disk.wprot:
            mm.poke(s["DISKOP_ERR"], 68)
            mm.cpu.a = 0
            mm.cpu.f |= 0x01
            return
        if not disk.writable:
            FAILS.append("a sector was written")
        sec = mm.cpu.de
        disk.writes.append(sec)
        disk.sec[sec] = bytearray(mm.peek(mm.cpu.hl, SECSIZE))
        mm.poke(s["DISKOP_ERR"], 0)
        mm.cpu.f &= ~0x01

    def stmt_end(mm):
        m.out.update(end="stmt", hl=mm.cpu.hl)
        mm.abort_call()

    def err_exit(mm):
        m.out.update(end="err", a=mm.cpu.a)
        mm.abort_call()

    trap_sector_io(m, read_sector, write_sector)
    m.trap("fb_stmt_end", stmt_end)     # LOAD's end: BASIC runs `:CLEAR` or `:RUN`
    m.trap(0xEEEE, stmt_end)            # hook_frame's return word: BSAVE goes back to whoever called the statement
    m.trap("hk_err_exit", err_exit)
    m.poke(s["DISKSLOT_OK"], 1)
    m.poke_w(s["CLAIM_D"], s["GETWRK_AREA"])    # the plain boot's claim cells: the FCB rows' base
    m.poke(s["DRVCNT"], 2)
    m.poke_w(s["FILTAB"], FILTAB_AT)
    m.poke_w(FILTAB_AT, BLOCK0)
    m.poke_w(s["STKTOP"], STKTOP)
    m.poke_w(s["SAVSTK"], FRAME_AT + 0x40)
    msbasic_model.install(m)            # MAKINT, the moves, the math entries, CALBAS's targets
    return m


def hook(m, label, **regs):
    """Run a hook handler to its exit; return what the exit saw (empty: it returned)."""
    m.out.clear()
    m.call(label, **regs)
    return dict(m.out)


FRAME_AT = 0xDC00      # where hook_frame puts the entry SP: free RAM below the disk ROM's work cells


def hook_frame(m, label, words=(), ret=0xEEEE, max_steps=2_000_000, **regs):
    """Run a channel hook as BASIC enters it: the inter-slot call's frame (3 words, the
    first the return into the harness), BASIC's return word `ret`, then `words` (BC, DE, HL as
    BASIC pushed them). Such a handler drops BASIC's words and returns above its own
    entry SP, which the harness's own call() refuses, so the run is driven here.
    BLOAD and BSAVE end by a return through the frame: the model's callf_ret goes on from there."""
    cpu, sp = m.cpu, FRAME_AT
    for k, w in enumerate((msbasic_model.CALLF_RET if label == "bsv_go" else 0xFFFF, 0, 0, ret) + tuple(words)):
        m.poke_w(sp + 2 * k, w)
    for k, v in regs.items():
        setattr(cpu, k, v)
    cpu.sp = sp
    m.out.clear()
    m._call_sp0.append(FRAME_AT + 0x80)
    try:
        m._call_run(cpu, FRAME_AT + 0x80, label, max_steps)
    finally:
        m._call_sp0.pop()
    return dict(m.out)


def open_block(m, name, mode=1):
    """BASIC's NULO for file 0: the name in FILNAM, the open the handler does."""
    m.poke(m.sym["FILNAM"], name83(name))
    return hook(m, "msn_open", hl=BLOCK0, a=mode, e=mode, b=0)


def load(m, name, run=False):
    """LOAD "name"[,R]: NULO's open, then H.BINL with BASIC's run flag in FILNAM+0.
    Returns the exit; an open that failed ends the statement there."""
    out = open_block(m, name)
    if out:
        return out
    m.poke(m.sym["FILNAM"], 0xFF if run else 0)
    return hook(m, "ms_binl")


def calbas(mm):
    """FRMQNT (CALBAS, IX = $542F): the integer at HL (decimal or &H, optionally
    negative) in DE, HL past it at the `,` or the end."""
    if mm.cpu.ix != 0x542F:
        return mm.basic_entry(mm)
    hl, t = mm.cpu.hl, bytearray()
    while mm.mem[hl] not in (0, 0x2C):
        t.append(mm.mem[hl])
        hl += 1
    t = t.decode().strip()
    v = int(t[2:], 16) if t.upper().startswith("&H") else int(t)
    mm.cpu.de, mm.cpu.hl = v & 0xFFFF, hl


def bload(m, name, tail=""):
    """BLOAD's second entry: HL on `tail`, the text after the name."""
    s = m.sym
    m.trap("CALBAS", calbas)
    m.poke(s["FILNAM"], name83(name))
    m.poke(TEXT, tail.encode() + b"\x00")
    m.poke(s["BSV_DRV"], 0)                  # H.PARD's: the drive
    m.poke(s["BSV_VERB"], 0)                 # H.PARD's: BLOAD
    m.poke(s["DISKOP_ERR"], 0x55)            # stale: the open must clear it
    return hook_frame(m, "bsv_go", hl=TEXT)      # the stack in free RAM, as BASIC's


def word(m, name):
    return m.mem[m.sym[name]] | m.mem[m.sym[name] + 1] << 8


def ok_row(label, start, end, exec_, ofs=0):
    n = end - start + 1
    d = Disk()
    pat = bytes((i * 7 + 3) & 0xFF for i in range(n))
    d.add_file("T.BIN", header(start, end, exec_) + pat)
    m = machine(d)
    tail = f",{ofs}" if ofs else ""
    out = bload(m, "T.BIN", tail)
    lo = (start + ofs) & 0xFFFF
    hi = (end + ofs) & 0xFFFF
    check(out == {"end": "stmt", "hl": TEXT + len(tail)},
          f"{label}: the statement ends on the text past its arguments ({out})")
    check(m.peek(lo, n) == pat, f"{label}: {n} B at ${lo:04X}")
    check(m.mem[(lo - 1) & 0xFFFF] == 0 and m.mem[(hi + 1) & 0xFFFF] == 0,
          f"{label}: nothing outside [${lo:04X}..${hi:04X}]")
    check(word(m, "SAVENT") == (exec_ + ofs) & 0xFFFF,
          f"{label}: SAVENT ${word(m, 'SAVENT'):04X} (want ${(exec_ + ofs) & 0xFFFF:04X})")
    check(m.mem[m.sym["DISKOP_ERR"]] == 0 and word(m, "PTRFIL") == 0,
          f"{label}: no code pending, the file closed")


def fail_row(label, disk, name, want):
    m = machine(disk)
    out = bload(m, name)
    check(out == want, f"{label}: exit {out} (want {want})")
    return m


def main():
    build()
    ok_row("plain", 0xC000, 0xC00F, 0xC000)
    ok_row("exec", 0xC000, 0xC00F, 0xC005)
    ok_row("one byte", 0xD000, 0xD000, 0xD000)
    ok_row("3 clusters (2500 B)", 0x9000, 0x9000 + 2499, 0x9000)
    ok_row("offset +&H1000 (start, end AND exec)", 0xC000, 0xC0FF, 0xC010, ofs=0x1000)
    ok_row("offset &HF000 wraps $C000 -> $B000", 0xC000, 0xC0FF, 0xC000, ofs=0xF000)
    ok_row("negative offset -&H100", 0xC100, 0xC1FF, 0xC100, ofs=-0x100)

    # ,S: the bytes through LDIRVM ($005C) at the header's VRAM addresses (+ offset), from a buffer in the free RAM
    # above STREND (ram_room), as the CF-3300 reads them into its free RAM first (evidence/AE_loadregs.out)
    d = Disk()
    pat = bytes((i * 5 + 1) & 0xFF for i in range(256))
    d.add_file("V.BIN", header(0x1800, 0x18FF, 0x1800) + pat)
    m = machine(d)
    m.poke_w(m.addr("STREND"), 0xA000)
    vram = {}

    def ldirvm(mm):
        src, dst, n = mm.cpu.hl, mm.cpu.de, mm.cpu.bc
        for k in range(n):
            vram[(dst + k) & 0x3FFF] = mm.mem[(src + k) & 0xFFFF]
    m.trap(LDIRVM, ldirvm)
    out = bload(m, "V.BIN", ",S,256")
    check(out.get("end") == "stmt", f",S: the statement ends ({out})")
    check(bytes(vram.get(0x1900 + i, 0) for i in range(256)) == pat and len(vram) == 256,
          f",S: the file's 256 bytes in VRAM at $1900.. ({len(vram)} written)")
    check(m.peek(0x1900, 256) == bytes(256), ",S: RAM at the VRAM addresses untouched")

    # a file across the page 1 / page 2 edge: the bytes from $8000 on land
    d = Disk()
    pat = bytes(range(1, 9))
    d.add_file("P.BIN", header(0x7FFC, 0x8003, 0x7FFC) + pat)
    m = machine(d)
    out = bload(m, "P.BIN")
    check(out.get("end") == "stmt" and m.peek(0x8000, 4) == pat[4:],
          "page 2: the 4 bytes at $8000-$8003 stored")

    # the dispositions: the error code in A, or the statement ending
    d = Disk()
    d.add_file("T.BIN", header(0xC000, 0xC00F, 0xC000) + bytes(16))
    fail_row("not found", d, "NOSUCH.BIN", {"end": "err", "a": 53})
    d = Disk()
    d.add_file("PROG.BAS", b"\xFF\x07\x80\x0A\x00\x91\x31\x00\x00\x00")
    m = fail_row("tokenised BASIC: no $FE marker", d, "PROG.BAS", {"end": "err", "a": 61})
    check(word(m, "PTRFIL") == 0, "no $FE marker: the file is closed")
    d = Disk()
    d.add_file("TEST.BIN", b"ABCDEFGH")
    fail_row("data with a .BIN name", d, "TEST.BIN", {"end": "err", "a": 61})
    # no disk: EVERY read fails -- fat_mount reads sector 1 (the media ID) first
    fail_row("no disk", Disk(fail_read={0, 1}), "T.BIN", {"end": "err", "a": 70})
    d = Disk()
    d.add_file("E.BIN", b"")
    fail_row("empty file: no marker", d, "E.BIN", {"end": "err", "a": 61})
    # a file that ends early ends the statement with what it had, nothing raised
    d = Disk()
    d.add_file("H.BIN", header(0xC000, 0xC00F, 0xC000)[:4])
    fail_row("header cut short", d, "H.BIN", {"end": "stmt", "hl": TEXT})
    d = Disk()
    d.add_file("S.BIN", header(0xC000, 0xC00F, 0xC000) + bytes(range(1, 9)))
    m = fail_row("data cut short (8 of 16)", d, "S.BIN", {"end": "stmt", "hl": TEXT})
    check(m.peek(0xC000, 8) == bytes(range(1, 9)), "data cut short: the 8 bytes it had are stored")
    # a read failure INSIDE the file: the statement's disk error, the file closed (both references print Disk
    # offline for a disk ejected mid-BLOAD: evidence/AE_bloadeject_ref.out@a5bdd1314)
    d = Disk()
    d.add_file("R.BIN", header(0x9000, 0x9000 + 1999, 0x9000) + bytes(i & 0xFF | 1 for i in range(2000)))
    d.fail_read.add(FIRSTDATA + 1)           # the file's second sector
    m = fail_row("eject mid-file", d, "R.BIN", {"end": "err", "a": 70})
    check(word(m, "PTRFIL") == 0, "eject mid-file: the file is closed")

    if FAILS:
        print(f"\n{len(FAILS)} FAILED")
        return 1
    print("\nALL PASS -- BLOAD from disk runs on bsv_go / bld_go")
    return 0


if __name__ == "__main__":
    sys.exit(main())
