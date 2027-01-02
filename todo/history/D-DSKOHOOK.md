# D-DSKOHOOK — history (moved verbatim from TODO.md on 2026-12-05)

<!-- TODO.md@12f23e9d:2396-2435 -->
⚡ **D-DSKOHOOK (2026-09-15) — `H_DSKO` WAS THE WRONG ADDRESS IN BOTH FILES, AND
THAT IS EXACTLY WHY NOTHING WENT RED.**
🎯 **THE CONTRADICTION WAS SITTING IN THE TREE.** `basic/sysvars.inc` said
`H_DSKO equ $FDF4`; `docs/archive/disk/expansion-protocol.md` §2's own hook table says
`$FDEF`. The CF-3300's claimed-cell census (D-NODISKDEN) showed `$FDEF` claimed
and `$FDF4` **not** — the one equate we name that the reference does not claim.
🔬 **SETTLED BY UN-CLAIMING, NOT BY READING** (`evidence/hookid_probe.py@3934b4f4d`'s
method: `POKE <cell>,201` is a bare `RET`, which is what an unclaimed hook IS):
| poke | `DSKO$ 0,0` on the CF-3300 |
|---|---|
| nothing (control) | ERR 70 |
| `H_FILE $FE7B` + `FILES` (method control) | ERR 5 |
| **`$FDEF`** | **ERR 5** — DSKO$ notices |
| `$FDF4` | ERR 70 — nothing happens |
🟢 **AND THE OTHER SIX VERB HOOKS WERE VERIFIED THE SAME WAY AND ARE ALL RIGHT**:
`FILE $FE7B`, `KILL $FDFE`, `NAME $FDF9`, `COPY $FE08`, `DSKI $FE17`,
`DSKF $FE12` — each reads ERR 70 at baseline and ERR 5 with its own cell
un-claimed. Only `DSKO` was wrong. ⚠️ (§2's table is not infallible either: it
calls `$FDF9` *"HSETS / SET statement"* and the machine says that cell is
**NAME**'s.)
🔴 **WHY IT WAS INVISIBLE, AND IT IS THE INTERESTING PART: WE CLAIMED OUR OWN
WRONG ADDRESS ON BOTH SIDES.** `disk/kernel.asm` claims whatever the equate says,
and `chan_gate` consults the same equate — so our BASIC and our disk ROM agreed
with each other and `h.dsko` read `ok` on all three `nodisk-acceptance` sides. It
would only ever have shown with a **FOREIGN** disk ROM, which claims the real
`$FDEF` and leaves `$FDF4` alone: `DSKO$` would have consulted an unclaimed cell
and **refused a verb the machine can do** — breaking the interop
`basic/fat.asm:11` calls *"the NECESSARY PRICE of the universal sector
interface"*.
⚠️ **THE EQUATE IS DEFINED TWICE AND FIXING ONE COPY WOULD HAVE BEEN WORSE THAN
THE BUG.** `basic/sysvars.inc` and `disk/equates.inc` each carry an `H_*` block
and **14 names appear in both**; the BASIC side consults, the disk side claims.
Change one and our own build refuses `DSKO$` outright.
🟢 **SO THE FIX IS BOTH FILES (0 B — an equate) PLUS A GATE THAT MAKES THE DRIFT
IMPOSSIBLE**: `tools/check_hook_equates.py` / `make hook-equate-check`, in the
battery. It does NOT verify addresses — only the reference can say those — it
verifies that the two copies cannot diverge unnoticed, and it REFUSES if it ever
finds zero shared names (a renamed block would otherwise make it silently blind).
📏 Main page 1 free: **3 B**, unchanged (2026-09-15) — an equate costs nothing.
