- [ ] **D-PCMRECRATE — At what rate does a real turbo R's PCMREC sample?**
      🎚️ TIER 5 — our recording already sounds right; this decides whether it also matches the machine.
      ⛔ **BLOCKED** — needs a real turbo R; Joost 2026-12-22 knows people with one, not reachable for a few months.
      📏 The FS-A1GT and FS-A1ST under openMSX record at 111.6 / 95.6 / 111.3 / 63.5 µs a sample for rate codes 0-3, PCMPLY plays at
        63.7 / 127.4 / 191.1 / 254.8 ([PCMREC](../../docs/turbor/main/PCMREC.md)). Ours records at PCMPLY's rates.
      🔬 In openMSX a write to port $A4 sets the counter read there back to 0, its tick running on (our own test, 2026-12-22). A
        recording writes $A4 eight times a sample, so a wait on that counter would lose ticks. Whether the real chip clears it, and
        whether the BIOS waits on it, is not known: a suspicion of an openMSX bug, not a finding.
      ➡️ The test, own code, on the real machine: (1) does a write to $A4 clear the counter, playing (port $A5 = $03) and recording
        ($A5 = $0C); (2) the time PCMREC takes for 8192 samples at each rate code, by the system timer (port $E6). Results on screen.
        If they differ from openMSX: a bug report there; if they are openMSX's: ask Joost whether ours follows.
