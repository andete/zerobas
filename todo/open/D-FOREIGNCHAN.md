- [ ] **D-FOREIGNCHAN — DISK FILE CHANNELS UNDER A FOREIGN BASIC (OPEN / PRINT # / INPUT # / CLOSE / GET / PUT / LOAD / SAVE / BLOAD / BSAVE): MEASURE AND PRICE FIRST**
      🎚️ TIER 6 — every edge (filed 2026-12-03): split out of D-FOREIGNBASIC by Joost's scope ruling.
      🤖 **AUTONOMOUS** — measure and price only; what to build is Joost's call once the price is known.
      🧭 **JOOST 2026-12-03 ("Verbs now, channels later"):** on a foreign BASIC (the VG-8020 with this ROM as a cartridge)
        D-FOREIGNBASIC delivers the statement / function verbs (FILES, KILL, NAME, COPY, DSKF, DSKI$ / DSKO$, MKx$ / CVx,
        FORMAT), the error texts and MSX-DOS; disk FILE CHANNELS stay zerobas-only until this item has measured the
        MS-BASIC channel chain and priced it against the 16 KB (scratchpad/disk-rom-budget.md: the ROM is about full).
      📏 WHAT IS KNOWN (D-FOREIGNBASIC's measurements, scratchpad/xfbhook.py): OPEN "A:X" enters H.PARD (HL = the name,
        A = its length); its exit is the function shape (drop 4, A := the device, HL past "A:"), then H.NOFO and H.NULO
        (A = the device, E = the mode, HL = the file block: +0 mode, +4 device); H.NULO's handler must write +0 / +4.
        PRINT # and CLOSE then enter H.GETP, and neither a RAM dispatch table nor the block in HL answers it.
      ➡️ Measure H.GETP's answer, then each channel hook's (H.FILO, H.INDS, H.NTFL, H.EOF, H.LOC, H.LOF, H.BAKU, H.BINS,
        H.BINL, H.DGET), the file block's layout (MS-BASIC's FILTAB / PTRFIL, published cells), and price the handler
        set against the disk ROM's room.
      🧭 **JOOST 2026-12-03: "as some of the file channel code is also used for the likes of CRT and GRP, quite a bit of it
        belongs in basic rom?"** -- MS-BASIC's shape: the channel layer (file numbers and blocks, PRINT # formatting,
        INPUT # parsing, CLOSE) is the BASIC ROM's, generic over CRT: / GRP: / LPT: / CAS:; a disk ROM supplies the DISK
        DEVICE's operations through the hooks. zerobas's disk ROM took more than that with D-ROMSIZE step (1) ("disk
        BASIC + FAT engine into the disk ROM"). Example, by reading: hk_chin (disk/fat.asm, 311 B exclusive) does the
        disk byte, EOF, LOF / LOC (device) AND one numeric INPUT # item and the CR-swallows-LF line rule (generic).
        ➡️ So this item also: classify each piece of the disk ROM's channel code GENERIC (back to zerobas BASIC: frees
          disk-ROM bytes, and MS-BASIC brings its own) or DEVICE (stays); price both sides (main / sub room is tight
          too). The disk side under MS-BASIC then shrinks to device primitives.
