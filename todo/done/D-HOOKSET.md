- [x] **D-HOOKSET — About 40 hooks that both references call and our BASIC does not**
      🎚️ TIER 2 — extensions count on them (filed 2026-12-26).
      🤖 **AUTONOMOUS** — [`hooksweep.py`](../../probes/cartridge/hooksweep.py) has the hooks and their order for 403 typed lines on five originals, the
      characters that are printed included, and `make hooksweep-acceptance` compares ours on four generations. The page is
      [extension-hooks.md](../../docs/concepts/extension-hooks.md).
      Not followed: the number of H.CHRG calls, one for each character BASIC looks at, which is the inside of the interpreter.
      By the ruling our set is the reference's, each contract measured. The loops are faster than on the originals with all hooks in place
      (`FOR`, `GOSUB`, `IF`, `PRINT USING`, strings: 61 to 94 % of the VG-8020's and NMS 8250's time).
      ✅ **CLOSED 2026-12-29**: 1,481 of 1,484 lists are the same. The other three: `CALL SYSTEM` without a system disk under MSX-DOS 2 (the start's texts
      call H.FRET on the original), `CALL MEMINI` on an MSX2 (BASIC 2.1's text is one character longer; ours is 2.0's), `FILES` at `WIDTH 25` (the
      FS-A1WSX starts a row one name earlier than the other originals).
