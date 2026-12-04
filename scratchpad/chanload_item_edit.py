#!/usr/bin/env python3
"""D-FOREIGNCHAN: record LOAD's hook chain on the reference vs ours (scratchpad/AE_chanload1.out, AE_chanload_zbf.out)."""
import sys
P = "todo/open/D-FOREIGNCHAN.md"
s = open(P).read()
old = "      ➡️ Measure H.GETP's answer, then each channel hook's"
new = ("      📏 **LOAD'S CHAIN (2026-12-04, the LOAD-only piece for AUTOEXEC; scratchpad/xchanload.py: hook cells + registers +\n"
       "        RAM >= $8000 only):** the VG-8020 + NMS 1200, `LOAD\"AUTO.BAS\"` (ASCII): PARD (HL = the name, A = 8) -> NODE\n"
       "        (A = $FF: no device in the name) -> MERG (D = **0** = the device, E = 1) -> NULO (HL = the block $DC67, A = 0,\n"
       "        E = 1 input) -> GETP (A = 0, HL = block+4, DE = 4) -> SETF (A = 1, HL = the block, PTRFIL := the block) -> INDS\n"
       "        once per byte (HL = the block; +6 counts) -> GETP -> NTFL. The block after the open: +0 the mode (1), +1/+2 a RAM\n"
       "        pointer ($DE92, the disk ROM's own), +3 the read-ahead byte, +4 the device (0), +6 the position\n"
       "        ([`AE_chanload1.out`](../../scratchpad/AE_chanload1.out)). Ours (the VG-8020 + this ROM): PARD, NODE, MERG with D = $FF (no NODE handler:\n"
       "        nothing supplies the default drive), NULO, then ERRP 51 \"Internal error\" -- it never reaches GETP\n"
       "        ([`AE_chanload_zbf.out`](../../scratchpad/AE_chanload_zbf.out)). So the earlier \"stuck past H.GETP\" was OPEN \"A:X\" with OUR PARD's device 1;\n"
       "        a plain LOAD stops one hook sooner. ➡️ The LOAD piece: NODE (device 0), NULO (open for input, fill +0..+6),\n"
       "        GETP / SETF (their exits: measure next, from the state at the following hook), INDS (a byte), NTFL (close) --\n"
       "        under 2026-12-04's ONE MECHANISM ruling these REPLACE zerobas's own LOAD hooks, not sit beside them: design\n"
       "        and price before building (disk ROM 0 B free).\n" + old)
if s.count(old) != 1:
    sys.exit("REFUSING: anchor")
open(P, "w").write(s.replace(old, new))
print(P + ": 1 edit")
