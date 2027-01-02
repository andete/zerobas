#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""FAT-primitive error-disposition gate: the path `diskbasic-acceptance` misses.

zerobas's build reaches every FAT12 primitive through resident shims that bounce
into the sub-ROM tenant (`fatprim_bounce`, basic/fat.asm) and marshal the
primitive's disposition back over the DISKOP result block: Cy=1 on a tenant
error, Cy=0 on success.  Neutering the error tail (`scf` -> `or a`) left

    make diskbasic-acceptance   ->  34/34 CONVERGED, with the error
                                           disposition provably broken.

All 34 oracle-differential verbs exercise the success path only.  A gate that
stays green while the code under test is broken measures nothing, so this probe
measures the other half.

What it measures: eight verb/mode combinations driven at a filename that does not
exist, each of which must reach `fat_find` (or `fat_io_open`) and take the
STATUS != 0 return.  zerobas answers with its own lowercase `load error` where
the reference says "File not found" (a documented divergence, see
basic/PROVENANCE.md / load_error), so this is a self-check against zerobas's
pinned wording, not an oracle differential: an oracle comparison would fail on
the divergence, not on the disposition.

The want is per case, and all eight now carry `File not found`
(docs/archive/spec-basic-dskmsg.md §4.3, docs/archive/spec-basic-dkname.md §3.3,
docs/archive/loaderr-fix-notes.md).  A row with its own want prints
`[reference-exact: ...]`.  Each pin moved in the same commit as its own verb's
code: a pin that drifts on a neighbour's evidence stops being a pin.

`WANT` (zerobas's own `load error`) is no longer the default of any scored verb
row.  It stays so the report can print what a row is not pinned to.

Falsification record: with the error tail neutered, load-missing, run-missing,
open-missing and merge-missing silently report nothing; restoring the tail
restores the message (now `File not found`, raised).  bload-missing and
append-missing postdate that experiment; append-missing shares open-missing's
disposition.  If you change fatprim_bounce, re-run that experiment rather than
trusting a green here.

That record proves the rows go red when the error tail breaks, not when the disk
subsystem breaks (docs/archive/spec-rom-gate-diskrom.md §2.2): on an all-$00
build/disk.rom this probe scored `ALL PASS 8/8` at exit 0.  A battery whose
expected answer is an error passes a dead subject.  The precondition row
(CONTROL) asserts the FAT layer can reach a success disposition before any of the
eight failures is believed.

The precondition is battery-scoped, and two rows pin one verb's message
(docs/archive/spec-fat-error-verb-control.md).  `fat-alive` never runs NAME, whose
failure and success paths share almost nothing: a NAME that reports success and
renames nothing scored `8/8 ALL PASS` at exit 0.  A verb-scoped claim needs a
verb-scoped control, so a case may name one (VERB_CONTROLS): if it fails, that
case prints NOT MEASURED and the run exits 2, while the others are still scored.
The gate prints the count of rows with a verb control on every run: closing one
hole and saying ALL PASS louder is how a gate stops describing itself.

  python3 probes/disk/disk_probe_fat_error_disposition.py [--machine NAME]

Exit codes: 0 = every scored row converged; 1 = a real error-disposition
regression; 2 = an instrument failure and nothing below it was measured -- the
PRECONDITION failed (no row measured), or a VERB CONTROL failed (its row not
measured).  2 dominates 1: a run that is part measurement and part noise must say
so before anything in it is read.
"""
from __future__ import annotations
import argparse, os, struct, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "lib"))
import omsx_repl  # noqa: E402
import msxrun  # noqa: E402
import probe_report  # noqa: E402

# zerobas's own lowercase wording for the no-disk / mount / I-O class (the
# quarantined divergence), and the default `want` for a row not measured on the
# reference.  Defined before the table that cites it.
WANT = "load error"

# The missing-file half of the load-error class is measured: `File not found` is
# what both references answer for LOAD / RUN"f" / MERGE / OPEN..FOR INPUT /
# OPEN..FOR APPEND (docs/archive/loaderr-msx1-characterization.md), and zerobas raises it
# too.  BLOAD's tenant tells a missing name from a missing volume at
# fat_io_open's mount/find boundary and files BL_STAT = 2, which the resident stub
# raises as ERR 53; only the not-found arm moved, BLOAD's own mount failure is a
# separate class.  Each pin moves in the same commit as its verb's code.
NOTFOUND = "File not found"

# Each verb must route a "not found" through the FAT primitive shim layer and
# surface the pinned message.  Direct-mode one-liners, so the failure lands on the
# line right below the echoed command.
CASES = [
    ("load-missing",  'LOAD"A:NOSUCH.BAS"', NOTFOUND, "load-alive"),
    ("run-missing",   'RUN"A:NOSUCH.BAS"', NOTFOUND, "run-alive"),
    # kill-missing is pinned to `File not found` (docs/archive/spec-basic-dskmsg.md §4.3):
    # the reading was taken for KILL itself, not borrowed from another verb, and the
    # CF-3300 answers it (docs/archive/dskmsg-msx1-characterization.md).
    ("kill-missing",  'KILL"A:NOSUCH.BAS"', "File not found", "kill-alive"),
    ("bload-missing", 'BLOAD"A:NOSUCH.BIN"', NOTFOUND, "bload-alive"),
    ("open-missing",  'OPEN"A:NOSUCH.DAT" FOR INPUT AS #1', NOTFOUND,
     "open-alive"),
    # docs/archive/spec-basic-append-missing-refuse.md §5c.  APPEND on a missing file must
    # refuse as the CF-3300 does: `File not found`, no channel opened, no directory
    # entry written.  This row says the refusal lands on the same class as its
    # INPUT sibling above: the LOF battery reads the last error on screen, so it
    # reads `File not open` from the trailing statement whatever OPEN raised, and
    # its `err_class` does not know zerobas's `load error` wording.  append-missing
    # red with open-missing green means the APPEND path reached a different class.
    ("append-missing", 'OPEN"A:NOSUCH.DAT" FOR APPEND AS #1', NOTFOUND,
     "append-alive"),
    # name-missing (docs/archive/spec-basic-dkname.md): same reading as kill-missing, taken
    # in the same CF-3300 session.  `nm_fail` (basic/files.asm, do_name) shared one
    # exit for the fat_mount failure and the fat_find miss, so the arm is split
    # (nm_notfound) and only the measured half moves.
    ("name-missing",  'NAME"A:NOSUCH.BAS" AS "B.BAS"', "File not found",
     "name-alive"),
    ("merge-missing", 'MERGE"A:NOSUCH.BAS"', NOTFOUND, "merge-alive"),
]

# A row is `(key, line)` -- pinned to WANT, no verb control -- or
# `(key, line, want)` when its disposition is measured on the reference and is
# reference-exact -- or `(key, line, want, verb_control)` when a control in this
# run must show the verb reaching a success disposition before the row is scored
# at all (docs/archive/spec-fat-error-verb-control.md §2.1).  Normalised below so the
# defaults stay visible in the table above.
CASES = [(c[0], c[1],
          c[2] if len(c) > 2 else WANT,
          c[3] if len(c) > 3 else None) for c in CASES]

# --- the mount group (docs/archive/spec-fat-error-mount-row.md) ---------------------
# Every row above runs with a disk mounted and reaches `fat_find`.  These run in a
# second boot with no disk at all, so they reach only `fat_mount`: re-pointing
# that arm in KILL, NAME or BLOAD reddens nothing otherwise.
#
# A separate group, never a widened `CASES`: an unmounted boot among the find rows
# measures the mount miss while claiming the find miss, and the two are
# indistinguishable by their answer.
#
# The positive evidence is the contrast, which costs nothing.  `twin` names the
# mounted row typing the same verb: measured, `KILL"A:NOSUCH.BAS"` answers
# `File not found` with a disk and a different string (MOUNT_WANT) without one.
# A verb that always errors and a dead disk ROM produce one answer, so two
# different answers from one verb is evidence no dead subject can fake.
#
# BLOAD's tenant splits fat_io_open at the mount/find boundary and routes one side
# at ERR 53, so BLOAD has its own mount row: a new arm needs its own mount row the
# day it lands.
MOUNT_CASES = [
    ("kill-nodisk", 'KILL"A:NOSUCH.BAS"', "kill-missing"),
    ("name-nodisk", 'NAME"A:NOSUCH.BAS" AS "B.BAS"', "name-missing"),
    ("bload-nodisk", 'BLOAD"A:NOSUCH.BIN"', "bload-missing"),
]

# The battery's own precondition cannot run in that boot (`FILES"A:HI.TXT"` is
# what an empty drive cannot do), so the mount group carries a liveness control
# that needs no disk: if the machine did not boot or the harness delivered
# nothing, this reads `<none>` and the group is NOT MEASURED rather than passing
# on silence.
MOUNT_LIVE = ("mount-live", "PRINT 6*7", "42")

# The empty-drive face is measured on the CF-3300: `Disk offline`, ERR 70,
# trapped, the program stops (docs/archive/spec-basic-diskerr.md); zerobas raises it
# through disk_error.  The arm's purpose is that the no-disk answer differs from
# the mounted twin's `File not found`.
MOUNT_WANT = "Disk offline"

assert {t for _, _, t in MOUNT_CASES} <= {k for k, *_ in CASES}, \
    "a MOUNT_CASES twin names a row that is not in CASES"


# --- the precondition (docs/archive/spec-rom-gate-diskrom.md §3.2) ------------------
# Every row above passes on a dead disk ROM.  Measured: with `build/disk.rom`
# replaced by 16384 bytes of $00 this probe reported `ALL PASS  8/8 + directory
# check` at exit 0, and likewise on all-$FF, truncated to 50 % and 99 %, and a
# byte flipped at each of the $4010 / $5006 canonical entries, while `probe`,
# `bdos-acceptance` and `diskbasic-acceptance` between them caught all six.
#
# The reason is structural: the battery's expected observable is an error, and
# with a dead disk subsystem every file is missing, so all eight report
# `load error` for a reason unrelated to the disposition.  The directory check
# passes too: a machine that cannot write cannot create NOSUCH.DAT either.
# Mounting a disk removes only one reason `fat_mount` can fail; a dead disk ROM,
# an unhooked HPHYD and a pageenv regression are others.
#
# So prove the FAT layer can reach a success disposition on this machine before
# believing eight failures.  `HI.TXT` is on disk/test720.dsk (26 B); listing it
# needs `fat_mount` (a real boot-sector read through DSKIO), the root-directory
# walk and a `fat_find` hit -- the Cy=0 half of `fatprim_bounce` that all eight
# rows above are the Cy=1 half of.
#
# The assertion is positive text on screen, not "no `load error`": a broken error
# tail returns silently, so absence of error is also what a broken build
# produces, and a row whose pass condition can be met by silence is not a
# control.
CONTROL = ("fat-alive", 'FILES"A:HI.TXT"')
# Both tokens, not the rendered `HI      .TXT` string: the 8.3 column layout is
# FILES' business and is gated by disk_probe_files_wildcard.py, so pinning it here
# would red this gate on someone else's slice.  A `load error` tail, or an empty
# one, contains neither token, which is all this row has to separate.
CONTROL_WANT = ("HI", "TXT")

# --- the per-verb controls (docs/archive/spec-fat-error-verb-control.md) -------------
# The precondition above is battery-scoped and cannot cover a row that pins one
# verb's message.  `fat-alive` proves the FAT layer reaches a success disposition
# but says nothing about a particular verb; NAME's failure path (fat_mount ->
# fat_find miss -> nm_notfound) shares almost nothing with its success path (the
# DISKOP_SEL_NAME_STAMP tenant: read the sector, LDIR the 8.3 field, write it
# back).
#
# Measured (docs/archive/spec-basic-dkname.md §6.4, knife K-NAMECTL): with `tnt_name_stamp`
# re-reading the directory sector instead of writing it back, NAME reports
# success and renames nothing, and this whole battery scored `8/8 ALL PASS` at
# exit 0 with `fat-alive` and the directory check green.  basic_probe_dskmsg.py
# caught that build through its own per-verb control.
#
# So a case may name a control that must succeed in this same run before the case
# is scored.  The control's blast radius is its verb: if it fails, that one case
# prints NOT MEASURED and the run exits 2, while the other cases are still
# scored.  A second precondition would blank all eight rows on a NAME bug.
#
# Two instruments.  The screen half asserts positive text (a NAME that renamed
# nothing prints `File not found` here, which holds neither token).  The
# directory half is parsed by the host from the machine's own image after openMSX
# exits, and says the sector was actually written back.
#
# PROG2.BAS, not HI.TXT: the battery is batched on one image and `fat-alive`
# lists HI.TXT.  PROG2.BAS is on disk/test720.dsk (TEST.BIN, HI.TXT, PROG.BIN,
# PROG.BAS, PROG2.BAS), no row here reads it, and `REN2` appears nowhere else in
# the tree, so the screen assertion cannot match by accident.
#
# KILL's success is an absence, which a machine that cannot list a directory also
# satisfies.  So `kill-alive` asserts the survivors by name (positive text, the
# listing ran) and the casualty gone; either half alone is not evidence.  Same
# reasoning as `dsk-killhit` in basic_probe_dskmsg.py.
#
# Every line below was scouted on the machine.  `MERGE"A:PROG.BAS"` (the
# tokenised fixture) raises `Syntax error` and merges nothing, since MERGE wants
# a text file, so `merge-alive` has one on its disk.  Design a
# control from what the verb prints, not from what it is assumed to print.
#
# The battery is batched (one boot, `NEW`/`CLS` between cases), so page-3 RAM
# survives from case to case and a landmark left by an earlier case would read as
# this one's success.  `run-alive` and `bload-alive` write 0 to their landmark
# first.
#
# dir_present/dir_absent are optional (None = no directory instrument): the
# read-only verbs LOAD, RUN, BLOAD, OPEN change no directory entry, so their
# evidence is screen-only.
#
# Two controls lean on a second verb: `append-alive` on OPEN/OUTPUT + OPEN/INPUT, `kill-alive` on FILES.  If one of
# those breaks, the control reds for a reason that is not its own verb.  That is
# acceptable here because the failure is loud: the row prints NOT MEASURED at
# exit 2, never a silent PASS.
VERB_CONTROLS = {
    # --- read-only / creating controls run first; the two mutating ones last ---
    "load-alive": dict(
        lines=['LOAD"A:PROG.BAS"', "LIST"],
        shown='LOAD"A:PROG.BAS" : LIST',
        want=("POKE", "123"),                 # the fixture line, detokenised
        absent=(),
        dir_present=None, dir_absent=None,
        guards="load-missing",
    ),
    "run-alive": dict(
        lines=["POKE &HD002,0", 'RUN"A:PROG.BAS"', "PRINT PEEK(&HD002)"],
        shown='POKE 0 : RUN"A:PROG.BAS" : PRINT PEEK',
        want=("123",),                        # PROG.BAS is `10 POKE &HD002,123`
        absent=(),
        dir_present=None, dir_absent=None,
        guards="run-missing",
    ),
    "bload-alive": dict(
        lines=["POKE &HC000,0", 'BLOAD"A:PROG.BIN"', "PRINT PEEK(&HC000)"],
        shown='POKE 0 : BLOAD"A:PROG.BIN" : PRINT PEEK',
        want=("62",),                         # $3E = the blob's first opcode
        absent=(),
        dir_present=None, dir_absent=None,
        guards="bload-missing",
    ),
    "open-alive": dict(
        lines=['OPEN"A:HI.TXT" FOR INPUT AS #1', "LINE INPUT#1,A$", "CLOSE",
               "PRINT A$"],
        shown='OPEN"A:HI.TXT" INPUT : LINE INPUT# : PRINT',
        want=("Hello", "zerobas-disk"),       # HI.TXT's actual first line
        absent=(),
        dir_present=None, dir_absent=None,
        guards="open-missing",
    ),
    "append-alive": dict(
        lines=['OPEN"A:AP.TXT" FOR OUTPUT AS #1', 'PRINT#1,"AA"', "CLOSE",
               'OPEN"A:AP.TXT" FOR APPEND AS #1', 'PRINT#1,"BB"', "CLOSE",
               'OPEN"A:AP.TXT" FOR INPUT AS #1', "LINE INPUT#1,A$",
               "LINE INPUT#1,B$", "CLOSE", "PRINT A$;B$"],
        shown='OUTPUT "AA" : APPEND "BB" : read both back',
        want=("AABB",),                       # APPEND kept AA and added BB
        absent=(),
        dir_present=b"AP      TXT", dir_absent=None,
        # The size is the witness that needs no second verb.  `AA\r\n` + `BB\r\n` +
        # the `$1A` EOF marker is 9; an APPEND that behaved like OUTPUT would
        # truncate to `BB\r\n` + EOF = 5.  It comes from the directory sector, so a
        # break in OPEN FOR INPUT does not mark this row NOT MEASURED.
        # Measured, not derived: reasoning gives 8 because the EOF byte is easy to
        # forget; the probe printed `dir size 9` in observe-only mode and the pin
        # was written from that.
        dir_size=9,
        guards="append-missing",
    ),
    "merge-alive": dict(
        # MERGE's distinguishing property is that it merges into an existing program
        # where LOAD replaces it.  Line 20 is typed after the NEW and must survive:
        # `MG` proves the file arrived, `ZQ` proves the resident program was not
        # replaced.  Asserting only `MG` would be green on a MERGE that acted like
        # LOAD.
        lines=["20 REM ZQ", 'MERGE"A:M.BAS"', "LIST"],
        shown='20 REM ZQ : MERGE : LIST',
        want=("MG", "ZQ"),
        absent=(),
        dir_present=None, dir_absent=None,
        guards="merge-missing",
    ),
    "name-alive": dict(
        lines=['NAME"A:PROG2.BAS" AS "REN2.BAS"', 'FILES"A:REN2.BAS"'],
        shown='NAME"A:PROG2.BAS" AS "REN2.BAS" : FILES',
        want=("REN2", "BAS"),                 # screen: positive text
        absent=(),
        dir_present=b"REN2    BAS",           # directory: the rename LANDED
        dir_absent=b"PROG2   BAS",            # directory: and the old one went
        guards="name-missing",
    ),
    "kill-alive": dict(
        lines=['KILL"A:PROG.BIN"', 'FILES"*.BIN"'],
        shown='KILL"A:PROG.BIN" : FILES"*.BIN"',
        want=("TEST", "BIN"),                 # screen: the survivor, by name
        absent=("PROG    .BIN",),             # screen: the casualty, 8.3-rendered
        dir_present=b"TEST    BIN",           # directory: the volume still has files
        dir_absent=b"PROG    BIN",            # directory: the delete LANDED
        guards="kill-missing",
    ),
}

# The order is load-bearing, so it is asserted: `bload-alive` reads PROG.BIN and
# `kill-alive` deletes it.  A reorder would make bload-alive red for a reason that
# is not BLOAD (loudly, exit 2, but wrongly); this turns it into an import-time
# stop.
assert (list(VERB_CONTROLS).index("bload-alive")
        < list(VERB_CONTROLS).index("kill-alive")), \
    "bload-alive reads PROG.BIN, which kill-alive DELETES -- order is load-bearing"

# Every case that names a control must name one that exists, and vice versa: a
# typo would silently leave a row ungated while the denominator counted it.
assert {v for *_, v in CASES if v} == set(VERB_CONTROLS), \
    "CASES' verb-control names and VERB_CONTROLS disagree"

# The file `append-missing` must NOT leave behind, and where to look for it.
SRC_DSK = os.path.join(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))), "disk", "test720.dsk")
MUST_NOT_EXIST = b"NOSUCH  DAT"


def dir_sizes(dsk_path: str):
    """{11-byte name: size in bytes} from the FAT12 root directory, or None.

    The size is the evidence `append-alive` wants: APPEND keeps what was there and
    adds to it, where an APPEND that behaved like OUTPUT would truncate.  The
    directory entry carries the length in the same sector `dir_names` walks, so
    no second verb is asked.  It does not replace the readback: the readback
    proves the bytes are right, the size proves the file grew.
    """
    try:
        with open(dsk_path, "rb") as fh:
            d = fh.read()
    except OSError:
        return None
    if len(d) < 512 or struct.unpack("<H", d[11:13])[0] != 512:
        return None
    res = struct.unpack("<H", d[14:16])[0]
    nfat, nroot = d[16], struct.unpack("<H", d[17:19])[0]
    spf = struct.unpack("<H", d[22:24])[0]
    root = (res + nfat * spf) * 512
    out = {}
    for i in range(nroot):
        e = d[root + i * 32: root + i * 32 + 32]
        if len(e) < 32 or e[0] == 0:
            break
        if e[0] != 0xE5 and not (e[11] & 0x18):
            out[bytes(e[:11])] = struct.unpack("<I", e[28:32])[0]
    return out


def dir_names(dsk_path: str):
    """The 11-byte names in the FAT12 root directory, or None if unreadable."""
    try:
        with open(dsk_path, "rb") as fh:
            d = fh.read()
    except OSError:
        return None
    if len(d) < 512 or struct.unpack("<H", d[11:13])[0] != 512:
        return None
    res = struct.unpack("<H", d[14:16])[0]
    nfat, nroot = d[16], struct.unpack("<H", d[17:19])[0]
    spf = struct.unpack("<H", d[22:24])[0]
    root = (res + nfat * spf) * 512
    out = []
    for i in range(nroot):
        e = d[root + i * 32: root + i * 32 + 32]
        if len(e) < 32 or e[0] == 0:
            break
        if e[0] != 0xE5 and not (e[11] & 0x18):
            out.append(bytes(e[:11]))
    return out


def main() -> int:
    # Every exit path that prints report rows ends with one terminator stating how
    # many (docs/archive/spec-probe-rowshape.md I3), so a knife runner reads a count.  The
    # rows themselves are untouched: this probe already satisfied I1 and I2.
    nrows = 0
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", default="zerobas_MSX1_EU_DISK")
    ap.add_argument("--diska", default=None,
                    help="disk image; default = a /tmp COPY of disk/test720.dsk")
    ap.add_argument("--boot-per-case", action="store_true",
                    help="isolation escape hatch when a batched case looks wrong")
    args = ap.parse_args()

    # A disk must be mounted: with an empty drive every case fails in `fat_mount`
    # and never reaches `fat_find`, so the battery would measure the mount miss
    # while claiming the find miss, and the two answer alike (`load error`).
    # Checked by deleting the code under test (fat_io_append's refusal reverted to
    # `jp c,fat_io_create`): the row stayed green without a disk and went red
    # (silent, no error) with one, while the other seven still passed.
    # It must be a /tmp copy: on a build where APPEND still creates,
    # `append-missing` writes `NOSUCH.DAT` into the mounted image (measured, via
    # the directory readout below), which would mutate the committed
    # disk/test720.dsk.
    dsk, tmp = args.diska, None
    if dsk is None:
        if not os.path.isfile(SRC_DSK):
            print(f"missing test image: {SRC_DSK}")
            return 2
        tmp = tempfile.NamedTemporaryFile(suffix=".dsk", prefix="faterr_",
                                          delete=False).name
        with open(tmp, "wb") as f:
            f.write(msxrun.disk({"M.BAS": "10 REM MG"}, base=SRC_DSK))       # the text program `merge-alive` merges
        dsk = tmp

    # The controls run first, in the same batch: same machine, same mounted image,
    # same boot, so a green control is evidence about the run the eight rows below
    # were measured in.
    vkeys = list(VERB_CONTROLS)
    specs = ([("direct", [CONTROL[1]])]
             + [("direct", VERB_CONTROLS[k]["lines"]) for k in vkeys]
             + [("direct", [line]) for _, line, _, _ in CASES])
    raws = omsx_repl.run_cases(args.machine, specs,
                               batch=not args.boot_per_case,
                               reset=("NEW", "CLS"), capture="screen",
                               diska=dsk)
    ctl_raw = raws[0]
    vraws = dict(zip(vkeys, raws[1:1 + len(vkeys)]))
    raws = raws[1 + len(vkeys):]

    # --- the mount group: a second boot with no disk (docs/archive/spec-fat-error-mount-row.md §3)
    # `diska` is omitted rather than pointed at a blank image: a blank-but-valid
    # image would reach fat_mount successfully and measure the find miss again.
    mspecs = ([("direct", [MOUNT_LIVE[1]])]
              + [("direct", [line]) for _, line, _ in MOUNT_CASES])
    mraws = omsx_repl.run_cases(args.machine, mspecs,
                                batch=not args.boot_per_case,
                                reset=("NEW", "CLS"), capture="screen")
    mlive_tail = omsx_repl.screen_tail(mraws[0], MOUNT_LIVE[1])
    mlive_ok = MOUNT_LIVE[2] in (mlive_tail or "")
    mraws = mraws[1:]

    ok = True
    print("=" * 72)
    print("FAT-primitive ERROR disposition (Cy=1 out of fatprim_bounce)")
    print("=" * 72)

    ctl_tail = omsx_repl.screen_tail(ctl_raw, CONTROL[1])
    ctl_got = " | ".join(t.strip() for t in str(ctl_tail or "").split("\n") if t.strip())
    ctl_ok = all(w in (ctl_tail or "") for w in CONTROL_WANT)
    print(f"  {'PASS' if ctl_ok else 'FAIL'}  {CONTROL[0]:14} {CONTROL[1]:38} "
          f"-> {ctl_got[:60]!r}   [PRECONDITION]")
    nrows += 1
    if not ctl_ok:
        want = " + ".join(CONTROL_WANT)
        print(f"\n*** THE PRECONDITION FAILED: {CONTROL[1]} did not list "
              f"{want!r}.\n"
              f"    The FAT layer never reached a SUCCESS disposition on this "
              f"machine, so the\n"
              f"    eight error rows below are VACUOUS -- on a dead disk ROM "
              f"every file is\n"
              f"    missing and all eight report {WANT!r} for the wrong reason "
              f"(measured:\n"
              f"    an all-$00 build/disk.rom scored 8/8 here). Check "
              f"build/disk.rom, the\n"
              f"    mounted image, and `make machines`, THEN re-read the "
              f"rows.\n"
              f"    Exit 2 (not 1) = the instrument was broken, NOT an "
              f"error-disposition regression.")
        for (key, line, _, _), raw in zip(CASES, raws):
            tail = omsx_repl.screen_tail(raw, line)
            got = " | ".join(t.strip() for t in str(tail or "").split("\n") if t.strip())
            print(f"  ....  {key:14} {line:38} -> {got[:60]!r}  (not scored)")
            nrows += 1
        print("\n===== FAT error disposition: NOT MEASURED (precondition failed) =====")
        print(probe_report.footer(nrows, 0,
                                  "NOT MEASURED (the precondition failed)"))
        if tmp:
            os.unlink(tmp)
        return 2

    # One read of the machine's own image, after openMSX exited.  It is the second
    # instrument for both the per-verb controls (did the rename reach the sector?)
    # and `append-missing` (was the file created anyway?).
    names = dir_names(dsk)
    sizes = dir_sizes(dsk) or {}

    # --- the per-verb controls (docs/archive/spec-fat-error-verb-control.md §2.2), screen and directory
    vok = {}
    for k in vkeys:
        vc = VERB_CONTROLS[k]
        tail = omsx_repl.screen_tail(vraws[k], vc["lines"][-1])
        got = " | ".join(t.strip() for t in str(tail or "").split("\n") if t.strip())
        scr = (all(w in (tail or "") for w in vc["want"])
               and not any(u in (tail or "") for u in vc["absent"]))
        # The directory instrument is optional: a read-only verb changes no
        # directory entry.  `None` means "not applicable", never "passed".
        dpres = (names is not None and vc["dir_present"] in names
                 if vc["dir_present"] else None)
        dabs = (names is not None and vc["dir_absent"] not in names
                if vc["dir_absent"] else None)
        # The size witness.  `None` means "not applicable", never "passed".
        want_sz = vc.get("dir_size")
        got_sz = sizes.get(vc["dir_present"]) if vc["dir_present"] else None
        dsz = None if want_sz is None else (got_sz == want_sz)
        vok[k] = (scr and dpres is not False and dabs is not False
                  and dsz is not False)
        szinfo = ""
        if vc["dir_present"] and got_sz is not None:
            szinfo = (f"  dir size {got_sz}"
                      + ("" if want_sz is None else f" (want {want_sz})"))
        print(f"  {'PASS' if vok[k] else 'FAIL'}  {k:14} {vc['shown']:38} "
              f"-> {got[:60]!r}{szinfo}   [VERB CONTROL for {vc['guards']}]")
        nrows += 1
        if not vok[k]:
            # Every field is optional and this branch runs only when the control
            # fails, so format `dir_present.decode()` only when it is set: the
            # read-only controls have None there.
            why = [f"screen wanted {' + '.join(vc['want'])}"
                   + (f" and NOT {' / '.join(vc['absent'])}" if vc["absent"] else "")
                   + f": {'ok' if scr else 'MISSING'}"]
            if vc["dir_present"]:
                why.append(f"directory wanted {vc['dir_present'].decode()!r} "
                           f"present: {'ok' if dpres else 'ABSENT'}")
            if vc["dir_absent"]:
                why.append(f"directory wanted {vc['dir_absent'].decode()!r} "
                           f"absent: {'ok' if dabs else 'STILL THERE'}")
            if names is None:
                why.append("the image was unreadable")
            print("        " + ";  ".join(why))
            print(f"        => the verb never reached a SUCCESS disposition, so "
                  f"{vc['guards']!r} below is NOT a measurement: its error is "
                  f"what a\n        DEAD verb prints too. Exit 2, not 1.")

    instrument_fault = not all(vok.values())

    scored = 0
    for (key, line, want, vc_key), raw in zip(CASES, raws):
        tail = omsx_repl.screen_tail(raw, line)
        got = " | ".join(t.strip() for t in str(tail or "").split("\n") if t.strip())
        pin = "" if want == WANT else f"   [reference-exact: {want!r}]"
        if vc_key and not vok[vc_key]:
            print(f"  ....  {key:14} {line:38} -> {got[:60]!r}"
                  f"   NOT MEASURED (verb control {vc_key!r} failed)")
            nrows += 1
            continue
        good = want in (tail or "")
        ok &= good
        scored += 1
        guard = f"   [verb control: {vc_key}]" if vc_key else ""
        print(f"  {'PASS' if good else 'FAIL'}  {key:14} {line:38} "
              f"-> {got[:60]!r}{pin}{guard}")
        nrows += 1
        if not good:
            print(f"        want {want!r} -- a SILENT return here is the exact "
                  f"signature of a broken error tail")

    npass = sum(1 for (k, l, w, v), r in zip(CASES, raws)
                if (not v or vok[v]) and w in (omsx_repl.screen_tail(r, l) or ""))

    # --- the mount group, scored (docs/archive/spec-fat-error-mount-row.md §3) -------
    # Order is load-bearing.  A tail that is not the pinned string is a real
    # disposition regression (exit 1) and is checked first; only a row that still
    # reads the pin can then fail the contrast, which means the machine cannot
    # tell a mount miss from a find miss, the dead-disk-ROM signature (exit 2).
    # Reversed, a build that moved the mount arm to `File not found` would be
    # reported as an instrument fault instead of the regression it is.
    mtails = {}
    print(f"\n  {'PASS' if mlive_ok else 'FAIL'}  {MOUNT_LIVE[0]:14} "
          f"{MOUNT_LIVE[1]:38} -> "
          f"{str(mlive_tail or '<none>').strip()[:60]!r}   "
          f"[LIVENESS for the no-disk boot]")
    if not mlive_ok:
        print(f"        want {MOUNT_LIVE[2]!r} -- the no-disk boot never reached "
              f"a working interpreter, so the mount rows below are two rows of\n"
              f"        silence, not a measurement. Exit 2, not 1.")
    mscored = mpass = 0
    for (key, line, twin), raw in zip(MOUNT_CASES, mraws):
        tail = omsx_repl.screen_tail(raw, line)
        got = " | ".join(t.strip() for t in str(tail or "").split("\n") if t.strip())
        twin_tail = omsx_repl.screen_tail(
            raws[[c[0] for c in CASES].index(twin)],
            [c[1] for c in CASES][[c[0] for c in CASES].index(twin)])
        mtails[key] = got
        pinned = MOUNT_WANT in (tail or "")
        if not mlive_ok:
            print(f"  ....  {key:14} {line:38} -> {got[:60]!r}"
                  f"   NOT MEASURED (liveness failed)")
            nrows += 1
            continue
        if not pinned:
            mscored += 1
            ok = False
            print(f"  FAIL  {key:14} {line:38} -> {got[:60]!r}"
                  f"   [MOUNT arm, pinned {MOUNT_WANT!r}]")
            nrows += 1
            print(f"        want {MOUNT_WANT!r} at an EMPTY DRIVE -- this row exists "
                  f"because K-KILL2/K-NAME2 reddened nothing without it")
            continue
        differs = (tail or "") != (twin_tail or "")
        if not differs:
            print(f"  ....  {key:14} {line:38} -> {got[:60]!r}"
                  f"   NOT MEASURED (reads the same as {twin!r})")
            nrows += 1
            print(f"        the mounted twin answers the SAME string, so this "
                  f"machine cannot distinguish a MOUNT miss from a FIND miss --\n"
                  f"        which is what a dead disk ROM looks like. Exit 2, "
                  f"not 1.")
            continue
        mscored += 1
        mpass += 1
        print(f"  PASS  {key:14} {line:38} -> {got[:60]!r}"
              f"   [MOUNT arm; twin {twin!r} answers differently]")
        nrows += 1
    mount_fault = (not mlive_ok) or mscored < len(MOUNT_CASES)

    # The second instrument, for `append-missing`: a refusal that still created the
    # file is not a refusal.  A build that printed `load error` and created the
    # entry anyway would pass the screen check above, so the machine's own image is
    # parsed after it exits.
    if names is None:
        print(f"\n*** could not read the directory of {dsk} -- the "
              f"created-anyway check did not run")
        ok = False
    else:
        for k in vkeys:
            vc = VERB_CONTROLS[k]
            if not (vc["dir_present"] or vc["dir_absent"]):
                continue                    # read-only verb: no second instrument
            bits, good = [], True
            if vc["dir_present"]:
                hit = vc["dir_present"] in names
                good &= hit
                bits.append(f"{vc['dir_present'].decode()!r} "
                            f"{'present' if hit else 'ABSENT'}")
            if vc["dir_absent"]:
                gone = vc["dir_absent"] not in names
                good &= gone
                bits.append(f"{vc['dir_absent'].decode()!r} "
                            f"{'gone' if gone else 'STILL THERE'}")
            print(f"\n  {'PASS' if good else 'FAIL'}  {k} (directory) "
                  f"-> {', '.join(bits)}"
                  f"   [{vc['guards'].split('-')[0].upper()} reached the SECTOR, "
                  f"not just the screen]")
        made = MUST_NOT_EXIST in names
        print(f"\n  {'FAIL' if made else 'PASS'}  append-missing (directory) "
              f"-> {MUST_NOT_EXIST.decode()!r} "
              f"{'WAS CREATED' if made else 'absent, as on the CF-3300'}")
        ok &= not made
    if tmp:
        os.unlink(tmp)

    ndirs = 1 + sum(1 for k in vkeys
                    if VERB_CONTROLS[k]["dir_present"]
                    or VERB_CONTROLS[k]["dir_absent"])
    print(f"\n===== FAT error disposition: {npass}/{scored} FIND scored "
          f"({len(CASES)} rows, {len(CASES) - scored} NOT MEASURED) "
          f"+ {mpass}/{mscored} MOUNT scored ({len(MOUNT_CASES)} rows) "
          f"+ {ndirs} directory checks, over a LIVE FAT layer =====")

    # The denominator, printed every run (docs/archive/spec-fat-error-verb-control.md §4).
    # A row with no verb control is satisfied by a verb that always errors.  Every
    # clause of this paragraph is derived, none typed: a hard-coded "'kill-missing'
    # among them is the other reference-exact row" went false when kill-missing got
    # a control, and the gate would have printed it as if measured.
    uncovered = [k for k, _, _, v in CASES if not v]
    exact = [k for k, _, w, v in CASES if not v and w != WANT]
    nodir = [k for k in vkeys if not (VERB_CONTROLS[k]["dir_present"]
                                      or VERB_CONTROLS[k]["dir_absent"])]
    print(f"VERB-SUCCESS CONTROLS: {len(CASES) - len(uncovered)} of {len(CASES)} "
          f"rows.")
    if not uncovered:
        # The all-covered branch is written out so a format string does not print
        # "The other 0 are satisfied by:" and an empty list.
        print(f"  (every row's verb is shown reaching a SUCCESS disposition in "
              f"this same run. {len(nodir)} of the {len(vkeys)} controls are "
              f"SCREEN-ONLY --\n   {', '.join(nodir)} -- because a read-only verb "
              f"changes no directory entry for a second instrument to read.)")
    else:
        print(f"  The other {len(uncovered)} are satisfied by a verb that always "
              f"errors:\n  {', '.join(uncovered)}")
        if exact:
            note = ("REFERENCE-EXACT and still uncovered: " + ", ".join(exact)
                    + " -- pinned to a MEASURED reference answer with no control "
                      "behind the verb, which is the pairing that matters most")
        else:
            note = (f"none of the {len(uncovered)} is reference-exact -- every one "
                    f"is pinned to zerobas's own {WANT!r}, the quarantined "
                    f"divergence")
        print(f"  ({note}. TODO.md / docs/archive/spec-fat-error-verb-control.md §4)")

    # The mount group's own denominator.  Its rows have no VERB_CONTROLS entry and
    # cannot: at an empty drive neither verb can reach a success disposition.  What
    # stands in for it is one liveness row for the boot and a per-row contrast
    # against the mounted twin.
    print(f"MOUNT-ARM ROWS: {len(MOUNT_CASES)} ({', '.join(k for k, _, _ in MOUNT_CASES)}), "
          f"at an EMPTY DRIVE, pinned to zerobas's own {WANT!r}.")
    print(f"  (no verb control is possible there -- neither verb CAN succeed at "
          f"an empty drive. In its place: {MOUNT_LIVE[0]!r} proves the boot, and "
          f"each row\n   must answer DIFFERENTLY from its mounted twin "
          + ", ".join(f"{k}<>{t}" for k, _, t in MOUNT_CASES)
          + ". These rows are what make D-DSKMSG's K-KILL2 and\n   D-DKNAME's "
          "K-NAME2 real cuts instead of predicted misses -- "
          "docs/archive/spec-fat-error-mount-row.md)")

    print(probe_report.footer(nrows, scored + mscored,
                              "ALL PASS" if ok else "SOME FAILED"))
    if instrument_fault or mount_fault:
        print("SOME NOT MEASURED -- exit 2 = the instrument was broken, NOT an "
              "error-disposition regression")
        return 2
    print("ALL PASS" if ok else "SOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
