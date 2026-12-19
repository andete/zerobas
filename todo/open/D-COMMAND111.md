- [ ] **D-COMMAND111 — Run the MSX-DOS session suites with COMMAND.COM 1.11 too, beside 1.08**
      🎚️ TIER 2 — coverage: 1.11 is what MSX2 machines, external drives and the companion DOS project use.
      🤖 **AUTONOMOUS** — the suites already take the boot disk as an argument; record both versions' answers.
      (Filed 2026-12-19 from the companion DOS project's note that its reference moves to 1.11, Joost's decision.)

      📍 **THE DISK:** ~/Documents/msx/msx/disks/msxdos103-cmd111tp.dsk (local only, like test.dsk; never in the
        repo): 360 KB, MSXDOS.SYS 1.03 (SHA-1 61cd9b4a..., the same file as test.dsk's) and Tim Paterson's
        COMMAND.COM 1.11 (SHA-1 af5f2ef3..., 6656 bytes; not Hal-F's 22f57add..., which Philips shipped).
      📏 **WHAT 1.11 DOES DIFFERENTLY (the companion project's measurements, CF-3300 / VG-8020 + HBD-F1 /
        NMS 8250 / 8255):** COPY onto itself refused; a single-file COPY keeps the source's date; 0-byte files
        copied; DATE's bare Enter after "Invalid date" ends it; MODE 80 on MSX2; at the prompt no 0Eh before
        19h, and three 06h (direct console read) calls before a program or batch file starts.
      ➡️ **TO DO:** the dossession, ctlout, dosdrvbx and fmtdos suites with this disk on the CF-3300 and ours
        (one parameter: the boot disk), compared as with 1.08; the three 06h reads are console code the 1.08
        sessions never reach. A 360 KB single-sided disk is new for those suites too.
