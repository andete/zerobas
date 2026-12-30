- [ ] **D-CTRLTOP — with CTRL held at the start, the disk ROM's `$F34B` stays `$DD0E`**
      🎚️ TIER 1 — happy path: a collection disk with a menu of games does not start.
      🤖 **AUTONOMOUS** — A third-party start program wants the high byte of `$F34B` to be `$E0` or more, and says "hold down the [CTRL] key" otherwise. On the NMS 8250 it starts when CTRL is held. On ours `$F34B` holds `$DD0E` with and without CTRL, though `HIMEM` goes from `$DE77` to `$E48D`; the same distance gives `$E324`.
      `$F34B` (`CLAIM_D`) is also what `$4030` hands to MSX-DOS. First measure under MSX-DOS, with CTRL held, where a program's memory ends (the word at `$0006`), on the originals and on ours.
      Then hold CTRL, start three such disks and compare; two of their games do `CLEAR 200,&HF380` ([D-CLEARHIGH](../done/D-CLEARHIGH.md)).
