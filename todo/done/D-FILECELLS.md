- [x] **D-FILECELLS — Disk BASIC's file statements keep their per-call state in other cells than both references**
      🎚️ TIER 4 — RAM usage: no program result differs; a PEEK of these cells after a file statement does.
      🤖 **AUTONOMOUS** — for Disk BASIC's own cells (Joost 2026-12-28); the kernel's cells are measured first, then asked. Joost 12-20: whenever we can match the reference, RAM cells included, we should; the
        cells are many, so measure which are the same job before any move, then ask.
      (Filed 2026-12-20 from D-ATLASQUOTES: docs/ram-atlas.md's `basic` scenario, OPEN / PRINT# / CLOSE / FILES.)

      📏 **MEASURED (evidence/ramatlas.json, the BASIC moment):** ours alone writes $F2C5-$F2DB, $F300-$F301,
        $F314-$F322 (the FAT engine's record size, first cluster, byte counts, current cluster, media, found
        file). Both the CF-3300 and the VG-8020 + HBD-F1 write, and ours does not, $F237, $F23C, $F243-$F244,
        $F248-$F24E, $F2E2-$F2FD, $F303, $F30B-$F30C, $F323-$F326, $F33D-$F33F, $F353-$F356, $F36E,
        $F378-$F37C. $F243-$F244 is the data buffer header's last word ($F195 on the CF-3300, D-DPBFATPTR).
      ➡️ **TO DO:** per reference cell, the job (value at the moment, which call writes it: data writes only), and
        which of ours does that job; then the list to Joost with the cost of each move.
      📎 **THE MEDIA ID (2026-12-26):** both references keep it per drive in the DPB (+1: $F196 / $F1AB on the CF-3300)
        and pass it to DSKIO in C. Ours fills the same DPB, but its FAT layer passes C = 0, "the disk of the last call",
        so DSKIO keeps a copy, DSK_MEDIA ($F2F0; it was at $F313, the published MSX-DOS version cell). As the references
        do it: the FAT layer passes the DPB's byte, and the 0 rule goes. DSKIO still needs a byte during a transfer;
        where theirs has it is not measured. It takes room in the disk ROM.
      📏 **2026-12-28:** a program started with `RUN"HELLO.BAS` finds a drive number and the name in its 8.3 form in `BUF`, from `$F568`, on the CF-3300, the
        VG-8020 + NMS 1200, the NMS 8250 and the FS-A1WSX ([dosbasic_name_ref.out](../../evidence/dosbasic_name_ref.out)). Ours makes that block in `DISK_FCB`, `$EF9B`.
      🧭 **JOOST 2026-12-28:** "We probably still use some own inventions and it would be good to match the references where possible."
      📏 **2026-12-27:** the job of most of these reference cells is measured: [diskcells_list.md](../../evidence/diskcells_list.md) (D-DOS2KCELLS). Left here: Disk BASIC's own cells in `$EF9B`-`$F09D`.
      📋 **THE LIST FOR DISK BASIC (2026-12-28):** [diskbasic_cells.md](../../evidence/diskbasic_cells.md), from runs already recorded: the references keep the typed name at `$F568`, the found entry at
        `$F5B2` and COPY's destination file at `$F5D7`, all in `BUF`; the record length and the record number are in the file's own block when GET and PUT call the kernel. 15 names of ours that no code
        used are gone.         Measured the same day on six machines of four generations, as Joost asked ([diskbasic_cells_ref.out](../../evidence/diskbasic_cells_ref.out)): they agree in every statement above `$F39A`.
        🧭 JOOST 2026-12-28: the moves go ahead, with the autonomous loop. Order: 1. names and COPY; 2. the record length and number; 3. FIELD, LSET, FILES, BSAVE / BLOAD.
        ✅ Step 1 done 2026-12-28: names, COPY, NAME and FILES use the references' blocks in `BUF` (disk ROM 35 bytes smaller). Left of it: the drive byte 1 for "none typed", `$F574` / `$F576`.
        ✅ Step 2 done 2026-12-28: record length and number in the file's block, FIELD's bytes at `$F568`; GET, PUT and FIELD answer as the CF-3300 and the HBD-F1 in 20 cases.
        ✅ Step 3 done 2026-12-28: LSET, RSET, FILES, BSAVE and BLOAD have no cells of their own; BSAVE / BLOAD fill `SAVEND`, `SAVENT`, `FLBMEM` and `RUNBNF` as the references. Found on the way and
        repaired: `BSAVE "F",S,E` with variables was a Syntax error, and too many addresses were taken. Left: `$EF9B`, the drive byte of a name without a drive, `$F574` / `$F576`, the media ID.
        A step that does not fit in the disk ROM goes back to Joost; nothing is given up for it.
      ✅ **CLOSED 2026-12-28**: every per-call cell is where the references have it, or gone (evidence/diskbasic_cells.md). Left as it is: the drive byte 0 for "none typed"
        (NAME's Rename across disk reads it), and two bytes of the kernel's own (`DK_FCB_DRV`, `DSK_MEDIA`), whose place in the references is not known.
