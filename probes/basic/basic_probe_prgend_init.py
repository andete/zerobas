#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Regression guard for arrays slice-4b §13a-F1 (cold-boot wild write).

F1 (Fable adversarial review, 2026-07-17): slice-4b added `call vars_reset` to
`clear_vars`, which reads (VARTAB) and WRITES a $0000 array sentinel THROUGH
(ARYTAB)=(VARTAB). At cold INIT `clear_vars` runs BEFORE `new_prog` sets
VARTAB, so VARTAB still holds power-on RAM garbage -> a wild write. With garbage
VARTAB=$FC4A, (VARTAB) == HIMEM ($FC4A), so the boot zeroes HIMEM.

This is GREEN-SUITE-INVISIBLE: openMSX zero-fills RAM, so VARTAB reads $0000 and
the write lands at $0002 (ROM, a silent no-op) -- every differential/acceptance
suite passes. Only PLANTED garbage in VARTAB (as here) exposes it. The fix
removes the `vars_reset` call from `clear_vars` (every caller resets the
scalar+array regions itself AFTER establishing VARTAB).

Method: break at `clear_vars` entry, plant VARTAB=$FC4A + a HIMEM sentinel
($F380); break at `new_prog` entry (after clear_vars ran, before new_prog
rewrites VARTAB); read HIMEM back. FIXED => HIMEM survives ($F380). BUGGY =>
$0000. Non-vacuous: re-adding the `clear_vars` vars_reset call turns it red
(confirmed: pre-fix this probe reads HIMEM=$0000).

Runs the installed
zerobas machine; run `make machines` first. Reads addresses from
build/basic-reloc.sym so it survives relayout.
"""
import os
import re
import subprocess
import sys
import tempfile

# --- zerobas: the openMSX preflight guard (probes/lib) ---
import os as _zbo, sys as _zbs  # noqa: E402
_zbs.path.insert(0, _zbo.path.join(_zbo.path.dirname(
    _zbo.path.dirname(_zbo.path.abspath(__file__))), "lib"))
import omsx_preflight  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SYM = os.path.join(ROOT, "build", "basic-reloc.sym")
MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE", "zerobas_MSX1_EU")

# Fixed system-var addresses (basic/sysvars.inc; RAM, mapping-independent).
VARTAB = 0xF6C2
HIMEM = 0xFC4A
GARBAGE_VARTAB = HIMEM         # it names HIMEM: the F1 corruption target
HIMEM_SENTINEL = 0xF380


def find_omsx():
    return omsx_preflight.find_omsx()


def sym_addr(name):
    with open(SYM) as f:
        for line in f:
            m = re.match(rf"^{name}\s+EQU\s+([0-9A-Fa-f]+)H", line)
            if m:
                return int(m.group(1), 16)
    raise SystemExit(f"symbol {name} not found in {SYM} (run `make basic-reloc`)")


def main():
    clear_vars = sym_addr("clear_vars")
    new_prog = sym_addr("new_prog_quiet")
    out = tempfile.NamedTemporaryFile("r", suffix=".txt", delete=False)
    out.close()
    tcl = tempfile.NamedTemporaryFile("w", suffix=".tcl", delete=False)
    tcl.write(f"""
debug set_bp {clear_vars:#06x} {{}} {{
    poke {VARTAB} {GARBAGE_VARTAB & 0xFF} ; poke {VARTAB + 1} {GARBAGE_VARTAB >> 8}
    poke {HIMEM} {HIMEM_SENTINEL & 0xFF} ; poke {HIMEM + 1} {HIMEM_SENTINEL >> 8}
}}
debug set_bp {new_prog:#06x} {{}} {{
    set fh [open "{out.name}" w]
    puts $fh [format "%02x%02x" [peek {HIMEM + 1}] [peek {HIMEM}]]
    close $fh
    exit
}}
after time 20 {{ exit }}
""")
    tcl.close()
    subprocess.run(omsx_preflight.guarded([find_omsx(), "-machine", MACHINE,
                    "-command", "set renderer none; set sound_driver null", "-script", tcl.name]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=60)
    with open(out.name) as f:
        himem = (f.read().strip() or "????").lower()
    os.unlink(tcl.name)
    os.unlink(out.name)

    want = f"{HIMEM_SENTINEL:04x}"
    if himem == want:
        print(f"PASS  §13a-F1: HIMEM survived garbage-VARTAB cold-boot "
              f"(HIMEM={himem}, sentinel intact)")
        return 0
    print(f"FAIL  §13a-F1: cold-boot wild write through garbage VARTAB -- "
          f"HIMEM={himem} (want {want}; $0000 == the F1 corruption)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
