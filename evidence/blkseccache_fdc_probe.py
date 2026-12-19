# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/blkseccache_fdc_probe.py [--grow | --put1] > evidence/AE_blkseccache_fdc.out
"""D-BLKSECCACHE, measure first: the FDC commands that GET and PUT issue, record by record -- 16 GETs of
LEN 32 records (sequential, then the same record again), then 16 PUTs, on the CF-3300 and on zerobas.
recslow_fdc_probe.py's apparatus: a write watchpoint on the WD2793 command register, phase marker in
$D000 (POKE), each command with the track / sector registers. Clean-room: I/O register writes and reads and
work-area RAM; no ROM byte is read.
--grow: printspeed_probe.py's put100 instead -- OPEN a new file, PUT 1..100 (LEN 32: the file grows to 7
sectors), CLOSE.
--put1: the same on ONE line, as printspeed_probe.py types it, with each command's emulated time: where the
time between the commands goes.
"""
import collections, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                # the counts are a side log: a cached screen would skip the run
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402
import shutil                                       # noqa: E402

LINES = ['OPEN "R" AS 1 LEN=32:FIELD 1,32 AS A$:FOR I=1 TO 40:LSET A$=STR$(I):PUT 1,I:NEXT:CLOSE 1',
         'OPEN "R" AS 1 LEN=32:FIELD 1,32 AS A$',
         'POKE &HD000,1:FOR I=1 TO 16:GET 1,I:NEXT:POKE &HD000,0',
         'POKE &HD000,2:FOR I=1 TO 4:GET 1,5:NEXT:POKE &HD000,0',
         'POKE &HD000,3:FOR I=17 TO 32:LSET A$="P":PUT 1,I:NEXT:POKE &HD000,0',
         'POKE &HD000,4:FOR I=1 TO 4:PUT 1,20:NEXT:POKE &HD000,0',
         'POKE &HD000,5:CLOSE 1:POKE &HD000,0',
         'PRINT "[DONE]"']
PHASES = {1: "GET 1..16 (one sector's 16 records)", 2: "GET 5 four times", 3: "PUT 17..32 (the next sector)",
          4: "PUT 20 four times", 5: "CLOSE"}
if "--grow" in sys.argv:
    LINES = ['POKE &HD000,1:OPEN "R.DAT" AS 1 LEN=32:FIELD 1,32 AS A$:POKE &HD000,0',
             'POKE &HD000,2:FOR I=1 TO 100:LSET A$="X":PUT 1,I:NEXT:POKE &HD000,0',
             'POKE &HD000,3:CLOSE 1:POKE &HD000,0',
             'PRINT "[DONE]"']
    PHASES = {1: "OPEN a new file", 2: "PUT 1..100 (growing)", 3: "CLOSE"}
if "--put1" in sys.argv:
    LINES = ['POKE &HD000,1:OPEN "R.DAT" AS 1 LEN=32:FIELD 1,32 AS A$:POKE &HD000,2:FOR I=1 TO 100:LSET A$="X":'
             'PUT 1,I:NEXT:POKE &HD000,3:CLOSE 1:POKE &HD000,4:POKE &HD000,0',
             'PRINT "[DONE]"']
    PHASES = {1: "OPEN a new file", 2: "PUT 1..100 (growing)", 3: "CLOSE", 4: "end"}


def kind(b):
    return ("READ" if (b & 0xE0) == 0x80 else "WRITE" if (b & 0xE0) == 0xA0 else
            "force-int" if (b & 0xF0) == 0xD0 else "restore/seek" if (b >> 5) == 0 else "other")


for side, m in (("CF-3300", "National_CF-3300"), ("zerobas", "C-BIOS_MSX1_EU_REPACK_DISK")):
    log = probe_tmp.tmp(f"blkseccache_{m}.txt")
    if os.path.exists(log):
        os.unlink(log)
    dsk = probe_tmp.tmp(f"blkseccache_{m}.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    pro = (f"set __cf [open {{{log}}} w]",
           "proc __fdc {} { set p [debug read memory 0xD000]; if {$p != 0} "
           "{ puts $::__cf [format {%d:%02X:%d:%d:%.4f} $p $::wp_last_value "
           "[debug read memory 0x7FB9] [debug read memory 0x7FBA] [machine_info time]]; flush $::__cf } }",
           "proc __mk {} { set p [debug read memory 0xD000]; if {$p != $::__lp} "
           "{ set ::__lp $p; puts $::__cf [format {M:%d:%.4f} $p [machine_info time]]; flush $::__cf } }",
           "set ::__lp 0",
           "debug set_watchpoint write_mem 0xD000 {} { __mk }",
           "debug set_watchpoint write_mem 0x7FB8 {} { __fdc }")
    scr = omsx_repl.run_cases(m, [("direct", LINES)], batch=False, diska=dsk, boot=14.0,
                              reset=("", "SCREEN 0:WIDTH 40", "POKE &HD000,0"), step=4.0,
                              run_gap=60.0, prologue=pro)[0]
    v = open(log).read().split() if os.path.exists(log) else []
    print(f"== {side}: finished={'[DONE]' in (scr or '')}", flush=True)
    by = collections.defaultdict(list)
    marks = [x for x in v if x.startswith("M:")]
    v = [x for x in v if not x.startswith("M:")]
    if "--put1" in sys.argv:
        t0 = float(marks[0].split(":")[2]) if marks else 0.0
        print("  marks: " + " ".join(f"{m.split(':')[1]}@{float(m.split(':')[2]) - t0:.3f}" for m in marks))
        print("  commands (s after mark 1): " + " ".join(
            f"{'R' if (int(x.split(':')[1], 16) & 0xE0) == 0x80 else 'W' if (int(x.split(':')[1], 16) & 0xE0) == 0xA0 else 's'}"
            f"{x.split(':')[3]}@{float(x.split(':')[4]) - t0:.3f}" for x in v))
    for x in v:
        p, b, trk, sec, _t = x.split(":")
        k = kind(int(b, 16))
        if k in ("READ", "WRITE"):
            by[int(p)].append(f"{k[0]}{trk}/{sec}")
        elif k == "restore/seek":
            by[int(p)].append("s")
    for p, name in PHASES.items():
        c = collections.Counter(x[0] for x in by[p])
        print(f"  {p} {name:38s} R={c['R']:3d} W={c['W']:3d}  {' '.join(by[p])[:400]}", flush=True)
