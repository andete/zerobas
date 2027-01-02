#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: BASIC's published work area ($F39A-$FD98) read between two statements, on machines emulated in openMSX. No ROM byte is
# read, no code is followed; the cells' names are C-BIOS's own list.
"""BASIC's work area after every statement: ours against the original machines of the same generation.

    python3 probes/basic/statesweep.py [-g GENERATION] [-v] [GROUP...]    both, and what differs
    python3 probes/basic/statesweep.py --record                           the originals' answers to evidence/statesweep_ref.out
    python3 probes/basic/statesweep.py --check [-g GENERATION]            ours against that file

Each statement is a line of a program on disk. BASIC stores the line number in CURLIN at the start of a line; at that write the work
area is read. The typed and tape groups are typed at the prompt instead, and read when the prompt is back. A difference is shown at the statement where it appears, when the generation's originals agree with each other."""
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "tools", "probes/dos2")]
import probe_tmp  # noqa: E402,F401 -- temporary files go to the shared folder
import cas_encode  # noqa: E402
from dos2calls import fat12_add, omsx_preflight as op, omsx_repl  # noqa: E402
from statesweep_cases import EXCEPT, GROUPS, MSX2, SKIP, SKIP_2P, SKIP_N, TAPE, TYPED  # noqa: E402

LO, HI = 0xF39A, 0xFD98
GEN = {"1": (["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1"], "zerobas_MSX1_EU_DISK"),
       "2": (["Philips_NMS_8250", "Sony_HB-F700P"], "zerobas_MSX2_EU_DISK"),
       "2p": (["Panasonic_FS-A1WSX"], "zerobas_MSX2P_JP_DISK"),
       "r": (["Panasonic_FS-A1GT"], "zerobas_MSXTR_JP_DISK"),
       # without a drive: the program comes from tape, and SHIFT at power-on keeps an original's own disk ROM out
       "1n": (["Philips_VG_8020"], "zerobas_MSX1_EU"),
       "2n": (["Philips_NMS_8250", "Sony_HB-F700P"], "zerobas_MSX2_EU"),
       "2pn": (["Panasonic_FS-A1WSX"], "zerobas_MSX2P_JP")}
REF = os.path.join(R, "evidence/statesweep_ref.out")
TCL = r"""
set save_settings_on_exit false
set renderer none
set throttle off
set ::o [open {@D@/o} w]
set ::prev -1
set ::dated 0
@KEY@
proc on_line {} {
  set l [expr {[peek 0xF41C] + 256 * $::wp_last_value}]
  if {$::prev >= 0} { binary scan [debug read_block memory 0xF39A 0x9FF] H* h; puts $::o "L $::prev $l $h" }
  set ::prev $l
  if {$l == 9999} { puts $::o "END"; close $::o; exit }
}
set ::typed {@TYPED@}
set ::before {@BEFORE@}
set ::takes {@TAKES@}
@BOOT@
proc typed {n} {
  if {$n > 0} { binary scan [debug read_block memory 0xF39A 0x9FF] H* h; puts $::o "L [expr {99 + $n}] 0 $h" }
  if {$n >= [llength $::typed]} { puts $::o "END"; close $::o; exit }
  eval [lindex $::before $n]
  __key "[lindex $::typed $n]\r"
  after time [lindex $::takes $n] [list typed [expr {$n + 1}]]
}
proc look {} {
  if {[catch {get_screen} s]} { set s "" }
  if {[string first "Ok" $s] >= 0} {
    close [open {@D@/prn} w]; set ::printerlogfilename {@D@/prn}; plug printerport logger
    if {[llength $::typed]} { typed 0; return }
    debug set_watchpoint write_mem 0xF41D {$::wp_last_value < 255} on_line
    __key "RUN\"@FROM@\"\r"
    after time @LIMIT@ { catch {puts $::o "X [get_screen]"}; close $::o; exit }
    return
  }
  if {[machine_info time] > 90} { puts $::o "X $s"; exit }
  if {!$::dated && [regexp -nocase {date|日付} $s]} { set ::dated 1; __key "\r" }
  after time 1 { if {[catch look e]} { puts $::o "X $e"; exit } }
}
after time 3 { if {[catch look e]} { puts $::o "X $e"; exit } }
"""


def cells():
    """[(address, name)] of the published work area, from C-BIOS's list; the first name of an address."""
    seen = {}
    for m in re.finditer(r"^([A-Z][A-Z0-9_]*): +equ +\$([0-9A-Fa-f]{4})", open(os.path.join(R, "cbios/src/systemvars.asm")).read(), re.M):
        a = int(m.group(2), 16)
        if LO <= a <= HI:
            seen.setdefault(a, m.group(1))
    return sorted(seen.items())


def run(gen, spec, group):
    prep, steps = ([], TYPED[group]) if group in TYPED else {**GROUPS, **MSX2}[group]
    m, *ext = spec.split("+")
    prog = ["1 REM"] + [f"{2 + i} {x}" for i, x in enumerate(prep)]
    prog += [re.sub(r"\{\+(\d)\}", lambda m, i=i: str(100 + i + int(m[1])), f"{100 + i} {x}".replace("{next}", str(101 + i))) for i, x in enumerate(steps)] + ["6999 GOTO9999", "7000 RETURN", "9000 RESUMENEXT", "9999 END"]
    with tempfile.TemporaryDirectory(prefix="sws_") as d:
        img = bytearray(open(os.path.join(R, "disk/empty720.dsk"), "rb").read())
        fat12_add(img, "T", "BAS", ("\r\n".join(prog) + "\r\n\x1a").encode())
        fat12_add(img, "S1", "TXT", b"HELLO,12\r\nWORLD\r\n\x1a")
        tape, limit = gen.endswith("n"), 170
        more = TAPE.get(group) or [(x, "", 5) for x in steps]
        if tape:
            img = cas_encode.build_cas_ascii("T", "\r\n".join(prog) + "\r\n")
            limit += len(img) // 80                 # the tape's own time
        open(d + ("/a.cas" if tape else "/a.dsk"), "wb").write(img)
        open(d + "/t", "w").write(TCL.replace("@BEFORE@", " ".join("{" + x[1] + "}" for x in more)).replace("@TAKES@", " ".join(str(x[2]) for x in more)).replace("@D@", d).replace("@FROM@", "CAS:" if tape else "T.BAS").replace("@LIMIT@", str(limit))
                                  .replace("@BOOT@", "after time 0.5 { keymatrixdown 6 1 }\nafter time 12 { keymatrixup 6 1 }" if tape else "").replace("@KEY@", omsx_repl.key_proc())
                                  .replace("@TYPED@", " ".join('"' + x.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("[", "\\[")
                                                               .replace("\r", "\\r").replace("\x03", "\\x03") + '"' for x in steps if group in TYPED)))
        cmd = [op.find_omsx(), "-machine", m] + [x for e in ext for x in ("-ext", e)] + ["-cassetteplayer", d + "/a.cas"] * tape + ["-diska", d + "/a.dsk"] * (not tape) + ["-script", d + "/t"]
        try:
            p = subprocess.run(op.guarded(cmd), capture_output=True, timeout=110, text=True)
            err = p.stderr[-300:]
        except subprocess.TimeoutExpired:
            err = "timeout"
        out = open(d + "/o", errors="replace").read()
    got = {}                                    # step -> (the error, the area)
    lines = [x.split() for x in out.splitlines() if x.startswith("L ")]
    for i, (_l, frm, to, h) in enumerate(lines):
        if 100 <= int(frm) < 6999 and int(frm) - 100 not in got:
            if group not in TYPED and steps[int(frm) - 100] in ("RETURN", "RESUMENEXT", "E=1:RESUME") and to != "9000" and i + 1 < len(lines):
                h = lines[i + 1][3]             # they put the old line number back before they are done
            b = bytes.fromhex(h)
            got[int(frm) - 100] = (b[0xF414 - LO] if to == "9000" else 0, b)
    if os.environ.get("SWEEP_LINES"):
        print(spec, group, " ".join(x[1] for x in lines))
    if "END" not in out:
        print(f"   {spec} {group}: stopped after step {max(got, default=-1)}: {err} {out[-300:] if 'X ' in out else ''}")
    return got


def groups_of(gen):
    out = {**GROUPS, **({} if gen in ("1", "1n") else MSX2), **{k: ([], v) for k, v in TYPED.items()}}
    return {k: v for k, v in out.items() if (k not in TAPE if not gen.endswith("n") else k != "disk")}


def skipped(gen):
    return {n for d in (SKIP, SKIP_2P if gen in ("2p", "r", "2pn") else {}, SKIP_N if gen.endswith("n") else {}) for v in d.values() for n in v.split()}


def sweep(jobs):
    with ThreadPoolExecutor(int(os.environ.get("SWEEP_JOBS", "4"))) as pool:
        return dict(zip(jobs, pool.map(lambda j: run(*j), jobs)))


def agreed(gen, res, grp, i, names):
    """{cell: its bytes} where the generation's originals agree, None for a cell where they do not, and the error likewise."""
    r = [res[gen, m, grp].get(i) for m in GEN[gen][0]]
    if None in r:
        return None
    out = {"ERROR": r[0][0] if len({x[0] for x in r}) == 1 else None}
    for n, (at, e) in names.items():
        v = {x[1][at - LO:e - LO] for x in r}
        out[n] = v.pop() if len(v) == 1 else None
    return out


def text(v):
    return "?" if v is None else v.hex() if isinstance(v, bytes) else str(v)


def record(gens, spans):
    res = sweep([(g, m, grp) for g in gens for m in GEN[g][0] for grp in groups_of(g)])
    with open(REF, "w") as f:
        f.write("# command: python3 probes/basic/statesweep.py --record\n"
                "# The work area ($F39A-$FD98) six original machines, emulated in openMSX, leave after each statement. A cell is named where it changed since the statement before; ? = the generation's originals differ.\n")
        for g in gens:
            for grp, (_prep, steps) in groups_of(g).items():
                f.write(f"## {g} {grp}: {' '.join(GEN[g][0])}\n")
                last = {}
                for i, st in enumerate(steps):
                    a = agreed(g, res, grp, i, spans(g))
                    if a is None:
                        sys.exit(f"{g} {grp} {st!r}: not measured")
                    f.write(f"{st!r}\n")
                    d = [f"{n}={text(v)}" for n, v in a.items() if n not in last or last[n] != v]
                    f.write("".join(f"   {' '.join(d[k:k + 8])}\n" for k in range(0, len(d), 8)))
                    last = a


def recorded():
    """(generation, group, step) -> (the statement, {cell: text})"""
    out, cur, key = {}, {}, None
    for l in [x for x in open(REF).read().splitlines() if not x.startswith("# ")]:
        if l.startswith("## "):
            g, grp = l[3:].split(":")[0].split()
            cur, i = {}, -1
        elif l.startswith("   "):
            cur.update(x.split("=", 1) for x in l.split())
            out[key] = (st, dict(cur))
        else:
            i, st = i + 1, l
            key = (g, grp, i)
            out[key] = (st, dict(cur))
    return out


def compare(gens, groups, ours, want):
    """Prints what differs, at the statement where it appears; the number of differences."""
    bad, tally = 0, {}
    for g in gens:
        for grp, (_prep, steps) in groups_of(g).items():
            if grp not in groups:
                continue
            last = {}
            for i, st in enumerate(steps):
                z, w = ours[g, GEN[g][1], grp].get(i), want(g, grp, i, st)
                if z is None or w is None:
                    print(f"{g} {grp} {st!r}: NOT MEASURED")
                    bad += 1
                    continue
                for n, v in w.items():
                    at, e = SPANS[n] if n != "ERROR" else (0, 0)
                    mine = str(z[0]) if n == "ERROR" else z[1][at - LO:e - LO].hex()
                    pair = None if v in ("?", mine) else (v, mine)
                    if pair and last.get(n) != pair and not {(g, st, n), ("", st, n)} & set(EXCEPT):
                        k = 0 if n == "ERROR" else next(j for j in range(0, len(v), 2) if v[j:j + 2] != mine[j:j + 2])
                        print(f"{g} {grp} {st!r}: {n}{'+%d' % (k // 2) if k else ''} {v[k:k + 16]} ours {mine[k:k + 16]}")
                        bad += 1
                        tally[n] = tally.get(n, 0) + 1
                    last[n] = pair
    if tally:
        print("cells that differ, by the number of statements: " + ", ".join(f"{n} {c}" for n, c in sorted(tally.items(), key=lambda x: -x[1])))
    return bad


NAMES = cells()
SPANS = {n: (a, e) for (a, n), e in zip(NAMES, [x for x, _ in NAMES[1:]] + [HI + 1])}


def main():
    a = sys.argv[1:]

    def spans(g):
        return {n: v for n, v in SPANS.items() if n not in (() if "-v" in a else skipped(g))}

    gens = [a[a.index("-g") + 1]] if "-g" in a else list(GEN)
    if "--record" in a:
        return record(list(GEN), spans)
    groups = [x for x in a if any(x in groups_of(g) for g in gens)] or [x for g in gens for x in groups_of(g)]
    ours = [(g, GEN[g][1], grp) for g in gens for grp in groups_of(g) if grp in groups]
    if "--check" in a:
        rec = recorded()

        def want(g, grp, i, st):
            x = rec.get((g, grp, i))
            return x[1] if x and x[0] == repr(st) else None
        res = sweep(ours)
    else:
        res = sweep(ours + [(g, m, grp) for g, _m, grp in ours for m in GEN[g][0]])

        def want(g, grp, i, st):
            x = agreed(g, res, grp, i, spans(g))
            return x and {n: text(v) for n, v in x.items()}
    bad = compare(gens, groups, res, want)
    print(f"{sum(len(groups_of(g)[grp][1]) for g, _m, grp in ours)} statements, {bad} differences")
    print("ALL PASS" if not bad else "FAIL")
    return bad and 1


if __name__ == "__main__":
    sys.exit(main())
