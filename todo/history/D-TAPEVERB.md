# D-TAPEVERB — history (moved verbatim from TODO.md on 2026-12-05)

<!-- TODO.md@12f23e9d:2371-2395 -->
⚡ **D-TAPEVERB (2026-09-15) — ONE OF THE SIX UNASKABLE VERBS IS NOW ASKED, AND
THE OTHER TWO TURN OUT TO NEED A DIFFERENT INSTRUMENT FOR A REASON THIS TREE
SHIPPED ITSELF THIS MORNING.**
🎯 D-NODISKDEN left `SAVE`/`BLOAD`/`BSAVE` out of the diskless denominator because
with no disk ROM a bare `SAVE"X"` is a **CASSETTE** save and waits on the tape
motor — it blocked the VG-8020 and poisoned nine later cases.
🟢 **THE BLANK-TAPE RIG UNBLOCKS THE DECK** (`cassetteplayer new <path>`, the same
prologue `NEEDS-BLANKTAPE:` uses) **and `BSAVE` is now measured on three sides and
AGREES**: VG-8020 runs, zerobas-NODISK runs, CF-3300 answers ERR 5. Controls green
(`FROG` → Syntax error, `FILES` → 5/70/5).
🔴 **BUT `SAVE` AND `BLOAD` ARE NOT A WINDOW PROBLEM, AND THREE WINDOWS PROVED
IT.** At `step=8` the reference read nothing; at 30 it reached `Ok`; at **60** it
still reached `Ok` and **never printed the fence**. That is not the capture
closing — **`SAVE` ENDS THE RUN**, which is exactly the behaviour **D-KWSAVEEND
shipped earlier the same day**, so a `PRINT` after it is unreachable BY
CONSTRUCTION. `BLOAD` against a tape with no matching file never returns either.
🎯 **SO THEIR READING MUST COME FROM THE TAPE, NOT FROM A MARKER PRINTED
AFTERWARDS** — `basic_probe_kwsweep.py`'s `NEEDS-BLANKTAPE:` rig already decodes
the recording, and that is the instrument these two need. The probe now carries
only what its shape can honestly measure, with the reason written where the two
missing cases used to be.
⚠️ **AND THE FIRST CUT WOULD HAVE CALLED IT A DIVERGENCE**: at `step=8` zerobas
read `<X>` for all three while the reference read nothing, which is the
`step`-window trap wearing a divergence's clothes for the second time today.
