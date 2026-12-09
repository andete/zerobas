"""Host test for LOAD of a tokenised file reading it in place, as the CF-3300 does
(ms_binl / hdl_direct, disk/kernel-hooks.asm), after NULO's open (msn_open).

The CF-3300's read commands land each full sector at its final address (HL steps $200
a command); only the first (the $FF marker's) and the last partial sector pass through
a buffer (scratchpad/fdccmd_cf1107.out). The program is copied, never walked: whatever
the bytes after the marker are is what lands at TXTTAB, and VARTAB is the end of them.
Each row runs the open and ms_binl on the FAT12 model of test_hk_dpbload and checks the
exit (fb_stmt_end on BUF, or hk_err_exit), the bytes at TXTTAB and VARTAB:
  * a 3.7 KB (8-sector) program whose bodies straddle its sector edges: bytes exact,
    VARTAB = TXTTAB + its length, BUF holding the direct-mode line `:CLEAR` (LOAD) or
    `:RUN` (LOAD ,R, FILNAM+0 = $FF), the file closed;
  * the same file ending early (a directory size cut on and around sector edges): the
    bytes the file has, VARTAB at their end;
  * a sector read that fails mid-file ends the program at that sector;
  * STKTOP around the file's end: a file that would reach STKTOP is out of memory (7)
    before any data sector beyond the first is read, and nothing is stored;
  * a chain across the FAT-sector straddle loads exactly with no FAT sector read for
    the chain, and every full data sector's read lands at its final address, $200 apart;
    fragmented chains (one and three breaks) load exactly, each full sector still at
    its own final address. (Reading runs of consecutive clusters in one DSKIO, as the
    CF-3300 does, measured slower here: disk/kernel-hooks.asm hd_full.)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_hk_dpbload as D  # noqa: E402  (the FAT12 model, the hook exits and the disk build)

BODIES = [1, 7, 250, 33, 128, 200, 5, 90, 250, 250, 17, 64, 3, 180]
AT = 0x8001
BUF = 0xF55E


def program(base=AT, nlines=34):
    """A tokenised image (after the $FF marker) linked from `base`, then the $0000 end link."""
    out, addr = bytearray(), base
    for k in range(nlines):
        body = bytes((0x41 + (k + i) % 26) for i in range(BODIES[k % len(BODIES)]))
        rec = (10 * (k + 1)).to_bytes(2, "little") + body + b"\x00"
        nxt = addr + 2 + len(rec)
        out += nxt.to_bytes(2, "little") + rec
        addr = nxt
    return bytes(out) + b"\x00\x00"


def machine(data, size=None, at=AT, stktop=None, fail=()):
    d = D.Disk()
    d.add_file("P.BAS", data, size)
    d.fail_read.update(fail)
    m = D.machine(d)
    m.poke_w(m.sym["TXTTAB"], at)
    m.poke_w(m.sym["VARTAB"], 0x1234)           # stale: LOAD must set it
    if stktop is not None:
        m.poke_w(m.sym["STKTOP"], stktop)
    return m, d


def line(token):
    return b":" + bytes([token]) + bytes(3)


def vartab(m):
    return D.word(m, "VARTAB")


def logged(m, log):
    """Log every sector read as (sector, destination), through both doors of read_sector."""
    s = m.sym
    orig = m.traps[s["read_sector"]]

    def counting(mm):
        log.append((mm.cpu.de, mm.cpu.hl))
        orig(mm)
    m.traps[s["read_sector"]] = counting
    if "read_sector_nh" in s:       # frs_to's door past the check
        m.traps[s["read_sector_nh"]] = counting


def run():
    D.build()
    fails = 0

    def check(ok, msg):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {msg}")

    img = b"\xff" + program()
    n = len(img)

    # whole file, LOAD and LOAD ,R
    for run_flag, tok, what in ((False, 0x92, "LOAD :CLEAR"), (True, 0x8A, "LOAD,R :RUN")):
        m, _ = machine(img)
        out = D.load(m, "P.BAS", run_flag)
        got = bytes(m.peek(AT, vartab(m) - AT))
        check(out == {"end": "stmt", "hl": BUF} and got == img[1:] and m.peek(BUF, 5) == line(tok)
              and D.word(m, "PTRFIL") == 0 and D.word(m, "CURLIN") == 0xFFFF,
              f"{what}: exit {out}, {len(got)} B at TXTTAB (want {n - 1}, the same bytes), "
              f"BUF {m.peek(BUF, 5).hex()}, file closed, direct mode")

    # the file ending early: the bytes it has
    for cut in (1, 2, 3, 5, 200, 511, 512, 513, 1023, 1024, 1025, 1536, 2047, 2048,
                2600, 3000, n - 3, n - 1):
        m, _ = machine(img, cut)
        out = D.load(m, "P.BAS")
        got = bytes(m.peek(AT, vartab(m) - AT))
        check(out.get("end") == "stmt" and got == img[1:cut],
              f"file ends at byte {cut}: exit {out.get('end')}, {len(got)} B stored (want {cut - 1})")

    # a failed sector read ends the program at that sector (the 3rd data sector, a full one)
    m, _ = machine(img, fail=(D.FIRSTDATA + 2,))
    out = D.load(m, "P.BAS")
    want = 511 + D.SECSIZE
    check(out.get("end") == "stmt" and vartab(m) == AT + want
          and bytes(m.peek(AT, want)) == img[1:1 + want] and m.mem[AT + want] == 0,
          f"a read failing on the 3rd sector: exit {out.get('end')}, VARTAB ${vartab(m):04X} "
          f"(want ${AT + want:04X}), nothing stored past it")

    # STKTOP: in place iff the file's end is below it; else out of memory, nothing read
    plen = n - 1
    for slack in (40, 1, 0, -1, -200, -3000):
        stk = AT + plen + slack
        m, d = machine(img, stktop=stk)
        guard = bytes(m.peek(stk, 16))
        reads = []
        logged(m, reads)
        out = D.load(m, "P.BAS")
        data_reads = {sec for sec, _ in reads if sec >= D.FIRSTDATA}
        if slack > 0:
            ok = out.get("end") == "stmt" and bytes(m.peek(AT, plen)) == img[1:]
        else:
            ok = (out == {"end": "err", "a": 7} and data_reads <= {D.FIRSTDATA}
                  and m.peek(AT, 8) == bytes(8) and vartab(m) == 0x1234)
        check(ok and bytes(m.peek(stk, 16)) == guard,
              f"the file ends {-slack:+d} B past STKTOP: exit {out}, data sectors read "
              f"{sorted(data_reads)}, STKTOP..+16 {'untouched' if bytes(m.peek(stk, 16)) == guard else 'WRITTEN'}"
              f" ({'loaded' if slack > 0 else 'out of memory, only the open read the first sector'})")

    # a chain across the FAT-sector edge, and the reads counted: the mount reads the whole
    # FAT into the RAM image (D.SPF sectors) and the chain walk reads no sector, so the
    # FAT-sector reads are the mount's media read plus the image whatever the chain: 1 + D.SPF
    big = b"\xff" + program(nlines=120)
    for first, label in ((2, "contiguous from cluster 2"), (338, "from cluster 338, across the straddle")):
        d = D.Disk()
        d.next_clus = first
        d.add_file("P.BAS", big)
        m = D.machine(d)
        m.poke_w(m.sym["TXTTAB"], AT)
        reads = []
        logged(m, reads)
        out = D.load(m, "P.BAS")
        s = m.sym
        end = vartab(m)
        nclus = -(-len(big) // (D.SPC * D.SECSIZE))
        secs = sorted(set((c * 3 // 2) // D.SECSIZE for c in range(first, first + nclus)))
        fatreads = [sec for sec, _ in reads if D.RESERVED <= sec < D.RESERVED + D.SPF]
        # a LOAD writes no FAT, so the image is clean after (IMG_ST bit 7)
        check(out.get("end") == "stmt" and bytes(m.peek(AT, end - AT)) == big[1:]
              and not m.mem[s["IMG_ST"]] & 0x80,
              f"{label}: exit {out.get('end')}, {end - AT} B = the program's bytes, "
              f"the image clean after (IMG_ST ${m.mem[s['IMG_ST']]:02X})")
        want = 1 + D.SPF
        check(len(fatreads) == want,
              f"{label}: {len(fatreads)} FAT-sector reads (want {want}: the mount's media read and "
              f"its FAT image -- none for the chain, which touches FAT sectors {secs}) for {nclus} clusters")
        # the design: the data sectors after the first land IN PLACE, $200 apart
        buf = s["FAT_DBUF"]
        full = (len(big) - D.SECSIZE) // D.SECSIZE
        inplace = [h for _, h in reads if h not in (buf, s["FAT_MBUF"]) and _ >= D.FIRSTDATA]
        want_in = [AT + (D.SECSIZE - 1) + k * D.SECSIZE for k in range(full)]
        check(inplace == want_in,
              f"{label}: {len(inplace)} data sectors read in place at "
              f"${inplace[0] if inplace else 0:04X}..${inplace[-1] if inplace else 0:04X} step $200 "
              f"(want {len(want_in)})")

    # --- fragmented chains: exact, every full sector at its final address ---
    def frag_disk(data, moves):
        """`data` laid out from cluster 2, then each cluster in `moves` relocated
        (old -> new): its sectors copied, the chain relinked around it."""
        d = D.Disk()
        d.add_file("P.BAS", data)
        nclus = -(-len(data) // (D.SPC * D.SECSIZE))
        chain = list(range(2, 2 + nclus))
        for old, new in moves.items():
            for k in range(D.SPC):
                d.sec[D.FIRSTDATA + (new - 2) * D.SPC + k] = d.sec.pop(D.FIRSTDATA + (old - 2) * D.SPC + k)
            d.set_fat(old, 0)
            chain[chain.index(old)] = new
        for a, b in zip(chain, chain[1:] + [0xFFF]):
            d.set_fat(a, b)
        d.sync_fat()
        return d, chain

    for moves, label in (({}, "a contiguous file"),
                         ({7: 40, 8: 41}, "two clusters moved away (one gap, rejoined)"),
                         ({5: 60, 9: 30, 12: 50}, "three scattered clusters")):
        d, chain = frag_disk(big, moves)
        m = D.machine(d)
        m.poke_w(m.sym["TXTTAB"], AT)
        reads = []
        logged(m, reads)
        out = D.load(m, "P.BAS")
        s = m.sym
        ok = out.get("end") == "stmt" and bytes(m.peek(AT, vartab(m) - AT)) == big[1:]
        # the full sectors after the first: each from its chain position to its own address
        full = (len(big) - D.SECSIZE) // D.SECSIZE
        secs = [D.FIRSTDATA + (c - 2) * D.SPC + k for c in chain for k in range(D.SPC)][1:1 + full]
        want = [(x, AT + (D.SECSIZE - 1) + k * D.SECSIZE) for k, x in enumerate(secs)]
        got = [g for g in reads if g[0] >= D.FIRSTDATA and g[1] not in (s["FAT_DBUF"], s["FAT_MBUF"])]
        check(ok and got == want,
              f"{label}: exit {out.get('end')}, program {'exact' if ok else 'WRONG'}; "
              f"{len(got)} full sectors each read from its chain position to its own address "
              f"(want {len(want)})")
    return fails


if __name__ == "__main__":
    f = run()
    print(f"{'OK' if not f else 'FAILED'}: {f} failure(s)")
    sys.exit(1 if f else 0)
