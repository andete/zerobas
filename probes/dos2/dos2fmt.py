#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2fmt -- 67h, formatting and new boot sectors: the results, the calls of the disk driver, and what is on the disk after each row.

    python3 probes/dos2/dos2fmt.py [--record | --rom build/dos2.rom] [--machine NAME] [SET...]       --record: what 2.20 does on the NMS 8250

CLEAN-ROOM: registers at the disk ROM's published entries, and disks we made. Of a boot sector only its fields up to 2Fh are shown; of the program behind them only
whether it changed. The volume id's four bytes are random: shown as "id".
"""
import argparse
import concurrent.futures
import difflib
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dos2calls as d2  # noqa: E402
import probe_tmp  # noqa: E402,F401
S = d2.S
WHERE = os.path.join(d2.ROOT, "evidence", "dos2k_format_220.out")
SLOT = {"Philips_NMS_8250": (3, 3), "Sony_HB-F700P": (3, 0), "zerobas_MSX2_EU_DISK": (3, 1)}
d2.RESULT[0x67] = "B HL"
EMPTY = open(os.path.join(d2.ROOT, "disk", "empty720.dsk"), "rb").read()
TCL = r"""
set ::log {}
proc drv {n} {
  if {![pc_in_slot %(ps)d %(ss)d]} return
  if {$n eq "DSKFMT"} { lappend ::log [format "DSKFMT A=%%%%02X D=%%%%02X HL=%%%%04X BC=%%%%04X" [reg A] [reg D] [reg HL] [reg BC]] }
  if {$n eq "CHOICE"} { lappend ::log CHOICE }
  if {$n eq "DSKIO"} { lappend ::log [format "%%%%s A=%%%%02X B=%%%%02X sector %%%%d" [expr {[reg F] & 1 ? "write" : "read"}] [reg A] [reg B] [reg DE]] }
}
foreach {at name} {0x4010 DSKIO 0x4019 CHOICE 0x401C DSKFMT} { debug set_bp $at {} "drv $name" }
rename row row0
proc row {} { file copy -force {%(img)s} "%(img)s.$::n"; puts $::o "LOG $::log"; set ::log {}; row0 }
debug set_bp %%(rowdone)d {} {set ::log $::log}
after time 16.5 {diska {%(img)s}}
"""


def bad(**k):
    """the empty disk with other bytes in its boot sector"""
    b = bytearray(EMPTY)
    for at, v in k.items():
        b[int(at[1:], 16):int(at[1:], 16) + len(v)] = v
    return bytes(b)


def small(kind):
    """an empty disk of another format: (media, root entries, sectors, clusters' sectors, FAT's sectors, track's sectors, heads)"""
    media, root, total, spc, fat, spt, heads = kind
    b = bytearray(EMPTY[:512]) + bytes(total * 512 - 512)
    b[0x0B:0x1C] = (512).to_bytes(2, "little") + bytes([spc, 1, 0, 2]) + root.to_bytes(2, "little") + total.to_bytes(2, "little") + bytes([media, fat, 0, spt, 0, heads, 0])
    for f in (512, 512 * (1 + fat)):
        b[f:f + 3] = bytes([media, 255, 255])
    return bytes(b)


def sets():
    f = lambda label, b=1, a=0, hl=0x8000, de=0x4000, **k: (label, 0x67, dict(A=a, B=b, HL=hl, DE=de, **k))
    alloc, dparm = ("ALLOC", 0x1B, dict(DE=0x0100)), ("DPARM", 0x31, dict(DE=d2.BUF, A=0, HL=1, show=d2.BUF))
    out = {"calls": ([f("CHOICE of the current drive", 0), f("CHOICE of A:"), f("CHOICE of drive 3", 3), f("CHOICE of H:", 8), f("CHOICE of drive 9", 9), f("choice 0Ah", 1, 0x0A), f("choice 80h", 1, 0x80), f("choice FDh", 1, 0xFD)]
                     + [f(f"choice 9, buffer {h:04X} size {n:04X}", 1, 9, h, n) for h, n in ((0x8000, 0x4000), (0x7000, 0x4000), (0x4000, 0x8000), (0x3F00, 0x8000), (0xB800, 0x1000), (0xBFFF, 0x0100), (0, 0), (0x8000, 0), (0x8000, 0xFFFF), (0x9000, 0x0100), (0xD000, 0x6000))]
                     + [f("format drive 3", 3, 1), f("new boot sector on drive 3", 3, 0xFF)], EMPTY)}
    files = [("CREATE directory", 0x44, dict(DE=S("SUB"), B=0x10)), ("CHDIR", 0x5A, dict(DE=S("SUB"))), ("CREATE", 0x44, dict(DE=S("X.DAT"), save=1)), ("WRITE", 0x49, dict(b=1, DE=0xC000, HL=700))]
    after = [("GETCD", 0x59, dict(B=1, DE=d2.BUF, show=d2.BUF)), ("WRITE", 0x49, dict(b=1, DE=0xC000, HL=3)), ("CLOSE", 0x45, dict(b=1)), ("a search", 0x40, dict(DE=S("\\*.*"), B=0x17, IX=d2.F1))]
    out["double"] = (files + [f("format, choice 2", 1, 2), alloc, dparm] + after, EMPTY)
    out["single"] = ([f("format, choice 1", 1, 1), alloc, dparm, f("format, choice 3", 1, 3)], EMPTY)
    out["again"] = ([f("format an unformatted disk", 1, 2), dparm], bytes(737280))
    for n, a in (("ff", 0xFF), ("fe", 0xFE)):
        out[n] = (files + [f(f"new boot sector {a:02X}", 1, a), dparm, *after, f("again", 1, a), dparm], EMPTY)
    for k, img in {"zeros": bad(_0=bytes(512)), "e5": bad(_0=b"\xE5" * 512), "nojump": bad(_0=b"\0"), "volid": bad(_20=b"VOL_ID\0\x12\x34\x56\x78"), "undelete": bad(_20=b"VOL_ID\1\x12\x34\x56\x78"),
                   "nospc": bad(_d=b"\0"), "nototal": bad(_13=b"\0\0"), "noheads": bad(_18=bytes(4)), "nofatmedia": bad(_200=bytes(3), _800=bytes(3)), "filled": bad(_3=b"MYNAME!!", _2b=b"\x11\x22\x33\x44\x55"), "hidden": bad(_1c=b"\x77\x66"),
                   "wrong": bad(_0=bytes(512), _b=b"\0\2\1\1\0\2\x40\0\x68\1\xFC\2\0\x09\0\1\0"),
                   "f8": small((0xF8, 112, 720, 2, 2, 9, 1)), "f8zeros": bytes(512) + small((0xF8, 112, 720, 2, 2, 9, 1))[512:], "f9zeros": bytes(512) + EMPTY[512:], "fazeros": bytes(512) + small((0xFA, 112, 640, 2, 1, 8, 1))[512:], "fczeros": bytes(512) + small((0xFC, 64, 360, 1, 2, 9, 1))[512:],
                   "fezeros": bytes(512) + small((0xFE, 64, 320, 1, 1, 8, 1))[512:], "ffzeros": bytes(512) + small((0xFF, 112, 640, 2, 1, 8, 2))[512:], "fbzeros": bytes(512) + small((0xFB, 112, 1280, 2, 2, 8, 2))[512:],
                   "fdzeros": bytes(512) + small((0xFD, 112, 720, 2, 2, 9, 2))[512:], "f0zeros": bytes(512) + small((0xF0, 112, 1440, 2, 3, 9, 2))[512:]}.items():
        for a in (0xFE, 0xFF):
            out[f"{k}-{a:02x}"] = ([f(f"new boot sector {a:02X}", 1, a), dparm], img)
    out["codes"] = ([f(f"code {a:02X}", 1, a) for a in (0x80, 0x82, 0xFC, 0xFE, 0x7F, 0x40, 0x81, 0xFB)], EMPTY)
    for k, img in list(out.items()):
        if k.endswith("-fe") and k[:-3] not in ("volid", "undelete", "filled", "hidden", "f8"):
            out["see-" + k[:-3]] = ([dparm, ("a search", 0x40, dict(DE=S("*.*"), IX=d2.F1))], img[1])
    # which fields make 2.20 ask the driver instead: the media byte F8h in the FAT shows it, for that format is another one
    for k, img in {"size256": bad(_b=b"\0\1"), "size1024": bad(_b=b"\0\4"), "size513": bad(_b=b"\1\2"), "spc3": bad(_d=b"\3"), "spc4": bad(_d=b"\4"), "spc128": bad(_d=b"\x80"), "spc64": bad(_d=b"\x40"), "res0": bad(_e=b"\0\0"), "res9": bad(_e=b"\x09\0"),
                   "res256": bad(_e=b"\0\1"), "fats0": bad(_10=b"\0"), "fats3": bad(_10=b"\3"), "fats8": bad(_10=b"\x08"), "root0": bad(_11=b"\0\0"), "root17": bad(_11=b"\x11\0"), "root256": bad(_11=b"\0\1"), "media0": bad(_15=b"\0"),
                   "mediaf0": bad(_15=b"\xF0"), "mediaf8": bad(_15=b"\xF8"), "spf0": bad(_16=b"\0\0"), "spf13": bad(_16=b"\x0D\0"), "spf256": bad(_16=b"\3\1"), "total10": bad(_13=b"\x0A\0")}.items():
        img = bytearray(img)
        img[0x200] = img[0x800] = 0xF8
        out["bpb-" + k] = ([dparm], bytes(img))
    out["protected"] = ([f("format", 1, 2), f("new boot sector", 1, 0xFF), f("CHOICE")], EMPTY)
    out["none"] = ([f("CHOICE"), f("format, no disk", 1, 2, eject=True), f("CHOICE, no disk"), f("new boot sector, no disk", 1, 0xFF)], EMPTY)
    return out


def shape(b, before, fn):
    """the disk B in a line or two, against the one before the row"""
    if b == before:
        return ["      disk: as it was"] if fn == 0x67 else []
    h = lambda x, y: b[x:y].hex(" ")
    out = [f"boot sector {h(0, 3)} {b[3:11]!r}, {h(0x0B, 0x1E)}, {h(0x1E, 0x20)}, " + (f"VOL_ID {b[0x26]:02x} id" + (" with bit 7 set" if any(x > 127 for x in b[0x27:0x2B]) else "") if b[0x20:0x26] == b"VOL_ID" else h(0x20, 0x2B)) + f", {h(0x2B, 0x30)}; the program " + ("as it was" if b[0x30:512] == before[0x30:512] else "changed")]
    if b[512:] != before[512:]:
        n, root, media = int.from_bytes(b[0x16:0x18], "little"), int.from_bytes(b[0x11:0x13], "little"), b[0x15]
        fats = [b[512 * (1 + i * n):512 * (1 + (i + 1) * n)] for i in (0, 1)]
        r = 512 * (1 + 2 * n)
        rt = b[r:r + root * 32]
        data = b[r + root * 32:int.from_bytes(b[0x13:0x15], "little") * 512]
        out.append("; ".join(f"FAT {i + 1}: {x[:3].hex(' ')}" + (" and zeros" if not any(x[3:]) else " and more") for i, x in enumerate(fats)) + f"; root directory {'zeros' if not any(rt) else 'not empty'}; data {data[:1].hex() + ' everywhere' if len(set(data)) == 1 else 'mixed'}, {len(data)} bytes")
    return ["      disk: " + x for x in out]


def job(a, name):
    rows, img = sets()[name]
    td = tempfile.mkdtemp(prefix="dos2fmt_")
    p = os.path.join(td, "d.dsk")
    open(p, "wb").write(img)
    if name == "protected":
        os.chmod(p, 0o444)
    m = a.machine or "Philips_NMS_8250"
    args = ["-machine", m] + (["-cart", a.rom, "-romtype", "MSXDOS2"] if a.rom else ["-ext", "msxdos2"])
    ps, ss = SLOT[m]
    logs = []
    got = d2.run(args, rom=True, blocks=rows, extra=(TCL % dict(img=p, ps=ps, ss=ss)), logs=logs)
    out, n, before = [], -1, img
    for x in got:
        if not x.startswith(" ") and n + 1 < len(rows):
            n += 1
            new = [re.sub(r"  \| .*", "", x)]
            if a.machine and rows[n][1] == 0x67 and not rows[n][2]["A"]:    # where the text lies in our disk ROM may change with every build
                new[0] = re.sub(r" HL=[4-7]\w{3}\b", " HL=a text in the disk ROM", new[0])
            if " A=9D" in new[0]:
                new[0] = new[0].split(" HL=")[0]
            if rows[n][1] == 0x67 and rows[n][2]["A"]:
                new[0] = new[0].split(" B=")[0]
            seq = re.findall(r"\{([^}]*)\}|(CHOICE)", logs[n][4:]) if n < len(logs) else []
            seq = [a or b for a, b in seq]
            f = f"{p}.{n}"
            tail = []
            if os.path.exists(f):
                b = open(f, "rb").read()
                tail = shape(b.ljust(max(len(b), len(before)), b"\0"), before, rows[n][1])
                before = b
            out += new + (["      driver: " + "; ".join(x for x in seq if not x.startswith("read"))] if rows[n][1] == 0x67 and seq else []) + tail
        elif x.startswith(("      buffer", "      DISK", "      BREAK", "NOT")) and not x.startswith(("      DISK FAULT",)):
            x = re.sub(r"^(      buffer = (?:\w\w ){20})(?!ff ff ff ff|12 34 56 78|00 00 00 00)(?:[0-7]\w ){4}", r"\1id ", x)
            out.append(re.sub(r" SP=\w+", "", x))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true"); ap.add_argument("--rom"); ap.add_argument("--machine"); ap.add_argument("sets", nargs="*")
    a = ap.parse_args()
    names = a.sets or list(sets())
    global WHERE
    who = "2.20"
    if a.machine:                               # another driver has other formats: our kernel's answers there, reviewed against 2.20's when they were recorded
        WHERE, who = WHERE.replace("_220", "_zb"), "recorded"
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("DOS2_JOBS", 3))) as ex:
        got = dict(zip(names, ex.map(lambda n: job(a, n), names)))
    old = {x.split("\n")[0]: x.rstrip("\n").split("\n")[1:] for x in open(WHERE).read().split("\n== ")[1:]} if os.path.exists(WHERE) else {}
    if a.record and bool(a.rom) == bool(a.machine):
        new = {**old, **got}
        open(WHERE, "w").write((f"# command: python3 probes/dos2/dos2fmt.py --record --rom build/dos2.rom --machine {a.machine}; our kernel on disk.rom's driver\n" if a.machine else "# command: python3 probes/dos2/dos2fmt.py --record; kernel 2.20, -machine Philips_NMS_8250 -ext msxdos2\n") + "".join(f"== {n}\n" + "\n".join(new[n]) + "\n" for n in sets() if n in new))
        print(" ".join(f"{n}: {len(v)}{' UNFINISHED' if any(x.startswith('NOT') for x in v) else ''}" for n, v in got.items()))
        return 0
    bad_ = 0
    for n in names:
        if not a.rom and not a.record:
            print("==", n, *got[n], sep="\n")
        d = [x for x in difflib.unified_diff(old[n], got[n], who, "now", lineterm="", n=0) if not x.startswith("@@")]
        bad_ += bool(d)
        print(f"{n}: " + (f"the same as {who}, {len(got[n])} lines" if not d else "\n".join(d)))
    return 1 if bad_ else 0


if __name__ == "__main__":
    sys.exit(main())
