- [x] **D-P1NONEXP — THE DISK ROM IN A NON-EXPANDED SLOT LOSES A DSKIO INTO PAGE 1: A 32 KB COPY GETS 16 KB WRONG**
      🎚️ TIER 1 — happy path (filed 2026-12-03): COPY says "1 file copied" and the copy is wrong.
      🤖 **AUTONOMOUS** — reported by the C-BIOS side (2026-12-03), found while making the disk ROM an openMSX extension.
      WHAT: the disk ROM at tag cbios-disk-rom-2 as an openMSX extension (WD2793, National style, `primary slot="any"` /
      `secondary slot="any"`), which openMSX puts in cartridge slot 1, NOT expanded (DRVTBL 02 01). VY-0010 MSX-DOS disk,
      AUTOEXEC.BAT deleted, a 32 KB random SRC.BIN, `COPY SRC.BIN BIG.ROM`: "1 file copied", DIR agrees, but BIG.ROM's
      bytes $3ED3..$7ED2 are wrong (16322 of 16384) -- the rest is right. File offset $3ED3 is $4000 in COMMAND's copy
      buffer if it starts at $012D: page 1. The wrong bytes are not the disk ROM's image. C-BIOS MSX1 EU / JP, MSX2 EU,
      MSX2+ EU and the Philips VG-8020 with the extension: all wrong. The same ROM in expanded slot 3-1 (the
      C-BIOS_*_DISK machines, DRVTBL 02 87): byte-identical on all 12. COPY of COMMAND.COM (6656 B) is right everywhere.
      🔬 **READ (2026-12-03), our own code:** P1_BLIT (disk/kernel-errtext.asm p1_blit_tmpl, installed at $EFFE by install_p1blit)
        maps page 1 to RAM by flipping the page-1 bits of the SECONDARY register $FFFF only (p1_patch: our subslot XOR the
        RAM's). With the disk ROM in a non-expanded primary slot, $FFFF is page 3's expander and page 1 stays the disk
        ROM: the LDIR writes into the ROM and the RAM under it keeps what it had. Every page-1 copy goes this way: dskio's
        page-1 bounce (disk/driver.asm dskio_next), dta_put / blit1 (RDBLK into a page-1 DTA). Fits the report: the
        source's 16 KB that land in page 1 are lost, the old buffer bytes are written out.
        The write side: fdc_write_data_body reads (HL) straight -- from page 1 that would be the disk ROM's bytes, and
        the report says they are not, so the write side looks unaffected here (to measure, not assume).
      📏 **REPRODUCED (2026-12-03):** evidence/xp1nonexp.py@75c35e018 (msxdos103-cmd111.dsk + a 32 KB random SRC.BIN, `COPY SRC.BIN
        BIG.ROM`, the image read back on the host). C-BIOS_MSX1_EU_REPACK_NODISK + `-ext zerobas-disk` (build/disk.rom =
        af3be9bf, the tag's): **16104 bytes wrong, $3ED3..$7ED2** ([`AE_p1ne_ext.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_p1ne_ext.out); predicted: hit).
        C-BIOS_MSX1_EU_REPACK_DISK (slot 3-1, expanded): identical ([`AE_p1ne_exp.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_p1ne_exp.out)). (openMSX's own C-BIOS_MSX1_EU
        is C-BIOS 0.29, which starts no disk: use the repack.)
      ➡️ **THE FIX:** P1_BLIT must flip the PRIMARY slot of page 1 (port $A8 bits 3-2 := page 3's primary, bits 7-6)
        when the disk ROM's slot is not expanded (HOOK_SLOT bit 7 clear), and only the secondary when it is -- and if
        the RAM's primary is expanded its page-1 subslot must be the RAM's (ram_p1bits). P1_BLIT's run is 27 B of 27
        ($EFFE..$F018, FLD_END $F019): the room is the first question. Same check for every other page-1 switch in the
        disk ROM (wa_seg_*_tmpl's $F368 / $F36B bodies assume "slot 3, subslot 1 = disk ROM" in their comments).
      ✅ **ACCEPTANCE:** the COPY above byte-identical with the ROM in a non-expanded cartridge slot -- C-BIOS MSX1 EU +
        the extension and VG-8020 + the extension -- and still byte-identical on the C-BIOS_*_DISK machines. A fix
        means a new disk-ROM tag; C-BIOS 0.33 shipped without the extension because of this item.
      ✅ **FIXED (2026-12-03):** install_p1blit asks p1_sel (in front of $7F7C) which body: at install page 1 is this ROM
        and page 3 the RAM, so `in a,($A8)` compares their primary slots -- the same -> p1_blit_tmpl (the expander, as
        before), another -> p1n_tmpl (in front of $75A5, 23 B: page 1's PRIMARY := the RAM's, the IFF handling
        unchanged). LDIR keeps Z, so the one test picks the patch too. Same 27 B at $EFFE: the RAM map is unchanged.
        After: the 32 KB COPY byte-identical on C-BIOS_MSX1_EU_REPACK_NODISK + the extension ([`AE_p1ne_ext_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_p1ne_ext_fix.out)),
        the Philips VG-8020 + the extension ([`AE_p1ne_vg_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_p1ne_vg_fix.out)) and REPACK_DISK's 3-1 ([`AE_p1ne_exp_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_p1ne_exp_fix.out)); predicted: hit on all
        three. Room (42 B): evidence/carve_p1ne.py@75c35e018 -- tail merges from a read-only review, each re-read against its
        callers. NOT CHANGED: the $F368 / $F36B segment-hook bodies (wa_seg_*_tmpl) still switch page 3's expander
        only; the COPY / DIR / TYPE path does not need them. If a program that calls them fails with the ROM in a
        primary slot of its own, that is a new item.
