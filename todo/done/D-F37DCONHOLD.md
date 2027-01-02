- [x] **D-F37DCONHOLD — CONST through $F37D leaves the key in the BIOS buffer; references hold it in the DOS**
      ➕ 2026-11-22: since D-F37DCONIN, R-BC-RAW and R-BC-ECHO fail through this alone (the screen shows CONIN's
      echo of the waiting 'A' where the references echoed the held 'X'; evidence/AE_speclive_conin.out@a5bdd1314).
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/CONIN.md R-BC-CONST / R-BC-HOLD (evidence/XBCON1_run1.out, run2.out XN 1 .. 3):
      on both references CONST answers $FF and takes the waiting key out of the BIOS buffer into a hold that the next
      input call returns first; CONIN's echo takes a waiting key into it too, so DIRIO E $FF returns a key with the
      BIOS buffer empty. zerobas's CONST answers $FF and leaves the key; its DIRIO answers 0 there. A program that
      clears the BIOS buffer (KILBUF) after CONST loses the key on zerobas only. Round 2 (R-BC-HOLD2,
      evidence/XBCON2_run1.out, run2.out XN2 1 .. 18): the hold is one place, taken by CONST one key at a time and
      by ANY console output (CONOUT too), and served first by every input call. disk/ (the $F37D console input).
      ➕ 2026-12-18: the hold is served by the disk ROM's $5454 entry too, for a direct caller: in the earlier build of
      [`dirio54.asm`](../../probes/disk/dirio54.asm), BDOS output took a waiting "W" into the hold and a direct $5454
      E = $FF call then returned "W" with the BIOS buffer still holding "XY" (both references;
      [`DIRIO54_run.out`](../../evidence/DIRIO54_run.out), the last section). So the hold lives with the disk ROM's
      console code, not in MSXDOS.SYS. Ours has no hold, so ours returns "X" there; the gated rows keep the buffer
      empty during BDOS output so they compare $5454 alone.
      📏 **WHERE THE HOLD LIVES (2026-12-18, [HOLDCELL_run.out](../../evidence/HOLDCELL_run.out), probes/disk/holdcell.asm):**
        on the CF-3300 CONST moves the key from the BIOS buffer to $F337 and sets $F336 = $FF; DIRIO answers the
        held key and clears $F336. Both bytes are unused in zerobas (docs/ram-atlas.md: no zerobas reader or
        writer), so the hold can sit at the CF-3300's own place -- a RAM-placement decision (Joost's).
      ✅ **DONE 2026-12-18** (Joost approved $F336 / $F337 the same day): CONST takes a waiting key out of the BIOS
        buffer into the hold (HOLD_F / HOLD_K); every input call ($01, $06 E = $FF, $07, $08, $0A and $5454 E = $FF)
        serves the held key first; any console output takes a waiting key into an empty hold (co_ctl, every host),
        and MSX-DOS's ^C / ^S check during output reads the held key. INIT clears the hold. docs/bdos/CONIN.md:
        R-BC-CONST, -HOLD, -RAW, -ECHO, -HOLD2, -HOLD3 now hold on zerobas (only R-BC-WORK, D-F37DREGS, left).
        Suites green: unit 111/111, dosctl, ctlout, dossession, bdos, strout, bufinctl, dosbasic, diskbasic, dosmode,
        dosdate, copy, bdosf37d, input, dosdrvbx, catcopy, p1dta, wrblkalt, dskio.

