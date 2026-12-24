- [ ] **D-BASICPAR — BASIC at the reference's size, in the reference's places, on MSX1, MSX2, MSX2+ and turbo R**
      🎚️ TIER 2 — Joost's direction since 2026-12-24.
      🤖 **AUTONOMOUS** — in the order of docs/basic-placement.md, agreed 2026-12-24.
      🧭 **JOOST 2026-12-24**: "bring BASIC up to par with the reference, also size wise", with the four generations "together now so we can make proper
        choices for placement and size". A lead in speed over the reference may go for room; never slower than the reference.
      ✅ **MEASURED 2026-12-24**: where the references run each statement and how long it takes (evidence/basic_where_probe.py and .out, eight machines),
        and what each part of ours takes (evidence/basic_sizes.py and .out). About 46,600 bytes today, 21,300 is the room on MSX1.
      ✅ **STEP 1, PREPARED 2026-12-24**: cbios/ follows C-BIOS 0.36; the BASIC assembles into its MSX2 and MSX2+ main ROMs, every fixed address in
        place (BASIC_ORG per generation).
      ➡️ Next: our sub-ROM's slot on MSX2, the logo ROM with the banner, the test machine, and the BASIC probes on it. The turbo R's BIOS is about
        700 bytes longer before BASIC and keeps `slot0_page1` in page 1.
