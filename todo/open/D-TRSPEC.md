- [ ] **D-TRSPEC — Specification pages for the BIOS calls of the turbo R: the last small questions**
      🎚️ TIER 1 — the calls' pages are part of the product.
      🤖 **AUTONOMOUS** — The [four pages](../../docs/turbor/index.md) are measured on the FS-A1GT and the FS-A1ST and were read twice by a reader who knew only them (the second time on 2026-12-30: 20 findings, answered by [turbor_calls_probe.out](../../evidence/turbor_calls_probe.out) and in the text). All other calls were measured again on the turbo R: [remeasured.md](../../docs/turbor/remeasured.md).
      A third reading (2026-12-30) had no findings on `GETCPU` and nine others, below.
      Left: those, then a reading without findings, and the pages are final. Not known, and named on the pages: how `PCMREC` rounds its input, its compression into video memory, a recording over 16 KB in `SCREEN 0`, 2 and 3.
      Third reading, to answer: (1) `CHGCPU`: "lay a frame each time" against "a processor stopped by its own `OUT` goes on behind it"; a frame before the second switch back: is it used? the same for `PCMPLY` / `PCMREC` from the Z80.
      (2) index and remeasured: on which processor were the other calls measured? (3) `H.MDTM`: must the handler acknowledge the timer (port `$EA`); both hooks when both are pending; may A change?
      (4) `PCMREC`'s speeds: three lines disagree on whether the recording rate is openMSX's. (5) STOP while it waits for a threshold. (6) is `R#14` kept after a VRAM transfer? (7) interrupts off during the call: the
      cases ran with the VDP interrupt off; compare `JIFFY`. (8) interrupts after a refused speed. (9) D and E after STOP in video memory. (10) text: the start-up exceptions in one place.
