- [x] **D-DOS2CTRLRAM — With MSX-DOS 2, CTRL held at the start gives 21 bytes more on the originals, none on ours**
      🎚️ TIER 5 — reason: 21 bytes of memory with a key held at the start.
      🤖 **AUTONOMOUS** — `FRE(0)` without a key and with CTRL held: 25271 and 25292 on the FS-A1GT, 25335 and 25356 on the NMS 8250 with the MSX-DOS 2.20 cartridge; ours 25333 both times
      (turbo R, and an MSX2 with our MSX-DOS 2 ROM or with that cartridge). 21 bytes is the parameter block of the second drive. Seen with probes/start/startbeep_probe.py, which lists ours as known.
      ✅ **CLOSED 2027-01-02**: as a later disk ROM ours takes a parameter block for each drive letter, so one with CTRL held: 21 bytes more, as on the originals (probes/start/startbeep_probe.py, every row).
