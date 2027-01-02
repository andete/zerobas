#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DOSSESSION (gate: dossession-acceptance): MSX-DOS commands typed at A>, the National CF-3300 against zerobas.

Joost 2026-11-23 (the order "3, 2, 1"): MSX-DOS's commands are an INTEGRATION suite, not spec pages --
COMMAND.COM and MSXDOS.SYS are Microsoft's, loaded from the user's disk; zerobas supplies the disk ROM, the BDOS
and the boot, and every command reaches the disk through them.

Both machines boot a private copy of the reference DOS disk (test.dsk: MSX-DOS 1.03 / COMMAND 1.08) with one known
text file added (HELLO.TXT), answer the date prompt, then type each step of SESSION and snapshot after it: the
text screen (the current mode's name table) and the cursor. After the session the disk image the machine wrote is
read back -- the root directory (name, extension, attribute, size, date and time) and every file's bytes -- and compared too.
The CF-3300 has no clock, so its stamps are the default date. A host with a clock chip (MSX2 and newer) shows and stamps
the day of the run instead; a_clock_day() checks that it is that day, and all the rest is compared as it is.

Clean-room: typed keys in; work-area RAM, VRAM and the disk image the machine wrote out. Microsoft's DOS files run
as they are; nothing of theirs is read.
Each snapshot is a row: `ROW <step> SAME|DIVERGES`, the two screens printed under a divergence.
Exit 0 all agree; 1 a divergence; 2 no reading / no DOS disk.
usage: disk_probe_dossession.py [DOSDISK]
"""
import datetime
import hashlib
import re
import os
import shutil
import signal
import struct
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
import omsx_preflight                               # noqa: E402
import probe_tmp                                    # noqa: E402
import probe_refcache                               # noqa: E402
from disk_probe_bdos import fat12_add               # noqa: E402  (reuse, don't duplicate)

OMSX = omsx_preflight.find_omsx()
from omsx_session import dos_disk                   # noqa: E402
DOS = sys.argv[1] if len(sys.argv) > 1 else dos_disk()
MACHINES = (("CF", "National_CF-3300"), ("ZB", "zerobas_MSX1_EU_DISK"))
# DOSSESSION_ZB_MACHINE: another of our machines (`make dosall-acceptance` runs them all)
if os.environ.get("DOSSESSION_ZB_MACHINE"):
    MACHINES = (MACHINES[0], ("ZB", os.environ["DOSSESSION_ZB_MACHINE"]))
# DOSSESSION_REF_MACHINE: another reference, for a machine with an MSX-DOS 2 kernel: MSX-DOS 1 shows some things differently there. Extra openMSX
# arguments may follow either name.
if os.environ.get("DOSSESSION_REF_MACHINE"):
    MACHINES = (("CF", os.environ["DOSSESSION_REF_MACHINE"]), MACHINES[1])
# the order of a date is the machine's own (probes/start/dosdateorder_probe.py): year first on both here
TYPE_LINE = DATE_LINE = '  if {$tag ni {boot date}} { debug write memory 0xF30E 0 }\n'
HELLO = b"HELLO FROM THE SESSION\r\nSECOND LINE\r\n\x1a"
# D-DISKMSX2HOST (2026-11-27): P1TEST.COM, our own 53 bytes -- keeps a byte in page 1 of the TPA across a call of
# the disk ROM's BDOS entry $F37D (an MSX-DOS program calling it, page 0 = RAM: the br_bdos bridge) and says
# whether it is still there. Before 742324436 br_bdos put RAM back in page 1 only when its subslot was 0 -- on C-BIOS
# MSX2 it is 2. ($0005 under MSX-DOS is MSXDOS.SYS's own road, not br_bdos: measured, a $0005 version of this
# program read KEPT on the knifed ROM too -- evidence/AE_p1ram_knife_msx2.out@a5bdd1314.) The large COPY below cannot see it
# either (its data crosses page 1 only through the disk ROM's page-1 bounce). Assembled by hand (org $0100):
#   ld hl,$4000 / ld (hl),$A5 / ld c,$0C / call $F37D / ld a,($4000) / cp $A5 / ld de,ok / jr z,+3 / ld de,bad /
#   ld c,9 / call 5 / ret / ok: "P1 RAM KEPT$" / bad: "P1 RAM LOST$"
P1TEST = bytes.fromhex("21004036A50E0CCD7DF33A0040FEA5111D012803112901" "0E09CD0500C9") + b"P1 RAM KEPT$P1 RAM LOST$"
# The big COPY's source: 56 KB of a pattern that does not repeat within 256 bytes, so COMMAND.COM's copy buffer runs
# through pages 1 and 2 of the TPA and a byte landing in the wrong place shows in the copy's sha1.
BIGSRC = bytes((n * 7 + (n >> 8)) & 0xFF for n in range(56 * 1024))

# (tag, the line typed -- None: nothing, wait only -- and the seconds to wait after it)
SESSION = [
    ("boot", None, 14),
    ("date", "", 5),
    ("mode", "MODE 40", 4),
    ("dir", "DIR", 8),
    ("dirw", "DIR /W", 8),
    ("type", "TYPE HELLO.TXT", 5),
    ("copy", "COPY HELLO.TXT COPY1.TXT", 8),
    ("dircopy", "DIR COPY1.TXT", 6),
    ("ren", "REN COPY1.TXT COPY2.TXT", 6),
    ("dirren", "DIR COPY?.TXT", 6),
    ("concat", "COPY HELLO.TXT+HELLO.TXT CAT.TXT", 8),
    ("typecat", "TYPE CAT.TXT", 5),
    # D-FCBDEVNAMES: the device names in COPY. CON prints the file, NUL takes it; COPY CON reads typed lines up to
    # a ^Z first on a line (typed through the key buffer: `type` has no key for it) and writes them to the file.
    ("copyconout", "COPY HELLO.TXT CON", 6),
    ("copynul", "COPY HELLO.TXT NUL", 6),
    ("copyconin", "COPY CON TYPED.TXT", 4),
    ("conline", "TYPED LINE ONE", 3),
    ("conend", "^Z", 6),
    ("typetyped", "TYPE TYPED.TXT", 5),
    ("del", "DEL COPY2.TXT", 6),
    ("dirdel", "DIR COPY?.TXT", 6),
    ("delnone", "DEL NOSUCH.TXT", 5),
    ("typenone", "TYPE NOSUCH.TXT", 5),
    ("verify", "VERIFY ON", 4),
    ("datecmd", "DATE", 4),
    # 🔴 2026-11-25: this was "11-23-87", which both machines answer "Invalid date" (their order is Y-M-D,
    # "Current date is Sun 1984-01-01") -- so the date prompt stayed open and the rows after it (REM, an unknown
    # command) were typed INTO it, and agreed for that reason. The date now in the machines' order:
    ("dateset", "87-11-23", 4),
    ("rem", "REM A REMARK", 3),
    ("bad", "NOSUCHCMD", 5),
    # D-DISKMSX2HOST (2026-11-27): a COPY big enough that COMMAND.COM's buffer runs through pages 1 and 2 of the TPA
    # ($4000-$BFFF). Before 742324436 every BDOS call on C-BIOS MSX2 left the disk ROM in page 1 (br_bdos put RAM
    # back only when its subslot was 0), and no row reached past the 16 KB of page 0. The copy's bytes are checked
    # against the source too (BIGCOPY below), so both machines going wrong the same way cannot pass.
    ("p1ram", "P1TEST", 5),
    ("bigcopy", "COPY BIGSRC.DAT BIG.ROM", 150),
    ("bigdir", "DIR BIG.ROM", 6),
    # D-DOSSESSION (a), 2026-11-25: BASIC typed at A> hands over to Disk BASIC (BASENT). Its screen differs by
    # design (zerobas's banner and "ZB" prompt, basic/repl.asm), so the row after it is compared by its VALUES:
    # HIMEM, FRE(0), FRE("") -- the RAM Disk BASIC gets after MSX-DOS (D-DISKROMHOST step 4 (c)).
    ("basic", "BASIC", 12),
    ("basicmem", 'PRINT "M";HEX$(PEEK(&HFC4A)+256*PEEK(&HFC4B));FRE(0);FRE("")', 5),
]
# steps that do not end at the A> prompt (a reply, BASIC, or a line typed into a running COPY CON): each waits only
# for the screen to settle. disk_probe_dosdrvbx.py and disk_probe_bdoswatch.py add their own steps to this list.
NO_PROMPT = ("boot", "datecmd", "basic", "basicmem", "copyconin", "conline")
# how a step's text is typed (a "^Z" step through the keyboard buffer, as `type` has no key for it); the probes that
# reuse this Tcl find this line to add to it or replace it (disk_probe_ctlout.py, disk_probe_dosctl.py)
if os.environ.get("DOSSESSION_REF_MACHINE"):
    # COPY CON of MSX-DOS 1 on an MSX-DOS 2 kernel, the originals too: closing the new file gives a disk error ("wrong disk"), and Ignore is right
    SESSION.insert([s[0] for s in SESSION].index("conend") + 1, ("conignore", "I", 6))
    NO_PROMPT += ("conend",)
    TYPE_LINE += '  if {$tag eq "conignore"} { type "I"; set typed {}; set tag boot }\n'
TYPE_LINE += '  if {$typed eq "^Z"} { type_via_keybuf "\\x1a\\r" } elseif {$tag ne "boot"} { type "$typed\\r" }'
# rows whose screen is not compared, only the numbers after an "M" (see "basic" above)
VALUE_ROWS = ("basicmem",)
UNSCORED = ("basic",)
if os.environ.get("DOSSESSION_REF_MACHINE") and MACHINES[1][1].startswith("zerobas_"):
    UNSCORED += ("basicmem",)           # each machine's own floppy driver takes some of it: `make dos2-check-map` compares the kernels


def has_clock(machine):
    return "MSX1" not in machine and "CF-3300" not in machine


def a_clock_day(lines, screens, listing):
    """A clock machine's reading with the day of its run put back to the CF-3300's default, 1984-01-01 at 00:00. Any
    other date stays and diverges. The script writes the day itself, so a stored reading is judged by its own day."""
    first = datetime.date.fromtimestamp(int(next(ln.split()[1] for ln in lines if ln.startswith("host "))))
    days = [first, first + datetime.timedelta(1)]           # the run may pass midnight
    shown = {f"Current date is {d:%a %Y-%m-%d}" for d in days}
    words = {f"{(d.year - 1980) << 9 | d.month << 5 | d.day:04X}" for d in days}
    screens = {tag: (w, ["Current date is Sun 1984-01-01" + r[30:] if r[:30] in shown else r for r in rows])
               for tag, (w, rows) in screens.items()}
    # a new file's time of day in a DIR, after the day of the run (a stored reading has another day) or the session's own date
    today = "|".join(f"{d:%y-%m-%d}" for d in days)
    screens = {tag: (w, [re.sub(r"87-11-23 +\d+:\d\d[ap]", "87-11-23 (time)", re.sub(rf"(?:{today}) +\d+:\d\d[ap]", "(day) (time)", r)) for r in rows])
               for tag, (w, rows) in screens.items()}
    listing = [re.sub(r"date=\w+ time=\w+", "date=0821 time=0000", e) if e.split(" date=")[1][:4] in words else e
               for e in listing]
    listing = [re.sub(r"date=0F77 time=\w+", "date=0F77", e) for e in listing]        # written after the session's own date, 87-11-23
    return screens, listing


def tcl(out):
    """The session as a chain of Tcl callbacks: type a step's line, then poll every 0.25 s until the machine is
    back at the prompt -- the cursor at column 3 of a row reading `A>`, and the screen unchanged for 1 s -- then
    snapshot and go on. The two machines run at different speeds (a 42-file DIR scrolls for longer on one), so a
    fixed delay types the next command into a machine still busy with the last one."""
    steps = " ".join("{%s %s %d}" % (tag, "{}" if typed is None else "{" + typed + "}", wait)
                     for tag, typed, wait in SESSION)
    return "\n".join([
        "set throttle off",
        "proc rd {a} { debug read memory $a }",
        "proc rd16 {a} { expr {[rd $a] + 256*[rd [expr {$a+1}]]} }",
        "proc screen {} {",
        "  set m [rd 0xFCAF]",
        "  if {$m == 0} { set base [rd16 0xF3B3]; set w 40 } else { set base [rd16 0xF3BD]; set w 32 }",
        "  binary scan [debug read_block VRAM $base [expr {$w*24}]] H* h",
        "  return [list $w $h] }",
        "proc snap {tag} {",
        "  lassign [screen] w h",
        f"  set f [open {{{out}}} a]",
        "  puts $f \"$tag W=$w CSR=[rd 0xF3DD],[rd 0xF3DC] $h\"",
        "  close $f }",
        "proc atprompt {} {",
        "  lassign [screen] w h",
        "  set y [rd 0xF3DC]; set x [rd 0xF3DD]",
        "  set row [string range $h [expr {($y-1)*$w*2}] [expr {($y-1)*$w*2+3}]]",
        "  return [expr {$x == 3 && $row eq \"413e\"}] }",
        f"set ::steps {{{steps}}}",
        "set ::last {}; set ::still 0; set ::tries 0",
        "proc next {} {",
        "  if {[llength $::steps] == 0} { exit }",
        "  set ::cur [lindex $::steps 0]; set ::steps [lrange $::steps 1 end]",
        "  lassign $::cur tag typed wait",
        TYPE_LINE,
        "  set ::last {}; set ::still 0; set ::tries 0",
        "  after time $wait poll }",
        "proc poll {} {",
        "  lassign $::cur tag typed wait",
        "  incr ::tries",
        "  set s [screen]",
        "  if {$s eq $::last} { incr ::still } else { set ::still 0; set ::last $s }",
        "  set prompt [expr {$tag in {" + " ".join(NO_PROMPT) + "} ? 1 : [atprompt]}]",
        "  if {($prompt && $::still >= 4) || $::tries > 240} { snap $tag; next; return }",
        "  after time 0.25 poll }",
        "next", ""])


def disk_listing(img):
    """The root directory (name.ext, attribute, size) and each file's sha1, from the image the machine wrote.
    And each entry's date and time words (+24 / +22), deterministic on a machine without a clock --
    the default 1984-01-01, the date the session sets, or the source's (D-COPYDATE: a copy keeps it) -- and the DIR
    screen must not be the only witness of them (added 2026-11-25; until then this row left them out)."""
    bps = struct.unpack_from("<H", img, 11)[0]
    spc = img[13]
    resv = struct.unpack_from("<H", img, 14)[0]
    nfat = img[16]
    nroot = struct.unpack_from("<H", img, 17)[0]
    fatsz = struct.unpack_from("<H", img, 22)[0]
    root = (resv + nfat * fatsz) * bps
    data = root + nroot * 32
    fat = img[resv * bps:(resv + fatsz) * bps]

    def nxt(c):
        v = struct.unpack_from("<H", fat, c * 3 // 2)[0]
        return (v >> 4) if c & 1 else (v & 0xFFF)
    out = []
    for i in range(nroot):
        e = img[root + i * 32:root + i * 32 + 32]
        if e[0] == 0:
            break
        if e[0] == 0xE5 or e[11] & 0x08:
            continue
        name = e[0:8].decode("latin-1").rstrip() + "." + e[8:11].decode("latin-1").rstrip()
        size = struct.unpack_from("<I", e, 28)[0]
        c, body, guard = struct.unpack_from("<H", e, 26)[0], b"", 0
        while 2 <= c < 0xFF0 and len(body) < size and guard < 4096:
            off = data + (c - 2) * spc * bps
            body += img[off:off + spc * bps]
            c, guard = nxt(c), guard + 1
        tm, dt = struct.unpack_from("<HH", e, 22)
        out.append(f"{name} attr={e[11]:02X} size={size} date={dt:04X} time={tm:04X} "
                   f"sha1={hashlib.sha1(body[:size]).hexdigest()[:12]}")
    return sorted(out)


# HELLO.TXT's directory date: 1990-05-05, not 0 -- so a COPY shows whether the copy keeps the SOURCE's date or is
# stamped with the current one (the CF-3300 keeps it: D-COPYDATE)
HELLO_DATE = ((1990 - 1980) << 9) | (5 << 5) | 5


def _date(img, name11, date):
    bps = struct.unpack_from("<H", img, 11)[0]
    resv = struct.unpack_from("<H", img, 14)[0]
    root = (resv + img[16] * struct.unpack_from("<H", img, 22)[0]) * bps
    for i in range(struct.unpack_from("<H", img, 17)[0]):
        off = root + i * 32
        if bytes(img[off:off + 11]) == name11:
            struct.pack_into("<H", img, off + 24, date)
            return
    raise SystemExit(f"dossession: {name11!r} not in the root directory")


def run(machine, extra=()):
    """One session. `extra`: other files the caller's Tcl makes the machine write."""
    name = re.sub(r"[^\w-]+", "_", machine)
    out = probe_tmp.tmp(f"dossession_{name}.txt")
    dsk = probe_tmp.tmp(f"dossession_{name}.dsk")
    img = bytearray(open(DOS, "rb").read())
    fat12_add(img, "HELLO", "TXT", HELLO)
    fat12_add(img, "P1TEST", "COM", P1TEST)
    fat12_add(img, "BIGSRC", "DAT", BIGSRC)
    _date(img, b"HELLO   TXT", HELLO_DATE)
    open(dsk, "wb").write(img)
    if os.path.exists(out):
        os.unlink(out)
    script = probe_tmp.tmp(f"dossession_{name}.tcl")
    # openMSX's Tcl has no `clock`: the new file's own time says which day the run is
    day = f'set f [open {{{out}}} a]; puts $f "host [file mtime {{{out}}}]"; close $f\n' if has_clock(machine) else ""
    open(script, "w").write(day + tcl(out))
    cmd = [OMSX, "-machine", *machine.split(), "-diska", dsk, "-command",
           "set renderer none; set sound_driver null", "-script", script]

    def spawn():
        proc = subprocess.Popen(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
        deadline = time.time() + 300
        while proc.poll() is None and time.time() < deadline:
            time.sleep(0.2)
        if proc.poll() is None:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            return "TIMEOUT"
        return None
    # A reference machine's session can be recorded into tests/recorded/ and replayed from there (probes/lib/recorded.py)
    probe_refcache.cached_run(cmd, [out, *extra], spawn, inouts=[dsk], ok=lambda v: v is None, optional=list(extra))
    lines = open(out).read().splitlines() if os.path.exists(out) else []
    return lines, disk_listing(bytearray(open(dsk, "rb").read()))


def render(lines):
    out = {}
    for line in lines:
        parts = line.split()
        if len(parts) < 4:
            continue
        tag, w, csr, hx = parts[0], int(parts[1][2:]), parts[2], parts[3]
        txt = "".join(chr(c) if 32 <= c < 127 else " " for c in bytes.fromhex(hx))
        rows = [txt[i:i + w].rstrip() for i in range(0, len(txt), w)]
        while rows and not rows[-1]:
            rows.pop()
        out[tag] = (f"W={w} {csr}", rows)
    return out


# The start-up screen is the host's (the main ROM's $7D2F routine): JP SCREEN 1 / 29 on the CF-3300, EU TEXT1 / 37 on
# zerobas since D-DISKROMHOST step 2b -- a style split the VG-8020 decides, measured against the VG-8020 + HBD-F1 by
# dosmode-acceptance. So `boot` and `date` are printed here but scored there, and the session fixes its own screen
# with MODE 40 (dosmode's mode40 row: identical cells on both machines) before the commands this probe is about.
SCORED_ELSEWHERE = ("boot", "date")


def main():
    if not os.path.isfile(DOS):
        print(f"INSTRUMENT FAULT: no MSX-DOS 1 system disk at {DOS}")
        return 2
    got = {}
    for side, m in MACHINES:
        lines, listing = run(m)
        got[side] = (render(lines), listing)
        if has_clock(m):
            got[side] = a_clock_day(lines, *got[side])
    bad, blind = [], []
    for tag, typed, _ in SESSION:
        cf, zb = got["CF"][0].get(tag), got["ZB"][0].get(tag)
        if cf is None:
            verdict = "NO-REFERENCE"
            blind.append(tag)
        elif tag in UNSCORED:
            verdict = ("printed (Disk BASIC's banner: zerobas's own by design; the next row is scored)" if tag == "basic" else
                       "printed (the two floppy drivers take different room)")
        elif tag in VALUE_ROWS:
            pick = lambda v: next((m.group(1).split() for r in reversed(v[1])        # the margin differs: strip
                                   for m in [re.match(r"M([0-9A-F]{4}\s+-?\d+\s+\d+)$", r.strip())] if m),
                                  None) if v else None
            a, b = pick(cf), pick(zb)
            verdict = f"SAME (values {a})" if a and a == b else "DIVERGES"
            if verdict == "DIVERGES":
                bad.append(tag)
        elif cf == zb:
            verdict = "SAME"
        elif tag in SCORED_ELSEWHERE:
            verdict = "differs (the start-up screen: scored by dosmode-acceptance)"
        else:
            verdict = "DIVERGES"
            bad.append(tag)
        print(f"ROW {tag:9s} {typed if typed is not None else '(wait)'!r:40s} {verdict}", flush=True)
        if verdict.startswith("SAME") and cf:   # a witness: what the agreement was ON (2026-11-25: for a month
            for r in [r for r in cf[1] if r.strip()][-2:]:   # REM / NOSUCHCMD agreed INSIDE an open date prompt)
                print(f"   == {r}")
        if verdict == "DIVERGES":
            for side, v in (("CF", cf), ("ZB", zb)):
                print(f"   {side} {v[0] if v else None}")
                for r in (v[1] if v else []):
                    print(f"   {side} |{r}")
    cfl, zbl = got["CF"][1], got["ZB"][1]
    same_disk = cfl == zbl
    print(f"ROW {'disk':9s} {'(the directory and file bytes after)':40s} {'SAME' if same_disk else 'DIVERGES'}")
    if same_disk:                       # what was compared, so an agreement can be read (dates included)
        for e in zbl:
            print(f"   == {e}")
    if not same_disk:
        for side, lst in (("CF", cfl), ("ZB", zbl)):
            for e in lst:
                print(f"   {side} {e}")
        bad.append("disk")
    # BIGCOPY: the copy holds the source's bytes, on each machine (not only the same bytes as the reference)
    for side, lst in (("CF", cfl), ("ZB", zbl)):
        sha = {e.split()[0]: (e.split()[2], e.split()[-1]) for e in lst}
        ok = "BIG.ROM" in sha and sha.get("BIG.ROM") == sha.get("BIGSRC.DAT")
        print(f"ROW {'bigbytes':9s} {side} BIG.ROM {sha.get('BIG.ROM')} vs BIGSRC.DAT {sha.get('BIGSRC.DAT')}"
              f"  {'SAME' if ok else 'DIFFERS'}")
        if not ok:
            (blind if side == "CF" else bad).append("bigbytes")
    if blind:
        print(f"\nINSTRUMENT FAULT: the CF-3300 gave no reading on {', '.join(blind)}")
        return 2
    n = len(SESSION) + 2 - len(SCORED_ELSEWHERE) - len(UNSCORED)
    print(f"\n{'PASS' if not bad else 'FAIL'}: MSX-DOS commands typed at A> ({n - len(bad)}/{n})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
