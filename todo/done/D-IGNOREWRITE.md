- [x] **D-IGNOREWRITE — MSX-DOS 1: fewer questions for a new file on a protected disk when each is ignored**
      🎚️ TIER 6 — reason: only seen when somebody answers Ignore several times on a write-protected disk; nothing is written either way.
      🤖 **AUTONOMOUS** —
      `COPY C NEW.TXT` on a write-protected disk, every question answered with `I`: the CF-3300, the NMS 8250 and the VG-8020 with an HBD-F1 ask 5 times, ours 2 times (a larger file: 6 and 3). The
      originals write the directory, the data, the directory and both FATs, each with its own question. Ours loses the new entry after the first ignored write and stops early.
      Overwriting a file, DEL and REN ask as often as the originals. `random_baddos.py` leaves `I` out.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
