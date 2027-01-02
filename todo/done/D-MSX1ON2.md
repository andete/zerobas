- [x] **D-MSX1ON2 — The MSX1 BIOS calls on the MSX2 / MSX2+ references: same cases, not assumed same answers**
      🔁 THE RULE IS GENERAL (Joost 2026-11-23): every generation's calls are re-measured on EVERY later one --
      MSX1 on MSX2 / MSX2+ / turbo R, MSX2 on MSX2+ / turbo R, MSX2+ on turbo R. An MSX2 page's MSX2+ row is a
      separate reading (the FS-A1WSX), never inherited from the NMS 8250 / HB-F900 rows.
      🎚️ TIER 1 — Joost 2026-11-23: "we cannot assume that e.g. msx1 bios calls behave exactly the same on an msx2";
      part of D-MSX2SPEC.
      🤖 **AUTONOMOUS** — probes/bios/m1on2_run.py runs every MSX1 spec probe and biosl rung with biosl_run.py
      `--row msx2all` (NMS 8250 / HB-F900 / FS-A1WSX vs C-BIOS's MSX2 builds), one file per probe in
      evidence/AE_m1on2/. Then: set each MSX2 `CAP ref` against the VG-8020's committed one; where they differ, the
      MSX1 page grows a per-generation row (a rule that names its generation), and where C-BIOS MSX2 differs from its
      MSX2 reference, that is a C-BIOS finding. First reading (smoke): b2vdp's CAP E037 ref $FF / C-BIOS $00 on all
      three. The BDOS / disk-ROM probes (xb*, xd*, xchoice*) give no reading on C-BIOS's MSX2 builds
      -- expected: no C-BIOS build has a disk ROM yet (Joost 2026-11-23); for those only the reference-vs-VG-8020
      comparison applies.
      FIRST PASS DONE (2026-11-23): 137 probes run, triaged per byte into GEN / CONFIG / TIMING / APPARATUS /
      UNKNOWN -- evidence/m1on2-triage-{vdp,gfx,slots,disk}.md (their summaries are the index). NEXT, in order:
      (a) APPARATUS, so every probe gives a reading on all three: ✅ xlin / xlin2a-c DONE 2026-11-23 (`@type-ready`, a
          KEYREADY handshake; VG-8020 captures byte-identical, now gen=0 on all three MSX2s); ✅ xinit3 / xinit4 DONE 2026-11-23 (an H.KEYI guard,
          installed only where EXBRSA != 0; VG-8020 byte-identical bar xinit4's 4 known run-to-run cells) -- and a GEN
          FINDING: RG0SAV $1A hangs the NMS 8250 (IE1 reaches R#0, the line interrupt is never acknowledged; $4A does
          not), C-BIOS MSX2 the same; ✅ xvdpreg DONE 2026-11-23 (R#8-R#23 + copies put back per case, MSX2 only;
          all three references read; C-BIOS's MSX2 JP / MSX2+ builds overrun RAM there, the EU build does not);
          ✅ xsetw DONE 2026-11-23 (@caplen 19; gen=0 on all three); ✅ xcalslt DONE 2026-11-23 (the copy selects RAM's sub-slot,
          the preset is RAM's + 1; VG-8020 and CF-3300 byte-identical; every target now runs on all three, and the
          triage's "interrupts on in the target" (U1) was the copy bug, not the BIOS); xenaslt2 / xrdslt2
          stay CF-3300-only BY DESIGN (fixed IDs $83 / $87; reading 3-1's header is ruled for the CF-3300's ROM only --
          ENASLT / RDSLT on the MSX2s are covered by xenaslt / xrdslt, CONFIG only); ✅ xdsk3 DONE 2026-11-23 (@timeout
          60 emulated s ran out on the NMS 8250 / HB-F900 -- not a hang; 300 now, all three read); disk
          R-BS-SLOT's per-row IY constant. A probe edit changes the MSX1 runs too: re-measure the VG-8020 rows.
      (b) ✅ DONE 2026-11-23: every MSX1 page (docs/bios, docs/bdos, docs/disk) has "On later generations (MSX2,
          MSX2+)" (docs/spec-method.md §2 item 6, §4), its rules evaluated on the three machines' captures. LEFT: b3int's
          50 / 60 Hz blindness has no call page; CALSLT's Open [A] (a sub-slot other than 3-0) is partly measured now.
          WAS: a rule that names its generation, [M] on the three machines,
          MSX2 and MSX2+ separately (e.g. INIT* clear RG1SAV bit 7; SETTXT no longer computes RG3/5/6SAV; WRTPSG
          forces R7 bit 7; the BDOS / disk entries return with interrupts ON on all three MSX2s).
      (c) ✅ DONE 2026-11-23: sent to the C-BIOS session with the c0c0b31 rebase reply (inbox,
          2026-11-23-zerobas-rebased-on-c0c0b31.md). WAS: the C-BIOS MSX2 findings (where it keeps MSX1 behaviour the MSX2 changed, or matches neither) to the
          C-BIOS session -- after (a), so no finding rests on a probe that cannot run there.
      (d) the UNKNOWNs listed in each triage file. ✅ 2026-11-23: OUTDLP's $85 / $FF conversion is the JAPANESE
          machines' (the CF-3300, a Japanese MSX1, converts as the HB-F900), not the MSX2's; WRTPSG's R7 bit 7 is the
          MSX2s' PSG (bits 7 / 6 read 1 / 0 through the ports too -- probes/bios/spec/xpsgr7.asm), R-WP-REG holds.
          ✅ 2026-12-02: the disk triage's "SDATE month 6 -> 4" -- new probes/bios/spec/xbsys4.asm (SDATE 2025-m-15 + GDATE,
          every month) on the three MSX2s: GDATE returns each month as set, weekday right ([AE_xbsys4_run1.out](../../evidence/AE_xbsys4_run1.out),
          [AE_xbsys4_run2.out](../../evidence/AE_xbsys4_run2.out)); 🔮 "SDATE is clean, the stamp is not": HIT. It is the FILE STAMP path
          ✅ SAME DAY, probes/bios/spec/xbstamp.asm: FMAKE's stamp is two months LOW exactly when SDATE moved the month
          BACK (the first after start-up -- the clock at 2026-12 --, June after December), right for every rise, an $FF-
          prefilled FCB no different; the MSX1 references and zerobas stamp every month as set (docs/bdos/FILES.md, later
          generations). 🔮 "the prefill is the cause": MISS. Settled as an MSX2 GEN difference.
          ✅ 2026-12-02: finding 8 (the NMS 8250's lost WRABS) -- probes/bios/spec/xbabs3.asm: it is the FIRST DISK ACCESS
          after start-up when that is a write (sector 21 first: lost; sector 20 afterwards: kept, twice); a read first and
          every write lands. The F900, WSX, VG-8020 and zerobas keep it (docs/bdos/WRABS.md). 🔮 "first write lost": HIT
          on the second probe -- the first (a read before the writes) had predicted it and every write landed, which is
          what pointed at the first ACCESS. The same probe on the disk and cf3300 rows is round 4 of
          docs/bdos/SYSTEM.md, R-BS-DATE4 -- holds on both MSX1 references and on zerobas ([XBSYS4_run1.out](../../evidence/XBSYS4_run1.out), [XBSYS4_run2.out](../../evidence/XBSYS4_run2.out)).
      📋 **WHAT IS LEFT (audit 2026-12-15):** (d)'s UNKNOWNs not yet settled -- vdp: FILVRM's carry at HL $5234, the
        all-VRAM sums after TOTEXT from SCREEN 2 / 3, the FS-A1WSX's F7 text (MSX2+ or machine); gfx: BEEP's E ($04 JP /
        $07 EU: model or locale), CMASK for X > 255, U2 (b8save on C-BIOS MSX2); slots: U2 (where XSET stops on C-BIOS
        MSX2). And (b)'s LEFT: b3int's 50 / 60 Hz blindness has no page; CALSLT's other-sub-slot [A].
      ✅ **CLOSED 2026-12-30**: what was left is settled or gone. BEEP's E goes with the country (4 on Japanese machines, 7 on the European NMS 8250 and HB-F700P); the seventh
        function key is `load"` on every MSX2+ and turbo R asked and `cload"` on the MSX2s, on zerobas too; FILVRM's carry was the same for nine addresses on five machines;
        MAPXYC's mask past X 255 has no meaning and isn't measured further. Screens after TOTEXT are compared by the screen sweep, slots by [sharedslot_probe.py](../../probes/disk/sharedslot_probe.py).
        The two U2 were about C-BIOS builds that are no longer made. The rule at the top stands in [spec-method.md](../../docs/spec-method.md).
