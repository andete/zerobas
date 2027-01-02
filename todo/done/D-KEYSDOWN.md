- [x] **D-KEYSDOWN — $0D89 in the main BIOS: Nextor calls it and hung**
      🎚️ TIER 2 — reason: a machine with a Nextor disk interface does not start.
      🤖 **AUTONOMOUS** — reported as https://github.com/cbios/cbios/issues/28. Nextor's start calls $0D89 with A = $40 and B = 7, and takes the character with CHGET.
      On ours that address was in the middle of other code. On six originals it handles the keys of a row, A, as if they were just pressed; B = 11 minus the row; BC, DE
      and HL are kept.
      ✅ **CLOSED 2027-01-01**: `keys_down` (cbios/src/main.asm) stands at $0D89 in every main ROM, and the key scan uses it too. 550 calls on each of five generations and countries are as
      the originals (probes/bios/keysdown_probe.py). Nextor 2.1.1 (Sunrise IDE, in openMSX)
      starts on our MSX1 with 512 KB, MSX2, MSX2+ and turbo R as on the NMS 8250 and the FS-A1GT: the DOS prompt, files, a directory, `BASIC` and `FILES`. With the version in
      C-BIOS 0.39 the screen stays blank on MSX1 and MSX2, and on MSX2+ and turbo R BASIC starts without Nextor.
