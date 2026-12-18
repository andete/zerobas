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
      ➡️ NEXT: a disk with HID.TXT (02h), SYS.TXT (04h), and one with both bits and the read-only bit; FOPEN, SFIRST /
        SNEXT, FDEL, FREN, FMAKE over each, bit 7 clear and set, on the CF-3300 and ours. Then also Disk BASIC's
        FILES / OPEN / KILL on the same disk (the same search).
