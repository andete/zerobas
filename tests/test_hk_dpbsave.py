# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: BSAVE and tokenised SAVE to disk (bsv_go and ms_bins) -- no emulator.

BSAVE: bsv_go entered as the name's parse returns into it (HL on `,start,end[,exec][,S]`,
FILNAM the name, BSV_VERB bit 7 set as H.PARD leaves it for BSAVE), FRMQNT modelled through
CALBAS. SAVE: msn_open as NULO opens file 0 in mode $80, then ms_bins in BASIC's frame
(hook_frame of test_hk_dpbload). The disk is the FAT12 model of test_hk_dpbload with its
writes served; fat_mount, fat_dir_create, the allocator, the FAT patching and the close
run for real.

What is asserted:
  * the BSAVE file: [$FE][start LE][end LE][exec LE] then start..end inclusive, its
    directory size, its cluster chain and the 0821h date (DATE_DAYS = 1461, the boot
    value, as on the CF-3300); the exec address defaults to start; the statement ends
    on the text past the arguments, the file closed;
  * `,S`: the header verbatim, the data copied by LDIRMV into the free RAM, then written;
  * fewer than two addresses is a Syntax error (2) and creates nothing;
  * errors leave through hk_err_exit: no disk 70 with nothing written, write protect
    68, a disk too small for the image 66 with the records that fit kept (the CF-3300
    stamps the file with them), and an image that fits to the byte;
  * tokenised SAVE writes $FF then TXTTAB..VARTAB, returns with the file closed, and
    leaves PTRFIL = 0.

Clean-room: our own routines (disk/kernel-binio.asm, disk/kernel-hooks.asm,
basic/fat-prim-body.inc) and the public FAT12 / BSAVE layouts.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_hk_dpbload as D  # noqa: E402  (the FAT12 model, the hook exits and the disk build)

LDIRMV = 0x0059
TEXT = D.TEXT
check = D.check


def machine(disk):
    m = D.machine(disk)
    m.poke_w(m.sym["DATE_DAYS"], 1461)          # the boot value: 1984-01-01
    m.trap("CALBAS", D.calbas)
    return m


def bsave(m, name, start, end, exec_=None, vram=False, data=None, tail=None):
    s = m.sym
    if tail is None:
        tail = f",{start},{end}" + (f",{exec_}" if exec_ is not None else "") + (",S" if vram else "")
    m.poke(s["FILNAM"], D.name83(name))
    m.poke(TEXT, tail.encode() + b"\x00")
    m.poke(s["BSV_DRV"], 0)                     # H.PARD's: the drive
    m.poke(s["BSV_VERB"], 0x80)                 # H.PARD's: BSAVE
    m.poke(s["DISKOP_ERR"], 0x55)               # stale: the open must clear it
    if data is not None and not vram:
        m.poke(start, data)
    return D.hook_frame(m, "bsv_go", hl=TEXT), len(tail)   # the stack in free RAM, as BASIC's


def ok_row(label, start, end, exec_=None, vram=False):
    n = end - start + 1
    d = D.Disk(writable=True)
    m = machine(d)
    pat = bytes((i * 7 + 3) & 0xFF for i in range(n))
    if vram:
        m.poke_w(m.addr("STREND"), 0xA000)    # ram_room's buffer: the free RAM above the arrays

        def ldirmv(mm):                         # VRAM byte v reads (v * 5 + 1)
            for k in range(mm.cpu.bc):
                mm.mem[(mm.cpu.de + k) & 0xFFFF] = ((mm.cpu.hl + k) * 5 + 1) & 0xFF
        m.trap(LDIRMV, ldirmv)
        pat = bytes(((start + i) * 5 + 1) & 0xFF for i in range(n))
    out, tlen = bsave(m, "T.BIN", start, end, exec_, vram, None if vram else pat)
    check(out == {"end": "stmt", "hl": TEXT + tlen}, f"{label}: the statement ends past its arguments ({out})")
    check(D.word(m, "PTRFIL") == 0 and m.mem[m.sym["DISKOP_ERR"]] == 0,
          f"{label}: file closed, no code pending")
    body, info = d.read_file("T.BIN")
    want = D.header(start, end, start if exec_ is None else exec_) + pat
    check(body == want, f"{label}: file is header + {n} B ({len(body or b'')} B read)")
    if info:
        e, chain = info
        size = int.from_bytes(e[28:32], "little")
        check(size == 7 + n, f"{label}: directory size {size} (want {7 + n})")
        clusters = -(-(7 + n) // (D.SPC * D.SECSIZE))
        check(len(chain) == clusters, f"{label}: {len(chain)} cluster(s) (want {clusters})")
        date = e[24] | e[25] << 8
        check(date == 0x0821, f"{label}: dated {date:#06x} (want 0x0821)")


def main():
    D.build()

    ok_row("plain", 0xC000, 0xC00F)
    ok_row("exec", 0xC000, 0xC00F, exec_=0xC005)
    ok_row("one byte", 0xD000, 0xD000)
    ok_row("2 clusters + (1200 B)", 0x9000, 0x94AF)
    ok_row("exactly one sector of file (505 B data)", 0x9000, 0x9000 + 504)
    ok_row(",S from VRAM", 0x1800, 0x18FF, vram=True)

    # fewer than two addresses: Syntax error, nothing created
    d = D.Disk(writable=True)
    m = machine(d)
    out, _ = bsave(m, "T.BIN", 0xC000, 0xC00F, tail=",49152")
    check(out == {"end": "err", "a": 2} and not d.writes and d.dir_entry("T.BIN") is None,
          f"one address: exit {out}, nothing written")

    # four addresses, or an exec and ,S: Syntax error, nothing created
    for tail in (",49152,49167,1,2", ",49152,49167,1,S", ",49152,49167,S,1"):
        d = D.Disk(writable=True)
        m = machine(d)
        out, _ = bsave(m, "T.BIN", 0xC000, 0xC00F, tail=tail)
        check(out == {"end": "err", "a": 2} and not d.writes, f"{tail}: exit {out}, nothing written")

    # no disk: nothing can be read -- 70 pending, nothing written
    d = D.Disk(writable=True, fail_read={0, 1})   # sector 1 (the media ID) and the boot sector
    m = machine(d)
    out, _ = bsave(m, "T.BIN", 0xC000, 0xC00F, data=b"\x00" * 16)
    check(out == {"end": "err", "a": 70} and not d.writes, f"no disk: exit {out}, nothing written")

    # write protect: the create's first write fails -- 68
    d = D.Disk(wprot=True)
    m = machine(d)
    out, _ = bsave(m, "T.BIN", 0xC000, 0xC00F, data=b"\x00" * 16)
    check(out == {"end": "err", "a": 68}, f"write protect: exit {out} (want error 68)")

    # disk full (one free cluster = 1024 B, image 7 + 2000 B): 66, and the file is its header and a Ctrl-Z,
    # as the CF-3300 stamps it (evidence/AE_diskfullstamp.out, row bstamp)
    d = D.Disk(writable=True, free=1)
    m = machine(d)
    out, _ = bsave(m, "F.BIN", 0x9000, 0x9000 + 1999, data=bytes(2000))
    check(out == {"end": "err", "a": 66}, f"disk full: exit {out} (want error 66)")
    body, _ = d.read_file("F.BIN")
    want = D.header(0x9000, 0x9000 + 1999, 0x9000) + b"\x1a"
    check(body == want, f"disk full: the header and $1A are kept ({(body or b'').hex(' ')})")

    # exactly fits: one free cluster, 7 + 1017 = 1024 B
    d = D.Disk(writable=True, free=1)
    m = machine(d)
    pat = bytes(range(256)) * 4
    out, tlen = bsave(m, "X.BIN", 0x9000, 0x9000 + 1016, data=pat[:1017])
    check(out == {"end": "stmt", "hl": TEXT + tlen}, f"fits to the byte: exit {out}")
    body, _ = d.read_file("X.BIN")
    check(body == D.header(0x9000, 0x9000 + 1016, 0x9000) + pat[:1017], "fits to the byte: the whole image")

    # tokenised SAVE: NULO's open in mode $80, then H.BINS in BASIC's frame
    d = D.Disk(writable=True)
    m = machine(d)
    s = m.sym
    prog = bytes([0x07, 0x80, 0x0A, 0x00, 0x91, 0x31, 0x00, 0x00, 0x00])
    base = 0x8001
    m.poke(base, prog)
    m.poke_w(s["TXTTAB"], base)
    m.poke_w(s["VARTAB"], base + len(prog))
    opened = D.open_block(m, "P.BAS", 0x80)
    out = D.hook_frame(m, "ms_bins", words=(0x1111, 0x2222, 0x3333), hl=0x4444)
    body, _ = d.read_file("P.BAS")
    check(not opened and out == {} and body == b"\xFF" + prog and D.word(m, "PTRFIL") == 0,
          f"SAVE: open {opened}, exit {out}, file {body!r} (want $FF + the image), PTRFIL "
          f"{D.word(m, 'PTRFIL')}")

    if D.FAILS:
        print(f"\n{len(D.FAILS)} FAILED")
        return 1
    print("\nALL PASS -- BSAVE and tokenised SAVE write to disk")
    return 0


if __name__ == "__main__":
    sys.exit(main())
