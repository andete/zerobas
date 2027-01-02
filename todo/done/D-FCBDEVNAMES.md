- [x] **D-FCBDEVNAMES — FOPEN of "CON" / "NUL" opens a disk file here; the CF-3300 opens the device**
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
      📎 **2026-12-17, the open rows measured** ([`devnx2.asm`](../../probes/disk/devnx2.asm) ->
        [`DEVNX2_run1.out`](../../evidence/DEVNX2_run1.out)). CF-3300:
        - CON.TXT and A:CON open as CON (A=00, +24 FF, +25 2B, +20/21 today, the rest of +12..31 zero); FMAKE CON
          A=00, +24 FF. So the open value is F8h + the device (CON 7, PRN 3, LST 4, NUL 5, AUX 6); run 1's CON BF
          was read after its ^Z.
        - NUL: WRSEQ 00, RDSEQ 01, WRRND 00, RDRND 01, FCLOSE 00. CON: WRSEQ prints up to a ^Z; FCLOSE 00.
        - RDBLK from CON reads whole lines (echoed, each delivered with CR LF) until its count; a ^Z first on a line
          ends it, delivered and counted (10 asked, "AB" Return ^Z Return typed: A=01, HL=5, 41 42 0D 0A 1A) and
          clears +24's 40h, after which a CON read answers A=01, HL=0 at once. A ^Z after other keys is an ordinary key.
        - COMMAND.COM's `COPY T1.TXT CON` makes FOPEN, SFIRST, FMAKE, SETDTA, WRBLK, RDBLK and FCLOSE calls (BDOS
          function numbers at $0005, CF-3300), so the block calls are what COPY needs; SEQ / RND are for other programs.
        ➡️ ROOM, sized 2026-12-17: the pads of 5 B or more hold 161 B in 11 pieces (35 24 21 18 17 12 10 8 6 5 5).
          The write half (name table + match, the FOPEN / FMAKE fill, WRBLK to a device; a device read already
          ends at once on the FCB's size 0) is about 135 B and only fits by using nearly every piece. The CON line
          read for `COPY CON X` is another 110-130 B, and one line typed past the count needs a held line, which
          is RAM. Does not fit without more room.
      📎 **2026-12-17, THE WRITE HALF BUILT** (in the room D-DISKCARVE's fourth pass made). One name match (a
        15-byte table) at FOPEN / FMAKE's entry, before the drive select: a device name fills the FCB as the
        CF-3300 (+20..21 the date, +24 F8h + the device, +25 2B, the rest of +14..31 zero; no disk access).
        WRBLK / WRSEQ / WRRND / WRZER on a device FCB (+24 bit 7) answer A 0 (WRBLK HL = the count); CON prints
        the DTA up to a ^Z, one byte at a time through P1_BLIT (any DTA page). FCLOSE answers 0 for +24 $40 or $80.
        [`tests/test_fcbdev.py`](../../tests/test_fcbdev.py) pins the rows. On the emulator, DEVNX2's opens now match
        the CF-3300 byte for byte ([`DEVNX2_zbwrite.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DEVNX2_zbwrite.out)).
        Not matched: +28..30 = 51 01 01 after device I/O; PRN / LST / AUX writes are taken, not sent to the
        printer or AUX. ➡️ NEXT: the CON line read (`COPY CON X`).
      📎 **2026-12-17, THE CON READ BUILT.** RDBLK from CON reads typed lines through the transfer loop's own byte
        fetch: dev_seek (CON: no sector run, BDOS_BYTESLEFT +3 = $80 + the index in the line), dnb (the next typed byte;
        a new line through conin_line_body into FAT_MBUF, LF echoed and stored after the CR), dnb_z (a ^Z first on a
        line is the last byte, +24 := BF; then CON is at its end). DEVNX2 now matches the CF-3300 except +28..30 and
        +32 after the block calls; [`tests/test_fcbdev.py`](../../tests/test_fcbdev.py) pins DEVNX2's read rows.
        The DOS session gained `COPY HELLO.TXT CON` and `COPY HELLO.TXT NUL`: both SAME as the CF-3300.
        Not matched: DEVNX1 leaves CON's +24 at BF with no ^Z typed (after WRBLK + RDBLK), so on the CF-3300
        bit 6 is not what holds "at its end"; ours uses it. A line typed past the count loses its tail.
      📎 **2026-12-17, `COPY CON X` NEEDS SFIRST TOO** ([`COPYCON_bdoswatch.out`](../../evidence/COPYCON_bdoswatch.out),
        [`DEVNX3_run1.out`](../../evidence/DEVNX3_run1.out)). COMMAND.COM's first call for COPY CON X is SFIRST on
        "CON"; on the CF-3300 it answers 00 and COMMAND.COM opens the name from the DTA. Ours answers FF and COPY
        stops without a word. The CF-3300's SFIRST on a device (CON, NUL, CON.TXT, A:PRN; not the wildcard CO?):
        A 00, the DTA = 01, the name with a blank extension, +13 the device code, +25..26 the date, the rest 00;
        SNEXT after it FF; the search FCB untouched. ➡️ NEXT: SFIRST's device answer, about 60 B (a made-up entry
        in FAT_MBUF handed to dsm_found, which writes the DTA, page 1 included). The pads left: 20, 17, 13, 10, 10,
        9, 8, 8 ... B: it needs another small carve first; then add COPY CON rows to the DOS session
        (disk_probe_bdoswatch.py has the ^Z typing).
      ✅ **2026-12-17, DONE: `COPY CON X` works.** SFIRST finds a device name (sf_dev: a made-up entry handed to
        dsm_found, the CF-3300's DTA byte for byte, DEVNX3 0-byte), in room from SNEXT's scan rebuilt on fr_entry
        (54 B; the DOS session's DIR / REN / DEL rows unchanged). The LF of a CON line is echoed when it is delivered
        and after a ^Z line, as the CF-3300 (DEVNX1's 3-byte read leaves the cursor on the line). The DOS session
        types COPY HELLO.TXT CON, COPY HELLO.TXT NUL and COPY CON TYPED.TXT + a line + ^Z: 31/31 SAME, the written
        file identical; COMMAND.COM makes the CF-3300's calls in the CF-3300's order (disk_probe_bdoswatch.py).
        DEVNX / DEVNX2 / DEVNX3 joined bdos-acceptance (DEVNX / DEVNX2 with seven allowlisted FCB bytes each).
        Left, written up in [devices.md](../../disk/docs/overview/devices.md) "Differences": +28..30 / +32 after a
        device's block call; +24's $40 on CON; a line's tail past the count; PRN / LST / AUX writes dropped
        (D-DEVPRNOUT).
