- [ ] **D-LINEPTR — GOTO and GOSUB search for their line every time; the reference searches once**
      🎚️ TIER 1 — speed of ordinary programs (the charter), found while timing the program flow rewrite (filed 2026-12-23).
      🤖 **AUTONOMOUS** — part of the loader BASIC's program flow (D-LOADERBASIC).
      MEASURED ([`flowspeed_probe.py`](../../evidence/flowspeed_probe.py), ticks): 300 times GOSUB over 32 lines, VG-8020 22, ours 46; next to each
      other (400 times) 29 and 37. The reference's time does not grow with the distance, ours does, so a long program with its
      subroutines at the end suffers most. READ after RESTORE is behind too (89 and 123).
      HOW THE REFERENCE DOES IT ([`lineptr_probe.out`](../../evidence/lineptr_probe.out)): the first time a jump runs, the number in the program text,
      `0E 14 00` for 20, becomes the address of the byte before the line, `0D 09 80`. LIST, `A=1` and CLEAR leave it so; adding a
      line turns them all back into numbers.
      TO DO: the same. Everything that reads program text must know $0D: LIST, SAVE, the editor, RENUM, DELETE, MERGE, RESTORE, ON, RESUME,
      ERL's comparison; and everything that moves or stores the program must turn them back first. Measure first which statements the
      reference turns into addresses, and when it turns them back.
