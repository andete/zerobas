- [x] **D-DOS2EXTRASWAP — MSX-DOS 2 with one drive: now and then one swap of the disks more than 2.20**
      🎚️ TIER 6 — reason: the results are the same; the user changes the disks once more, in about one random program of 250.
      🤖 **AUTONOMOUS** — find out which buffer 2.20 gives up, by the sectors it asks the driver for.
      📏 2027-01-01, `random_baddisk.py --hunt 244-244 220s`: a file on B: is open and has been written to, then `DSKF(1)`. 2.20 asks for A: once. Ours asks
      for A:, then for B:, then for A: again. Probably a changed buffer of B: has to make room while A:'s FAT is read; not traced yet.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
