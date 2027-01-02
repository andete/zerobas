- [x] **D-F37DDTA — The DTA cell starts at $0080 and DSKRST does not reset it; the references differ on both**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/SYSTEM.md R-BS-DTA: before any SETDTA the references' DTA cell ($F23D) reads
      $0000 (zerobas $0080, dta_init, disk/driver.asm); after SETDTA $A800 both read $A800; DSKRST then resets it
      to $0080 on the references, zerobas keeps $A800.
      📏 2026-11-30 (D-COPYSLOW 2.4b-2 S3, evidence/seqbugs_probe.py@3934b4f4d R4): a third case of the same cell. A Disk BASIC
      `OPEN` / `PRINT #` between two $F37D SEQWRITEs moves the CF-3300's $F23D to BASIC's own buffer: its second record
      is BASIC's 'Q' (W = "pQ"). zerobas's Disk BASIC never writes $F23D, so it writes the program's own DTA ('q', W =
      "pq"). Whatever the fix, it is the cell's writers, not SEQWRITE's (S3 made the writer per call: the clobbered,
      unprintable record of before is gone).
      🔬 **SIZED (2026-12-02), not built:** only BDOS bodies read the two DTA cells (DOS_DTAPTR $F23D and BDOS_DTA, via
        dta_from_dos / bdos_setdta_body); zerobas's Disk BASIC hooks use the FAT primitives directly, so a $0000 start
        cannot reach BASIC. The change: dta_init starts both cells at $0000 (`ld hl,0` for `ld hl,DTA_DEFAULT`, 0 B);
        both DSKRST bodies set $0080 through a shared tail (`dta_80: ld hl,DTA_DEFAULT` falling into dta_init's two
        stores, +4 B before $456F, where 4 are free) and a `call dta_80` in bb_dskrst (before $46BA, 0 B free) and
        dskrst_fl (before $4720, 0 B free). ➡️ Room in those two regions first (a reviewer pass is looking); the
        DOS-side DSKRST's reset is unmeasured -- measure it ($0005 SETDTA, DSKRST, read $F23D) before applying there.
      📏 **The DOS-side DSKRST, measured (2026-12-02):** BDOSXW `--op2 0x0D --op2dta 0xA800` (new: a SETDTA before record
        2) through $0005: after DSKRST the CF-3300's $F23D reads **$0080**, zerobas's **$A800** ([`AE_dskrst_dta.out`](../../evidence/AE_dskrst_dta.out);
        predicted: hit). So both DSKRST bodies take the reset (bb_dskrst and dskrst_fl).
      🔨 **FIXED, the boot and DSKRST halves (2026-12-02):** dta_init starts both cells at $0000; dta_80 (in front of
        $44F4, the pad after rhc_go) sets $0080, called by bb_dskrst ($F37D) and dskrst_fl ($0005, HL kept). Room (the
        third read-only reviewer pass, re-read): dsl_bcheck raises through hdg_raise (4 B before $46BA);
        bdos_create_body's failures through bsw_err, fat.asm's failpop / err tail gone (4 B before $4720); rnd_parse's
        DE := 0 by `sbc hl,hl` (1 B). XBSYS1..4 re-run on both rows: **R-BS-DTA holds on zerobas** (14 cases before),
        R-BS-WORK 136 -> 132, nothing worse; SYSTEM.md rendered, its row gone (predicted: R-BS-DTA holds -- hit).
      ➡️ LEFT: the third case -- a Disk BASIC OPEN moving the CF-3300's $F23D to BASIC's own buffer (seqbugs_probe R4).
      📏 **THE DISK BASIC OPEN CASE, MEASURED (2026-12-03):** `BASIC` at A>, then `PRINT HEX$(PEEK(-3523)+256*PEEK(-3522))`
        ($F23D) before and after `OPEN "X" FOR OUTPUT AS 1`, the CF-3300 against the C-BIOS target: the CF-3300 reads
        **$0100** after the `BASIC` command and **$F5B2** after the OPEN -- an address in its own BASIC work area --
        while zerobas reads 0 both times ([`AE_f37ddta_open_scr.out`](../../evidence/AE_f37ddta_open_scr.out); predicted "it moves to a buffer, zerobas stays $80": half
        -- it moves, but zerobas is 0, not $80: the DOS session's DTA does not survive BASENT's restart here).
        Apparatus note: disk_probe_diff's --keys2 goes into a Tcl `type "..."`, so `$` and `"` need `\$` / `\"`.
        ➡️ Two separate faces now: (a) BASENT from MSX-DOS leaves $F23D 0 where the CF-3300 has $0100; (b) OPEN does
        not move it. (b) names the reference's own buffer address; which zerobas buffer would stand for it (if any)
        is a design question before a fix -- a program reading $F23D after OPEN is the only observer.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept: no program is known that sees it. One that does gets an item of its own.
