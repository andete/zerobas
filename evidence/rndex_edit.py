#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-WRZEREXT (2026-12-03): WRRND's and WRZER's success tail (wrrnd_ok) leaves the FCB as RDRND's does -- CR (+32) :=
r0 MOD 128, then rdrnd_ex: EX (+12) := RR >> 7, +14 := 0, +28..31 := the record's cluster and its index. The references
(docs/bdos/BLOCKS.md R-BK-PAST255FCB, XRR 2-4; R-BK-ROUND7: +12 1 / 2 and +32 28 / 44 at RR 156 / 300): zerobas left +12
0, the raw low byte in +32 and the last cluster in +28 / +30. RDRND's success tail IS the new wrrnd_ok: it jumps there
(-11 B), wrrnd_ok grows 5 B; -6 B in the $782B..$7F7C region. The refusal (wrrnd_ext's) is left as it is (unmeasured
past 128). Anchored; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

K = "disk/kernel.asm"


def edit(old, new):
    p = os.path.join(carve_apply.REPO, K)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {K}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


before = carve_apply.pads() if carve_apply.build() else {}
edit("""                jr      nz, rrnd_finish     ; EOF from seqread -- pass A through, HL untested
                ld      a, (ix+33)          ; CR (copy+32) := r0 MOD 128 (stock's random-op
                and     $7F                 ; side effect; 🔴 D-RNDFCB 2026-11-08: it was raw r0
                ld      (ix+32), a          ; -- record 199 left $C7 where the CF-3300 has $47,
""", """                jr      nz, rrnd_finish     ; EOF from seqread -- pass A through, HL untested
                jr      wrrnd_ok            ; CR, EX and the cluster fields, as WRRND / WRZER now (D-WRZEREXT, 11 B)
""")
# the old rest of rdrnd's tail: its comment's tail, `call rdrnd_ex`, `jr wrrnd_zero`
src = open(os.path.join(carve_apply.REPO, K)).read()
i = src.index("                jr      wrrnd_ok            ; CR, EX and the cluster fields")
j = src.index("rrnd_eof:", i)
tail = src[i:j]
lines = tail.split("\n")
keep = [lines[0]] + [ln for ln in lines[1:] if ln.strip().startswith(";") and "scratchpad/rndfcb" not in ln]
dropped = [ln for ln in lines[1:] if ln.strip() and not ln.strip().startswith(";")]
need = {"call    rdrnd_ex", "jr      wrrnd_zero"}
if not all(any(n in d for d in dropped) for n in need) or len(dropped) != 2:
    sys.exit(f"REFUSED: rdrnd's tail is not the expected two instructions: {dropped}")
src = src[:i] + "\n".join(keep).rstrip("\n") + "\n" + src[j:]
open(os.path.join(carve_apply.REPO, K), "w").write(src)
edit("""wrrnd_ok:
                ld      a, (ix+33)          ; CR (copy+32) := r0 (stock's random-op side effect)
                ld      (ix+32), a
wrrnd_zero:""", """wrrnd_ok:                                   ; (RDRND's and WRZER's success too)
                ld      a, (ix+33)          ; CR (copy+32) := r0 MOD 128 (D-RNDFCB; 🔨 D-WRZEREXT 2026-12-03: WRRND /
                and     $7F                 ; WRZER stored the raw low byte -- 156 where the references hold 28)
                ld      (ix+32), a
                call    rdrnd_ex            ; +12 EX := RR >> 7, +14 := 0, +28..31 the record's cluster (R-BK-PAST255FCB)
wrrnd_zero:""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): (before.get(k), p.get(k)) for k in p if before.get(k) != p.get(k)})
