- [x] **D-DOSDEFACTO — Entries MSXDOS.SYS calls ($5604, $402D) and ALLOC's IX / IY differ from references**
      🎚️ TIER 3 — ALLOC's IX / IY (function $1B is published: MSX2 TH ch.3 -- IY = the drive's FAT buffer); TIER 6 for
      $5604 / $402D (unpublished; Microsoft's MSXDOS.SYS boots on zerobas regardless). Filed 2026-12-03.
      🤖 **AUTONOMOUS** — reported 2026-12-03 (measured outside this repo, on a machine built from pushed commit
      91afb407): a stand-in MSXDOS.SYS with its own page-0 services calls each entry with Microsoft's MSXDOS.SYS's
      registers, then varied inputs, on the CF-3300, the VG-8020 + HBD-F1 and the NMS 8250 (all three agree) and zerobas.
      THE SAME: $4030 -> HL = $DD0E; $50A9 -> DE = IX = $F1AA (drive B's DPB), HL = $F359; $4462 FOPEN's FCB fields;
      F36Bh / $F368 page 1 to RAM / the disk ROM; the published functions through $F37D (ALLOC's A / BC / DE / HL,
      SFIRST, SNEXT, FOPEN, RDSEQ, FMAKE, WRSEQ, FCLOSE: A = 0).
      DIFFERENT: (1) $5604 (HL source, DE target): the references copy 11 bytes, letters upper-cased ("abcdefghtxt" ->
      "ABCDEFGHTXT", "?" kept, the 12th byte untouched), return HL + 11, DE + 11, BC = $0300; zerobas copies nothing,
      BC = DE = HL = 0, A = 0, F = $45 (Microsoft's MSXDOS.SYS copies the FCB name to $F2B9 with it, which its FOPEN
      already filled -- invisible at its boot). (2) $402D: the references return A = the disk ROM's slot ID ($87
      CF-3300, $81 HBD-F1, $8F NMS 8250), C = $80 + its primary slot, B = DE = 0, HL = that primary slot's SLTTBL entry
      ($FCC5 + slot), whatever HL was, and never jump to HL; zerobas returns A = 1 with HL as given, or A = 0, F = $50.
      (3) ALLOC ($1B) for drive B on a one-drive machine (after the ROM's own prompt): the references IX = drive B's DPB
      ($F1AA), zerobas drive A's ($F195). (4) ALLOC's IY: the references the drive's FAT buffer ($E595 A:, $DF94 B: on
      the CF-3300), zerobas leaves IY ($C0AB). (5) minor: the references' $F368 / F36Bh switch page 1 through page-0
      ENASLT ($0024) and FOPEN calls DSKCHG through page-0 CALSLT; zerobas does both directly -- visible only to a
      page 0 that watches its services.
      ➡️ FIRST (3) / (4): our own probe of ALLOC's IX / IY from BASIC and from a DOS-like page 0; the CF-3300's IY is
      its FAT buffer -- zerobas's FAT image addresses (D-COPYSLOW step 3) are the CF's, so IY can point at ours.
      Related: docs/bdos/ (the BDOS pages), D-F37DREGS.
      🧭 **DESIGN FOR (3) / (4) (2026-12-03, by reading):** getalloc_body (disk/kernel.asm, $7890) returns A / BC / DE / HL
        only. The references' contract: IX = the selected drive's DPB ($F195 A:, $F1AA B: -- zerobas's DRVA_DPB and the
        cell $50A9 already returns as drive B's), IY = that drive's FAT buffer. zerobas keeps ONE FAT image (FAT_IMG =
        $E595, the CF-3300's drive-A buffer), reloaded at every mount -- so IY = FAT_IMG always holds the selected
        drive's FAT, which is what the published contract promises (the CF-3300's separate B: buffer at $DF94 is step 3
        S4's, D-COPYSLOW). IX by the drive fat_mount selected. ~10-14 B, and the region in front of $7F7C has 0 B free
        (2026-12-03): room first (one more routine out, or a carve).
      (D-ITEMTRIAGE 2026-12-07: [D-ALLOCIXIY](../done/D-ALLOCIXIY.md) merged here -- points (3) / (4) above are the same gap.)
      📬 **RE-REPORTED 2026-12-13 on tag cbios-disk-rom-4 (measured outside this repo; C-BIOS 0.34's disk build gives
        the same, its disk ROM byte-identical to the tag's):** every difference above STANDS -- $5604 copies nothing (A
        $BF, F $B8, BC = DE = HL = 0); $402D returns A = 1 with HL as given and no slot answer; ALLOC on drive B returns
        drive A's DPB ($F195; the references $F1AA); ALLOC leaves IY as it was (the references: the FAT buffer, $E595 /
        $DF94). Moved towards the references since: SFIRST, SNEXT, RDSEQ and WRSEQ through $F37D switch page 1 by
        page-0 ENASLT ($83 / $87). Still different: $F368 / $F36B switch directly, and FOPEN does not call DSKCHG
        through CALSLT. Microsoft's MSXDOS.SYS 1.03 / COMMAND.COM 1.08 boot, and a DIR session matches.
      ✅ **(3) / (4) DONE 2026-12-18:** getalloc_body returns IX = the mounted drive's DPB and IY = FAT_IMG, through
        $0005 and $F37D ([ALLOCIXIY_run.out](../../evidence/ALLOCIXIY_run.out), gated as bdos-acceptance's ALLOCIXIY).
        ✅ IY for B: is $DF94 too since D-DRVBIMAGE step 2 (2026-12-18): B's FAT has its own image there.
      📏 **(1) / (2) MEASURED 2026-12-18** (probes/disk/k5604.asm, k5604b.asm; CF-3300, black box through CALSLT):
        $402D returns A = the disk ROM's slot ID ($87) with F = $84, B = 0, C = $80 + its primary slot, HL = $FCC5 +
        that primary slot; DE kept; HL is never called. $5604 ignores B / C on entry and copies a name field from HL
        to DE in two parts, 8 then 3 characters: C = the parts left (2, 1, 0), B = the characters left in the part
        it stopped in. It stops (copying nothing more) at $00-$20, `"` `+` `,` `.` `/` `:` `;` `=` `[` `]`; a..z
        are upper-cased, every other byte kept, $E5 as the first character stored as $05. Out: A = the next source
        byte, HL / DE past the copy. Open: a space after the first character was copied (`ab cd`); the flags.
      ✅ **(2) DONE 2026-12-18:** $402D jumps to k402d_body (kernel-date.asm), which answers as the CF-3300
        ([K402D_run.out](../../evidence/K402D_run.out)). With two disk interfaces it answers the master's slot
        (DRVTBL+0); the references' answer there is unmeasured.
      ✅ **(1) DONE 2026-12-18:** $5604 jumps to k5604_body (kernel-errtext.asm), the CF-3300's name-field copy over
        every byte value and the field edges ([K5604_run.out](../../evidence/K5604_run.out), gated as K5604B /
        K5604C; docs disk/docs/fixed/5604.md). F's P/V and undocumented bits are not matched. Room: the stop test
        shares f83_chk's scan and table (reordered, +2 B), fcb_rs moved into the $782B pad.
      ✅ **(5) HOOKS DONE 2026-12-18:** the $F368 / F36Bh bodies switch page 1 through page-0 ENASLT ($0024) with the
        disk ROM's slot / RAMAD1 and H = $40, as the CF-3300's ([PG0SVC_run.out](../../evidence/PG0SVC_run.out),
        probes/disk/pg0svc.asm + evidence/pg0svc_run.py@75c35e018: every phase's ENASLT calls match in order, A and H). The
        RAM template keeps its 27 B (AF BC DE HL IX kept around ENASLT), so no cell moves; the install-time patch
        code went (+25 B of ROM).
      ➡️ LEFT: (5b) the CF-3300's kernel calls DSKCHG ($4013) and DSKIO ($4010) through page-0 CALSLT (IY = its
        slot, returning to $607B) in FOPEN, RDSEQ, SFIRST, ALLOC; ours calls its driver directly. Routing ours
        through CALSLT needs care: our $4010 drops the FAT image on a write (an outside caller's), so the kernel's
        own calls would need telling apart; an inter-slot call per transfer.
      ✅ **CLOSED 2026-12-18** (Joost: "go ahead with closing ... D-DOSDEFACTO"): (1)-(5) done; (5b), the kernel's
        DSKCHG / DSKIO through page-0 CALSLT, Joost left filed (2026-12-18) -- moved to its own item,
        [D-KERNELCALSLT](../open/D-KERNELCALSLT.md).

