- [ ] **D-KANJIFONT — A kanji font ROM of our own, built from a public-domain font**
      🎚️ TIER 4 — Japanese MSX2+ and turbo R games show blocks where their letters belong.
      🤖 **AUTONOMOUS** — Joost 2026-12-23: a kanji font based on a public-domain one "would be great as well", beside CALSLT, before a C-BIOS release.
      WHAT: a 16x16 font ROM, 128 KB for JIS level 1 and 128 KB for level 2, laid out as the hardware at ports $D8-$DB reads it, and the
        C-BIOS MSX2+ JP and turbo R machines with it. KNJPRT draws already.
      CANDIDATES (web search 2026-12-23): Shinonome 16 (NetBSD, Gentoo and FreshPorts list it as public domain; the /efont/ project) and
        Jiskan16 (X.Org's font-jis-misc; Debian calls the JIS X 0213 fonts of the same family public domain).
      FIRST: read the licence text in the original archive itself, not a packager's word, and keep a copy beside the font.
      THEN: a converter from the BDF file to the ROM, in tools/; the characters the BDF lacks stay blank; the layout is checked with
        our own test font (evidence/xknj2.py), never by reading a reference font ROM.
      ACCEPTANCE: KNJPRT shows the right character for a sample of codes from both levels; Illusion City's sound menu shows letters.
