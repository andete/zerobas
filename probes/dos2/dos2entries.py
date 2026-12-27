#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2entries.py -- the fixed addresses in a disk ROM's page 1 that MSX-DOS 1 calls, on an MSX-DOS 2 kernel: does each do what $F37D does?

    python3 probes/dos2/dos2entries.py --record            kernel 2.20: evidence/dos2k_entries_220.out
    python3 probes/dos2/dos2entries.py --rom build/dos2.rom   ours against it
    python3 probes/dos2/dos2entries.py --show MACHINE [ARG...]   another machine

The disk is ours: a boot sector that loads MSXDOS.SYS, and an MSXDOS.SYS of our own (dos2entries.asm) that makes a table of calls. The table is run
twice: with the calls at their fixed addresses, and at $F37D with the function's number in C. The addresses: disk/docs/index-by-address.md.
Left out of the comparison: registers in which a function answers nothing.
CLEAN-ROOM: registers at our own program's call and at its return, memory of our own program, the screen, the disk we made.
"""
import concurrent.futures
import hashlib
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dos2calls as d  # noqa: E402
import probe_tmp  # noqa: E402,F401

OUT = os.path.join(d.ROOT, "evidence", "dos2k_entries_220.out")
NMS = ["-machine", "Philips_NMS_8250"]
# at $C01E: carry clear: return. FOPEN the FCB behind it, DTA = $0100, RDBLK $3F00 bytes, jump there
BOOT = bytes.fromhex("D0 1150C0 0E0F CD7DF3 110001 0E1A CD7DF3 210100 225EC0 21003F 1150C0 0E27 CD7DF3 C30001".replace(" ", ""))
FCB, FCB2, DTA, TXT = 0x8100, 0x8140, 0x8200, 0x1000
ENTRY = {0x01: 0x5445, 0x02: 0x53A7, 0x06: 0x5454, 0x07: 0x5462, 0x08: 0x544E, 0x0A: 0x50E0, 0x0B: 0x543C, 0x0C: 0x41EF, 0x0D: 0x509F, 0x0E: 0x50D5, 0x0F: 0x4462, 0x10: 0x456F,
         0x11: 0x4FB8, 0x12: 0x5006, 0x13: 0x436C, 0x14: 0x4775, 0x15: 0x477D, 0x16: 0x461D, 0x17: 0x4392, 0x18: 0x504E, 0x19: 0x50C4, 0x1A: 0x5058, 0x1B: 0x505D,
         0x21: 0x4788, 0x22: 0x4793, 0x23: 0x501E, 0x24: 0x50C8, 0x26: 0x47BE, 0x27: 0x47B2, 0x28: 0x47D1, 0x2A: 0x553C, 0x2B: 0x5552, 0x2C: 0x55DB, 0x2D: 0x55E6,
         0x2E: 0x55FF, 0x2F: 0x46BA, 0x30: 0x4720}


def fcb(name):
    return b"\0" + name.encode().ljust(11) + bytes(25)


RESULT = {0x1B: ("A", "BC", "DE", "HL"), "allocation of a wrong drive": ("A",), 0x2A: ("A", "DE", "HL"), 0x2B: ("A",), 0x2C: ("A", "DE", "HL"), 0x2D: ("A",), 0x2F: ("A",), 0x30: ("A",), 0xF1C9: ("A", "DE"), 0xF36E: ("BC", "DE", "HL"), 0xF365: ("A",), 0x8340: (), 0xF371: ("A",), 0xF374: ("A",),
          0x5183: ("A",)}     # where an answer is; A and HL otherwise
STEPS, DATA = [], bytearray()       # a step: (name, function or address or None, de, hl, a, b, memory to show, keys)


def data(b):
    DATA.extend(b)
    return TXT + len(DATA) - len(b)


def call(name, fn, de=0, hl=0, a=0, show=(), keys=""):
    STEPS.append((name, fn, de, hl, a, 0, show, keys))


def put(b, to):                     # bytes of ours to anywhere, page 1's RAM too
    STEPS.append(("", None, to, data(b), 0, len(b), (), ""))


def copy(src, to, n, show=()):
    STEPS.append(("", None, to, src, 0, n, show, ""))


F = (FCB, 16), (FCB + 32, 5)        # 18h-1Fh are the kernel's own
D = (DTA, 32),
call("get the work area", 0x4030, 0x1234, 0x5678)
call("the slot", 0x402D, 0x1234, 0x5678)
call("set date first", 0x2B, 0x0101, 1999)
for f in (0x0C, 0x19, 0x18, 0x0B):
    call({0x0C: "version", 0x19: "current drive", 0x18: "login", 0x0B: "console status"}[f], f)
call("select A:", 0x0E, 0)
call("select B:", 0x0E, 1)
call("select Z:", 0x0E, 25)
call("select A: again", 0x0E, 0)
call("allocation", 0x1B, 0, show=((0xF355, 16),))      # per drive the address of its parameter block
call("allocation of a wrong drive", 0x1B, 9)
call("set date", 0x2B, 0x0203, 1999)
call("get date again", 0x2A)
call("set a wrong date", 0x2B, 0x0D03, 1999)
call("set time", 0x2D, 0x0500, 0x0304)
call("set a wrong time", 0x2D, 0x0500, 0x1904)
call("get time", 0x2C)
call("verify on", 0x2E, 1)
call("verify off", 0x2E, 0)
call("set DTA", 0x1A, DTA)
put(fcb("DATA    TXT"), FCB)
call("open", 0x0F, FCB, show=F)
call("size", 0x23, FCB, show=F)
call("read sequentially", 0x14, FCB, show=F + D)
call("read sequentially on", 0x14, FCB, show=F + D)
call("set random", 0x24, FCB, show=F)
call("read randomly", 0x21, FCB, show=F + D)
put(b"\x10\0", FCB + 14)
put(b"\3\0\0\0", FCB + 33)
call("read a block", 0x27, FCB, 2, show=F + D)
call("read a block past the end", 0x27, FCB, 100, show=F)
put(fcb("DATA    TXT"), FCB)
call("open once more", 0x0F, FCB)
put(b"\0\2", FCB + 14)
call("DTA in page 1", 0x1A, 0x4800)
call("read a block into page 1", 0x27, FCB, 2, show=F)
copy(0x4800, DTA, 32, show=D)
call("DTA in page 0", 0x1A, 0x3000)
put(bytes(37 - 32), FCB + 32)
call("read a block into page 0", 0x27, FCB, 2, show=((0x3000, 32),))
call("DTA back", 0x1A, DTA)
put(fcb("NONE    TXT"), FCB2)
call("open what is not there", 0x0F, FCB2)
call("open with a wrong drive", 0x0F, data(b"\x09" + fcb("DATA    TXT")[1:]))
put(fcb("NEW     TXT"), FCB)
call("make", 0x16, FCB, show=F)
put(b"The first record of 128 bytes ".ljust(128, b"."), DTA)
call("write sequentially", 0x15, FCB, show=F)
call("write sequentially on", 0x15, FCB, show=F)
put(b"\5\0\0\0", FCB + 33)
call("write randomly", 0x22, FCB, show=F)
put(b"\7\0\0\0", FCB + 33)
call("write with zeroes", 0x28, FCB, show=F)
put(b"\x10\0", FCB + 14)
put(b"\1\0\0\0", FCB + 33)
call("write a block", 0x26, FCB, 3, show=F)
call("close", 0x10, FCB, show=F)
put(fcb("????????TXT"), FCB2)
call("search first", 0x11, FCB2, show=((DTA, 12), (DTA + 29, 4)))
call("search next", 0x12, FCB2, show=((DTA, 12), (DTA + 29, 4)))
call("search next, none", 0x12, FCB2)
put(b"\0NEW     TXT\0\0\0\0\0OLD     TXT" + bytes(10), FCB2)
call("rename", 0x17, FCB2)
call("rename once more", 0x17, FCB2)
put(fcb("OLD     TXT"), FCB2)
call("open the renamed", 0x0F, FCB2)
put(fcb("DATA    TXT"), FCB)
call("delete", 0x13, FCB)
call("delete once more", 0x13, FCB)
call("read a sector", 0x2F, 0, 0x0100, show=((DTA, 16), (DTA + 0x1C, 6)))
call("read a sector past the end", 0x2F, 1500, 0x0100)
put(b"Sector 1000", DTA)
call("write a sector", 0x30, 1000, 0x0100)
put(b"block of page 1!", 0x4400)
call("a block copy out of page 1", 0xF36E, 0x8300, 0x4400, show=((0x8300, 16),))
call("the slot register", 0xF365)
call("the serial port, in", 0xF371)
call("the serial port, out", 0xF374, a=0x41)
call("CR LF", 0x5183, 0x1234, 0x5678)
call("print a string by $F1C9", 0xF1C9, data(b"String\r\n$no"))
put(b"Page1\r\n$", 0x4400)
call("print a string in page 1 by $F1C9", 0xF1C9, 0x4400)
for c in b"\tA\7B\x01":
    call(f"print {c:02X}", 0x02, c)
call("print E=47h, A=46h", 0x02, 0x47, a=0x46)
for c in b"\tC\r\n":
    call(f"print {c:02X} directly", 0x06, c)
put(b"\xFB\x76\xC9", 0x8340)              # EI, HALT, RET: "no key" stays the answer until the next interrupt, so the two calls must lie between two
call("after an interrupt", 0x8340)
call("a key directly, none", 0x06, 0xFF)
call("a key directly", 0x06, 0xFF, keys="p")
call("read that key with echo", 0x01)
call("read a key without echo", 0x08, keys="m")
call("read a key directly", 0x07, keys="n")
put(b"\x14\0", 0x8300)
call("read a line", 0x0A, 0x8300, keys="line\\r", show=((0x8300, 7),))
put(b"\x14\0", 0x4300)
call("read a line into page 1", 0x0A, 0x4300, keys="page1\\r")
copy(0x4300, 0x8300, 9, show=((0x8300, 9),))
call("console status with a key", 0x0B, keys="q")
call("read that key", 0x08)
for what, fn, n, size, keys in (                                  # CON by a file control block: line after line, until one starts with Ctrl-Z
        ("a block, 200 of 1", 0x27, 200, 1, r"AB\rCD\r\x1a\r"), ("a block, 5 of 1", 0x27, 5, 1, r"ABCDEFGH\r"), ("a block, the rest of that line", 0x27, 200, 1, r"\x1aXY\r"),
        ("a block, 3 of 4", 0x27, 3, 4, r"ABCD\rEFGHIJKLM\r"), ("a block, Ctrl-Z in a line", 0x27, 200, 1, r"AB\x1aCD\r\x1aQ\r"), ("a sequential read", 0x14, 0, 128, r"AB\rCD\r\x1a\r"),
        ("a random read", 0x21, 0, 128, r"GH\r\x1a\r"), ("a block, Ctrl-Z at once", 0x27, 200, 1, r"\x1a\r"), ("a block of 4, the last not full", 0x27, 50, 4, r"AB\rC\r\x1a\r")):
    put(fcb("CON        "), FCB); call(f"CON, {what}: open", 0x0F, FCB)
    put(size.to_bytes(2, "little"), FCB + 14); put(b"\xAA" * 40, DTA)
    call(f"CON, {what}", fn, FCB, n, show=((DTA, 40), (FCB + 32, 5)), keys=keys)
call("reset the disks", 0x0D)
call("the start's set-up", 0x50A9, 0x1234, 0x5678)

# Not asked: $535D, whose words depend on what ended a program, and the addresses that do nothing we know of (disk/docs/fixed/).
# $F306 is 1 at a call of a fixed address, as MSXDOS.SYS has it: an entry whose answer is in HL clears it, else MSXDOS.SYS gives HL = B, A.
TCL = r"""
set save_settings_on_exit false; set throttle off
set ::o [open {%(out)s} w]; set ::n 0; set ::k {%(keys)s}; set ::show {%(show)s}
%(key)s
proc rd16 {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {$a + 1}]]} }
proc nr {} { expr {([rd16 0x%(step)s] - 0x%(table)s) / 14} }
proc mem {} { set s ""; foreach {a n} [lindex $::show [nr]] { binary scan [debug read_block memory $a $n] H* h; append s " | [format %%04X $a] $h" }; return $s }
proc regs {} { set s ""; foreach r {A BC DE HL} n {2 4 4 4} { append s [format "%%s %%0${n}X " $r [reg $r]] }; return $s }
proc flag {} { if {[rd16 [rd16 0x%(step)s]] == 0xF37D} { return "" }; return [expr {[debug read memory 0xF306] ? "" : "| the flag cleared"}] }
proc in0 {} { expr {[string index [get_selected_slot 0] 0] ne "0" && [rd16 0x100] == 0x0031 && [debug read memory 0x102] == 0xBF} }      ;# our program is in page 0
debug set_bp 0x%(where)s {[in0]} { if {[rd16 [rd16 0x%(step)s]] != 0xF37D} { debug write memory 0xF306 1 }; set kk [lindex $::k [nr]]; if {$kk ne ""} { __key [subst $kk] } }
debug set_bp 0x%(got)s {[in0]} { puts $::o "[nr] [regs][flag][mem]" }
debug set_bp 0x%(copied)s {[in0]} { if {[rd16 [rd16 0x%(step)s]] == 0} { puts $::o "[nr] [mem]" } }
proc bye {} { if {[catch {get_screen} s]} { set s "" }; puts $::o "SCREEN\n$s"; close $::o; exit }
debug set_bp 0x%(done)s {[in0]} { bye }
after time %(end)d bye
"""


def disk(prog):                     # a disk whose boot sector starts our own MSXDOS.SYS, on every kernel
    img = bytearray(open(os.path.join(d.ROOT, "disk", "empty720.dsk"), "rb").read())
    img[0:3], img[0x1E:0x1E + len(BOOT)], img[0x50:0x75] = b"\xEB\xFE\x90", BOOT, fcb("MSXDOS  SYS")
    img[0x1E:0x20] = b"\x18\x10"                    # over VOL_ID, which a turbo R wants for its MSX-DOS 2
    img[0x20:0x30], img[0x30:0x30 + len(BOOT)], img[0x70:0x95] = b"VOL_ID".ljust(16, b"\0"), BOOT.replace(b"\x50\xC0", b"\x70\xC0").replace(b"\x5E\xC0", b"\x7E\xC0"), fcb("MSXDOS  SYS")
    d.fat12_add(img, "MSXDOS", "SYS", prog)
    return img


def run(how, end=40):
    args, fixed = how
    with tempfile.TemporaryDirectory(prefix="dos2entries_") as td:
        p = lambda n: os.path.join(td, n)  # noqa: E731
        subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(HERE, "dos2entries.asm"), p("bin"), p("sym")], check=True, stderr=subprocess.DEVNULL)
        sym = {x.split()[0]: x.split()[2].rstrip("H") for x in open(p("sym"))}
        table = bytearray()
        w = lambda *v: b"".join((x & 0xFFFF).to_bytes(2, "little") for x in v)  # noqa: E731
        for name, fn, de, hl, a, n, show, keys in STEPS:
            if fn is None:
                table += w(0, 0, n, de, hl, 0, 0)
            else:
                addr = fn if fn > 255 else ENTRY[fn] if fixed else 0xF37D
                table += w(addr, a << 8, 0x10 if fn == 0xF36E else 0x5A00 + (fn if fn < 256 else 0), de, hl, 0x1111, 0x2222)
        table += w(1, 0, 0, 0, 0, 0, 0)
        prog = open(p("bin"), "rb").read()
        assert 0x100 + len(prog) == 0x200 and len(table) <= TXT - 0x200, len(table)
        prog = (prog + table).ljust(TXT - 0x100, b"\0") + DATA
        img = disk(prog)
        d.fat12_add(img, "DATA", "TXT", bytes(65 + i // 128 for i in range(700)))
        open(p("d.dsk"), "wb").write(img)
        open(p("t.tcl"), "w").write(TCL % dict(sym, out=p("o"), end=end, key=d.omsx_repl.key_proc(), keys=" ".join("{%s}" % s[7] for s in STEPS),
                                               show=" ".join("{%s}" % " ".join(f"{a} {n}" for a, n in s[6]) for s in STEPS)))
        r = subprocess.run(d.omsx_preflight.guarded([d.omsx_preflight.find_omsx(), *args, "-diska", p("d.dsk"), "-command", "set renderer none; set sound_driver null",
                                                     "-script", p("t.tcl")]), capture_output=True, timeout=100)
        text = open(p("o"), encoding="latin1").read() if os.path.exists(p("o")) else r.stderr.decode()
        after = open(p("d.dsk"), "rb").read()
    lines = []
    head, _, screen = text.partition("SCREEN\n")
    for x in head.splitlines():
        n, rest = x.split(" ", 1)
        s = STEPS[int(n)]
        if s[1] is None and "|" not in rest:
            continue
        rest = rest.strip()
        if s[1] is not None:                            # the registers that carry nothing: the kernel's own leftovers
            r = dict(zip(rest.split()[::2], rest.split()[1:8:2]))
            keep = RESULT.get(s[0], RESULT.get(s[1], ("A", "HL")))
            rest = " ".join(f"{k} {r[k]}" for k in ("A", "BC", "DE", "HL") if k in keep) + (" |" + rest.split("|", 1)[1] if "|" in rest else "")
        lines.append(f"{s[0] or '  the memory'}: {rest}")
    lines += ["screen: " + "".join(c if " " <= c < "\x7f" else "." for c in x).rstrip() for x in screen.splitlines() if x.strip()]
    if "SCREEN" not in text or f"{len(STEPS) - 1} " not in head:
        lines.append("STOPPED before the end")
    lines.append("disk: " + hashlib.sha256(after[512:]).hexdigest()[:16])
    return lines


def report(args):
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        fixed, f37d = ex.map(run, ((args, True), (args, False)))
    out = ["== at the fixed addresses", *fixed, "== at $F37D, where it differs"]
    out += [y for x, y in zip(fixed, f37d) if x != y] + ([] if len(fixed) == len(f37d) else [f"{len(f37d)} lines, not {len(fixed)}"])
    return out


def main():
    a = sys.argv[1:]
    if a[:1] == ["--show"]:
        print("\n".join(report(["-machine", *a[1:]])))
        return 0
    if a[:1] == ["--record"]:
        got = report([*NMS, "-ext", "msxdos2"])
        open(OUT, "w").write("# command: python3 probes/dos2/dos2entries.py --record; kernel 2.20, -machine Philips_NMS_8250 -ext msxdos2\n" + "\n".join(got) + "\n")
        print("\n".join(got))
        return 0
    got, want = report([*NMS, "-cart", a[1], "-romtype", "MSXDOS2"]), open(OUT, encoding="latin1").read().splitlines()[1:]
    bad = [f"  2.20: {x}\n  ours: {y}" for x, y in zip(want, got) if x != y] + ([] if len(got) == len(want) else [f"  {len(got)} lines, not {len(want)}"])
    print("\n".join(bad) or "dos2entries: the same as kernel 2.20")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
