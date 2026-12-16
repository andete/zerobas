- [ ] **D-FCBDEVNAMES — FOPEN of "CON" / "NUL" opens a disk file here; the CF-3300 opens the device**
      (Reported 2026-12-16, from a replay of Microsoft's MSXDOS.SYS / COMMAND.COM on C-BIOS 0.34's disk machine with
      our disk ROM.)
      🎚️ TIER 1 — `COPY T1.TXT CON` is an everyday MSX-DOS command: here it writes a disk file "CON." and prints
      nothing; `COPY T1.TXT NUL` writes "NUL."; `COPY CON C6.TXT` copies that file instead of reading the keyboard.
      On all four reference machines CON prints the file, NUL writes nothing, COPY CON reads the keys.
      🤖 **AUTONOMOUS** — black-box rows, as reported (one-drive machine, MSXDOS.SYS / COMMAND.COM either Microsoft's
      or ours):
      - FOPEN ($0F), FCB drive 0, name "CON        ": CF-3300 A=00, the FCB's date field the current date (21 08 for
        1984-01-01), time 0. zerobas A=FF.
      - then RDBLK ($27), record size 1, HL=3: CF-3300 echoes the keys typed, returns after the CR with A=00, HL=3
        and the three characters. zerobas A=01, HL=0.
      Not yet measured one by one: PRN, LST, AUX, NUL by FOPEN, WRBLK to CON, FMAKE of a device name, a device name
      with an extension or a drive. ➡️ When picked up: write a probes/disk exerciser for those rows on the CF-3300
      first (FOPEN / FMAKE / RDBLK / WRBLK / RDSEQ / WRSEQ / FCLOSE on each name), then add the device table to the
      FCB open path. The disk ROM has 0 B free: the room is the first question.
