#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: plays our own data through the published calls; what is read back is what our cartridge and the port log wrote. The 64
# voices in the reference's ROM are never recorded: a ROM voice's eight bytes are shown as "..".
"""MSX-MUSIC's FM BIOS (probes/bios/xfm.asm): the chip writes that each piece of music data gives.

    python3 probes/bios/xfm.py measure     the FS-A1GT, FS-A1WSX and FM-PAC
    python3 probes/bios/xfm.py ours        C-BIOS's turbo R and MSX2+ machines; an MSX1 and an MSX2 with the cartridge
    python3 probes/bios/xfm.py check       those against the FS-A1GT's answers in evidence/AE_xfm.out"""
import concurrent.futures
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path[:0] = [os.path.join(ROOT, d) for d in ("probes/lib", "probes/bios", "tools")]
os.environ["ZEROBAS_REFCACHE"] = "0"
import probe_tmp                                      # noqa: E402,F401
import tempfile                                       # noqa: E402
import biosl_run as br                                # noqa: E402

CODE, V = 0xC010, 0x1234                              # V in a tune: replaced by the address of USER, our own voice
USER = bytes((0x21, 0x02, 0x13, 0x04, 0xA5, 0xB6, 0x17, 0x28))


def tune(*ch, rhythm=None):
    """header and data: melody channels (nine, or six behind a rhythm part); a channel not given is empty"""
    n = 9 if rhythm is None else 6
    parts = ([] if rhythm is None else [bytes(rhythm)]) + [bytes(c) for c in ch] + [b""] * (n - len(ch))
    pos, head, data = 2 * len(parts), b"", b""
    for p in parts:
        p = p if p else b"\xFF"
        head += (pos + len(data)).to_bytes(2, "little")
        data += p if p[-1] == 0xFF else p + b"\xFF"
    return head + data


# name, data, times, frames[, flags: 1 no INIOPL first, 2 ten calls after MSTOP]
CASES = [
    ("one note", tune([48, 10]), 1, 14),
    ("every octave", tune([0, 2, 12, 2, 24, 2, 36, 2, 48, 2, 60, 2, 72, 2, 84, 2, 95, 2]), 1, 22),
    ("a scale", tune([x for k in range(12, 25) for x in (k, 1)]), 1, 16),
    ("volume, voice, sustain", tune([0x62, 0x73, 48, 3, 0x81, 50, 3, 0x80, 0x6F, 52, 3, 0x7F, 0x60, 53, 3]), 1, 16),
    ("legato", tune([0x85, 48, 3, 50, 3, 50, 3, 0x84, 52, 3, 52, 3]), 1, 18),
    ("Q", tune([x for q in range(1, 9) for x in (0x86, q, 48, 16)]), 1, 132),
    ("Q, short notes", tune([0x86, 4] + [x for n in range(1, 10) for x in (48, n)]), 1, 48),
    ("long note", tune([48, 255, 20, 50, 2]), 1, 200),
    ("length 0", tune([48, 0, 50, 3]), 1, 8),
    ("own voice", tune([0x83, V & 255, V >> 8, 48, 3, 0x72, 50, 2, 0x70, 51, 2]), 1, 10),
    ("rom voices", tune([x for v in (0, 1, 2, 3, 6, 10, 14, 20, 33, 48, 63, 0x83) for x in (0x82, v, 48, 2)]), 1, 28),
    ("nine channels", tune(*[[0x60 + k, 0x71 + k, 40 + k, 3 + k] for k in range(9)]), 1, 14),
    ("twice", tune([48, 3, 50, 2], [0x63, 55, 4]), 2, 14),
    ("for ever", tune([48, 3], [55, 5]), 0, 20),
    ("rhythm", tune([48, 6], rhythm=[0x30, 2, 0x28, 2, 0x24, 2, 0x22, 2, 0x21, 2, 0x3F, 2, 0x20, 2]), 1, 18),
    ("rhythm volume", tune([48, 6], rhythm=[0xBF, 3, 0x3F, 2, 0xB0, 7, 0x30, 2, 0xA1, 9, 0x21, 2, 0xA8, 1, 0x28, 2]), 1, 14),
    ("rhythm twice", tune([48, 6, 50, 1], [52, 2], rhythm=[0x30, 2, 0x28, 2]), 2, 20),
    ("nothing", tune(), 1, 3),
    ("what a repeat keeps", tune([48, 2, 0x65, 0x74, 0x80, 0x85, 50, 2, 0x86, 2, 52, 4, 0x84, 53, 8]), 2, 38),
    ("a rest after legato", tune([0x85, 48, 2, 0, 3, 50, 2, 0x84, 0, 2, 0, 1, 51, 2]), 1, 16),
    ("codes the book calls unused", tune([48, 2, 0x87, 50, 2, 0xA0, 51, 2, 0xFE, 52, 2]), 1, 14),
    ("pitch 1 and 95", tune([1, 1, 95, 1, 96 - 2, 1]), 1, 5),
    ("Q 0 and 9", tune([0x86, 0, 48, 8, 0x86, 9, 50, 8, 0x86, 8, 51, 8]), 1, 30),
    ("own voice after a rom voice", tune([0x82, 0x85, 48, 2, 0x83, V & 255, V >> 8, 48, 2]), 1, 6),
    ("rhythm bits 6 and 7", tune([48, 6], rhythm=[0x50, 2, 0x10, 2, 0xC8, 5, 0x88, 5, 0x28, 2]), 1, 10),
    ("rhythm longer than melody", tune([48, 2], rhythm=[0x30, 4, 0x28, 4]), 1, 10),
    ("MSTART, 255 times", tune([48, 1]), 255, 5),
    ("Q, odd lengths", tune([x for q in (3, 5, 7) for n in (2, 3, 5, 7, 11) for x in (0x86, q, 48, n)]), 1, 88),
    ("stopped", tune([0x81, 0x72, 48, 3, 50, 3], [55, 8]), 1, 2, 2),
    ("rhythm stopped", tune([0x73, 48, 3, 50, 3], rhythm=[0x30, 4, 0x28, 4]), 1, 2, 2),
    ("a melody after it without INIOPL", tune([48, 2], [50, 2], [51, 2], [52, 2]), 1, 4, 1),
    ("rhythm again without INIOPL", tune([48, 2], rhythm=[0xBF, 6, 0x30, 2]), 2, 6, 1),
    ("sustain while legato holds", tune([0x85, 48, 2, 0x80, 0x66, 50, 2, 0x81, 0, 2, 0x84, 0, 1, 53, 1]), 1, 9),
]


def source(cases):
    body, table, off = [], [], 0
    blk = open(os.path.join(ROOT, "probes/bios/xfm.asm")).read()
    user = "xfm_user:\n                db      " + ",".join(map(str, USER))
    for k, (_n, data, times, frames, *flags) in enumerate(cases):
        table.append(f"                dw      CODE + xfm_{k} - blk\n                db      {times}, {frames}, {sum(flags)}")
        i = data.find(bytes((V & 255, V >> 8)))
        s = lambda d: "\n".join("                db      " + ",".join(map(str, d[j:j + 32])) for j in range(0, len(d), 32))  # noqa: E731
        body.append(f"xfm_{k}:\n" + (s(data) if i < 0 else s(data[:i]) + "\n                dw      CODE + xfm_user - blk\n" + s(data[i + 2:])))
    return blk + "cases:\n" + "\n".join(table) + "\n                dw      0\n" + "\n".join(body) + "\n" + user + "\nblk_end:\n"


def run(machine, cases, ext=None):
    with tempfile.TemporaryDirectory(prefix="xfm_") as td:
        p = os.path.join(td, "xfm.asm")
        open(p, "w").write(source(cases))
        st = br.settings(open(p).read())
        if ext:
            st["plug"] = [("[ext %s; set ::conn printerport]" % ext, "simpl")]
        g = br.run(machine, br.build(p, td), st, td)
    if not g or not g.get("CAP"):
        return [f"NO READING (DONE {g and g.get('DONE')})"]
    b = bytes.fromhex(g["CAP"])
    out, k, last, line = [], -1, None, ""
    for i in range(0, len(b) - 2, 3):
        r, v, t = b[i:i + 3]
        if r == v == t == 0:
            break
        if r == 0xFC:
            out.append(f"FM BIOS in slot {v:02X}")
            continue
        if r == 0xFE:
            if line:
                out.append(line)
            k, last, line = k + 1, None, ""
            out.append(f"[{k}] {cases[k][0]}")
            continue
        if t >= 0xE0 and t < 0xF0:
            if t != last:
                out.append(line)
                line = "    " + ("after the last MSTOP:" if t == 0xE0 else ("WRTOPL 0E", "WRTOPL 30", "RDDATA 5", "RDDATA 45H", "MSTOP", "TSTBGM", "OPLDRV")[t - 0xE1] + ":")
                last = t
            line += {0xFB: f" SLTWRK+{v}", 0xFA: f"={v:02X}", 0xF9: f" {v:02X}", 0xF8: f" wrote {v}"}.get(r, f" out {r:02X}={v:02X}")
            continue
        if t != last:
            if line:
                out.append(line)
            line = "    " + {0xF0: "INIOPL", 0xF1: "MSTART", 0xF2: "MSTOP"}.get(t, f"{t}") + ":"
            last = t
        line += (" playing" if v else " ended") if r == 0xFD else f" {r:02X}={v:02X}" if r > 7 else f" {r:02X}=.." if t == 0xF0 or "rom voice" in cases[k][0] else f" {r:02X}={v:02X}"
    return out + [line]


OURS = [("zerobas_MSXTR_JP_DISK", None), ("zerobas_MSX2P_JP_DISK", None),
        ("zerobas_MSX1_EU_DISK", "zerobas-music"), ("zerobas_MSX2_EU_DISK", "zerobas-music")]


def facts(lines):
    """what a program can rely on: every chip write and TSTBGM's answer in its frame; of the registers after a call, those the
    Datapack says are kept; not in which slot the FM BIOS is"""
    out = []
    for ln in lines:
        if ln.startswith(("#", "FM BIOS")):
            continue
        ln = re.sub(r"SLTWRK\+\d+", "SLTWRK", ln.replace(" SLTWRK+1=42", ""))                   # that one is our BASIC's own mark
        ln = re.sub(r"^(    RDDATA \w+:) \w\w", r"\1", ln)                                      # all but F
        ln = re.sub(r"^(    TSTBGM:) \w\w (\w\w).*", lambda m: m[1] + (" 0" if m[2] == "00" else " plays"), ln)
        ln = re.sub(r"^(    MSTOP: out.*?)((?: \w\w)+) wrote.*", r"\1", ln)                      # none
        out.append(ln)
    return out


def main():
    todo = {"measure": [("Panasonic_FS-A1GT", None), ("Panasonic_FS-A1WSX", None), ("Philips_NMS_8250", "fmpac")],
            "ours": OURS, "check": OURS}[sys.argv[1]]
    check = sys.argv[1] == "check"
    ref = facts(open(os.path.join(ROOT, "evidence", "AE_xfm.out")).read().split("\n# ")[1].splitlines()[1:]) if check else []
    worst = 0
    if not check:
        print(f"# command: python3 probes/bios/xfm.py {sys.argv[1]}")
    halves = [CASES[:6], CASES[6:12], CASES[12:18], CASES[18:25], CASES[25:]]
    with concurrent.futures.ThreadPoolExecutor(5) as ex:
        jobs = [(m, e, [ex.submit(run, m, h, e) for h in halves]) for m, e in todo]
        for m, e, fs in jobs:
            got = [ln for f in fs for ln in f.result()]
            if not check:
                print(f"# {m}{' + ' + e if e else ''}\n" + "\n".join(got))
                continue
            case, bad, mine = "", [], facts(got)
            for p, q in zip(ref, mine):
                case = p if p.startswith("[") else case
                bad += [f"    {case}\n      ref  {p.strip()}\n      ours {q.strip()}"] if p != q else []
            n = len(bad) + abs(len(ref) - len(mine))
            print(f"  DIFF {m}{" + " + e if e else ""} ({n} line(s)):\n" + "\n".join(bad[:8]) if n else f"  SAME {m}{" + " + e if e else ""} ({len(CASES)} pieces of music, {len(ref)} lines)")
            worst |= n > 0
    return int(worst)


if __name__ == "__main__":
    sys.exit(main())
