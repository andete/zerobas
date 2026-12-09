- [ ] **D-IFACEVALID — Validate the BASIC <-> disk BASIC interface once it is complete, beyond the screen**
      🎚️ TIER 6 — every edge (filed 2026-12-09 on Joost's "we need a short extra validation step").
      🤖 **AUTONOMOUS** — after D-FOREIGNCHAN's last hook and main driving the MS chain; before D-FOREIGNBASIC is called done.
      ❓ WHY: the foreignbasic rows compare screens. BSAVE agreed on all 39 rows while the reference's BSAVE fired
        H.NULO / H.GETP / H.NTFL and ours fired none ([`AE_pardtarget_ref.out`](../../scratchpad/AE_pardtarget_ref.out)),
        and a sentence saying the reference returned through H.PARD's own cell was written without a run and was
        false. The screen cannot see either.
      ➡️ Five checks, each one run, each one's output committed as evidence:
        1. **Claim census:** the hook cells this ROM claims after boot equal the reference's
           ([`AE_hookclaim.out`](../../scratchpad/AE_hookclaim.out)), no more and no fewer.
        2. **Hook-trace diff:** every foreignbasic row run under `xchanload.py --exits --slots` on both machines; the
           sequence of hooks fired, and per hook the exit registers a caller can use and the changed slot INDEXES,
           diffed. A difference is a DIFF row, as on the screen.
        3. **No private crossings:** every call from main into the disk ROM is a hook cell or a header entry ($4004
           STATEMENT, $4006 device, ...), and every call from the disk ROM into BASIC is a published entry through
           CALBAS; a grep plus a breakpoint run (page 1 in the disk ROM's slot, entered from anywhere but those).
        4. **The other direction:** zerobas BASIC with the reference disk interface (VG-8020 BASIC replaced, NMS 1200
           kept), the same rows. If the interface is the MS one, it runs.
        5. **Unrun claims:** every "the reference does X" in disk/docs and the disk sources cites an evidence file
           that shows X; one that does not is measured or deleted.
      🏁 DONE WHEN: all five ran, the differences are fixed or filed by name, and the evidence is committed.
