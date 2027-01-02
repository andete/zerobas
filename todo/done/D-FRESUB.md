- [x] **D-FRESUB — `FRE(0)` inside `VPOKE`'s or `COLOR`'s argument is 34 bytes lower than on an MSX2**
      🎚️ TIER 6 — nobody writes this (filed 2026-12-26).
      🤖 **AUTONOMOUS** — [`frestack_probe.py`](../../probes/basic/frestack_probe.py) on zerobas_MSX2_EU: 30 for the NMS 8250's -4, 36 for its 2.
      From MSX2 on both statements run in the sub-ROM, which reads the arguments through the main ROM: the inter-slot call is on the stack.
      The reference works its arguments out before it calls the sub-ROM. `VPOKE` would be simple (two arguments); `COLOR` has many forms.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
