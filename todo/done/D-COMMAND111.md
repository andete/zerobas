- [x] **D-COMMAND111 — Run the MSX-DOS session suites with COMMAND.COM 1.11 too, beside 1.08**
      🎚️ TIER 2 — coverage: 1.11 is what MSX2 machines, external drives and the companion DOS project use.
      🤖 **AUTONOMOUS** — the suites already take the boot disk as an argument; record both versions' answers.
      (Filed 2026-12-19 from the companion DOS project's note that its reference moves to 1.11, Joost's decision.)

      📍 **THE DISK:** ~/Documents/msx/msx/disks/msxdos103-cmd111tp.dsk (local only, like test.dsk; never in the
        repo): 360 KB, MSXDOS.SYS 1.03 (SHA-1 61cd9b4a..., the same file as test.dsk's) and Tim Paterson's
        COMMAND.COM 1.11 (SHA-1 af5f2ef3..., 6656 bytes; not Hal-F's 22f57add..., which Philips shipped).
      📏 **WHAT 1.11 DOES DIFFERENTLY (the companion project's measurements, CF-3300 / VG-8020 + HBD-F1 /
        NMS 8250 / 8255):** COPY onto itself refused; a single-file COPY keeps the source's date; 0-byte files
        copied; DATE's bare Enter after "Invalid date" ends it; MODE 80 on MSX2; at the prompt no 0Eh before
        19h. Corrected 12-20: the three 06h calls are console OUTPUT
        (ESC y 5, cursor on) before a .COM starts, none before a .BAT; ESC x 5 after a (re)start. A command typed
        WITH an extension (NAME.COM, NAME.BAT) is "Bad command or file name" in 1.11 with no search (NAME. still
        runs): any suite script that types NAME.COM must drop the extension. More prompt-text changes in its
        run cmd111_ext.out and its 12-20 note (blank line only after output, no CR LF after "Bad command",
        PAUSE reads with 08h, DIR writes ESC A after a wrapped row).
      ➡️ **TO DO:** the dossession, ctlout, dosdrvbx and fmtdos suites with this disk on the CF-3300 and ours
        (one parameter: the boot disk), compared as with 1.08; the 06h cursor writes and DIR's ESC A are console code the 1.08
        sessions never reach. A 360 KB single-sided disk is new for those suites too.
      ✅ **DONE (2026-12-20, evidence/COMMAND111_run.out@a5bdd1314, `make command111-acceptance`):** dossession 31/31, ctlout and
        dosdrvbx every row SAME, fmtdos 3/3 (choices 1 and 3, the formats this 360 KB medium is), all on the CF-3300
        and ours with COMMAND 1.11. Both boot "COMMAND version 1.11"; the date line's order is the ruled EU one.
        dosdrvbx now reads a listing by DIR's summary, not by a file on test.dsk, and takes the session's disk.
      🔎 Choice 4 (2 sides, 80 tracks) on this single-sided image: the CF-3300 says "Disk error", ours "Format
        complete" -> D-FMTSS.
