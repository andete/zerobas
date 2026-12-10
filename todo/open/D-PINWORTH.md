- [ ] **D-PINWORTH — Are the disk ROM's unofficial pins worth their placement cost?**
      🎚️ OTHER — a question for Joost, raised 2026-12-10 while writing disk/docs/fixed/5C11.md: "keeping this pin
        around [is it] worth the hassle for one program misbehavior".
      🔭 **SCOUT-THEN-ASK** — step 1 is a measurement; the ruling (step 2) is Joost's, and nothing in the ROM changes before it.
      Some pins are addresses no documentation names, kept only because a program calls them ($5C11: ROBOCOP.DSK's
      boot code CALSLTs it; a bare `ret` there). Each costs little code but fixes where the code around it sits
      (`ds $XXXX - $`), so it splits the disk ROM's free space; today's free space is 0 B in runs of 16 B or more.
      ➡️ 1. Count the callers: run the disk corpus on the CF-3300 and record every CALSLT / call into the disk ROM's
           slot at an address that is not a documented entry (the caller's side only: registers, stack, slot state).
           Per address: which programs, what breaks without it.
         2. List each such pin with its callers and the room freeing it would give, for Joost to rule on keeping,
           moving behind a cheaper stub, or dropping.
