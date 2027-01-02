- [x] **D-TAPINBLK — $72D4 past a block's end, and $72E9 with no tape**
      (Filed 2026-10-16.)
      🎚️ TIER 6 — no title known to need it.
      🤖 **AUTONOMOUS** — measure first.
      📏 evidence/basicint_tape_probe.out: reading 40 bytes from a one-file tape
      after one $72E9, the VG-8020 returns the 16-byte header, then `FF`, then the
      next block's bytes; zerobas raises 19 at the block's end (row `stop`). With
      no cassette the VG-8020's $72E9 waits (Ctrl-STOP ends it, row `break`);
      zerobas's raises 19 at once (row `notape`). Both are zerobas's own TAPION /
      TAPIN (tape/tape.asm@b9fe47e1a) against the reference's: whether its TAPIN rides over
      a leader, and how long its TAPION waits on silence (cassette.md already
      lists the silence case as not compared).
      📍 **2026-12-21 (tape layer retired, Joost):** tape/tape.asm is gone; the cassette BIOS is C-BIOS's
        (cbios/src/tape.asm, the routines C-BIOS took over from zerobas). A fix lands there, in zerobas's C-BIOS copy.
      ✅ **CLOSED 2027-01-02**: measured again with the cassette calls of C-BIOS, and no difference is left: `$72D4` goes on into the next block with the same 40 bytes as the VG-8020, and without a tape `$72E9` waits on both ([tapeend_probe.out](../../evidence/tapeend_probe.out)).
