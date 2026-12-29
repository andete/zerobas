- [ ] **D-HOOKSET — About 40 hooks that both references call and our BASIC does not**
      🎚️ TIER 2 — extensions count on them (filed 2026-12-26).
      🤖 **AUTONOMOUS** — what is left is what the line editor and the prompt print. [`hooksweep.py`](../../evidence/hooksweep.py) has the hooks and their
      order for 371 typed lines on five originals, and `make hooksweep-acceptance` compares ours on four generations: 1,142 lists, all the same but
      `CALL SYSTEM` without a system disk under MSX-DOS 2 (the start's texts call H.FRET there). The page is [extension-hooks.md](../../docs/concepts/extension-hooks.md).
      Left (measured 2026-12-29 on the VG-8020 and the NMS 8250):
      the line editor prints each character through $0018, so H.OUTD and H.ISFL see it; a TAB as spaces, one by one; after Return `ESC Y` with the
      line's last row, LF and CR. Ours calls CHPUT. The `Ok` of an MSX2 and the two CLS of its WIDTH go past H.OUTD too, and so does the character
      behind AUTO's number.
      H.ISFL alone, the question "is it a file": before a direct statement runs, before a line is typed, in the new line after a text, before a number,
      a comma and TAB( in PRINT, and at each line of LIST.
      Not followed: the number of H.CHRG calls, one for each character BASIC looks at, which is the inside of the interpreter.
      By the ruling our set is the reference's, each contract measured. The loops are faster than on the originals with all hooks in place
      (`FOR`, `GOSUB`, `IF`, `PRINT USING`, strings: 61 to 94 % of the VG-8020's and NMS 8250's time).
