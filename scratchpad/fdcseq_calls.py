#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-BLKIOPERCALL (2026-12-02), the separating case: every FDC command (kind, track register, sector register) while
BDOSXG's op 5 runs (its ($C000) marker reads 1) -- WRBLK calls of a few clusters each -- on both machines. Decides
whether the CF-3300 writes its FAT back at the end of EVERY call that grew the chain (D-COPYSLOW step 3 S3's rule) or
only when something else wants the buffer. Clean room: the WD2793's memory-mapped command / track / sector registers
and RAM; no ROM byte.

    python3 -u scratchpad/fdcseq_calls.py DISK [ours] [cf]      (DISK from build_bdosxg_disk.py --op calls)
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
import shutil  # noqa: E402
import probe_tmp  # noqa: E402
import disk_probe_wrblk_alt as A  # noqa: E402
RT = A.RT


def seq(machine, tag, src):
    dsk = probe_tmp.tmp(f"fdcseqc_{tag}.dsk")
    shutil.copy(src, dsk)
    out = probe_tmp.tmp(f"fdcseqc_{tag}.txt")
    # the command register at $7FB8 (page 1) AND its page-2 mirror $BFB8: the CF-3300's full-sector transfers reach the
    # FDC through page 2 (2026-12-02: 16 KB written, nothing seen at $7FB8 -- the images showed the data landed)
    tcl = f"set fc_f [open {{{out}}} w]\n"
    for base in (0x7FB8, 0xBFB8):
        tcl += (f"debug set_watchpoint write_mem {base:#06x} {{}} {{ set v $::wp_last_value; "
                "if {$v >= 0x80 && $v < 0xC0 && [debug read memory 0xC000] == 1} { "
                f"puts $::fc_f \"[expr {{$v < 0xA0 ? {{R}} : {{W}}}}][debug read memory {base + 1:#06x}]/"
                f"[debug read memory {base + 2:#06x}]\"; flush $::fc_f }} }}\n")
    A.run_once(machine, dsk, 14, 120, 400, None, cmd="BDOSXG", extra_tcl=tcl, type_cmd=False)
    cmds = open(out).read().split() if os.path.exists(out) else []
    meta = [c for c in cmds if c[1:].startswith("0/")]
    print(f"{tag}: {len(cmds)} commands, track 0 (FAT / directory) {len(meta)}: W {sum(c[0] == 'W' for c in meta)}",
          flush=True)
    print(f"  {tag} sequence: " + " ".join(cmds), flush=True)


src = sys.argv[1]
which = sys.argv[2:] or ["ours", "cf"]
if "ours" in which:
    seq(RT.OUR_MACHINE, "ours", src)
if "cf" in which:
    seq(RT.REF_MACHINE, "cf", src)
