- [ ] **D-SFIRSTDRIVE — SFIRST's DTA entry names the default drive, not the FCB's, so `B>A:TINY` asks for drive B:**
      (Reported 2026-12-16, from a replay of Microsoft's MSXDOS.SYS / COMMAND.COM on C-BIOS 0.34's disk machine with
      our disk ROM.)
      🎚️ TIER 1 — running a program from the other drive letter on a one-drive machine is a happy path: Microsoft's
      COMMAND.COM runs a program by FOPENing the DTA entry SFIRST left, so here "B>A:TINY" asks "Insert diskette for
      drive B:" and opens B:TINY.COM; the four reference machines ask nothing.
      🤖 **AUTONOMOUS** — black-box rows, as reported: one drive, B> current, SFIRST ($11) with an FCB whose drive
      byte is 1 (A): the DTA's first byte is 1 on the CF-3300, 2 (B) here. With A> current both give 1.
      Repro, a 59-byte .COM (SETDTA past itself, SFIRST "A:SF.COM", print A+'0' and the DTA's first byte +'0'):
      hex 1148010e1acd05001123010e11cd0500c6305f0e02cd05003a4801c6305f0e02c30500015346202020202020434f4d
      then 25 zero bytes. `SF` -> "01" on both; `B:` then `A:SF` -> CF-3300 "01"; zerobas asks for B, then A (SF's
      own search), and prints "02".
      ➡️ When picked up: measure SNEXT and a drive byte of 2 with A> current too, then make SFIRST / SNEXT write the
      FCB's drive (or the default when it is 0) into the DTA entry.
