- [ ] **D-FCBHIDDEN — FCB FOPEN / SFIRST / FDEL find hidden and system files; the references skip them**
      (Reported 2026-12-18 by the companion DOS project, script cmd_open_files; not yet measured here.)
      🎚️ TIER 2 — a happy-path difference: `DEL *.*`, `COPY`, `TYPE` reach hidden (02h) and system (04h) files that
      the references leave alone, so a command can delete or copy files it should not see.
      🤖 **AUTONOMOUS** — measure on the CF-3300 first, then fix in the directory search.
      📋 Their report, Microsoft's MSXDOS.SYS + COMMAND.COM on a machine from f8f3af07f against the CF-3300, VG-8020
        + HBD-F1 and NMS 8250: with a plain drive byte (bit 7 clear), FOPEN / SFIRST / FDEL on the references skip
        entries with attribute 02h or 04h: TYPE HID.TXT, COPY HID.TXT C6.TXT, DEL HID.TXT / SYS.TXT all say "File not
        found" and the files stay. Ours types, copies and deletes them. With bit 7 set (DIR's search) every entry is
        returned, as on ours.
      📏 **MEASURED (2026-12-18, [AE_fcbhid.out](../../evidence/AE_fcbhid.out), [fcbhid_probe.py](../../evidence/fcbhid_probe.py),
        [fcbhid.asm](../../evidence/fcbhid.asm)):** on the CF-3300, with the FCB's drive byte bit 7 CLEAR, an entry with
        attribute 02h (hidden) or 04h (system) is not there for FOPEN (FFh), SFIRST / SNEXT (skipped) or FDEL (FFh,
        the file stays); with bit 7 SET (80h, the default drive) all three find it. Read-only (01h) is no barrier: FOPEN
        finds it, DEL deletes it. COMMAND.COM: TYPE and COPY "File not found", a wildcard COPY skips them, REN "Rename
        error", DEL "File not found"; DIR hides them on both machines (its own filter: ours returns them to it). Ours
        finds them every way: TYPE / COPY / REN / DEL all act, and FDEL with 00h deletes.
        Where ours matches entries: fat_find (basic/fat-prim-body.inc: FOPEN, FDEL, and Disk BASIC's OPEN / KILL ...),
        dirscan_match (SFIRST / SNEXT), fw_ (FREN's walk, disk/kernel-wrblk.asm), hkm_ (BASIC NAME, kernel-date.asm),
        df_ (FILES, kernel-filecmd.asm). Each skips attribute 18h only.
      ➡️ NEXT: Disk BASIC on the CF-3300 with the same files (FILES, OPEN FOR INPUT, KILL, NAME, LOAD, BLOAD): whether
        BASIC sees them. Then the design: a mask in C for fat_find (18h, or 1Eh from an FCB with bit 7 clear) and the
        same test in dirscan_match / fw_; BASIC's walkers as measured. FMAKE over a hidden name: measure too.
      ➡️ (older) a disk with HID.TXT (02h), SYS.TXT (04h), and one with both bits and the read-only bit; FOPEN, SFIRST /
        SNEXT, FDEL, FREN, FMAKE over each, bit 7 clear and set, on the CF-3300 and ours. Then also Disk BASIC's
        FILES / OPEN / KILL on the same disk (the same search).
