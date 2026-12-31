- [ ] **D-ARABICMSX — What it takes to support Arabic MSX machines**
      🎚️ TIER 4 — an investigation for later (Joost 2026-12-29).
      🤖 **AUTONOMOUS** — the questions are answered; building waits for Joost's choices at the end.
      The answer is a page: [Arabic MSX machines](../../docs/concepts/arabic-msx.md), with the measurements in [arabicmsx_probe.out](../../evidence/arabicmsx_probe.out).
      In short: an Arabic MSX is a European MSX1 or MSX2 with one more ROM. A manual of 1987 lists all its statements, and the AX170 (1.01), the Bawareth and the AX370 (2.03) do what it says.
      Machines that start: AX170, AX230, Bawareth Perfect MSX1. The AX370 starts with the disk ROM file that is here, which is not the one openMSX's machine file names; its Arabic part does not depend on it.
      ROMs still missing, with the first file openMSX asks for (what comes after it in the list is not checked): AX350II `ax350ii_arabic.rom`; AX350IIF `ax350iif_basic-bios2.rom`; AX500 `ax500_basic-bios2.rom`;
        AX150 `ax-150_basic-bios.rom`; AX200 `ax200_basic-bios1.rom`. None is needed to begin. The AX350II would help most: a second MSX2, of another maker.
      Seen, but not in the record:
      - With a disk in the drive the AX170, the Bawareth and the AX370 start `AUTOEXEC.BAS` first, and show their menu when the program ends. The AX230 shows its menu first; the program starts after key 7.
      - `INPUT` after `CALL ARB1` switches to Arabic typing by itself (`$FCAC` becomes 255); after `CALL LATIN` it does not.
      - `CHR$(1)` with a second code puts the codes 1 to 31 on the screen on the AX170 and AX370, as on a European MSX. The signs themselves were not looked at.
      Clean-room trap: these machines send Arabic letters to the printer as pictures. Never show raw printer data of an original; the probe names only its kind. The same holds for `CALL HCOPY`, `CHCOPY` and `SPAINT`.
      A cartridge for these machines calls `$4010`, `$4013` and `$4016` (one value in, one out) in the slot at `$F91F`, another one `$4019`, `$401C` and `$401F` too. Ordinary originals stop at the first of these calls.
        Nothing published about these entries was found. Joost allowed calling them on an original, registers only (2026-12-31): one value in, and only the registers looked at after the return.
        Measured that way: `$4010` tells how a code joins, `$4016` gives a code's shape, `$4019` goes back. `$4013` is not clear, and `$401C` and `$401F` give 0 in A.
        Not used here: in trial runs the bytes that `$401C` and `$401F` send to the printer were counted, and the screen after `$401F` was looked at. That is more than the registers, so it needs Joost's yes first.
      Size: about that of the kanji text screen, by guess: a ROM of 16 KB, 150 to 200 letter shapes to draw ourselves, an editor that works in two directions. The steps are on the page.
      The choices for Joost:
      - Go on with it, and up to which step? Proposed: steps 1 and 2, for MSX1 and MSX2, without the built-in programs.
      - The slot: proposed 0-1, as on six of the nine machines. That makes slot 0 an expanded slot on our MSX1 and MSX2.
      - The memory for its state: proposed the published flags at `$FACC` and `$FCAD` first; anything else as its own question.
      - The entries `$401C` and `$401F`: may we also look at whether, and how many, bytes they send to the printer (never the bytes themselves)? The registers do not show what they do.
      - The sources: may the Sakhr manual, the Yamaha service manual, Al Alamiah's books and ECMA-114 go into [allowed-sources.md](../../docs/allowed-sources.md)?
