- [x] **D-LINEPTR — GOTO and GOSUB search for their line every time; the reference searches once**
      🎚️ TIER 1 — speed of ordinary programs (the charter), found while timing the program flow rewrite (filed 2026-12-23).
      🤖 **AUTONOMOUS** — a measured design to match; BASIC is picked up again (Joost 2026-12-23).
      MEASURED ([`flowspeed_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/flowspeed_probe.py), ticks): 300 times GOSUB over 32 lines, VG-8020 22, ours 45; next to each
      other (400 times) 29 and 35. The reference's time does not grow with the distance, ours does, so a long program with its
      subroutines at the end suffers most. READ after RESTORE is behind too (89 and 122).
      HOW THE REFERENCE DOES IT ([`lineptr_probe.out`](../../evidence/lineptr_probe.out)): the first time a jump runs, the number in the program text,
      `0E 14 00` for 20, becomes the address of the byte before the line, `0D 09 80`. LIST, `A=1` and CLEAR leave it so; adding a
      line turns them all back into numbers.
      WHICH ONES, AND WHEN BACK ([`lineptr2_probe.out`](../../evidence/lineptr2_probe.out), 38 programs on the VG-8020): only a jump that is taken:
        GOTO, GOSUB, THEN / ELSE with a number, RETURN n, RESUME n, RUN n in a program, a typed GOTO's way through it; of an ON list only the
        entry used. RESTORE, ON ERROR / STOP / KEY / INTERVAL, ERL=, LIST n and a line that is not there stay numbers. Adding or
        removing a line, DELETE and RENUM turn all of them back; typing the number of a line that is not there, LIST, CLEAR, DIM,
        STOP, CONT and an error do not.
      TO DO: every jump goes through `goto_find` now, and everything that reads program text takes both forms already (`lref_bc`,
        `tok_skip`, LIST). Left: write the address when a jump is taken, use it without a search, and turn all back in front of
        each change of the program.
      SAVE ([`lineptr3_probe.out`](../../evidence/lineptr3_probe.out), CF-3300): turns all back first, so a file holds numbers. $F6A9 (PTRFLG) is
        $0D while the program holds addresses, else 0. That byte is free here since D-READNUM; using it waits for Joost's yes (asked 2026-12-23).
      🔨 **FIXED -- CLOSED (2026-12-23)**: `jump_line` (basic/interp.asm) writes the address and uses it; `lines_to_numbers`
        (sub/lineedit.asm) turns all back. Joost approved $F6A9 on 2026-12-23. Now ([`flowspeed_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/flowspeed_run.out)):
        GOSUB far 25 (VG-8020 22), GOSUB 33 (29), GOTO 85 (111), GOTO far 69 (96), ON GOSUB 32 (34).
        SAVE to disk as the CF-3300 ([`lineptr3_ours.out`](../../evidence/lineptr3_ours.out)). Suite `jumpaddr-acceptance`.
        Found on the way and fixed: the error for a typed line number that is not there named the last line that ran, in ERL too.
