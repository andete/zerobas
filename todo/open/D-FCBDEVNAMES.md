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
      📎 **2026-12-16, measured** ([`devnx.asm`](../../probes/disk/devnx.asm) ->
        [`DEVNX_run1.out`](../../evidence/DEVNX_run1.out), not gated: it is red). CF-3300:
        - FOPEN CON / PRN / LST / AUX / NUL (drive 0, no extension): A=00 each. The FCB gets the date at +20 (21 08)
          and time 0, size 0, and at +24 / +25 a device byte and $2B: CON BF, PRN FB, LST FC, NUL FD, AUX FE.
        - FMAKE "NUL": A=00 (no file made).
        - NUL, record size 1: WRBLK 3 -> A=00, HL=3; RDBLK 3 -> A=01, HL=0, the buffer untouched (end of file).
        - CON: WRBLK "XYZ" prints XYZ, A=00, HL=3; RDBLK 3 with "AB" + Return typed -> A=00, HL=3, "AB" CR, echoed.
        - CON and NUL's FCBs after the block calls: +28 $51, +30 $01 (FCB fields a device call writes).
        zerobas: every FOPEN A=FF; FMAKE makes a disk file "NUL", which then serves both reads ("XYZ").
        Not yet measured: a name with an extension (CON.TXT) or a drive (A:CON); RDSEQ / WRSEQ / RDRND / WRRND /
        FCLOSE on a device; how a CON read ends (fewer keys, ^Z, a longer HL); AUX / PRN reads.
        ➡️ ROOM: carved 2026-12-16 (D-DISKCARVE's third re-read pass): the pads went 164 -> 282 B, in pieces of
        35 B ($75A5), 24 ($5FE5), 21 ($4E4B), 18 ($5C11), 17 ($53A7) and 12 usable before the FDC window. The
        feature (~180-200 B) has to be split across them with `call`s; the name table and match go where fopen_fill_body
        can reach them.
