- [x] **D-RENMANY — renaming with a wildcard writes the directory sector once per file in a small directory**
      🎚️ TIER 6 — reason: only with 16 files or fewer on the disk; `REN N? M?` on a write-protected disk asks Abort, Retry, Ignore for every file, the originals once
      🤖 **AUTONOMOUS** —
      With more than one directory sector the originals write for every file too: the search for the new name reads the other sectors in between. So they hold a changed sector back until another one
      is read, or the call ends (`fren_wild`, disk/kernel-wrblk.asm). Measured on the CF-3300, the HBD-F1, the NMS 8250 and the HB-F700P with 12 and with 28 files.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
