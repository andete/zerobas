#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""install_machines -- write every zerobas variant (docs/variants.md) as an openMSX machine.

One table, one tool (`make machines` runs it):

  zerobas_MSX1_EU, zerobas_MSX1_EU_DISK
      the product: the merged main ROM (C-BIOS + zerobas's BASIC) and its logo ROM in slot 0, RAM in slot 3. The _DISK one
      has sub-slots there: RAM in 3-0, zerobas's disk ROM in 3-1. Shipped, gated, probed.
  zerobas_<GEN>[_<REGION>], zerobas_<GEN>[_<REGION>]_DISK
      the same BASIC on C-BIOS's other machines: MSX1, MSX2, MSX2P (the MSX2+) and MSXTR (the turbo R), each international (no
      region in the name), EU, JP and BR; the MSX1 and MSX2 also AR, the EU machine with the Arabic ROM in slot 0-1. C-BIOS's
      own machine files, cbios/configs/openMSX/, give the hardware; the turbo R is the MSX2+ machine of that country with the
      turbo R's own chips added. The _DISK one has zerobas's disk ROM in the first free subslot of slot 3 (MSX1 / MSX2: 3-1;
      MSX2+: 3-3). The turbo R has its MSX-DOS 2 ROM in 3-2, where the real ones have their disk ROM, and the disk ROM behind
      it in 3-3. The one without a disk keeps that subslot empty (an MSX1 has no subslots then); the disk ROM can come in as
      `-ext zerobas-disk`.
  National_CF-3300_ZEROBASDISK
      a differential rig, not a variant: the CF-3300 reference with its disk ROM swapped for zerobas's.
  extensions/zerobas-disk
      zerobas's disk ROM as a cartridge, for any machine (`-ext zerobas-disk`).
  extensions/zerobas-disk-2drives
      the same with two drives.
  extensions/zerobas-dos2
      zerobas's MSX-DOS 2 ROM as a cartridge, for an MSX2 or MSX2+ with a disk drive (`-ext zerobas-dos2`).
  extensions/zerobas-music
      the FM BIOS, its chip and 8 KB of SRAM as a cartridge, for any machine (`-ext zerobas-music`).

Machines go to the share openMSX reads ($OPENMSX_USER_DATA when set: a worktree's private share). They name
this tree's ROMs by absolute path (build/, cbios/derived/bin/): every one of them measures this tree's build,
and the response cache knows them as the subject by those paths as well as by the `zerobas_` prefix.

    python3 tools/install_machines.py [--dry-run] [--only NAME[,NAME...]]
"""
from __future__ import annotations

import argparse
import base64
import glob
import os
import re
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import openmsx_paths  # noqa: E402

BUILD = os.path.join(ROOT, "build")
MAIN_ROM = os.path.join(BUILD, "zerobas-main-eu.rom")
LOGO_ROM = os.path.join(BUILD, "cbios_logo_msx1.rom")
DISK_ROM = os.path.join(BUILD, "disk.rom")
DOS2_ROM = os.path.join(BUILD, "dos2.rom")                  # the cartridge, as kernel 2.20
DOS2TR_ROM = os.path.join(BUILD, "dos2_msxtr.rom")          # in the turbo R, as its 2.31
# the country whose main ROM is main.rom in build/<generation>/; the others are main_<country>.rom (tools/build_main.py --msx2)
BUILT = {"MSX1": "EU", "MSX2": "EU", "MSX2+": "JP", "MSXTR": "JP"}
CBIOS_BIN = os.path.join(ROOT, "cbios", "derived", "bin")
CBIOS_CONFIGS = os.path.join(ROOT, "cbios", "configs", "openMSX")
KANJI_ROM = os.path.join(CBIOS_BIN, "cbios_kanji.rom")

# C-BIOS's own machine files, by generation and region (CBIOS_CONFIGS); the turbo R's come from the MSX2+'s
CONFIGS = [(g, r) for g in ("MSX1", "MSX2", "MSX2+") for r in ("", "EU", "JP", "BR")] + [("MSX1", "AR"), ("MSX2", "AR")]
# the ROM files the machines need from cbios/derived/bin (`make machines` builds them)
CBIOS_ROMS = ["cbios_music.rom", "cbios_music_cart_64k.rom", "cbios_music_msxtr.rom", "cbios_kanji.rom", "cbios_kanji_driver.rom", "cbios_kanji_dict.rom",
              "cbios_arabic.rom"]


def machine_name(gen: str, region: str, disk: bool) -> str:
    return "zerobas_" + gen.replace("+", "P") + ("_" + region if region else "") + ("_DISK" if disk else "")


def main_rom_of(gen: str, region: str) -> str:
    """the main ROM, or the turbo R's chip with it"""
    if (gen, region) == ("MSX1", "EU"):
        return MAIN_ROM
    return os.path.join(BUILD, gen.lower(), ("msxtr" if gen == "MSXTR" else "main") + ("" if region == BUILT[gen] else "_" + (region.lower() or "int")) + ".rom")


def shipped_name(path: str) -> str:
    """the file name in the package of a ROM a machine names: C-BIOS's own name for the ROM in that place"""
    for g in BUILT:
        for r in ("", "EU", "JP", "BR"):
            if path == main_rom_of(g, r):
                return ("cbios_msxtr" if g == "MSXTR" else f"cbios_main_{g.lower()}") + (f"_{r.lower()}" if r else "") + ".rom"
    for g in ("msx2", "msx2+"):
        for f, name in (("logo.rom", "logo"), ("cbios-sub.rom", "sub")):
            if path == os.path.join(BUILD, g, f):
                return f"cbios_{name}_{g}.rom"
    if path == LOGO_ROM:
        return "cbios_logo_msx1.rom"
    if path == DISK_ROM:
        return "cbios_disk.rom"
    if path == DOS2_ROM:
        return "cbios_dos2.rom"
    if path == DOS2TR_ROM:
        return "cbios_dos2_msxtr.rom"
    if os.path.dirname(path) != CBIOS_BIN:
        raise SystemExit(f"install_machines: no name for {path} in the package")
    return os.path.basename(path)


def config_name(gen: str, region: str) -> str:
    return "C-BIOS_" + gen + ("_" + region if region else "")


# how many the reference machines of the generation have (MSX2: NMS 8255)
DRIVES = {"MSX1": 1, "MSX2": 2, "MSX2+": 1, "MSXTR": 1}


def disk_block(sub: int, disk_rom: str, drives: int = 1) -> str:
    return ('      <secondary slot="%d">\n'
            '        <WD2793 id="zerobas-disk FDC">\n'
            '          <connectionstyle>National</connectionstyle>\n'
            '          <drives>%d</drives>\n'
            '          <rom>\n'
            '            <filename>%s</filename>\n'
            '          </rom>\n'
            '          <mem base="0x4000" size="0x8000"/>\n'
            '        </WD2793>\n'
            '      </secondary>') % (sub, drives, disk_rom)


def dos2_block(slot: str, rom: str) -> str:
    """the MSX-DOS 2 ROM (disk2/), which has no drives of its own"""
    return (f'      <secondary slot="{slot}">\n'
            '        <ROM id="zerobas MSX-DOS 2">\n'
            '          <mem base="0x4000" size="0x4000"/>\n'
            '          <rom>\n'
            f'            <filename>{rom}</filename>\n'
            '          </rom>\n'
            '          <mappertype>MSXDOS2</mappertype>\n'
            '        </ROM>\n'
            '      </secondary>\n')


def product(disk: bool, main_rom: str = MAIN_ROM, logo_rom: str = LOGO_ROM,
            disk_rom: str = DISK_ROM) -> str:
    """zerobas_MSX1_EU[_DISK]: the hardware of C-BIOS's MSX1 EU machine, slot 3 expanded for the disk only, and the VG-8020's
    PSG model (the reference: port-direction bits honoured, which also lets a probe press joystick
    triggers 1..4 the scriptable way; zerobas's ROM never sets them)."""
    code, desc = (("zerobas MSX1 EU, disk", "zerobas, the clean-room MSX1 BASIC, on C-BIOS, with zerobas's "
                   "Disk BASIC and one disk drive.") if disk else
                  ("zerobas MSX1 EU", "zerobas, the clean-room MSX1 BASIC, on C-BIOS: an MSX1 with no disk "
                   "drive."))
    ram = '<RAM id="Main RAM"><mem base="0x0000" size="0x10000"/></RAM>'
    slot3 = f"""      <secondary slot="0">
        {ram}
      </secondary>
{disk_block(1, disk_rom)}
      <secondary slot="2"/>
      <secondary slot="3"/>""" if disk else f"      {ram}"
    # no double hyphen inside an XML comment: a conforming reader refuses the file
    return f"""<?xml version="1.0" ?>
<!DOCTYPE msxconfig SYSTEM 'msxconfig2.dtd'>
<msxconfig>
  <info>
    <manufacturer>zerobas</manufacturer>
    <code>{code}</code>
    <release_year>2026</release_year>
    <description>{desc}</description>
    <type>MSX</type>
    <region>eu</region>
  </info>
  <CassettePort/>
  <devices>
    <primary slot="0">
      <ROM id="C-BIOS Main ROM"><mem base="0x0000" size="0x8000"/>
        <rom><filename>{main_rom}</filename></rom></ROM>
      <ROM id="C-BIOS Logo ROM"><mem base="0x8000" size="0x4000"/>
        <rom><filename>{logo_rom}</filename></rom></ROM>
    </primary>
    <primary external="true" slot="1"/>
    <primary external="true" slot="2"/>
    <primary slot="3">
{slot3}
    </primary>
    <PPI id="ppi"><io base="0xA8" num="4"/><sound><volume>16000</volume></sound>
      <key_ghosting>false</key_ghosting><keyboard_type>int</keyboard_type>
      <has_keypad>false</has_keypad><code_kana_locks>false</code_kana_locks>
      <graph_locks>false</graph_locks></PPI>
    <VDP id="VDP"><io base="0x98" num="2" type="O"/><io base="0x98" num="2" type="I"/>
      <version>TMS9929A</version><vram>16</vram></VDP>
    <PSG id="PSG"><type>YM2149</type><io base="0xA0" num="4" type="IO"/>
      <sound><volume>21000</volume></sound>
      <ignorePortDirections>false</ignorePortDirections></PSG>
    <PrinterPort id="Printer Port"><io base="0x90" num="2"/></PrinterPort>
  </devices>
</msxconfig>
"""


def retitle(xml: str, code: str, description: str) -> str:
    head, sep, rest = xml.partition("</info>")
    for tag, value in (("manufacturer", "zerobas"), ("code", code), ("description", description)):
        head, n = re.subn(rf"<{tag}>[^<]*</{tag}>", f"<{tag}>{value}</{tag}>", head, count=1)
        if n != 1:
            raise SystemExit(f"install_machines: no <{tag}> in a C-BIOS machine file's <info>")
    return head + sep + rest


def rom_path(name: str) -> str:
    """this tree's file for a ROM of C-BIOS, which its machine files call `name`"""
    kind, gen, region = re.fullmatch(r"cbios_([a-z]+)(?:_(msx1|msx2\+?))?(?:_(\w+))?\.rom", name).groups()
    if kind == "main":
        return main_rom_of(gen.upper(), (region or "").upper())
    if kind == "logo" and gen == "msx1":
        return LOGO_ROM
    if kind in ("logo", "sub"):
        return os.path.join(BUILD, gen, "logo.rom" if kind == "logo" else "cbios-sub.rom")
    if name not in CBIOS_ROMS:
        raise SystemExit(f"install_machines: {name} is not among the C-BIOS ROMs this tool installs (CBIOS_ROMS)")
    return os.path.join(CBIOS_BIN, name)


def hardware(gen: str, region: str) -> tuple[str, str]:
    """(the machine without a disk, the one with it) from C-BIOS's own machine file, on this tree's ROMs"""
    xml = open(os.path.join(CBIOS_CONFIGS, config_name(gen, region) + ".xml")).read()
    xml = re.sub(r"\s*<!--sha1:[^>]*-->", "", xml)
    xml = re.sub(r"<filename>([^<]+)</filename>", lambda m: f"<filename>{rom_path(os.path.basename(m[1]))}</filename>", xml)
    slot3 = re.search(r'([ \t]*)<primary slot="3">.*?</primary>', xml, re.DOTALL)
    body = slot3.group(0)
    if "<secondary" not in body:
        # MSX1: slot 3 is plain RAM -- expand it: RAM in 3-0, the disk in 3-1
        ram = re.search(r"<RAM\b.*?</RAM>", body, re.DOTALL).group(0)
        body = ('    <primary slot="3">\n      <secondary slot="0">\n        ' + ram
                + '\n      </secondary>\n%DISK%\n    </primary>')
        sub = 1
    else:
        # MSX2 / MSX2+: already expanded -- the first subslot the config leaves out, in subslot order
        used = {int(n) for n in re.findall(r'<secondary slot="(\d)"', body)}
        sub = next(n for n in (1, 2, 3) if n not in used)
        nxt = re.search(r'^[ \t]*<secondary slot="[%d-3]"' % (sub + 1), body, re.M) if sub < 3 else None
        at = nxt.start() if nxt else body.rindex("\n", 0, body.rindex("</primary>")) + 1
        body = body[:at] + "%DISK%\n" + body[at:]
    with_disk = xml[:slot3.start()] + body.replace("%DISK%", disk_block(sub, DISK_ROM, DRIVES[gen])) + xml[slot3.end():]
    bare = xml if gen == "MSX1" else \
        xml[:slot3.start()] + body.replace("%DISK%", f'      <secondary slot="{sub}"/>') + xml[slot3.end():]
    return bare, with_disk


def titled(xml: str, gen: str, region: str, disk: bool) -> str:
    return retitle(xml, f"zerobas {gen} {region}".rstrip() + (", disk" if disk else ""),
                   f"zerobas's BASIC on C-BIOS's {gen}" + (f", with zerobas's Disk BASIC and {'two disk drives' if DRIVES[gen] == 2 else 'one disk drive'}." if disk else ", without a disk drive."))


# What the RAM holds at power-on, repeated over all of it: as openMSX has it for the reference machine of the generation (VG-8020,
# NMS 8250, FS-A1WSX, FS-A1GT). Without it openMSX fills the RAM with $FF, and there are cartridges that crash on that.
RAM_START = {"MSX1": b"\xff\xff\0\0" * 64 + b"\0\0\xff\xff" * 64, "MSX2": b"\0\xff" * 128 + b"\xff\0" * 128,
             "MSX2+": b"\0\xff", "MSXTR": b"\xff\0\xff\0\0\xff\0\xff"}


def ram_start(xml: str, gen: str) -> str:
    """the machine with the RAM's contents at power-on"""
    xml = re.sub(r"\s*<initialContent.*?</initialContent>", "", xml)     # C-BIOS's files have it; the turbo R comes from an MSX2+'s
    data = RAM_START[gen]
    line = (f'<initialContent encoding="hex">{data.hex().upper()}<' if len(data) < 16 else
            f'<initialContent encoding="gz-base64">{base64.b64encode(zlib.compress(data, 9)).decode()}<') + "/initialContent>"
    xml, n = re.subn(r"</(RAM|MemoryMapper|PanasonicRAM)>", lambda m: line + m.group(0), xml)
    if n != 1 or xml.count("<initialContent") != 1:
        raise SystemExit(f"install_machines: {n} RAMs in a machine of {gen}, want 1, or its contents are there already")
    return xml


def rensha(xml: str) -> str:
    """the auto-fire slider of the Panasonic, Sanyo and Sony MSX2+ and of both turbo Rs: it pulses the space bar and trigger A.
    Hardware only, no BIOS call; openMSX's setting is `renshaturbo`, 0 to 100, and 0 is off"""
    at = "  <MapperReadBackBits>"
    if xml.count(at) != 1:
        raise SystemExit("install_machines: no place for the auto-fire in a Japanese MSX2+ machine")
    return xml.replace(at, """  <RenShaTurbo>
    <min_ints>47</min_ints>
    <max_ints>221</max_ints>
  </RenShaTurbo>

""" + at)


def turbor(xml: str, region: str) -> str:
    """a turbo R from the MSX2+ machine of the same country: the S1990 with the R800, the
    engine chip T9769C (one more wait at the VDP's ports on the Z80), the R800's timer, the pause port, the PCM, the memory chip and the FS-A1GT's MSX-MIDI added; no cassette port; the reset port's bits not inverted. The hardware
    numbers are those of openMSX's own turbo R configs. The disk controller stays the WD2793 our disk ROM drives."""
    country = "_" + region.lower() if region else ""
    if "<RenShaTurbo>" not in xml:
        xml = rensha(xml)
    xml = re.sub(r"cbios-msx2\+\w*\.cmos", f"cbios-msxtr{country}.cmos", xml)
    # The main ROM, sub-ROM and kanji driver are blocks of one chip, and in DRAM mode the last 64 KB of RAM take their place.
    for rom, first, last in ((main_rom_of("MSX2+", region), 40, 43), (rom_path("cbios_sub_msx2+.rom"), 56, 57),
                             (rom_path("cbios_kanji_driver.rom"), 58, 61)):
        xml, n = re.subn(r"( *)<rom>\s*<filename>" + re.escape(rom) + r"</filename>\s*</rom>",
                         rf"\1<mappertype>DRAM</mappertype>\n\1<rom>\n\1  <firstblock>{first}</firstblock>\n"
                         rf"\1  <lastblock>{last}</lastblock>\n\1</rom>", xml)
        if n != 1:
            raise SystemExit(f"install_machines: {n} x {rom} in the MSX2+ {region} machine, want 1")
    for a, b in (("cbios_music.rom", "cbios_music_msxtr.rom"),
                 ("<type>MSX2+</type>", "<type>MSXturboR</type>"), ("<inverted>true<", "<inverted>false<"),
                 ("  <CassettePort/>\n", ""),
                 *((("<keyboard_type>jp_ansi<", "<keyboard_type>jp_jis<"),
                    ("<keyboardlayout>50on<", "<keyboardlayout>JIS<")) if region == "JP" else ()),
                 ("<level_2_via>interlocked_write_read<", "<level_2_via>write<"),
                 ("<MemoryMapper ", "<PanasonicRAM "), ("</MemoryMapper>", "</PanasonicRAM>"),
                 ("  <MapperReadBackBits>", f"""  <PanasonicRom id="Firmware ROM">
    <rom>
      <filename>{main_rom_of("MSXTR", region)}</filename>
    </rom>
  </PanasonicRom>

  <MapperReadBackBits>"""),
                 ("  </devices>", """    <S1990 id="S1990">
      <io base="0xE4" num="2"/>
    </S1990>

    <T9769 id="T9769">
      <subtype>C</subtype>
    </T9769>

    <E6Timer id="Turbo-R timer">
      <io base="0xE6" num="2"/>
    </E6Timer>

    <TurboRPause id="TurboRPause">
      <io base="0xA7" num="1"/>
    </TurboRPause>

    <TurboRPCM id="PCM">
      <io base="0xA4" num="2"/>
      <sound>
        <volume>21000</volume>
      </sound>
    </TurboRPCM>

    <MSX-MIDI id="MSX-Midi">
      <io base="0xE8" num="8"/>
    </MSX-MIDI>

  </devices>""")):
        if xml.count(a) != 1:
            raise SystemExit(f"install_machines: {xml.count(a)} x {a!r} in the MSX2+ {region} machine, want 1")
        xml = xml.replace(a, b)
    # the slots of both turbo R models, which programs name by number: the main ROM in 0-0, MSX-MUSIC in 0-2, RAM in
    # 3-0, the sub-ROM in 3-1, their one disk ROM in 3-2: here the MSX-DOS 2 ROM, which has to come before the disk ROM, in 3-3
    slot = {n: re.search(rf'    <primary slot="{n}">\n(.*?)    </primary>\n', xml, re.S) for n in "03"}
    sub = dict(re.findall(r'      <secondary slot="(\d)">\n(.*?)      </secondary>\n', slot["3"].group(1), re.S))
    sub0 = dict(re.findall(r'      <secondary slot="(\d)">\n(.*?)      </secondary>\n', slot["0"].group(1), re.S))

    def primary(n: str, parts: list[str]) -> str:
        return f'    <primary slot="{n}">\n\n' + "\n".join(
            f'      <secondary slot="{i}">\n{b}      </secondary>\n' if b else f'      <secondary slot="{i}"/>\n'
            for i, b in enumerate(parts)) + "    </primary>\n"
    dos2 = dos2_block("2", DOS2TR_ROM).split("\n", 1)[1].rsplit("      </secondary>\n", 1)[0] if sub.get("3") else ""
    xml = xml.replace(slot["3"].group(0), primary("3", [sub["2"], sub["0"], dos2, sub.get("3", "")]))
    return xml.replace(slot["0"].group(0), primary("0", [sub0["0"], "", sub["1"], sub0["3"]]))


def cf3300_rig(share_machines: str) -> str:
    """the CF-3300 reference, its built-in disk ROM swapped for zerobas's (the BIOS keeps its sha1)"""
    xml = open(os.path.join(share_machines, "National_CF-3300.xml")).read()
    xml = re.sub(r"(<filename>)([^</]+)(</filename>)",
                 lambda m: m.group(1) + os.path.join(share_machines, m.group(2)) + m.group(3), xml)
    xml, n = re.subn(r"(<WD2793\b[^>]*>.*?)<rom>\s*<filename>[^<]*</filename>\s*(?:<sha1>[^<]*</sha1>\s*)?</rom>",
                     lambda m: m.group(1) + f"<rom>\n            <filename>{DISK_ROM}</filename>\n          </rom>",
                     xml, flags=re.DOTALL)
    if n != 1:
        raise SystemExit(f"install_machines: expected one WD2793 disk ROM in National_CF-3300, found {n}")
    return xml


def extension(name: str, description: str, kind: str, devices: str) -> str:
    return ('<?xml version="1.0" ?>\n'
            "<!DOCTYPE msxconfig SYSTEM 'msxconfig2.dtd'>\n"
            "<msxconfig>\n"
            "  <info>\n"
            f"    <name>{name}</name>\n"
            "    <manufacturer>zerobas</manufacturer>\n"
            f"    <code>{name}</code>\n"
            "    <release_year>2026</release_year>\n"
            f"    <description>{description}</description>\n"
            f"    <type>{kind}</type>\n"
            "  </info>\n"
            "  <devices>\n"
            '    <primary slot="any">\n'
            + devices.rstrip("\n") + "\n"
            "    </primary>\n"
            "  </devices>\n"
            "</msxconfig>\n")


def disk_extension(drives: int = 1) -> str:
    return extension("zerobas-disk" + ("-2drives" if drives == 2 else ""), "zerobas's disk interface (National-style WD2793) as a cartridge"
                     + (", with two drives." if drives == 2 else "."), "external disk interface",
                     disk_block(0, DISK_ROM, drives).replace('slot="0"', 'slot="any"'))


def dos2_extension() -> str:
    return extension("zerobas-dos2", "zerobas's MSX-DOS 2 as a cartridge, for a machine with a disk drive and 128 KB of RAM or more.", "OS ROM", dos2_block("any", DOS2_ROM))


def music_extension() -> str:
    """C-BIOS's own extension file, on this tree's ROM"""
    with open(os.path.join(ROOT, "cbios/configs/openMSX/extensions/C-BIOS_MSX-MUSIC.xml")) as f:
        xml = f.read()
    rom = os.path.join(CBIOS_BIN, "cbios_music_cart_64k.rom")
    return xml.replace("<filename>cbios_music_cart_64k.rom<", f"<filename>{rom}<").replace("C-BIOS MSX-MUSIC<", "zerobas-music<")


# names older trees installed; reported, never deleted (removing files from someone's openMSX folder is not
# this tool's call)
STALE = ("C-BIOS_MSX1*_BASIC*.xml", "C-BIOS_MSX1*_REPACK_*.xml", "C-BIOS_MSX1*_TAPE.xml", "CBIOS2_*.xml",
         "ZEROBAS_MAIN_EU_PROBE.xml", "ZEROBAS_OVF_PROBE.xml", "zerobas_CBIOS_*.xml")


def every_machine() -> dict[str, str]:
    """name -> machine file of every variant, from this repository alone"""
    out: dict[str, str] = {}
    for gen, region in CONFIGS:
        both = hardware(gen, region)
        kinds = [(gen, both)]
        if gen == "MSX2+":
            kinds.append(("MSXTR", tuple(turbor(xml, region) for xml in both)))
        for g, pair in kinds:
            for disk, xml in enumerate(pair):
                xml = product(bool(disk)) if (g, region) == ("MSX1", "EU") else titled(xml, g, region, bool(disk))
                out[machine_name(g, region, bool(disk))] = ram_start(xml, g)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="list what would be written")
    ap.add_argument("--only", help="comma-separated machine names (default: every one)")
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None

    if not os.environ.get("OPENMSX_USER_DATA") and os.path.isfile(os.path.join(ROOT, ".git")):
        sys.exit(f"install_machines: {ROOT} is a linked worktree and OPENMSX_USER_DATA is not set -- run it "
                 "through tools/agent_wt.py NAME -- make machines, never into ~/.openMSX")
    share_machines = os.path.join(openmsx_paths.find_share(), "machines")
    user_share = openmsx_paths.find_user_share()
    machines = os.path.join(user_share, "machines")

    out = every_machine()
    out["National_CF-3300_ZEROBASDISK"] = cf3300_rig(share_machines)
    if only:
        unknown = only - set(out)
        if unknown:
            ap.error(f"unknown machine(s): {', '.join(sorted(unknown))}")
        out = {k: v for k, v in out.items() if k in only}

    need = [p for p in (LOGO_ROM, DISK_ROM, DOS2_ROM, DOS2TR_ROM, KANJI_ROM) if not os.path.isfile(p)]
    need += [p for g in BUILT for r in ("", "EU", "JP", "BR") if not os.path.isfile(p := main_rom_of(g, r))]
    need += [p for g in ("msx2", "msx2+") for f in ("logo.rom", "cbios-sub.rom") if not os.path.isfile(p := os.path.join(BUILD, g, f))]
    need += [os.path.join(CBIOS_BIN, f) for f in CBIOS_ROMS if not os.path.isfile(os.path.join(CBIOS_BIN, f))]
    if need and not a.dry_run:
        sys.exit("install_machines: not built (make machines builds them): " + ", ".join(need))
    if a.dry_run:
        for name in out:
            print(f"would write {name}")
        return 0

    os.makedirs(machines, exist_ok=True)
    for name, xml in out.items():
        openmsx_paths.publish(os.path.join(machines, name + ".xml"), xml)
        print(f"installed: {name}")
    if not only:
        ext = os.path.join(user_share, "extensions")
        os.makedirs(ext, exist_ok=True)
        openmsx_paths.publish(os.path.join(ext, "zerobas-disk.xml"), disk_extension())
        openmsx_paths.publish(os.path.join(ext, "zerobas-disk-2drives.xml"), disk_extension(2))
        openmsx_paths.publish(os.path.join(ext, "zerobas-dos2.xml"), dos2_extension())
        openmsx_paths.publish(os.path.join(ext, "zerobas-music.xml"), music_extension())
        print("installed: extensions zerobas-disk, zerobas-disk-2drives, zerobas-dos2, zerobas-music")
    stale = sorted({os.path.basename(p)[:-4] for pat in STALE for p in glob.glob(os.path.join(machines, pat))})
    if stale:
        print(f"\nnot written by this tree any more (remove them from {machines} when convenient):")
        for s in stale:
            print(f"  {s}")
    print(f"\n{len(out)} machine(s) in {machines}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
