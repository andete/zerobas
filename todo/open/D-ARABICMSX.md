- [ ] **D-ARABICMSX — What it takes to support Arabic MSX machines**
      🎚️ TIER 4 — an investigation for later (Joost 2026-12-29).
      🤖 **AUTONOMOUS** — find out first, build nothing. The questions:
      - Which machines there are, of which generation, and which of them openMSX has.
      - What they add to an MSX: character set, keyboard, text from right to left, extra ROMs and their slots, extra BASIC statements, BIOS entries and hooks.
      - What a program sees of it: the version bytes, the screen, the printer, the codes a key gives.
      - What of that is published (manuals, the MSX wiki) and what has to be measured, by the clean-room rules.
      - What C-BIOS has for it (country is a build choice beside generation: character set, keyboard), and what a build for it needs: ROM room, letter
        shapes with a free licence, a machine file.
      - A program for these machines calls `$4010`, `$4013` and `$4016` (one value in, one out) in the slot at `$F91F`, the slot of the character set.
        Ordinary MSX originals stop dead at the first of these calls.
      The outcome is a short page with the size of the work and a proposal for Joost.
      Another one, seen 2026-12-29: a cartridge calls `$4019`, `$401C` and `$401F` in the slot at `$F91F` too, and stops with an error on the VG-8020 as well.
