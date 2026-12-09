#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Install the FOREIGN-BASIC machines (D-FOREIGNBASIC's acceptance; the third for D-IFACEVALID's check 4).

D-FOREIGNBASIC's target is zerobas's disk ROM as a cartridge in a real MSX with ITS OWN BASIC. Until now every check
of it was a scratchpad probe launching openMSX with `-machine Philips_VG_8020 -ext ...`; omsx_repl.run_cases -- the one
harness every gated probe uses, with the reference cache in front of it -- takes no extension, and adding one would
change the harness fingerprint and discard every cached reference reading. So the composition is a MACHINE instead:

  ZB_FOREIGN_VG_8020     the Philips VG-8020 (its own MSX BASIC 1.0) + zerobas-disk (--disk-rom) in external slot 1
  REF_VG_8020_NMS_1200   the Philips VG-8020 + the Philips NMS 1200 (the reference disk interface) in external slot 1
  ZB_NMS_1200            the other direction: zerobas's diskless repack machine (C-BIOS_MSX1_EU_REPACK_NODISK, from
                         `make repack-machine`) + the NMS 1200 in its external slot 1; skipped when that machine is
                         not installed. Re-run after repacking: it copies the machine's config, ROM paths included.

Both are openMSX's own VG-8020 config with the extension's device element put in primary slot 1 -- the empty
`<primary external="true" slot="1"/>` that `-ext` fills on that machine (the attribute dropped: openMSX refuses a
filled primary marked external). The VG-8020's ROMs and the NMS 1200's resolve by SHA-1 from the
user's openMSX systemroms, as with `-machine` / `-ext`; nothing is copied. The reference machine names no repo file,
so the reference cache treats it as a fixed reference (probe_refcache.is_subject); the zerobas one names build/disk.rom.

Clean-room: configuration composition only; no ROM byte is read.
"""
from __future__ import annotations

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import openmsx_paths  # noqa: E402

ZB = "ZB_FOREIGN_VG_8020"
ZBNMS = "ZB_NMS_1200"
NODISK = "C-BIOS_MSX1_EU_REPACK_NODISK"
REF = "REF_VG_8020_NMS_1200"
SLOT = '<primary external="true" slot="1"/>'

ZB_DEVICE = """<WD2793 id="zerobas-disk FDC">
          <connectionstyle>National</connectionstyle>
          <drives>1</drives>
          <rom>
            <filename>{rom}</filename>
          </rom>
          <mem base="0x4000" size="0x8000"/>
        </WD2793>"""


def ext_device(ext_xml: str) -> str:
    """The device element of an extension config: what sits inside its <secondary slot="any">."""
    m = re.search(r'<secondary slot="any">\s*(.*?)\s*</secondary>', ext_xml, re.S)
    if not m:
        sys.exit("install-foreign-machines: no <secondary slot=\"any\"> device in the extension config")
    return m.group(1)


def compose(machine_xml: str, device: str, name: str) -> str:
    if machine_xml.count(SLOT) != 1:
        sys.exit(f"install-foreign-machines: the machine config has {machine_xml.count(SLOT)} copies of {SLOT}")
    # not `external="true"`: openMSX refuses a primary marked external that is not empty (measured 2026-12-04)
    out = machine_xml.replace(SLOT, f'<primary slot="1">\n        {device}\n    </primary>')
    return out.replace("<msxconfig>", f"<msxconfig>\n  <!-- {name}: written by tools/install-foreign-machines.py -->", 1)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--disk-rom", default=os.path.join(os.path.dirname(HERE), "build", "disk.rom"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    rom = os.path.abspath(a.disk_rom)
    if not os.path.isfile(rom):
        sys.exit(f"missing disk ROM (make disk): {rom}")
    share = openmsx_paths.find_share()
    vg = open(os.path.join(share, "machines", "Philips_VG_8020.xml")).read()
    nms = open(os.path.join(share, "extensions", "Philips_NMS_1200.xml")).read()
    cfgs = {ZB: compose(vg, ZB_DEVICE.format(rom=rom), ZB), REF: compose(vg, ext_device(nms), REF)}
    nodisk = os.path.join(openmsx_paths.find_user_share(), "machines", NODISK + ".xml")
    if os.path.isfile(nodisk):
        cfgs[ZBNMS] = compose(open(nodisk).read(), ext_device(nms), ZBNMS)
    else:
        print(f"skipped {ZBNMS}: {NODISK} is not installed (make repack-machine)")
    if a.dry_run:
        for n, c in cfgs.items():
            print(f"=== {n}\n{c}")
        return 0
    # the same rule as install-repack-machine.py: a linked worktree installs into its OWN share
    here = os.path.dirname(HERE)
    if not os.environ.get("OPENMSX_USER_DATA") and os.path.isfile(os.path.join(here, ".git")):
        sys.exit(f"install-foreign-machines: {here} is a linked worktree and OPENMSX_USER_DATA is not set -- "
                 "run it through tools/gate_wt.py / agent_wt.py, never into ~/.openMSX")
    mdir = os.path.join(openmsx_paths.find_user_share(), "machines")
    os.makedirs(mdir, exist_ok=True)
    for n, c in cfgs.items():
        openmsx_paths.publish(os.path.join(mdir, n + ".xml"), c)
        print(f"wrote {n}  ({os.path.join(mdir, n + '.xml')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
