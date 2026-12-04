#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 1b (2026-12-04): docs/concepts/disk-rom-host.md gains item 5, the hand-over, and its Open list
stops calling "after the date" out of scope. Anchored; refuses on a missing or non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(REPO, "docs/concepts/disk-rom-host.md")
s = open(P).read()
ITEM5 = """## 5. On an MS-BASIC host, H.RUNC does not return: the disk ROM hands over [M]

After its H.RUNC work the disk ROM never returns to BASIC's start-up. Measured on the VG-8020 + NMS 1200, the National
CF-2000 + NMS 1200 and the NMS 8250's own disk ROM -- work-area cells, the stack pointer, the registers at two calls,
never a ROM byte ([AE_banner_stkw_ref.out](../../scratchpad/AE_banner_stkw_ref.out),
[AE_banner_stk_cf2000.out](../../scratchpad/AE_banner_stk_cf2000.out),
[AE_banner_stk_nms8250.out](../../scratchpad/AE_banner_stk_nms8250.out),
[AE_banner_target_ref.out](../../scratchpad/AE_banner_target_ref.out),
[AE_banner_target_cf2000.out](../../scratchpad/AE_banner_target_cf2000.out),
[AE_banner_target_nms8250.out](../../scratchpad/AE_banner_target_nms8250.out),
[AE_banner_handback_ref.out](../../scratchpad/AE_banner_handback_ref.out),
[AE_banner_handback_cf2000.out](../../scratchpad/AE_banner_handback_cf2000.out),
[AE_banner_handback_nms8250.out](../../scratchpad/AE_banner_handback_nms8250.out)):

1. BUF+10 := `RUN"AUTOEXEC.BAS`, or `RUN` (the quote zeroed) when the file is missing;
2. the program area's first three bytes, TXTTAB-1 and the end link, := 0 -- on a 16 KB machine the boot sector,
   read to $C000, lies there ([AE_1b_cf2000_c000w_Philips_NMS_1200.out](../../scratchpad/AE_1b_cf2000_c000w_Philips_NMS_1200.out));
3. CURLIN := $FFFF (direct mode), CNSDFG := $FF (the function-key row on);
4. SP := STKTOP, then CHR$(12) through OUTDO;
5. CALBAS with IX = $7D31: BASIC prints its version line (+ "Bytes free" on MSX1) and returns;
6. CR LF and the disk ROM's own line;
7. ENASLT the main ROM into page 1 and JP $4173 with HL = BUF+9, DE = $000C, BC = $00F3, A = 0 (Z, NC), the stack
   empty. BASIC crunches and runs BUF+10 -- that RUN is what fires H.RUNC / H.CLEA / H.LOPD / H.STKE again.

So the disk ROM's line ("Disk BASIC version 1.0") sits under BASIC's banner, and AUTOEXEC.BAS runs. No hook lies
between BASIC's banner and READY, and a line printed from H.STKE is wiped by its INITXT
([todo/open/D-FOREIGNBASIC.md](../../todo/open/D-FOREIGNBASIC.md)): this is the only moment a disk ROM can show
itself on a foreign BASIC. $7D31 and $4173 are not published; they were each recorded once, as a value only (Joost's
ruling, 2026-12-03), and are the same on all three machines -- MSX-BASIC 1.0's and the MSX2 BASIC's alike.

**zerobas (met in part, 2026-12-04, Joost: "the only real way zerobas can show to the user that a zb disk rom is in
use"):** on a foreign BASIC (ZB_HOST is not "ZB") hrunc_tail ([disk/kernel.asm](../../disk/kernel.asm)) does steps
2-7, with `RUN` and "zerobas Disk BASIC"; the jump runs from BUF, behind the line, since ENASLT takes page 1 from
the disk ROM. On zerobas's own main ROM it returns, as before: main prints the line ($7F7C) and runs AUTOEXEC.BAS.
After: the VG-8020 and the CF-2000 come up line for line as with the NMS 1200 -- SCREEN 1 and the key row kept on
the CF-2000, an error reads "Syntax error", not "in 0", a stored program runs
([AE_1b_vgtype_after.out](../../scratchpad/AE_1b_vgtype_after.out),
[AE_1b_cf2000type_after.out](../../scratchpad/AE_1b_cf2000type_after.out),
[AE_1b_cf2000type_ref2.out](../../scratchpad/AE_1b_cf2000type_ref2.out),
[AE_1b_zb_after.out](../../scratchpad/AE_1b_zb_after.out)). Still open: step 1's AUTOEXEC.BAS, and the line's text.

## What the disk ROM writes
"""
for old, new in [
    ("""
## What the disk ROM writes
""", "\n" + ITEM5),
    ("""- After the date: the reference enters Disk BASIC (MS-BASIC internals) -- out of scope for a host without MS-BASIC.
""", """- After the date: the reference enters Disk BASIC through MS-BASIC's own entries -- item 5; on zerobas's own BASIC
  main ROM does it instead.
"""),
]:
    if s.count(old) != 1:
        sys.exit(f"REFUSED: anchor x{s.count(old)}: {old[:80]!r}")
    s = s.replace(old, new)
open(P, "w").write(s)
print("edited docs/concepts/disk-rom-host.md")
