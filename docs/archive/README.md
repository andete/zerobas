# Archive: finished-work specs

The pages here record how a finished piece of work was specified, measured and signed off. They are kept as
evidence -- source comments cite their sections for why the code is shaped as it is -- but they do not describe the
code as it is now. For current behaviour read the reference pages: the code, `docs/concepts/`, `docs/keywords/`,
`docs/bios/` and the other pages in `docs/`.

The disk ROM's notebooks are in [disk/](disk/README.md).

| Page | What it records |
|---|---|
| [basic-release-plan.md](basic-release-plan.md), [release-notes.md](release-notes.md) | The plan for the first C-BIOS release with BASIC, and its release notes |
| [spec-lean-retire-s1-explicit-machine.md](spec-lean-retire-s1-explicit-machine.md) | The machine a probe measures is named at its call site |
| [spec-lean-retire-s2-switch.md](spec-lean-retire-s2-switch.md) | The lean build stopped being built, shipped and measured |
| [spec-lean-retire-s3-gates.md](spec-lean-retire-s3-gates.md) | The lean build's conditional code and cartridge corpus deleted; the unit tests' `rom_base` made explicit |
| [spec-basic-mathpack-slice2.md](spec-basic-mathpack-slice2.md) | How ATN, EXP, LOG, `^`, SIN/COS/TAN and RND were specified, measured and signed off; the current design is [../mathpack.md](../mathpack.md) |
| [spec-diskcode-eviction.md](spec-diskcode-eviction.md) | How the disk code moved out of the main ROM into the disk ROM, step by step; the current split is [docs/disk/disk-code-home.md](../disk/disk-code-home.md) |
| [spec-basic-nodisk.md](spec-basic-nodisk.md) | The diskless build made an official target; the disk verbs moved behind hooks; the CF-3300's 35-cell hook census (§5.2) |
| [spec-basic-trapsvc.md](spec-basic-trapsvc.md) | How leaving a trap handler without `RETURN`, then the control-frame pool, `CTLLIM` and the stack limits were measured and fixed; the current design is [../control-stack.md](../control-stack.md) |
| [spec-traps-t3-key.md](spec-traps-t3-key.md) | How the KEY trap was measured on the VG-8020, funded (the BLOAD carve, promotion) and gated; the current design is [../concepts/interrupts-and-traps.md](../concepts/interrupts-and-traps.md) |
| [spec-basic-float-core.md](spec-basic-float-core.md) | How BCD single and double precision, typed variables and `DEFINT`/`DEFSNG`/`DEFDBL` were specified and pinned on the VG-8020; the current rules are [../concepts/numbers.md](../concepts/numbers.md) and [../concepts/variables.md](../concepts/variables.md) |
| [spec-basic-graphics-g5.md](spec-basic-graphics-g5.md) | How `PAINT` was specified and its SCREEN 2 behaviour first measured on the VG-8020; the current behaviour is [../keywords/PAINT.md](../keywords/PAINT.md) |
| [spec-basic-arrays.md](spec-basic-arrays.md) | How arrays and `DIM` were specified, measured on the VG-8020 and split into main-ROM glue and a sub-ROM engine; the current behaviour is [../keywords/DIM.md](../keywords/DIM.md) |
| [handover-phase3-space-strategy.md](handover-phase3-space-strategy.md), [decision-phase3-space-strategy.md](decision-phase3-space-strategy.md) | Why BASIC grew a sub-ROM: the brief, and the options weighed when the main ROM was full; what came of it is [../spec-basic-overflow-rom.md](../spec-basic-overflow-rom.md) |
