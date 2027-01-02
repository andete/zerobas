#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: the disk image after statements typed at BASIC's prompt, on machines emulated in openMSX. No ROM byte is read and no
# code is followed; the only stop is the published hook H.CHGE, where BASIC waits for a key.
"""The disk after every disk statement, byte for byte: ours against the original machines of the same generation.

    python3 probes/disk/disksweep.py [-g GENERATION] [GROUP...]      both, and what differs
    python3 probes/disk/disksweep.py --record                        the originals' answers to evidence/disksweep_ref.out
    python3 probes/disk/disksweep.py --check [-g GENERATION]         ours against that file

Each statement is typed; when BASIC waits for a key again the image is kept. The free sectors of the disk are filled with a pattern of
their own, so a byte that should have stayed is seen too. The clock chip, where there is one, is set to a fixed time. What is
recorded per changed 32 bytes: the bytes themselves in the boot sector, the FAT and the directory, a checksum in the data.

What follows a file's last byte in its last sector is whatever the machine had in memory: it is blanked in every image before anything
else, so it is not compared, shown or recorded."""
import os
import subprocess
import sys
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "tools", "probes/dos2", "probes/basic")]
import probe_tmp  # noqa: E402,F401 -- temporary files go to the shared folder
from dos2calls import fat12_add, omsx_preflight as op, omsx_repl  # noqa: E402
from disksweep_cases import GROUPS, UNWRITTEN, prepare  # noqa: E402
from statesweep import GEN as KINDS  # noqa: E402

GEN = {k: v for k, v in KINDS.items() if not k.endswith("n")}       # the machines with a drive

REF = os.path.join(R, "evidence/disksweep_ref.out")
DATA = 14 * 512                                 # the first data sector of a 720 KB disk
TCL = r"""
set save_settings_on_exit false
set renderer none
set throttle off
set ::o [open {@D@/o} w]
set ::steps {@STEPS@}
set ::n 0
set ::dated 0
set ::sent 0
@KEY@
proc idle {} { expr {[peek16 0xF3F8] == [peek16 0xF3FA] && [peek 0xF41D] == 255} }
proc wait {} {
  if {!$::sent || ![idle]} { return }
  set ::sent 0
  after time 0.1 next
}
proc next {} {
  if {$::n > 0} {
    catch {diskmanipulator dir diska}
    file copy -force {@D@/a.dsk} [format {@D@/%03d.dsk} $::n]
    puts $::o "S $::n [peek 0xF414]"
  }
  if {$::n >= [llength $::steps]} { puts $::o "END"; close $::o; exit }
  poke 0xF414 0
  __key "[lindex $::steps $::n]\r"
  incr ::n
  set ::sent 1
}
proc look {} {
  if {[catch {get_screen} s]} { set s "" }
  if {[string first "Ok" $s] >= 0} { debug set_bp 0xFDC2 {} wait; next; return }
  if {[machine_info time] > 90} { puts $::o "X $s"; exit }
  if {!$::dated && [regexp -nocase {date|日付} $s]} { set ::dated 1; __key "\r" }
  after time 1 look
}
after time 3 look
after time 900 { puts $::o "X step $::n [get_screen]"; close $::o; exit }
"""
# The clock chip, block 0: 1987-04-05 14:23:46, as register,value. The tens go first and the day before the month: the chip rolls over
# at once at an hour 24 or a month 16, which the other order makes of some times of the day and the year.
CLOCKPROG = ["1 DATA5,1,4,4,3,2,2,3,1,4,0,6", "2 DATA6,5,8,0,7,5,10,0,9,4,12,0,11,7", "3 OUT180,13:OUT181,0:FORI=0TO12",
             "4 READR,A:OUT180,R:OUT181,A:NEXT"]


class Slack:
    """Blanks the bytes behind the end of every file, also after the file is gone, until a file covers them."""

    def __init__(self):
        self.at = set()

    def blank(self, img):
        img = bytearray(img)
        for e in range(7 * 512, DATA, 32):
            size, c = int.from_bytes(img[e + 28:e + 32], "little"), int.from_bytes(img[e + 26:e + 28], "little")
            if img[e] in (0, 0xE5) or img[e + 11] & 8 or not size:
                continue
            left = size
            while 2 <= c < 0xFF0 and left > 0:
                o = DATA + (c - 2) * 1024
                self.at -= set(range(o, o + min(left, 1024)))
                if left < 1024:
                    self.at |= set(range(o + left, o + (left + 511) // 512 * 512))
                left -= 1024
                f = 512 + c * 3 // 2
                w = img[f] | img[f + 1] << 8
                c = w >> 4 if c & 1 else w & 0xFFF
        for a in self.at:
            img[a] = 0
        return bytes(img)


def run(spec, group):
    kind, steps = GROUPS[group]
    m, *ext = spec.split("+")
    lines = CLOCKPROG + ["RUN", "NEW"] + steps
    assert max(map(len, lines)) < 39, max(lines, key=len)       # the key buffer
    quote = " ".join('"' + x.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("[", "\\[") + '"' for x in lines)
    with tempfile.TemporaryDirectory(prefix="dsw_") as d:
        img = prepare(bytearray(open(os.path.join(R, "disk/empty720.dsk"), "rb").read()), kind, fat12_add)
        open(d + "/a.dsk", "wb").write(img)
        open(d + "/t", "w").write(TCL.replace("@D@", d).replace("@KEY@", omsx_repl.key_proc()).replace("@STEPS@", quote))
        cmd = [op.find_omsx(), "-machine", m] + [x for e in ext for x in ("-ext", e)] + ["-diska", d + "/a.dsk", "-script", d + "/t"]
        try:
            err = subprocess.run(op.guarded(cmd), capture_output=True, timeout=170, text=True).stderr[-300:]
        except subprocess.TimeoutExpired:
            err = "timeout"
        if not os.path.exists(d + "/o"):
            raise SystemExit(f"disksweep: openMSX gave nothing for {spec}, {group}: {err}")
        out = open(d + "/o", errors="replace").read()
        slack = Slack()
        got, prev = {}, slack.blank(img)
        for l in out.splitlines():
            if l.startswith("S "):
                _s, n, e = l.split()
                now = steady(slack.blank(open(f"{d}/{int(n):03d}.dsk", "rb").read()))
                if int(n) > len(CLOCKPROG) + 2:
                    got[int(n) - len(CLOCKPROG) - 3] = (e, prev, now)
                prev = now
    if "END" not in out:
        print(f"   {spec} {group}: stopped after step {max(got, default=-1)}: {err} {out[-900:] if 'X ' in out else ''}")
    return got


def steady(img):
    """The clock runs on where a machine starts it again after a reading: a time within half an hour of the start becomes the start."""
    img = bytearray(img)
    for e in range(7 * 512, DATA, 32):
        t = int.from_bytes(img[e + 22:e + 24], "little")
        if img[e + 24:e + 26] == b"\x85\x0e" and 14 * 60 + 23 <= (t >> 11) * 60 + (t >> 5 & 63) < 14 * 60 + 53:
            img[e + 22:e + 24] = b"\xf7\x72"
    return bytes(img)


def row(img, at):
    return img[at:at + 32].hex() if at < DATA else "%08x" % zlib.crc32(img[at:at + 32])


def place(at):
    s = at // 512
    where = "boot" if s == 0 else f"FAT{1 + (s - 1) // 3}" if s < 7 else "dir" if s < 14 else f"cluster {(s - 14) // 2 + 2}"
    return f"{where} {at:05X}"


def changed(got):
    """{place: row} of the 32-byte rows a statement changed, plus those of the statements before that it left"""
    _e, a, b = got
    return {at for at in range(0, len(b), 32) if a[at:at + 32] != b[at:at + 32]}


def answers(got):
    """step -> (ERR, {offset: row}) with every row changed so far"""
    out, seen = {}, set()
    for i in sorted(got):
        seen |= changed(got[i])
        out[i] = (got[i][0], {at: row(got[i][2], at) for at in seen})
    return out


def sweep(jobs):
    with ThreadPoolExecutor(int(os.environ.get("SWEEP_JOBS", "4"))) as pool:
        return dict(zip(jobs, pool.map(lambda j: run(j[1], j[2]), jobs)))


def agreed(gen, res, grp, i, extra=()):
    """The originals' (ERR, {offset: row}); None for what they do not agree on. A row one of them left alone is taken from its image."""
    r = [res[gen, m, grp].get(i) for m in GEN[gen][0]]
    if None in r:
        return None
    ats = set(extra).union(*(answers(res[gen, m, grp])[i][1] for m in GEN[gen][0]))
    e = {x[0] for x in r}
    out = {}
    for at in ats:
        v = {row(x[2], at) for x in r}
        out[at] = v.pop() if len(v) == 1 and not ((gen, grp) in UNWRITTEN and at >= DATA) else "?"
    return (e.pop() if len(e) == 1 else "?", out)


def record():
    res = sweep([(g, m, grp) for g in GEN for m in GEN[g][0] for grp in GROUPS])
    with open(REF, "w") as f:
        f.write("# command: python3 probes/disk/disksweep.py --record\n"
                "# The 32-byte rows of the disk that changed with each statement, on six original machines emulated in openMSX; ? = the generation's originals differ.\n")
        for g in GEN:
            for grp, (kind, steps) in GROUPS.items():
                f.write(f"## {g} {grp} ({kind} disk): {' '.join(GEN[g][0])}\n")
                last = {}
                for i, st in enumerate(steps):
                    a = agreed(g, res, grp, i)
                    if a is None:
                        sys.exit(f"{g} {grp} {st!r}: not measured")
                    f.write(f"{st!r} ERR={a[0]}\n")
                    for at in sorted(a[1]):
                        if last.get(at) != a[1][at]:
                            f.write(f"   {at:05X} {a[1][at]}\n")
                    last = a[1]


def recorded():
    out, cur, key = {}, {}, None
    for l in open(REF).read().splitlines():
        if l.startswith("# "):
            continue
        if l.startswith("## "):
            g, grp = l[3:].split()[:2]
            cur, i = {}, -1
        elif l.startswith("   "):
            at, v = l.split()
            cur[int(at, 16)] = v
            out[key] = (st, e, dict(cur))
        else:
            st, e = l.rsplit(" ERR=", 1)
            i += 1
            key = (g, grp, i)
            out[key] = (st, e, dict(cur))
    return out


def show(v, at):
    if at >= DATA or v == "?":
        return v
    if 7 * 512 <= at:
        b = bytes.fromhex(v)
        return f"{b[:11].decode('latin1')!r} {b[11:26].hex()} cl {int.from_bytes(b[26:28], 'little')} size {int.from_bytes(b[28:], 'little')}"
    return v


def compare(gens, groups, ours, want):
    bad = 0
    for g in gens:
        for grp in groups:
            kind, steps = GROUPS[grp]
            a, last = answers(ours[g, GEN[g][1], grp]), {}
            start = Slack().blank(prepare(bytearray(open(os.path.join(R, "disk/empty720.dsk"), "rb").read()), kind, fat12_add))
            for i, st in enumerate(steps):
                z = a.get(i)
                w = z and want(g, grp, i, st, z[1])
                if not w:
                    print(f"{g} {grp} {st!r}: NOT MEASURED")
                    bad += 1
                    continue
                img = ours[g, GEN[g][1], grp][i][2]
                if w[0] not in ("?", z[0]):
                    print(f"{g} {grp} {st!r}: ERR {w[0]} ours {z[0]}")
                    bad += 1
                for at in sorted(set(w[1]) | set(z[1])):
                    v, mine = w[1].get(at, row(start, at)), row(img, at)
                    pair = None if v in ("?", mine) else (v, mine)
                    if pair and last.get(at) != pair:
                        print(f"{g} {grp} {st!r}: {place(at)}\n      {show(v, at)}\n ours {show(mine, at)}")
                        bad += 1
                    last[at] = pair
    return bad


def main():
    a = sys.argv[1:]
    if "--record" in a:
        return record()
    gens = [a[a.index("-g") + 1]] if "-g" in a else list(GEN)
    groups = [x for x in a if x in GROUPS] or list(GROUPS)
    jobs = [(g, GEN[g][1], grp) for g in gens for grp in groups]
    if "--check" in a:
        rec = recorded()

        def want(g, grp, i, st, _rows):
            x = rec.get((g, grp, i))
            return x[1:] if x and x[0] == repr(st) else None
        res = sweep(jobs)
    else:
        res = sweep(jobs + [(g, m, grp) for g, _m, grp in jobs for m in GEN[g][0]])

        def want(g, grp, i, st, rows):
            return agreed(g, res, grp, i, rows)
    bad = compare(gens, groups, res, want)
    print(f"{sum(len(GROUPS[grp][1]) for _g, _m, grp in jobs)} statements, {bad} differences")
    print("ALL PASS" if not bad else "FAIL")
    return bad and 1


if __name__ == "__main__":
    sys.exit(main())
