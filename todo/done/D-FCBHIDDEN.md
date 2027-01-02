- [x] **D-FCBHIDDEN — FCB FOPEN / SFIRST / FDEL find hidden and system files; the references skip them**
      (Reported 2026-12-18 by the companion DOS project, script cmd_open_files; not yet measured here.)
      🎚️ TIER 2 — a happy-path difference: `DEL *.*`, `COPY`, `TYPE` reach hidden (02h) and system (04h) files that
      the references leave alone, so a command can delete or copy files it should not see.
      🤖 **AUTONOMOUS** — measure on the CF-3300 first, then fix in the directory search.
      📋 Their report, Microsoft's MSXDOS.SYS + COMMAND.COM on a machine from f8f3af07f against the CF-3300, VG-8020
        + HBD-F1 and NMS 8250: with a plain drive byte (bit 7 clear), FOPEN / SFIRST / FDEL on the references skip
        entries with attribute 02h or 04h: TYPE HID.TXT, COPY HID.TXT C6.TXT, DEL HID.TXT / SYS.TXT all say "File not
        found" and the files stay. Ours types, copies and deletes them. With bit 7 set (DIR's search) every entry is
        returned, as on ours.
      📏 **MEASURED (2026-12-18, [AE_fcbhid.out](../../evidence/AE_fcbhid.out), [fcbhid_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/fcbhid_probe.py),
        [fcbhid.asm](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/fcbhid.asm)):** on the CF-3300, with the FCB's drive byte bit 7 CLEAR, an entry with
        attribute 02h (hidden) or 04h (system) is not there for FOPEN (FFh), SFIRST / SNEXT (skipped) or FDEL (FFh,
        the file stays); with bit 7 SET (80h, the default drive) all three find it. Read-only (01h) is no barrier: FOPEN
        finds it, DEL deletes it. COMMAND.COM: TYPE and COPY "File not found", a wildcard COPY skips them, REN "Rename
        error", DEL "File not found"; DIR hides them on both machines (its own filter: ours returns them to it). Ours
        finds them every way: TYPE / COPY / REN / DEL all act, and FDEL with 00h deletes.
        Where ours matches entries: fat_find (basic/fat-prim-body.inc: FOPEN, FDEL, and Disk BASIC's OPEN / KILL ...),
        dirscan_match (SFIRST / SNEXT), fw_ (FREN's walk, disk/kernel-wrblk.asm), hkm_ (BASIC NAME, kernel-date.asm),
        df_ (FILES, kernel-filecmd.asm). Each skips attribute 18h only.
      📏 **MEASURED, more (2026-12-18):** FREN with 00h over HID.TXT: FFh, not renamed; with 80h renamed. FMAKE with 00h
        over the hidden SYS.TXT: 00h, and the directory then holds TWO SYS.TXT entries (the hidden one untouched). A
        directory entry (10h) follows the same rule: SFIRST and FOPEN pass it by with 00h and find it with 80h (FOPEN
        opens it); COMMAND's DIR shows it as <DIR>, so DIR searches with 80h and drops 02h / 04h itself. Disk BASIC
        ([AE_basfcbhid.out](../../evidence/AE_basfcbhid.out), [basfcbhid_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/basfcbhid_probe.py)):
        FILES leaves them out; OPEN FOR INPUT, KILL and NAME give ERR 53.
      ✅ **FIXED (2026-12-18):** one rule for every search: a hidden, system or directory entry is seen only when the
        FCB's drive byte had bit 7; the volume label never. fcb_drv keeps bit 7 in DK_FCB_DRV under MSX-DOS (dsel_bdos
        drops it when it selects; BASIC's parser never sets it). attr_hl / attr_a (basic/fat-prim-body.inc) is
        name_cmp's tail, so every name match (fat_find: FOPEN, FDEL, FMAKE's same-name check, BASIC's OPEN / KILL /
        LOAD ...; SFIRST / SNEXT; FREN's walk; BASIC NAME) asks it; FILES calls attr_a. Net bytes: the checks moved
        into name_cmp freed more than the helper cost. After: every FCBHID row and command row SAME on the CF-3300
        and ours ([AE_fcbhid.out](../../evidence/AE_fcbhid.out)), Disk BASIC SAME; BDOS acceptance 53/53, Disk BASIC
        acceptance 35/35, dossession 31/31, dosbasic PASS, unit tests (test_dosdrvbx moved to the new cell contract,
        test_attrhid new). Docs: [the FCB overview](../../disk/docs/overview/fcb.md) and each FCB function's page.
