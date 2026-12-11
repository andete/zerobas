# X-SEVEN-FILED-PROBES-PRINT-DIVERGENCES-AND — history (moved verbatim from TODO.md on 2026-12-05)

<!-- TODO.md@12f23e9d:1321-1420 -->
🟢 **`LSET`/`RSET` ARE EACH OTHER'S CONTROL.** Both read the FIRST byte of the
fielded buffer: left-justified it is the data, right-justified it is a pad space.
The same program with the other verb answers the other value, so neither row is
scoring merely "not a stub".
🔍 **A SUBJECT AUDIT OVER THE WHOLE SWEEP CAME BACK CLEAN.** Eighteen rows name
more than one keyword in their crunch body and declare no `SUBJECT:`; every one is
a verb plus a MODIFIER (`STEP`, `TO`, `FOR`, `ON`) or a composite `stmt_subject`
already resolves, and the three genuine mis-attributions were all the
`wrapper(inner)` shape — `a=asc(mki$(...))` and friends — which are now tagged.
⚠️ **`STICK`, `STRIG` and `PDL` ARE DELIBERATELY NOT AWARDED** *(by THESE rows; the
joystick forms of STICK and STRIG have real-stick rows since D-RIGFW, 2026-09-26)*. Their rows read 0,
which is the correct answer with nothing plugged in **and also exactly what a stub
returns** — a reading that cannot fail. `input-devices-acceptance` exercises them
properly; the kwsweep denominator cannot, and a bar met by an unfailable row would
be worse than no bar.
      🔴 **CORRECTION 2026-09-17 (D-STICKSAMPLE) — D-HOLDROW'S FRAMING WAS WRONG
      AND THE TREE ALREADY HAD THE ANSWER.** It reported *"`STICK(0)` does not
      read what the injection drives"* as a localised blocker. It does read it:
      polled instead of sampled once, `STICK(0)` reads **1** with cursor-UP held
      and `STRIG(0)` reads **-1** with SPACE held, on BOTH machines, with silent
      negative controls ([`sticksample_probe.py`](https://github.com/andete/zerobas/blob/8525679eaf65/scratchpad/sticksample_probe.py)).
      🎯 **AND THE SHIPPING ROWS HAVE DONE EXACTLY THAT SINCE D-KWPLUG**:
      `stick_hold` reads `[2d 1 ]` and `strig_hold` reads `[1w-1 ]`, both
      SUPPORTED, both `NEEDS-HOLD:` with a poll — and `stick_hold`'s own note says
      why (*"`stick` below reads the idle 0 a stub also returns. This one holds the
      CURSOR-UP key … and reads the direction CODE"*). My probes sampled ONCE,
      immediately after `RUN`, which misses a press the poll catches. **The
      instrument was never broken; my probe was written worse than the row that
      already existed**, and three ticks went into it
      [[a-justification-parenthesis-is-an-unrun-claim]].
      ✅ **SO THE `cursor-keys` AND `space-bar` FORMS ARE ALREADY COVERED**, and
      the gap is EXACTLY the two the tier table names: `STICK`'s
      **`joystick-port`** and `STRIG`'s **`joystick-trigger`** (plus `PAD`'s
      **`switch`**). Those need a joystick that can be DRIVEN, which is what
      D-JOYPLUG measured and is the only part of this item still open.
      ⛔ **DO NOT INVESTIGATE `STICK`'s SAMPLING SOURCE** — that was D-HOLDROW's
      filed next step and it is withdrawn: `ev_ff_stick` calls `GTSTCK` and works.
      The next step is driving a PLUGGED device, nothing else.
      ⚠️ *(superseded by the correction above — kept because its INKEY$ rows are
      still the proof that the hold reaches row 8:)*
      ✅ **LOCALISED 2026-09-17 (D-HOLDROW,
      [`holdrow_probe.py`](https://github.com/andete/zerobas/blob/8525679eaf65/scratchpad/holdrow_probe.py)) — THE HOLD RIG
      WORKS AND ROW 8 IS REACHED. `STICK(0)` DOES NOT READ WHAT THE INJECTION
      DRIVES.** One change at a time from a known-good hold, both machines
      identical:
      | case | held | reading |
      |---|---|---|
      | `INKEY$` | row 8 bit `$20` (UP) | **30** — the up-arrow code |
      | `INKEY$` | row 8 bit `$01` (SPACE) | **32** — space |
      | `INKEY$` | nothing | none |
      | **`STICK(0)`** | row 8 bit `$20` | **0** |
      So the press lands, row 8 is the right row, bit 5 is the right bit, and the
      negative control is silent — but `STICK(0)`, which on a real MSX reads the
      cursor keys, sees none of it. **On the VG-8020 too**, so this is not a
      zerobas defect: it is the injection reaching the keyboard DECODER (which
      fills the buffer `INKEY$` reads) and not whatever `STICK` samples.
      🎯 **THAT IS THE WHOLE VALUE OF THIS TICK**: the blocker was "the rig reads
      flat" and is now "`STICK`'s SOURCE is not driven by `keymatrixdown`". The
      next person looks at what `STICK` samples, not at the hold — three cuts were
      spent on the hold and it was never the problem.
      ⚠️ **ONE CASE IS NOT A FAULT AND MUST NOT BE READ AS ONE**: the F1 hold
      (row 6 bit `$20`), included as the known-good control, came back
      `<no reading>` — F1's macro AUTO-REPEATS for as long as the key is held and
      floods the screen, which is exactly why the shipping `keykw_b` row disarms
      with `KEY 1,""` first. The three rows above make it redundant.
      🔬 **RE-VERIFIED 2026-09-17 (D-JOYPLUG,
      [`joyplug_probe.py`](https://github.com/andete/zerobas/blob/8525679eaf65/scratchpad/joyplug_probe.py)) — THE BLOCKER
      IS REAL AND ITS STATED REASON IS STALE.** Three things measured:
      * ✅ **`plug joyporta msxjoystick1` SUCCEEDS.** The pluggable exists in
        openMSX 21.0 and the prologue does not error, so *"no joystick pluggable
        in this openMSX"* is false. The plumbing to ask for one exists here too:
        `basic_probe_kwsweep.py` already has a `NEEDS-PLUG:` rig (`_plug_of`).
      * ⚠️ **PLUGGED CHANGES NOTHING**: `STICK(1)` and `STRIG(1)` read 0 plugged
        and 0 unplugged, on both machines. That row awards nothing by design — 0
        is also what nothing-plugged and what a stub return — it is here to show
        the plug did not BREAK the reads.
      * 🔴 **AND THE KEY MATRIX DOES NOT DRIVE `STICK(0)` — ON EITHER MACHINE.**
        `STICK(0)` is the KEYBOARD direction pad and needs no joystick at all, so
        arrow-UP held (row 8, bit `$20`) should read 1. It reads **0 on the
        VG-8020 as well as here.** So the instrument cannot currently move ANY
        `STICK`, and Joost's *"if needed create a testing pluggable device"* is
        still the route: what is missing is not a device to plug but a way to
        DRIVE one.
      🎯 **WHAT THAT LAST ROW COST, AND WHY THE REFERENCE COLUMN WAS WORTH IT.**
      With zerobas alone the same 0 looked like OUR `STICK(0)` being a stub — a
      TIER 1 defect reachable with no device at all, which is what I went looking
      for. The reference reading 0 too is what refuted it: an agreement on a value
      the CONTROL was supposed to move is a broken instrument, not a finding
      [[a-case-that-agrees-can-agree-for-the-wrong-reason]].
      ⚠️ **THREE CUTS, THREE DIFFERENT FAULTS, EACH CAUGHT BY THE CONTROL**: the
      first passed `holds` on DIRECT-mode cases, and the press is scheduled at the
      RUN SLOT which a direct case does not have; the second fixed that and still
      read flat; the third added the reference and showed the flatness is the rig,
      not the tree. The `(row, mask)` SHAPE was right throughout — `_hold_of`
      builds exactly the same 2-tuple — so the remaining suspect is the TIMING or
      the matrix row, and neither is worth another blind cut.
      📌 **NEXT STEP IS NOT ANOTHER CUT AT THIS PROBE**: take a row that is KNOWN
      to work (the `onkey` rows hold row 6 bit `$20` and score SUPPORTED) and
      change ONE thing at a time towards a `STICK(0)` read. That separates timing
      from matrix row in one run instead of guessing at both.
