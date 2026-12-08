#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Install the REPACK disk machine, the acceptance target for the reloc BASIC build.

The standing acceptance gates (diskbasic_acceptance.py / disk_bdos_acceptance.py) run on
"C-BIOS_MSX1_EU_BASIC_DISK": stock C-BIOS with zerobas BASIC applied as a page-1 IPS patch,
plus zerobas-disk in slot 3-1. That machine proves the lean 16 KB basic.rom against the
CF-3300 oracle. The relocated BASIC ($2781-$7FFF, STRMAX=64, concat-aware str_eval,
relocated kwtable), merged into C-BIOS as build/zerobas-main-eu.rom, behaves differently
for the string-touching verbs, so the lean result does not carry over to it.

This writes a sibling machine "C-BIOS_MSX1_EU_REPACK_DISK": the same disk hardware
(zerobas-disk behind a National-style WD2793 in slot 3-1, 64 KB RAM in slot 3-0), but
slot 0 holds the merged repack ROM directly, with BASIC baked in and no IPS patch. With
--sub-rom it also places zerobas-sub (the built-in MSX2-style sub-ROM) in slot 3-2
(RAM stays 3-0, disk stays 3-1, sub takes 3-2). Point the acceptance runner at it by
naming it; the runner puts it in each probe's environment, and no probe has a default of
its own to fall back to:

    python3 probes/disk/diskbasic_acceptance.py \
        --machine C-BIOS_MSX1_EU_REPACK_DISK --expect-build repack

Every probe's zerobas side then boots the repack build while its CF-3300 oracle side is
unchanged, and the runner refuses to start if that machine is not the repack build. See
the Makefile `diskbasic-acceptance-repack` target. (The real override variable is
ZEROBAS_BASIC_MACHINE.)

The config is self-contained (like probes/basic/basic_probe_repack_boot.py's machine): it
does not patch a stock C-BIOS config, it points slot 0 straight at the merged ROM. Slot 3
is expanded exactly like tools/install-openmsx-machine.py's `_BASIC_DISK` variant.

    python3 tools/install-repack-machine.py --merged build/zerobas-main-eu.rom \
                                            --disk-rom build/disk.rom
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import openmsx_paths  # noqa: E402

MACHINE = "C-BIOS_MSX1_EU_REPACK_DISK"

# The diskless sibling is an official build target: same merged main ROM and sub-ROM,
# slot 3-1 empty. That is the hardware shape of the Philips VG-8020 oracle, so a
# diskless zerobas can be scored against the machine it is meant to match
# (docs/archive/spec-basic-nodisk.md).
MACHINE_NODISK = "C-BIOS_MSX1_EU_REPACK_NODISK"


def find_logo() -> str:
    """Locate cbios_logo_msx1.rom in any openMSX share dir (same search as the repack-boot
    probe)."""
    cands = []
    share = openmsx_paths.find_share()
    cands.append(os.path.join(os.path.dirname(share), "**", "cbios_logo_msx1.rom"))
    for s in getattr(openmsx_paths, "SHARE_CANDIDATES", []):
        cands.append(os.path.join(s, "**", "cbios_logo_msx1.rom"))
    for pat in cands:
        hits = glob.glob(pat, recursive=True)
        if hits:
            return hits[0]
    sys.exit("cbios_logo_msx1.rom not found in any openMSX share dir")


def sub_secondary(sub_rom_abs: str) -> str:
    """The slot-3-2 secondary block holding zerobas-sub, the built-in MSX2-style sub-ROM:
    a plain 32 KB ROM mapped linearly across both pages ($0000-$7FFF). Returns an empty
    3-2 block when no sub ROM is supplied."""
    if not sub_rom_abs:
        return '      <secondary slot="2"/>'
    return (
        '      <secondary slot="2">\n'
        '        <ROM id="zerobas-sub ROM">\n'
        '          <rom>\n'
        f'            <filename>{sub_rom_abs}</filename>\n'
        '          </rom>\n'
        '          <mem base="0x0000" size="0x8000"/>\n'
        '        </ROM>\n'
        '      </secondary>'
    )


# Slot 3-3 is always written empty (the zerobas-sub2 ROM is retired).
EMPTY_3_3 = '      <secondary slot="3"/>'


def disk_secondary(disk_rom_abs: str) -> str:
    """The slot-3-1 secondary block holding zerobas-disk behind a National-style WD2793.
    With no disk ROM this is the diskless target: 3-1 stays empty and nothing else about
    the machine changes."""
    if not disk_rom_abs:
        return '      <secondary slot="1"/>'
    return (
        '      <secondary slot="1">\n'
        '        <WD2793 id="zerobas-disk FDC">\n'
        '          <connectionstyle>National</connectionstyle>\n'
        '          <drives>1</drives>\n'
        '          <rom>\n'
        f'            <filename>{disk_rom_abs}</filename>\n'
        '          </rom>\n'
        '          <mem base="0x4000" size="0x8000"/>\n'
        '        </WD2793>\n'
        '      </secondary>'
    )


def config(merged_abs: str, logo_abs: str, disk_rom_abs: str, sub_rom_abs: str = "") -> str:
    # No `--` inside an XML comment below: a double hyphen is illegal there, and a
    # conforming reader (`xml.etree.ElementTree`) refuses the whole file, though
    # openMSX's own parser tolerates it. The probe preflight reads configs back
    # (docs/spec-probe-preflight.md §5.2) and strips comments textually, because a
    # guard that cannot read the artifact it vouches for fails open.
    """Slot 0 = merged repack main ROM (0x0000-0x7FFF) + C-BIOS logo (0x8000-0xBFFF);
    slot 3 expanded: 3-0 = 64 KB RAM, 3-1 = zerobas-disk behind a National WD2793,
    3-2 = zerobas-sub (when --sub-rom is given), 3-3 = empty. Hardware
    (PPI/VDP/PSG/Printer/Cassette) mirrors the stock C-BIOS MSX1 EU machine and the
    repack-boot probe machine, so the only difference from the lean disk machine is the
    baked-in relocated BASIC (plus the sub-ROM in 3-2)."""
    sub_block = sub_secondary(sub_rom_abs)
    sub2_block = EMPTY_3_3
    disk_block = disk_secondary(disk_rom_abs)
    return f"""<?xml version="1.0" ?>
<!DOCTYPE msxconfig SYSTEM 'msxconfig2.dtd'>
<msxconfig>
  <info>
    <manufacturer>zerobas</manufacturer>
    <code>repack disk (acceptance)</code>
    <type>MSX</type>
  </info>
  <CassettePort/>
  <devices>
    <primary slot="0">
      <ROM id="C-BIOS Main ROM"><mem base="0x0000" size="0x8000"/>
        <rom><filename>{merged_abs}</filename></rom></ROM>
      <ROM id="C-BIOS Logo ROM"><mem base="0x8000" size="0x4000"/>
        <rom><filename>{logo_abs}</filename></rom></ROM>
    </primary>
    <primary external="true" slot="1"/>
    <primary external="true" slot="2"/>

    <primary slot="3">

      <secondary slot="0">
        <RAM id="Main RAM">
          <mem base="0x0000" size="0x10000"/>
        </RAM>
      </secondary>

{disk_block}

{sub_block}

{sub2_block}

    </primary>

    <PPI id="ppi"><io base="0xA8" num="4"/><sound><volume>16000</volume></sound>
      <key_ghosting>false</key_ghosting><keyboard_type>int</keyboard_type>
      <has_keypad>false</has_keypad><code_kana_locks>false</code_kana_locks>
      <graph_locks>false</graph_locks></PPI>
    <VDP id="VDP"><io base="0x98" num="2" type="O"/><io base="0x98" num="2" type="I"/>
      <version>TMS9929A</version><vram>16</vram></VDP>
    <PSG id="PSG"><type>YM2149</type><io base="0xA0" num="4" type="IO"/>
      <sound><volume>21000</volume></sound>
      <!-- Match the VG-8020 oracle's discrete-PSG model. openMSX DEFAULTS this to
           true (silently ignore R7's port-direction bits); the Philips_VG_8020 config
           sets it false. Leaving the default here made the two sides of every PSG
           differential structurally different, and specifically it blocked the only
           scriptable way to press joystick triggers 1..4 (put port A in output mode,
           then write the R14 latch), which the interrupt-trap STRIG gate needs.
           zerobas's ROM never sets the direction bits, so shipping behaviour is
           unaffected; this only removes a harness asymmetry. -->
      <ignorePortDirections>false</ignorePortDirections></PSG>
    <PrinterPort id="Printer Port"><io base="0x90" num="2"/></PrinterPort>
  </devices>
</msxconfig>
"""


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--merged", default=os.path.join(os.path.dirname(HERE), "build",
                                                      "zerobas-main-eu.rom"),
                    help="merged repack main ROM (default build/zerobas-main-eu.rom)")
    ap.add_argument("--disk-rom", default=os.path.join(os.path.dirname(HERE), "build",
                                                       "disk.rom"),
                    help="zerobas-disk ROM (default build/disk.rom)")
    ap.add_argument("--sub-rom", nargs="?", const=os.path.join(os.path.dirname(HERE),
                                                               "build", "sub.rom"),
                    default=None, metavar="ROM",
                    help="also place zerobas-sub (the built-in sub-ROM) in slot 3-2 "
                         "(default ROM: build/sub.rom). Omit to leave 3-2 empty.")
    ap.add_argument("--no-disk", dest="no_disk", action="store_true",
                    help=f"write the DISKLESS sibling {MACHINE_NODISK} instead: "
                         "slot 3-1 left empty, everything else identical. This is "
                         "an official build target (Joost, 2026-09-03) and the "
                         "hardware shape of the VG-8020 oracle, so disk-related "
                         "work is validated on BOTH configurations.")
    ap.add_argument("--dry-run", action="store_true", help="print the config, do not write")
    args = ap.parse_args()

    merged = os.path.abspath(args.merged)
    need = [(merged, "merged main ROM (build it: make build/zerobas-main-eu.rom)")]
    disk = ""
    if not args.no_disk:
        disk = os.path.abspath(args.disk_rom)
        need.append((disk, "disk ROM (build it: make disk)"))
    for p, what in need:
        if not os.path.isfile(p):
            sys.exit(f"missing {what}: {p}")

    sub = ""
    if args.sub_rom is not None:
        sub = os.path.abspath(args.sub_rom)
        if not os.path.isfile(sub):
            sys.exit(f"missing sub ROM (build it: make sub): {sub}")

    cfg = config(merged, find_logo(), disk, sub)
    if args.dry_run:
        print(cfg)
        return 0

    # A linked worktree must install into its own share ($OPENMSX_USER_DATA, set by
    # tools/gate_wt.py and tools/agent_wt.py). Without it this would rewrite the user's
    # ~/.openMSX machine to point at the worktree's build/, so refuse.
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not os.environ.get("OPENMSX_USER_DATA") and os.path.isfile(os.path.join(here, ".git")):
        sys.exit(f"install-repack-machine: {here} is a linked worktree and OPENMSX_USER_DATA is not set -- run it "
                 "through tools/agent_wt.py NAME -- make repack-machine (or gate_wt), never into ~/.openMSX")
    mdir = os.path.join(openmsx_paths.find_user_share(), "machines")
    os.makedirs(mdir, exist_ok=True)
    name = MACHINE_NODISK if args.no_disk else MACHINE
    out = os.path.join(mdir, name + ".xml")
    # Atomic publish: a torn write was measured to flake the battery (34.3 % torn).
    # The mechanism and cure live in `openmsx_paths.publish()`, shared by every
    # publisher into the tree; see docs/spec-probe-machxml.md.
    openmsx_paths.publish(out, cfg)
    subtail = ", zerobas-sub in slot 3-2" if sub else ""
    disktail = "slot 3-1 EMPTY (diskless target)" if args.no_disk \
        else "zerobas-disk in slot 3-1"
    print(f"wrote {name}  (-> machine \"{name}\": merged repack ROM in slot 0, "
          f"{disktail}{subtail})")
    print(f"     {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
