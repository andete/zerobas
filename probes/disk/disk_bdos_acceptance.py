#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""BDOSX acceptance gate — the STANDING differential replay of the whole BDOS surface.

The BDOSX/BDOSX2/BDOSX3/BDOSX0 exercisers (disk/docs/tier2-bdos-coverage.md) each
drive a block of MSX-DOS-1 BDOS functions from a real `.COM` and were proven
0-byte-identical to stock ONCE, during the M19-M26 milestone chain. This turns
those one-shot proofs into a re-runnable gate: for every exerciser it (re)builds
the throwaway disk and replays the SAME differential the build script prints, then
asserts convergence — so "proven once" becomes "proven every release".

The build scripts are the single source of truth for the exact probe invocations
(the anchors/regions are computed from freshly-assembled symbol addresses), so this
runner does NOT duplicate them: it runs each `build_bdosx*_disk.py`, harvests the
`disk_probe_diff.py ...` command lines it emits, and executes them. Two assertion
styles, by probe mode:

  * `capture` — diffs a memory region on ours vs stock; the probe already exits 1
    on any byte-diff, so its exit code IS the gate.
  * `callseq` — compares the BDOS call sequence; the probe always exits 0, so we
    gate on its "ALIGNED, NO DIVERGENCE" verdict line.
  * `screen`  — prints both machines' screens for human comparison only (no machine
    verdict); run for the record but NOT gated (skipped unless --with-screen).

HEAVY / oracle-dependent: boots openMSX for BOTH machines per probe, so it needs
the installed oracle machines (`make machines-oracle`) and your own CF-3300
reference ROMs — exactly like the other probes under probes/README.md. Not part of
the fast emulator-free `make unit-test`. Clean-room: stock is a black box; the
exercisers + this runner are our own code, diffed against the stock oracle.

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
# --- zerobas: the openMSX preflight guard (probes/lib) ---
import os as _zbo, sys as _zbs  # noqa: E402
_zbs.path.insert(0, _zbo.path.join(_zbo.path.dirname(
    _zbo.path.dirname(_zbo.path.abspath(__file__))), "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402  (D-REFUSALREGS (4): the kept images under the project's temp root)
_zbs.path.insert(0, _zbo.path.dirname(_zbo.path.abspath(__file__)))
from omsx_session import STOCK_MACHINE  # noqa: E402


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_DOS_DISK = os.path.expanduser("~/Documents/msx/msx/disks/test.dsk")

# name -> build script; each emits the disk_probe_diff.py command(s) to replay.
EXERCISERS = [
    ("BDOSX",  "build_bdosx_disk.py"),
    ("BDOSX2", "build_bdosx2_disk.py"),
    ("BDOSX3", "build_bdosx3_disk.py"),
    ("BDOSX0", "build_bdosx0_disk.py"),
    # BDOSX4 (Tier-C case 2, disk-full onset). M34 (tier2-m34-wrseq-diskfull-spec.md)
    # made ours byte-identical to stock: disk-full at WRSEQ #1, all-01, FCLOSE 00.
    # Now a standing regression guard — no allowlist needed (0-byte-diff buffer).
    ("BDOSX4", "build_bdosx4_disk.py"),
    # BDOSXC (D-DISKCONTRACT gap 5, 2026-11-17): what CONOUT / STROUT put ON THE SCREEN --
    # CLS, TAB, BS, BEL, ESC Y, two STROUTs -- the name table read back through the VDP's
    # ports by the program itself, plus LINLEN / CSRY / CSRX.
    ("BDOSXC", "build_bdosxc_disk.py"),
    # BDOSXK (D-DISKCONTRACT gap 5, D-BUFINECHO, 2026-11-17): CONIN's and BUFIN's ECHO on the
    # screen -- typed `xHelz` BS `lo` Return: BS erases (BS, space, BS), Return echoes CR.
    ("BDOSXK", "build_bdosxk_disk.py"),
    # BDOSXS (D-DISKCONTRACT gap 7, 2026-11-17): a DISK SWAP mid-run (disk_probe_diff.py
    # --swap-image): DSKCHG before / after, and an SFIRST for a file only the new disk holds.
    ("BDOSXS", "build_bdosxs_disk.py"),
    # BDOSXE (D-DISKCONTRACT gap 2, D-DISKVE, 2026-11-17): a disk ERROR through the BDOS --
    # FMAKE / WRABS on a write-protected disk, RDABS past the last cylinder -- with the
    # program's own DISKVE handler answering Ignore: the handler's entry registers per call
    # and each BDOS return. (Retry / Abort measured by hand: scratchpad/DVE_retry.out,
    # DVE_abort_ours.out.)
    ("BDOSXE", "build_bdosxe_disk.py"),
    # BDOSXE-R (D-DISKCONTRACT gap 2, 2026-12-02): the same program with the handler answering RETRY to its first
    # call (FMAKE's directory write on the protected disk), then Ignore -- gated, where it was by hand
    # (scratchpad/DVE_retry.out, 2026-11-17: only D-DSKIOCYL's RDABS code differed, since fixed).
    ("BDOSXE-R", "build_bdosxe_disk.py", ("--answers", "1,0,0,0,0,0")),
    # BDOSXW (D-DISKCONTRACT gap 2, 2026-12-02): write-protect on the FILE writes -- FOPEN a file the protected
    # disk holds, WRSEQ, WRBLK, FCLOSE -- with BDOSXE's handler answering Ignore.
    ("BDOSXW", "build_bdosxw_disk.py"),
    # BDOSXM (D-DISKCONTRACT gap 7, 2026-12-02): the console-output matrix -- every byte 0..255 through CONOUT /
    # DIRIO / STROUT / after ESC / after the graphic prefix, plus 7 extras; ($F237), CSRX, CSRY and A per case. 0 of
    # 5151 bytes differ since D-CONCOL (scratchpad/AE_g7_xm.out): a regression guard, nothing excused.
    ("BDOSXM", "build_bdosxm_disk.py"),
    # BDOSXG-TWICE (D-FULLWRITE, 2026-12-02): a WRBLK that fits, then one that cannot (2 clusters free) from record 0
    # with other bytes -- the CF-3300 refuses it whole (A 1, HL 0) and leaves the file as the first write made it.
    # This row sees the registers and the FCB; the IMAGE is compared by hand (disk_probe_diff --keep-disks +
    # probes/disk/img_cmp.py) until the gate runs that too.
    ("BDOSXG-TWICE", "build_bdosxg_disk.py", ("--op", "twice", "--free", "2", "--count", "2", "--count2", "8")),
    # D-REFUSALREGS (4) (2026-12-02): the full-disk refusals, gated ON THE IMAGE too (IMAGE_ROWS) -- the CF-3300 claims
    # nothing; zerobas left lost clusters before D-FULLWRITE. Each row's two written images must be byte-identical.
    ("BDOSXG-WRBLK", "build_bdosxg_disk.py", ("--op", "wrblk", "--free", "2", "--count", "8")),
    ("BDOSXG-WRRND", "build_bdosxg_disk.py", ("--op", "wrrnd", "--free", "2", "--count", "8")),
    ("BDOSXG-GROW", "build_bdosxg_disk.py", ("--op", "wrblk", "--free", "2", "--count", "0", "--recsz", "128",
                                             "--wrr", "40")),
    # BDOSXT (D-DISKCONTRACT gap 11, 2026-11-17): SDATE / STIME with valid and invalid input,
    # each read back by GDATE / GTIME -- 13 ten-byte rows.
    ("BDOSXT", "build_bdosxt_disk.py"),
    # BDOSXL (D-CONCOL, 2026-11-17; gated 2026-11-26 with the fix): the BDOS console's logical column
    # ($F237) and the cursor (CSRX) after every kind of output, case by case.
    ("BDOSXL", "build_bdosxl_disk.py"),
    # BDOSXB (D-DISKCONTRACT gap 8, D-DOSDRVB, 2026-11-17): drive B on a one-drive machine under
    # MSX-DOS -- SELDSK 1, CURDRV, SFIRST *.* on the default drive: the swap prompt on the
    # screen (read back through the VDP's ports), the key typed by the harness, the DTA.
    ("BDOSXB", "build_bdosxb_disk.py"),
    # BDOSX5 (Tier-C case 3, dir-full). FMAKE on a root-dir-full fixture returns
    # byte-identical to stock; standing guard (one allowlisted FOPEN-miss L byte).
    ("BDOSX5", "build_bdosx5_disk.py"),
    # BDOSX6 (Tier-C case 4, WRRND past-EOF, M36). Random write past EOF extends the
    # file size in the FCB AND the on-disk dirent (re-FOPEN confirms), byte-identical.
    ("BDOSX6", "build_bdosx6_disk.py"),
    # BDOSX7 (Tier-C case 5, FREN rename-collision, M35). Rename onto an existing name
    # is refused (A=FF), byte-identical to stock; source + dest left intact.
    ("BDOSX7", "build_bdosx7_disk.py"),
    # BDOSX8 (Item 5, spec-diskbasic-option-closure.md: WRSEQ $15 FCB position
    # write-back). FMAKE -> WRSEQ x12 (crosses a cluster boundary) -> FCLOSE; the
    # post-WRSEQ FCB position/size/first-cluster is now byte-identical to stock
    # (was stale -- the write branch had no advance, only the read branch did).
    ("BDOSX8", "build_bdosx8_disk.py"),
    # BDOSX9 (D-ENTRYTIERS step 2, 2026-11-08): the functions tools/entry_table.py found
    # NOT MEASURED -- CURDRV, SELDSK, ALLOC, SFIRST/SNEXT (both DTAs), CONOUT,
    # FMAKE/WRZER/FCLOSE (the written FCB), AUXOUT, and the seven numbers MSX-DOS 1
    # does not use. Byte-identical once D-WRZER ($47D1), D-AUXOUT ($5474),
    # D-SFIRSTVOL and D-WRRNDEXT landed (scratchpad/bdosx9_run6.out).
    ("BDOSX9", "build_bdosx9_disk.py"),
    # BUFINX (D-ENTRYTIERS step 2, 2026-11-08): BDOS $0A BUFIN with "AB" + Return typed
    # by the harness -- the buffer (max, count, characters) is byte-identical to the
    # CF-3300's (scratchpad/bufinx_both1.out). The capture is the BUFFER only: the exit
    # registers differ (the CF-3300 leaves A = the CR) and are outside the contract.
    ("BUFINX", "build_bufinx_disk.py"),
    # D-ENTRYTIERS step 3 (2026-11-09): the last entries tools/entry_table.py counted
    # NOT MEASURED, each probe recording its CONTRACT only (the other registers differ
    # outside it and are not captured): AUXINX -- BDOS $03 AUXIN's A ($1A on both;
    # scratchpad/auxinx_both2.out); DSKENT -- the disk ROM's MTOFF / DSKCHG / GETDPB
    # through CALSLT (Cy, DSKCHG's B, GETDPB's DPB); DSKCHG -- DSKCHG's B / Cy after
    # 0 / 1 / 3 / 10 s idle and the DPB it refreshes (scratchpad/dskchg_ours3.out).
    ("AUXINX", "build_auxinx_disk.py"),
    ("DSKENT", "build_dskent_disk.py"),
    ("DSKCHG", "build_dskchg_disk.py"),
    # WRZER (D-WRZER, 2026-11-09): BDOS $28 against $22 WRRND at RR 20 of an empty
    # file, over clusters WRABS filled with $CC first -- WRZER's records 0..19 read
    # zero, WRRND's the disk's $CC; records past the end answer A = 1
    # (scratchpad/wrzer_stock3.out / wrzer_stock4.out).
    ("WRZER", "build_wrzer_disk.py"),
    # D-DOSLADDER (2026-11-09): MSX-DOS programs of rising complexity, our own .COMs
    # (probes/disk/dosl/), each comparing only its contract block. D2: TYPE --
    # COMMAND.COM read sequentially to the end (records, byte sum, EX / size / CR).
    # D3: COPY -- COMMAND.COM to C.COM by SEQREAD / SEQWRITE in turn, re-read, FSIZE,
    # SFIRST; it found D-SEQTWO (ours never ended the copy). The CF-3300 takes 93 s.
    # D1: the console -- STROUT, CONOUT, version, CURDRV, LOGIN, CONST / DIRIO with no key,
    # GETDATE, then (keys typed at 40 s while it waits on CONST) BUFIN, CONIN of the key
    # past the Enter, SELDSK's count. Byte-identical at its first run (dosl_d1_1.out).
    ("DOSL-D1", "build_dosl_disk.py", ["--prog", "d1con", "--keys", "HELLO\\rX", "--settle", "80"]),
    ("DOSL-D2", "build_dosl_disk.py", ["--prog", "d2type"]),
    # D-SEQMIX (2026-11-14): settle 150 -> 220. SEQWRITE writes through now (no record
    # left in the shared buffer between calls): this COPY's side 153.2 s against the
    # CF-3300's 93.0 (scratchpad/SMX_d3_400b.out), so 150 s ended it before its anchor.
    ("DOSL-D3", "build_dosl_disk.py", ["--prog", "d3copy", "--settle", "220"]),
    # D4: DIR -- "*.COM" through SFIRST / SNEXT (names, sizes, the first raw DTA),
    # counts of "*.SYS" / "*.*", ALLOC. It found the DTA's entry[15..21] zeroed.
    ("DOSL-D4", "build_dosl_disk.py", ["--prog", "d4dir", "--settle", "150"]),
    # D5: REN / DEL -- a wildcard FREN, FREN of a missing file and onto an existing
    # name, wildcard FDEL; it found D-FRENWILD and D-FDELWILD (one match only).
    ("DOSL-D5", "build_dosl_disk.py", ["--prog", "d5rendel", "--settle", "150"]),
    # D6: a random-access file -- WRRND / RDRND, WRZER, FSIZE, SETRND, RDBLK / WRBLK
    # at RS 64, FCLOSE and re-open; it found D-RNDLIVE (RDRND of a just-written
    # record answered "past the end").
    ("DOSL-D6", "build_dosl_disk.py", ["--prog", "d6rand", "--settle", "200"]),
    # D7: an editor / sort -- SEQWRITE 20 records, SEQREAD them back, sort, one WRBLK
    # of 20, truncate by WRBLK of 0 at RR 10, append by WRRND past the end, FSIZE,
    # RDRND. It found D-WRBLKTRUNC (the truncated size never reached the FCB, so
    # FCLOSE wrote the old size back over the shortened chain).
    ("DOSL-D7", "build_dosl_disk.py", ["--prog", "d7sort", "--settle", "250"]),
]

CMD_RE = re.compile(r"(python3\s+probes/disk/disk_probe_diff\.py\s+.*)$")


def acc_dsk(name: str) -> str:
    """where build_and_plan leaves exerciser NAME's disk (also read by disk_probe_nobasicreach)"""
    return f"/tmp/zerobas_acc_{name.lower()}.dsk"


def build_and_plan(name: str, script: str, dos_disk: str,
                   extra: tuple = ()) -> tuple[list[list[str]], str]:
    """Run the build script; return (list of probe arg-lists, its raw output).
    `extra`: more build-script arguments (D-DOSLADDER's --prog)."""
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


# Documented / contract-undefined divergences, excused by EXACT address per exerciser.
# A diff at an allowlisted byte is cited-and-excused; a diff at ANY other byte still
# FAILS, and a diff region too large to fully enumerate (probe caps the per-byte dump)
# also FAILS — so the allowlist can never hide an un-inspected byte. Each entry carries
# its provenance. Addresses are tied to the current bdosx*.asm buffer layout; if an
# exerciser is re-assembled to a different layout, the moved bytes show up as UNEXCUSED
# (the gate stays honest). Root-caused 2026-07-04 (Fable write-path investigation).
ALLOWLIST = {
    # 🟢 D-WRBLKSEEK (b), 2026-10-01: the FCB date (+20/21), +24 and dirloc (+25)
    # entries every exerciser carried are GONE -- not excused, MATCHED. Joost ruled
    # "Stamp as 3300": FMAKE/FOPEN fill +20..25 and a write dates the FCB and clears
    # +24's 40h, as the CF-3300 does. They fired nowhere once that landed
    # (scratchpad/fcbfill_bdos_excused2.out), so keeping them would only have hidden
    # a regression at those bytes.
    "BDOSX": {},
    # D-DOSLADDER D7: the CF-3300's own WRBLK-0 truncation leaves the file unclosable
    # -- FCLOSE answers $FF, writes the entry and never the FAT chain, so SORTED.TXT's
    # clusters read FREE on its disk (scratchpad/dosl_d7_trunc_stock.out; the signed-off
    # divergence in disk/docs/diskbasic-option-surface.md, "`$26` WRBLK shrink"). The
    # bytes downstream of that are stock's broken file; OURS is PINNED at each one
    # (an (ours, reason) entry), so the excuse cannot hide a regression of ours.
    # 🟢 2026-11-10, D-BDOSFCB residual (2): SETRND now answers as all three
    # references do (RR = 1 + (RS >> 1) x 65536, Joost "Match the references"), so DOSL-D6's
    # RR byte MATCHES and its excuse (ours pinned at 3) is gone: kept, it would have
    # excused a regression back to the old CP/M rule.
    "DOSL-D6": {},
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
        # Tier-C case 3 (dir-full). The dir-full FMAKE returns (records 0/1) are
        # byte-identical to stock; the only diff is record 2's FOPEN of the name the
        # failed FMAKE couldn't create — A=FF (not-found) is pinned on both, L is the
        # undefined ancillary register (same class as BDOSX3's FOPEN-miss L above).
        0x01D6: "regs rec2 FOPEN-miss($0F) L — register UNDEFINED on the miss path (A=FF is pinned)",
    },
    "BDOSX6": {
        # Tier-C case 4 (WRRND past-EOF, M36). The size extension (in-memory FCB AND
        # the on-disk dirent, proven by the re-FOPEN size) is byte-identical to stock;
        # residuals are all documented/ancillary classes:
        0x023B: "regs rec1 RDRND($21) L — ancillary register (stock mirrors L:=A on EOF; contract pins A=01)",
    },
    "BDOSX7": {
        # Tier-C case 5 (FREN rename-collision, M35). The collision is now refused
        # byte-identically (record 0 A=FF; source survives; dest intact); residuals:
        0x01E3: "regs rec0 FREN($17) H — register UNDEFINED on return (contract pins A only)",
        0x01E4: "regs rec0 FREN($17) L — ditto (undefined; A=FF is pinned)",
    },
    # BDOSXE: D-DSKIOCYL's two pins dropped 2026-11-26 -- DSKIO now answers 2 past the last cylinder, as the
    # CF-3300 (the handler's C and RDABS's C, scratchpad/AE_dskiocyl2.out).
    # BDOSXT: D-STIMERANGE's four pins dropped 2026-11-26 -- hour / minute / second were fixed by
    # D-F37DSETDATE (2026-11-22), hundredths 100 the same day as the drop (scratchpad/AE_stime1.out).
    # BDOSXW: D-WPFILE's pins are GONE (2026-12-02) -- (b) FCLOSE's single entry write and (a) WRSEQ's held sector
    # (S1-S4) make every handler call the CF-3300's (scratchpad/AE_wps4v_steps.out): nothing excused.
    "BDOSX8": {
        # Item 5 (WRSEQ FCB position write-back). The post-WRSEQ FCB position (+12
        # EX / +32 CR), running size (+16..19), first cluster (+26/27), current
        # cluster (+28/29) and rec-in-cluster (+30) are now byte-identical to stock
        # in BOTH the live post-FCLOSE FCB (base $01AB) AND the frozen post-WRSEQ
        # snapshot (fcbsnap $0250). Since D-WRBLKSEEK (b) the date/dirloc residuals
        # match too, so nothing is excused here. (This exerciser is the one that
        # caught WRSEQ not clearing +24's 40h.)
    },
}


def gate(name: str, mode: str, rc: int, out: str, argv: list[str]) -> tuple[bool, str]:
    """Pass/fail verdict for one probe run, by mode.

    The capture gate is DEFENSIVE against two vacuity modes found 2026-07-04:
      1. a `done`-loop anchor colliding with a boot-time address before the program
         runs (the anchor fires at t≈0.3 s, comparing identical COMMAND.COM state);
      2. `mode_capture` returning rc=0 even WITH byte diffs (it only exits non-zero
         under --expect, which the builders don't pass), so rc alone never sees a diff.
    So we parse the probe's own report: reject misalignment, reject an anchor that
    fired before the program was launched (--keys-at), and fail on ANY byte/register
    diff — never trust the exit code alone."""
    if mode == "capture":
        # rc 2 = LOGICAL miss, rc 3 = APPARATUS miss (the emulator never finished) —
        # both are MISALIGNED and neither may be read as a result. Keyed on the codes
        # as well as the text so this does not rest on wording alone.
        if "MISALIGNED" in out or rc in (2, 3):
            klass = next((l.strip() for l in out.splitlines() if "miss class:" in l), "")
            return False, ("MISALIGNED — a side never reached the anchor "
                           "(fix --arm/--nth)" + (f"  [{klass}]" if klass else ""))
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
        # The EVIDENCE is the recorded regs-BUFFER in memory (this is exactly how the
        # M24-M26 differentials established "0-byte-diff"). The live CPU registers at the
        # `done` self-loop are incidental epilogue state — AF especially is volatile and
        # differs BENIGNLY on both convergent and divergent runs — so a register-only
        # delta is NOTED, never failed. Byte diffs in the buffer are the real verdict.
        if nbytes:
            # Enumerate the per-byte diffs the probe printed and excuse ONLY the
            # exact addresses on this exerciser's allowlist. Fail-safe on truncation:
            # if the probe capped its dump (printed < total), we cannot prove the
            # unseen bytes are excusable, so the diff stands.
            printed = [int(a, 16) for a in re.findall(r"^\s*([0-9A-Fa-f]{4}): stock=", out, re.M)]
            allow = ALLOWLIST.get(name, {})
            if len(printed) < nbytes:
                return False, (f"BYTE DIFF ({nbytes} byte(s); only {len(printed)} enumerated by the "
                               f"probe — too large to allowlist-verify, treated as real; regs: {regs})")
            # An (ours, reason) entry excuses the REFERENCE's byte only: ours must still
            # read the pinned value (DOSL-D7: stock's side is its own corrupted file).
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
        # D-SEQMIX (2026-11-14): BOTH sides' times -- the min alone hid how slow ours
        # was (DOSL-D3: 153 s against 93) until it crossed --settle and read MISALIGNED.
        tstr = (f" (anchor t={anchor_t:.1f} ≥ keys-at; stock {float(m.group(1)):.1f} s, "
                f"ours {float(m.group(2)):.1f} s)") if anchor_t is not None else ""
        return True, f"0-byte-diff{tstr}{note}"
    if mode == "callseq":
        if "NO DIVERGENCE" in out:
            return True, "ALIGNED, no divergence"
        m = re.search(r"FIRST DIVERGENCE.*", out)
        return False, (m.group(0) if m else "no ALIGNED verdict emitted")
    return True, "screen (not gated)"


# D-REFUSALREGS (4) (2026-12-02): rows whose WRITTEN IMAGES are compared too -- the capture keeps each machine's copy
# (disk_probe_diff --keep-disks) and probes/disk/img_cmp.py must find them byte-identical (rc 0).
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
                    help="run only this exerciser (repeatable), e.g. --only BDOSX3")
    ap.add_argument("--with-screen", action="store_true",
                    help="also run the (non-gated) screen probes")
    ap.add_argument("--list", action="store_true",
                    help="build + print the replay plan without running any probe")
    args = ap.parse_args()
    # D-DISKCONTRACT gap 1 (2026-12-02): name the OURS machine, so a run's log witnesses which host it measured
    # (bdos-nobasic-acceptance sets the BASIC-less C-BIOS host; omsx_session.OURS_MACHINE reads the same variable).
    print(f"ours: {os.environ.get('ZEROBAS_OURS_MACHINE', 'National_CF-3300_ZEROBASDISK (omsx_session default)')}")

    if not os.path.isfile(args.dos_disk):
        print(f"DOS source disk not found: {args.dos_disk}", file=sys.stderr)
        return 1
    # work off a /tmp copy of the DOS source so the committed oracle can't mutate.
    dos_copy = "/tmp/zerobas_acc_src.dsk"
    shutil.copyfile(args.dos_disk, dos_copy)

    wanted = {n.upper() for n in args.only} if args.only else None
    total = passed = failed = skipped = 0
    failures = []

    for name, script, *extra in EXERCISERS:
        if wanted and name not in wanted:
            continue
        print(f"\n===== {name} ({script}) =====")
        try:
            cmds, _ = build_and_plan(name, script, dos_copy, tuple(extra[0]) if extra else ())
        except RuntimeError as e:
            print(f"  BUILD-ERROR: {e}")
            failed += 1
            failures.append(f"{name}: build error")
            continue
        for argv in cmds:
            mode = mode_of(argv)
            region = next((argv[i + 1] for i, a in enumerate(argv) if a == "--mem"), "")
            label = f"{name} {mode}" + (f" {region}" if region else "")
            if mode == "screen" and not args.with_screen:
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
            ok, why = gate(name, mode, rc, out, argv)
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
          f"({skipped} screen skipped) =====")
    if failed:
        print("DIVERGENCE — the BDOS surface no longer matches stock:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("ALL CONVERGED — the BDOS surface still matches the stock oracle byte-for-byte.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
