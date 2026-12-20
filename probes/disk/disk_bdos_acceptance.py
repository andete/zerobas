#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""BDOSX acceptance gate -- the standing differential replay of the whole BDOS surface.

The BDOSX/BDOSX2/BDOSX3/BDOSX0 exercisers (docs/archive/disk/tier2-bdos-coverage.md) each
drive a block of MSX-DOS-1 BDOS functions from a real `.COM`. For every exerciser
this rebuilds the throwaway disk, replays the same differential the build script
prints, and asserts convergence, so a one-shot proof becomes a re-runnable gate.

The build scripts are the single source of truth for the probe invocations (anchors
and regions come from freshly-assembled symbol addresses), so this runner runs each
`build_bdosx*_disk.py`, harvests the `disk_probe_diff.py ...` command lines it
emits, and executes them. Assertion style by probe mode:

  * `capture` -- diffs a memory region on ours vs stock; the probe exits 1 on any
    byte-diff, so its exit code is the gate.
  * `callseq` -- compares the BDOS call sequence; the probe always exits 0, so we
    gate on its "ALIGNED, NO DIVERGENCE" verdict line.
  * `screen`  -- prints both machines' screens for human comparison only; not gated
    (skipped unless --with-screen).

Heavy and oracle-dependent: boots openMSX for both machines per probe, so it needs
the installed oracle machines (`make machines-oracle`) and your own CF-3300
reference ROMs, like the other probes under probes/README.md. Not part of the fast
emulator-free `make unit-test`. Clean-room: stock is a black box; the exercisers and
this runner are our own code, diffed against the stock oracle.

Usage:
  python3 probes/disk/disk_bdos_acceptance.py [--dos-disk test.dsk] [--only BDOSX3]
                                              [--with-screen] [--list]
Exit: 0 = every gated differential converged; 1 = a divergence / build/probe error.
"""
from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
# openMSX preflight guard (probes/lib)
import os as _zbo, sys as _zbs  # noqa: E402
_zbs.path.insert(0, _zbo.path.join(_zbo.path.dirname(
    _zbo.path.dirname(_zbo.path.abspath(__file__))), "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402  (D-REFUSALREGS (4): the kept images under the project's temp root)
_zbs.path.insert(0, _zbo.path.dirname(_zbo.path.abspath(__file__)))
from omsx_session import STOCK_MACHINE, dos_disk  # noqa: E402


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_DOS_DISK = dos_disk()

# name -> build script [, extra build args]; each emits the disk_probe_diff.py command(s) to replay.
EXERCISERS = [
    ("BDOSX",  "build_bdosx_disk.py"),
    # DEVNX / DEVNX2 / DEVNX3 (D-FCBDEVNAMES): the device names CON / AUX / NUL / LST / PRN in FOPEN, FMAKE,
    # the record reads and writes, FCLOSE, SFIRST / SNEXT; CON's typed lines and their echo on the screen.
    ("DEVNX", "build_devnx_disk.py"),
    ("DEVNX2", "build_devnx_disk.py", ("--asm", "devnx2.asm")),
    ("DEVNX3", "build_devnx_disk.py", ("--asm", "devnx3.asm")),
    # DEVNX4 (D-DEVPRNOUT): record writes to PRN, LST and AUX with a printer logger plugged on each side; the two
    # printer logs must match byte for byte (PRN / LST print up to a ^Z, as CON; AUX goes nowhere).
    ("DEVNX4", "build_devnx_disk.py", ("--asm", "devnx4.asm")),
    # DEVNX5 (D-DEVRECCOUNT): device writes on PRN move CR / EX / RR as file writes do, WRBLK sends HL x the
    # record size; the call answers, the FCB after each call and the printer logs must match.
    ("DEVNX5", "build_devnx_disk.py", ("--asm", "devnx5.asm")),
    # DIRIO54: the $5454 entry called directly with E = $FF reads a key (or 0) whatever C holds, a ^C with
    # no BREAK; BDOS $02 with E = $FF prints it.
    ("DIRIO54", "build_devnx_disk.py", ("--asm", "dirio54.asm")),
    # LOWSTK: a program's own stack in page 0, 1 and 2 while interrupts arrive in its code (MSX-DOS's $0038 handler
    # pages the main BIOS into page 0, and H.TIMI the disk ROM into page 1): the canary and SP back intact.
    ("LOWSTK", "build_devnx_disk.py", ("--asm", "lowstk.asm")),
    # DLOC: a device FCB's +25 after each kind of directory call -- the index where the last search stopped, carried
    # between calls (FOPEN found / missing, SFIRST, SNEXT, FMAKE, FCLOSE, FDEL).
    ("DLOC", "build_devnx_disk.py", ("--asm", "dloc.asm")),
    # C54: $5454's output leaves the console column ($F237) alone whatever C and $F306 hold (the program calls the
    # entry itself through CALSLT, each mix of C and $F306).
    ("C54", "build_devnx_disk.py", ("--asm", "c54.asm")),
    # ALLOCIXIY (D-DOSDEFACTO): BDOS $1B for the current drive, A: and B:, through $0005 and $F37D: every register,
    # IX (the drive's DPB) and IY (its FAT) included, and the DPB's and FAT's first bytes.
    ("ALLOCIXIY", "build_devnx_disk.py", ("--asm", "allocixiy.asm")),
    # K5604 / K5604B / K5604C (D-DOSDEFACTO): the unpublished entries MSXDOS.SYS calls, called directly. $402D answers
    # the disk ROM's slot; $5604 copies a name field as an FCB's -- every byte value, the field edges, the stops.
    ("K5604", "build_devnx_disk.py", ("--asm", "k5604.asm")),
    ("K5604B", "build_devnx_disk.py", ("--asm", "k5604b.asm")),
    ("K5604C", "build_devnx_disk.py", ("--asm", "k5604c.asm")),
    # BDOSXV-SEG (D-DISKVEWINDOW): a disk-error handler that switches page 1 through $F368 / $F36B, as an MSX-DOS's
    # console calls do, and answers Retry on each operation's first call: entered with every page on RAM, page 1
    # included (its secondary slot register recorded), it comes back to the disk ROM and the run finishes.
    ("BDOSXV-SEG", "build_bdosxv_disk.py", ("--via-bdos", "SEG")),
    # BDOSXV: the same handler printing through CALSLT -> CHPUT. Each operation's second call differs in C only:
    # the references retry with media byte $00, which DSKIO refuses (C = $0C | write); ours repeats the transfer
    # (evidence/DISKVERETRY_trace.out; the working Retry is kept on purpose).
    ("BDOSXV", "build_bdosxv_disk.py"),
    ("BDOSX2", "build_bdosx2_disk.py"),
    ("BDOSX3", "build_bdosx3_disk.py"),
    ("BDOSX0", "build_bdosx0_disk.py"),
    # BDOSX4 (disk-full onset; tier2-m34-wrseq-diskfull-spec.md): disk-full at WRSEQ #1,
    # all-01, FCLOSE 00. Byte-identical to stock, so no allowlist.
    ("BDOSX4", "build_bdosx4_disk.py"),
    # BDOSXC: what CONOUT / STROUT put on the screen -- CLS, TAB, BS, BEL, ESC Y, two
    # STROUTs -- the name table read back through the VDP's ports by the program itself,
    # plus LINLEN / CSRY / CSRX.
    ("BDOSXC", "build_bdosxc_disk.py"),
    # BDOSXK: CONIN's and BUFIN's echo on the screen -- typed `xHelz` BS `lo` Return:
    # BS erases (BS, space, BS), Return echoes CR.
    ("BDOSXK", "build_bdosxk_disk.py"),
    # BDOSXS: a disk swap mid-run (disk_probe_diff.py --swap-image): DSKCHG before / after,
    # and an SFIRST for a file only the new disk holds.
    ("BDOSXS", "build_bdosxs_disk.py"),
    # BDOSXE: a disk error through the BDOS -- FMAKE / WRABS on a write-protected disk,
    # RDABS past the last cylinder -- with the program's own DISKVE handler answering
    # Ignore: the handler's entry registers per call and each BDOS return. (Retry / Abort
    # measured by hand: evidence/DVE_retry.out, DVE_abort_ours.out.)
    ("BDOSXE", "build_bdosxe_disk.py"),
    # BDOSXE-R: the same program with the handler answering Retry to its first call
    # (FMAKE's directory write on the protected disk), then Ignore (evidence/DVE_retry.out).
    ("BDOSXE-R", "build_bdosxe_disk.py", ("--answers", "1,0,0,0,0,0")),
    # BDOSXE-A: the handler answers ABORT to the first disk error. MSX-DOS then warm-boots, so the
    # program never reaches its `done` anchor: the row is the SCREEN after it (SCREEN_ROWS), gated on the two
    # machines' text rows being equal -- the program line, then the warm boot's prompts
    # (evidence/AE_g2_abort_scr.out, measured identical 2026-12-02).
    ("BDOSXE-A", "build_bdosxe_disk.py", ("--answers", "2,0,0,0,0,0")),
    # BDOSXW: write-protect on file writes -- FOPEN a file the protected disk holds, WRSEQ,
    # WRBLK, FCLOSE -- with BDOSXE's handler answering Ignore.
    ("BDOSXW", "build_bdosxw_disk.py"),
    # BDOSXM: the console-output matrix -- every byte 0..255 through CONOUT / DIRIO / STROUT /
    # after ESC / after the graphic prefix, plus 7 extras; ($F237), CSRX, CSRY and A per case.
    # 0 of 5151 bytes differ (evidence/AE_g7_xm.out); nothing excused.
    ("BDOSXM", "build_bdosxm_disk.py"),
    # BDOSXG-TWICE: a WRBLK that fits, then one that cannot (2 clusters free) from record 0
    # with other bytes -- the CF-3300 refuses it whole (A 1, HL 0) and leaves the file as the
    # first write made it. Compared on the registers, the FCB and (IMAGE_ROWS) the image.
    ("BDOSXG-TWICE", "build_bdosxg_disk.py", ("--op", "twice", "--free", "2", "--count", "2", "--count2", "8")),
    # The full-disk refusals, gated on the image too (IMAGE_ROWS): the CF-3300 claims nothing,
    # so ours must not leave lost clusters. Each row's two written images must be byte-identical.
    ("BDOSXG-WRBLK", "build_bdosxg_disk.py", ("--op", "wrblk", "--free", "2", "--count", "8")),
    ("BDOSXG-WRRND", "build_bdosxg_disk.py", ("--op", "wrrnd", "--free", "2", "--count", "8")),
    ("BDOSXG-GROW", "build_bdosxg_disk.py", ("--op", "wrblk", "--free", "2", "--count", "0", "--recsz", "128",
                                             "--wrr", "40")),
    # BDOSXT: SDATE / STIME with valid and invalid input, each read back by GDATE / GTIME --
    # 13 ten-byte rows.
    ("BDOSXT", "build_bdosxt_disk.py"),
    # BDOSXL: the BDOS console's logical column ($F237) and the cursor (CSRX) after every
    # kind of output, case by case.
    ("BDOSXL", "build_bdosxl_disk.py"),
    # BDOSXB: drive B on a one-drive machine under MSX-DOS -- SELDSK 1, CURDRV, SFIRST *.* on
    # the default drive: the swap prompt on the screen (read back through the VDP's ports),
    # the key typed by the harness, the DTA.
    ("BDOSXB", "build_bdosxb_disk.py"),
    # BDOSX5 (dir-full): FMAKE on a root-dir-full fixture returns byte-identical to stock
    # (one allowlisted FOPEN-miss L byte).
    ("BDOSX5", "build_bdosx5_disk.py"),
    # BDOSX6 (WRRND past EOF): a random write past EOF extends the file size in the FCB and
    # the on-disk dirent (re-FOPEN confirms), byte-identical.
    ("BDOSX6", "build_bdosx6_disk.py"),
    # BDOSX7 (FREN rename collision): rename onto an existing name is refused (A=FF),
    # byte-identical to stock; source and dest left intact.
    ("BDOSX7", "build_bdosx7_disk.py"),
    # BDOSX8 (spec-diskbasic-option-closure.md: WRSEQ $15 FCB position write-back).
    # FMAKE -> WRSEQ x12 (crosses a cluster boundary) -> FCLOSE; the post-WRSEQ FCB
    # position/size/first-cluster is byte-identical to stock.
    ("BDOSX8", "build_bdosx8_disk.py"),
    # BDOSX9: the functions tools/entry_table.py found not measured -- CURDRV, SELDSK, ALLOC,
    # SFIRST/SNEXT (both DTAs), CONOUT, FMAKE/WRZER/FCLOSE (the written FCB), AUXOUT, and
    # the seven numbers MSX-DOS 1 does not use (evidence/bdosx9_run6.out).
    ("BDOSX9", "build_bdosx9_disk.py"),
    # BUFINX: BDOS $0A BUFIN with "AB" + Return typed by the harness -- the buffer (max,
    # count, characters) is byte-identical to the CF-3300's (evidence/bufinx_both1.out).
    # The capture is the buffer only: the exit registers differ (the CF-3300 leaves A = the
    # CR) and are outside the contract.
    ("BUFINX", "build_bufinx_disk.py"),
    # The last entries tools/entry_table.py counted not measured, each probe recording its
    # contract only (the other registers differ outside it and are not captured): AUXINX --
    # BDOS $03 AUXIN's A ($1A on both; evidence/auxinx_both2.out); DSKENT -- the disk
    # ROM's MTOFF / DSKCHG / GETDPB through CALSLT (Cy, DSKCHG's B, GETDPB's DPB); DSKCHG --
    # DSKCHG's B / Cy after 0 / 1 / 3 / 10 s idle and the DPB it refreshes
    # (evidence/dskchg_ours3.out).
    ("AUXINX", "build_auxinx_disk.py"),
    ("DSKENT", "build_dskent_disk.py"),
    ("DSKCHG", "build_dskchg_disk.py"),
    # WRZER: BDOS $28 against $22 WRRND at RR 20 of an empty file, over clusters WRABS
    # filled with $CC first -- WRZER's records 0..19 read zero, WRRND's the disk's $CC;
    # records past the end answer A = 1 (evidence/wrzer_stock3.out / wrzer_stock4.out).
    ("WRZER", "build_wrzer_disk.py"),
    # CRLFX: the $5183 entry MSX-DOS's disk-error handler calls after the answer key's echo, with
    # page 1 on the disk ROM: CR LF printed (cursor at column 1, one row down), A = 10, F = $44,
    # BC / DE / HL / IX / IY kept (evidence/CRLF5183_regs.out).
    ("CRLFX", "build_crlfx_disk.py"),
    # MSX-DOS programs of rising complexity, our own .COMs (probes/disk/dosl/), each
    # comparing only its contract block. D2: TYPE -- COMMAND.COM read sequentially to the
    # end (records, byte sum, EX / size / CR). D3: COPY -- COMMAND.COM to C.COM by SEQREAD /
    # SEQWRITE in turn, re-read, FSIZE, SFIRST; the CF-3300 takes 93 s. D1: the console --
    # STROUT, CONOUT, version, CURDRV, LOGIN, CONST / DIRIO with no key, GETDATE, then (keys
    # typed at 40 s while it waits on CONST) BUFIN, CONIN of the key past the Enter,
    # SELDSK's count (dosl_d1_1.out).
    ("DOSL-D1", "build_dosl_disk.py", ["--prog", "d1con", "--keys", "HELLO\\rX", "--settle", "80"]),
    ("DOSL-D2", "build_dosl_disk.py", ["--prog", "d2type"]),
    # settle 220: ours writes through (no record left in the shared buffer between calls),
    # so this COPY takes 153.2 s on our side against the CF-3300's 93.0
    # (evidence/SMX_d3_400b.out); a shorter settle ends it before its anchor.
    ("DOSL-D3", "build_dosl_disk.py", ["--prog", "d3copy", "--settle", "220"]),
    # D4: DIR -- "*.COM" through SFIRST / SNEXT (names, sizes, the first raw DTA),
    # counts of "*.SYS" / "*.*", ALLOC.
    ("DOSL-D4", "build_dosl_disk.py", ["--prog", "d4dir", "--settle", "150"]),
    # D5: REN / DEL -- a wildcard FREN, FREN of a missing file and onto an existing
    # name, wildcard FDEL.
    ("DOSL-D5", "build_dosl_disk.py", ["--prog", "d5rendel", "--settle", "150"]),
    # D6: a random-access file -- WRRND / RDRND, WRZER, FSIZE, SETRND, RDBLK / WRBLK
    # at RS 64, FCLOSE and re-open.
    ("DOSL-D6", "build_dosl_disk.py", ["--prog", "d6rand", "--settle", "200"]),
    # D7: an editor / sort -- SEQWRITE 20 records, SEQREAD them back, sort, one WRBLK
    # of 20, truncate by WRBLK of 0 at RR 10, append by WRRND past the end, FSIZE,
    # RDRND.
    ("DOSL-D7", "build_dosl_disk.py", ["--prog", "d7sort", "--settle", "250"]),
]

CMD_RE = re.compile(r"(python3\s+probes/disk/disk_probe_diff\.py\s+.*)$")


def acc_dsk(name: str) -> str:
    """where build_and_plan leaves exerciser NAME's disk (also read by disk_probe_nobasicreach, in the
    same process). This process's own scratch directory: the bdos suites run side by side."""
    return probe_tmp.tmp(f"acc_{name.lower()}.dsk")


def build_and_plan(name: str, script: str, dos_disk: str,
                   extra: tuple = ()) -> tuple[list[list[str]], str]:
    """Run the build script; return (list of probe arg-lists, its raw output).
    `extra`: more build-script arguments (e.g. --prog)."""
    out_dsk = acc_dsk(name)
    proc = subprocess.run(
        ["python3", os.path.join(HERE, script), "--dos-disk", dos_disk, "--out", out_dsk, *extra],
        cwd=ROOT, capture_output=True, text=True)
    blob = proc.stdout + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(f"{script} failed (exit {proc.returncode}):\n{blob}")
    cmds = []
    for line in blob.splitlines():
        m = CMD_RE.search(line.strip())
        if m:
            cmds.append(shlex.split(m.group(1))[1:])   # drop the leading "python3"
    if not cmds:
        raise RuntimeError(f"{script} emitted no disk_probe_diff.py commands:\n{blob}")
    return cmds, blob


def mode_of(argv: list[str]) -> str:
    for a in argv[1:]:                 # argv[0] == "probes/disk/disk_probe_diff.py"
        if not a.startswith("-"):
            return a
    return "?"


def _flag_val(argv: list[str], flag: str, default, cast):
    for i, a in enumerate(argv):
        if a == flag and i + 1 < len(argv):
            try:
                return cast(argv[i + 1])
            except ValueError:
                return default
    return default


# Rows that differ on zerobas-dos's boot disk only (ZEROBAS_DOS_DISK names build/zerobas-dos-*.dsk), Joost's ruling:
# ours is kept. BDOSXS: after the swap the program calls DSKCHG itself; the CF-3300 then searches a root sector still
# buffered from the old disk and misses SWAPPED.TXT, which on this disk lies in that sector; ours reads the new disk
# (evidence/XSWAP_cf.out). The DTA keeps the first disk's entry on the CF-3300 and gets SWAPPED.TXT's on ours.
ZDOS_ALLOWLIST = {
    "BDOSXS": {
        0x0348: (0x00, "SFIRST SWAPPED.TXT after the swap: stock FF (a stale root sector), ours 00 (found)"),
        0x0371: (0x53, "the DTA's name: the first disk's on stock, SWAPPED.TXT on ours"),
        0x0372: (0x57, "the DTA's name: the first disk's on stock, SWAPPED.TXT on ours"),
        0x0373: (0x41, "the DTA's name: the first disk's on stock, SWAPPED.TXT on ours"),
        0x0374: (0x50, "the DTA's name: the first disk's on stock, SWAPPED.TXT on ours"),
        0x0375: (0x50, "the DTA's name: the first disk's on stock, SWAPPED.TXT on ours"),
        0x0376: (0x45, "the DTA's name: the first disk's on stock, SWAPPED.TXT on ours"),
        0x0377: (0x44, "the DTA's name: the first disk's on stock, SWAPPED.TXT on ours"),
        0x0379: (0x54, "the DTA's name: the first disk's on stock, SWAPPED.TXT on ours"),
        0x037A: (0x58, "the DTA's name: the first disk's on stock, SWAPPED.TXT on ours"),
        0x037B: (0x54, "the DTA's name: the first disk's on stock, SWAPPED.TXT on ours"),
        0x037F: (0x01, "the DTA's entry: the first disk's on stock, SWAPPED.TXT's on ours"),
        0x0388: (0x00, "the DTA's entry: the first disk's on stock, SWAPPED.TXT's on ours"),
        0x0389: (0x00, "the DTA's entry: the first disk's on stock, SWAPPED.TXT's on ours"),
        0x038A: (0x00, "the DTA's entry: the first disk's on stock, SWAPPED.TXT's on ours"),
        0x038B: (0x0C, "the DTA's entry: the first disk's on stock, SWAPPED.TXT's on ours"),
        0x038D: (0x11, "the DTA's entry: the first disk's on stock, SWAPPED.TXT's on ours"),
        0x038E: (0x00, "the DTA's entry: the first disk's on stock, SWAPPED.TXT's on ours"),
    },
}
# Rows that cannot run on zerobas-dos's boot disk: LOWSTK measures the disk ROM's $0038 handler, which zerobas-dos
# replaces with its own (the row never reaches its anchor there).
ZDOS_SKIP = {"LOWSTK": "zerobas-dos installs its own $0038 handler"}
ZDOS_DISK = False

# Documented / contract-undefined divergences, excused by exact address per exerciser.
# A diff at an allowlisted byte is cited and excused; a diff at any other byte fails, and
# so does a diff region too large to enumerate (the probe caps its per-byte dump), so the
# allowlist cannot hide an un-inspected byte. Addresses are tied to the current bdosx*.asm
# buffer layout; a re-assembled exerciser shows its moved bytes as unexcused.
ALLOWLIST = {
    # The FCB date (+20/21), +24 and dirloc (+25) entries are matched, not excused: FMAKE/FOPEN
    # fill +20..25 and a write dates the FCB and clears +24's 40h, as the CF-3300 does. Keeping
    # entries there would hide a regression at those bytes (evidence/fcbfill_bdos_excused2.out).
    "BDOSX": {},
    # The device FCB bytes the CF-3300 writes and ours does not (disk/docs/overview/devices.md, "Differences"):
    # +28..+30 = $51 $01 $01 after a device's block call, CON's +32 = 1 after its read, and CON's +24 $40 cleared
    # by a read or write with no ^Z (ours clears it only at the ^Z). Ours is pinned at each byte.
    "DEVNX": {
        0x0348: (0xFF, "CON's +24 after WRBLK + RDBLK, no ^Z: stock BF, ours FF"),
        0x034C: (0x00, "CON's +28 after its block calls: stock $51, ours 0"),
        0x034D: (0x00, "CON's +29: stock $01, ours 0"),
        0x034E: (0x00, "CON's +30: stock $01, ours 0"),
        0x03E0: (0x00, "NUL's +28 after its block calls: stock $51, ours 0"),
        0x03E1: (0x00, "NUL's +29: stock $01, ours 0"),
        0x03E2: (0x00, "NUL's +30: stock $01, ours 0"),
    },
    # $5604's F after a whole name: P/V follows the reference's own internal steps (K5604B / K5604C record F
    # without it); S Z H N C match.
    "K5604": {
        0x0211: (0x04, "$5604 row 1's F: stock $00, ours $04 (P/V only)"),
    },
    "DEVNX2": {
        0x03BB: (0x00, "NUL's +28 after its calls: stock $51, ours 0"),
        0x03BC: (0x00, "NUL's +29: stock $01, ours 0"),
        0x03BD: (0x00, "NUL's +30: stock $01, ours 0"),
        0x03E0: (0x00, "CON's +28 after its reads: stock $51, ours 0"),
        0x03E1: (0x00, "CON's +29: stock $01, ours 0"),
        0x03E2: (0x00, "CON's +30: stock $01, ours 0"),
        0x03E4: (0x00, "CON's +32 after its reads: stock 1, ours 0"),
    },
    "DEVNX3": {},
    # BDOSXV: a Retry on the references calls DSKIO with media byte $00, refused before any disk access, so the
    # handler's second call gets C = $0C | write; ours repeats the transfer and the error, so C repeats the first
    # call's code. zerobas keeps the working Retry on purpose (disk/docs/bdos/WRABS.md, "Retry";
    # evidence/DISKVERETRY_trace.out). Ours is pinned at each byte.
    "BDOSXV": {
        0x021A: (0x01, "WRABS's second handler call C: stock $0D (its retry refused), ours $01 (write protect again)"),
        0x022A: (0x01, "FMAKE's second handler call C: stock $0D, ours $01"),
        0x023A: (0x02, "RDABS's second handler call C: stock $0C, ours $02 (past the end again)"),
    },
    # DOSL-D6 has no entry: SETRND answers as all three references do (RR = 1 + (RS >> 1) x
    # 65536), and an excuse would hide a regression to the CP/M rule.
    "DOSL-D6": {},
    # DOSL-D7: the CF-3300's own WRBLK-0 truncation leaves the file unclosable -- FCLOSE
    # answers $FF, writes the entry and never the FAT chain, so SORTED.TXT's clusters read free
    # on its disk (evidence/dosl_d7_trunc_stock.out; the signed-off divergence in
    # docs/archive/disk/diskbasic-option-surface.md, "`$26` WRBLK shrink"). The bytes downstream are
    # stock's broken file; ours is pinned at each one (an (ours, reason) entry), so the excuse
    # cannot hide a regression of ours.
    "DOSL-D7": {
        0x040B: (0x00, "FCLOSE after WRBLK-0 truncate: stock $FF (its truncate bug), ours 0"),
        0x0419: (0x0A, "SORTED.TXT record 9's byte: stock reads its freed cluster, ours 10"),
        0x041A: (0x00, "RDRND record 7: stock A=1 on its corrupted file, ours 0"),
        0x041B: (0x08, "record 7's byte: stock none, ours 8"),
        0x041C: (0x00, "RDRND record 8: stock A=1 on its corrupted file, ours 0"),
        0x041D: (0x09, "record 8's byte: stock none, ours 9"),
    },
    "BDOSX3": {
        0x044C: "regs rec14 FREN($17) L — register UNDEFINED on return (contract pins A only)",
        0x045B: "regs rec16 FOPEN-miss($0F) H — register UNDEFINED on the miss path (A=FF is pinned)",
        0x045C: "regs rec16 FOPEN-miss($0F) L — ditto (undefined on miss)",
    },
    "BDOSX5": {
        # The dir-full FMAKE returns (records 0/1) are byte-identical to stock; the only diff
        # is record 2's FOPEN of the name the failed FMAKE could not create: A=FF is pinned
        # on both, L is an undefined ancillary register (as BDOSX3's FOPEN-miss L above).
        0x01D6: "regs rec2 FOPEN-miss($0F) L — register UNDEFINED on the miss path (A=FF is pinned)",
    },
    "BDOSX7": {
        # The collision is refused byte-identically (record 0 A=FF; source survives; dest
        # intact); the residuals are:
        0x01E3: "regs rec0 FREN($17) H — register UNDEFINED on return (contract pins A only)",
        0x01E4: "regs rec0 FREN($17) L — ditto (undefined; A=FF is pinned)",
    },
    # BDOSXE, BDOSXT and BDOSXW have no entries: their handler and register calls match the
    # CF-3300 (evidence/AE_dskiocyl2.out, evidence/AE_stime1.out, evidence/AE_wps4v_steps.out).
    "BDOSX8": {
        # The post-WRSEQ FCB position (+12 EX / +32 CR), running size (+16..19), first cluster
        # (+26/27), current cluster (+28/29), rec-in-cluster (+30) and the date/dirloc bytes
        # match stock in both the live post-FCLOSE FCB (base $01AB) and the frozen post-WRSEQ
        # snapshot (fcbsnap $0250), so nothing is excused.
    },
}


def gate(name: str, mode: str, rc: int, out: str, argv: list[str]) -> tuple[bool, str]:
    """Pass/fail verdict for one probe run, by mode.

    The capture gate guards against two vacuous passes:
      1. a `done`-loop anchor colliding with a boot-time address before the program
         runs (the anchor fires at t~0.3 s, comparing identical COMMAND.COM state);
      2. `mode_capture` returning rc=0 even with byte diffs (it exits non-zero only
         under --expect, which the builders do not pass).
    So it parses the probe's own report: rejects misalignment, rejects an anchor that
    fired before the program was launched (--keys-at), and fails on any byte diff;
    the exit code is never trusted alone."""
    if mode == "capture":
        # rc 2 = logical miss, rc 3 = apparatus miss (the emulator never finished): both are
        # misaligned and neither is a result. Keyed on the codes as well as the text.
        if "MISALIGNED" in out or rc in (2, 3):
            klass = next((l.strip() for l in out.splitlines() if "miss class:" in l), "")
            return False, ("MISALIGNED — a side never reached the anchor "
                           "(fix --arm/--nth)" + (f"  [{klass}]" if klass else ""))
        if "PRINTER DIFFERS" in out:
            mp = re.search(r"PRINTER DIFFERS.*", out)
            return False, mp.group(0)
        keys_at = _flag_val(argv, "--keys-at", 0.0, float)
        m = re.search(r"ALIGNED:.*?stock t=([\d.]+), ours t=([\d.]+)", out)
        anchor_t = min(float(m.group(1)), float(m.group(2))) if m else None
        if anchor_t is not None and anchor_t < keys_at:
            return False, (f"VACUOUS anchor: fired at t={anchor_t:.2f} < keys-at={keys_at} "
                           f"(boot-time collision, not the program) — arm with --arm-check-val")
        mb = re.search(r"(\d+) of \d+ bytes differ", out)
        nbytes = int(mb.group(1)) if mb else 0
        mr = re.search(r"register diffs:\s*(.+)", out)
        regs = mr.group(1).strip() if mr else "NONE"
        # The evidence is the recorded regs buffer in memory. The live CPU registers at the
        # `done` self-loop are incidental epilogue state (AF especially is volatile and differs
        # on convergent and divergent runs alike), so a register-only delta is noted, never
        # failed. Byte diffs in the buffer are the verdict.
        if nbytes:
            # Excuse only the exact addresses on this exerciser's allowlist. If the probe
            # capped its dump (printed < total), the unseen bytes cannot be shown excusable,
            # so the diff stands.
            printed = [int(a, 16) for a in re.findall(r"^\s*([0-9A-Fa-f]{4}): stock=", out, re.M)]
            allow = {**ALLOWLIST.get(name, {}), **(ZDOS_ALLOWLIST.get(name, {}) if ZDOS_DISK else {})}
            if len(printed) < nbytes:
                return False, (f"BYTE DIFF ({nbytes} byte(s); only {len(printed)} enumerated by the "
                               f"probe — too large to allowlist-verify, treated as real; regs: {regs})")
            # An (ours, reason) entry excuses the reference's byte only: ours must still
            # read the pinned value.
            ours_at = {int(a, 16): int(v, 16) for a, v in
                       re.findall(r"^\s*([0-9A-Fa-f]{4}): stock=[0-9A-Fa-f]{2} ours=([0-9A-Fa-f]{2})", out, re.M)}
            unexcused = [a for a in printed if a not in allow
                         or (isinstance(allow[a], tuple) and ours_at.get(a) != allow[a][0])]
            if unexcused:
                shown = ", ".join(f"{a:04X}" for a in unexcused[:8])
                extra = f" (+{len(unexcused)-8} more)" if len(unexcused) > 8 else ""
                excused = nbytes - len(unexcused)
                return False, (f"BYTE DIFF ({len(unexcused)} UNEXCUSED: {shown}{extra}"
                               + (f"; {excused} allowlisted" if excused else "") + f"; regs: {regs})")
            reasons = "; ".join(sorted({allow[a][1] if isinstance(allow[a], tuple) else allow[a]
                                        for a in printed}))
            return True, f"0-byte-diff (all {nbytes} allowlisted — {reasons})"
        note = f"; live-reg delta [{regs}] (benign epilogue)" if regs != "NONE" else ""
        # Both sides' times: the min alone hides how slow ours is (DOSL-D3: 153 s against 93).
        tstr = (f" (anchor t={anchor_t:.1f} ≥ keys-at; stock {float(m.group(1)):.1f} s, "
                f"ours {float(m.group(2)):.1f} s)") if anchor_t is not None else ""
        return True, f"0-byte-diff{tstr}{note}"
    if mode == "callseq":
        if "NO DIVERGENCE" in out:
            return True, "ALIGNED, no divergence"
        m = re.search(r"FIRST DIVERGENCE.*", out)
        return False, (m.group(0) if m else "no ALIGNED verdict emitted")
    return True, "screen (not gated)"


# Rows whose written images are compared too: the capture keeps each machine's copy
# (disk_probe_diff --keep-disks) and probes/disk/img_cmp.py must find them byte-identical (rc 0).
# Rows scored on the screen instead of a capture: the capture command's disk and keys, run in `screen` mode,
# and gated on equal text rows (screen_gate).
SCREEN_ROWS = {"BDOSXE-A"}


def screen_argv(argv: list[str]) -> list[str]:
    """The capture command as a `screen` run: its disk and keys kept, the anchor dropped, 60 s to settle."""
    keep, i = [], 0
    rest = argv[argv.index("capture") + 1:]
    while i < len(rest):
        a = rest[i]
        if a in ("--diska", "--keys", "--keys-at", "--keys2", "--keys2-at", "--machine"):
            keep += [a, rest[i + 1]]
            i += 2
        elif a.startswith("--") and i + 1 < len(rest) and not rest[i + 1].startswith("--"):
            i += 2
        else:
            i += 1
    return argv[:argv.index("capture")] + ["screen", "--settle", "60"] + keep


def screen_gate(out: str) -> tuple[bool, str]:
    """Both machines' screens captured and their ROW lines' text equal. Trailing blanks are not compared: the
    CF-3300 runs MSX-DOS in its BASIC's SCREEN 1 at width 29, a zerobas EU machine in SCREEN 0 at width 37 as the
    VG-8020 (the mode is regional, not the disk ROM's)."""
    blocks = [b for b in out.split("=== screen: ")[1:]]
    rows = [[l.strip().rstrip("|").rstrip() for l in b.splitlines() if l.strip().startswith("ROW")] for b in blocks]
    if len(rows) != 2 or not all(rows):
        return False, f"NO READING ({len(rows)} screen(s) with rows)"
    if rows[0] != rows[1]:
        diff = [f"{a} / {b}" for a, b in zip(*rows) if a != b][:3]
        return False, "SCREEN DIFF: " + "; ".join(diff)
    text = [r.split("|", 1)[1].strip() for r in rows[0] if "|" in r and r.split("|", 1)[1].strip()]
    if not any(t.startswith("A>BDOSX") for t in text):
        return False, "VACUOUS: the program's command line is on neither screen"
    return True, "screens equal: " + " / ".join(text[-3:])


IMAGE_ROWS = {"BDOSXG-TWICE", "BDOSXG-WRBLK", "BDOSXG-WRRND", "BDOSXG-GROW"}


def image_gate(argv: list[str], keep: str) -> tuple[bool, str]:
    src = next((argv[i + 1] for i, a in enumerate(argv) if a == "--diska"), None)
    imgs = sorted(os.listdir(keep)) if os.path.isdir(keep) else []
    if not src or len(imgs) != 2:
        return False, f"IMAGE: expected 2 kept images in {keep}, found {imgs}"
    ref = next((f for f in imgs if f == STOCK_MACHINE + ".dsk"), None)
    ours = next((f for f in imgs if f != ref), None)
    if not ref:
        return False, f"IMAGE: no {STOCK_MACHINE}.dsk among {imgs}"
    proc = subprocess.run(["python3", os.path.join(HERE, "img_cmp.py"), src, os.path.join(keep, ref),
                           os.path.join(keep, ours)], capture_output=True, text=True)
    last = (proc.stdout.strip().splitlines() or ["(no output)"])[-1]
    return proc.returncode == 0, f"IMAGE: {last}"


def run_probe(argv: list[str]) -> tuple[int, str]:
    proc = subprocess.run(omsx_preflight.guarded(["python3"] + argv), cwd=ROOT, capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dos-disk", default=DEFAULT_DOS_DISK,
                    help="source MSX-DOS 1 disk the exercisers run from (default: test.dsk)")
    ap.add_argument("--only", action="append",
                    help="run only these exercisers (repeatable, or comma-separated), e.g. --only BDOSX3")
    ap.add_argument("--with-screen", action="store_true",
                    help="also run the (non-gated) screen probes")
    ap.add_argument("--list", action="store_true",
                    help="build + print the replay plan without running any probe")
    args = ap.parse_args()
    # Name the ours machine, so a run's log shows which host it measured
    # (bdos-nobasic-acceptance sets the BASIC-less C-BIOS host; omsx_session.OURS_MACHINE reads the same variable).
    print(f"ours: {os.environ.get('ZEROBAS_OURS_MACHINE', 'National_CF-3300_ZEROBASDISK (omsx_session default)')}")

    if not os.path.isfile(args.dos_disk):
        print(f"DOS source disk not found: {args.dos_disk}", file=sys.stderr)
        return 1
    # work off a copy of the DOS source so the committed oracle cannot mutate; this process's own, since the
    # bdos suites run side by side and a shared copy is truncated under a reader.
    dos_copy = probe_tmp.tmp("acc_src.dsk")
    shutil.copyfile(args.dos_disk, dos_copy)

    wanted = {n.strip().upper() for o in args.only for n in o.split(",") if n.strip()} if args.only else None
    unknown = sorted(wanted - {e[0] for e in EXERCISERS}) if wanted else []
    if unknown:
        sys.exit(f"--only: no exerciser named {', '.join(unknown)}")
    global ZDOS_DISK
    ZDOS_DISK = os.path.basename(args.dos_disk).startswith("zerobas-dos")
    total = passed = failed = skipped = 0
    failures = []

    for name, script, *extra in EXERCISERS:
        if wanted and name not in wanted:
            continue
        print(f"\n===== {name} ({script}) =====")
        if ZDOS_DISK and name in ZDOS_SKIP:
            print(f"  SKIP  {name} (on zerobas-dos's disk: {ZDOS_SKIP[name]})")
            skipped += 1
            continue
        try:
            cmds, _ = build_and_plan(name, script, dos_copy, tuple(extra[0]) if extra else ())
        except RuntimeError as e:
            print(f"  BUILD-ERROR: {e}")
            failed += 1
            failures.append(f"{name}: build error")
            continue
        if name in SCREEN_ROWS:
            cmds = [screen_argv(a) for a in cmds if mode_of(a) == "capture"][:1]
        for argv in cmds:
            mode = mode_of(argv)
            region = next((argv[i + 1] for i, a in enumerate(argv) if a == "--mem"), "")
            label = f"{name} {mode}" + (f" {region}" if region else "")
            if mode == "screen" and not args.with_screen and name not in SCREEN_ROWS:
                print(f"  SKIP  {label} (screen; not gated — use --with-screen)")
                skipped += 1
                continue
            if args.list:
                print(f"  PLAN  {label}: {' '.join(argv)}")
                continue
            total += 1
            keep = ""
            if name in IMAGE_ROWS and mode == "capture":
                keep = probe_tmp.tmp(f"accimg_{name}")
                shutil.rmtree(keep, ignore_errors=True)
                os.makedirs(keep)
                argv = argv + ["--keep-disks", keep]
            rc, out = run_probe(argv)
            ok, why = screen_gate(out) if name in SCREEN_ROWS else gate(name, mode, rc, out, argv)
            if ok and keep:
                ok, iwhy = image_gate(argv, keep)
                why = f"{why}; {iwhy}"
            if keep:
                shutil.rmtree(keep, ignore_errors=True)
            print(f"  {'PASS' if ok else 'FAIL'}  {label}: {why}")
            if ok:
                passed += 1
            else:
                failed += 1
                failures.append(f"{label}: {why}")
                tail = "\n".join(out.splitlines()[-12:])
                print(f"    --- probe tail ---\n{tail}")

    if args.list:
        print("\n(plan only — no probes run)")
        return 0

    print(f"\n===== BDOSX acceptance: {passed}/{total} gated differentials converged "
          f"({skipped} skipped) =====")
    if failed:
        print("DIVERGENCE — the BDOS surface no longer matches stock:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("ALL CONVERGED — the BDOS surface still matches the stock oracle byte-for-byte.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
