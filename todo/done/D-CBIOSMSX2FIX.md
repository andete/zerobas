- [x] **D-CBIOSMSX2FIX — Fix C-BIOS's MSX2 / MSX2+ sub-ROM where D-MSX2SPEC measured it wrong**
      🎚️ TIER 1 — Joost 2026-12-21: after the build change, "test and complete the msx2 and higher bios calls".
      🤖 **AUTONOMOUS** — one fix at a time in cbios/src, measured by `make msx2stage-acceptance` (D-MSX2STAGE).
      🧭 **JOOST 2026-12-03: zerobas takes it on -- D-MSX2STAGE (after D-FOREIGNBASIC): "the prime goal is be able to use
      zerobas as a staging area for fixes for the msx2 and higher bios calls, basic comes later".** This item is the
      list that staging area works through, once D-MSX2STAGE's split exists.
      📏 **The open list is the gate's pin** (tests/msx2stage-pin.txt): every DIFFERS / OURS-NO-READING row. The way:
        edit cbios/src, `make machines`, `make msx2stage-acceptance ONLY=<probe>`, move the rows that turn SAME into
        the pin (`--update`), commit; offer a fix to C-BIOS when it is SAME on all three references. The C-BIOS
        session has the list with a HOLD on it: do not let it start on them first. The wrong results, each on its docs/msx2 page's "Differences":
        SCALXY's F (bits 6 and 7; carry agrees).
      ✅ TRIGHT / TLEFTC (2026-12-21): written in cbios/src/sub.asm from their pages; every record agrees but HB-F900
        b8's IFF2 timing reading ([evidence/AE_tright_tleftc_cbios.out](../../evidence/AE_tright_tleftc_cbios.out)); xsubmv 123 -> 27
        and xsubmv2 105 -> 24 differing bytes (what is left there: RIGHTC / LEFTC in SCREEN 2, TDOWNC's stop).
      ✅ DSPFNK (2026-12-22): the sub-ROM entry calls the main ROM's DSPFNK through CALSLT, then EI; xsubfnk SAME on all
        three rows, A / F excused as published-destroyed ([evidence/AE_dspfnk_cbios.out](../../evidence/AE_dspfnk_cbios.out)).
      ✅ DOGRPH and the sub-ROM's SCALXY (2026-12-22): the open cases measured first (xdogrph, 26 cases, the references
        agree), then written in cbios/src/sub.asm; xdogrph SAME on all three rows
        ([evidence/AE_xdogrph_msx2.out](../../evidence/AE_xdogrph_msx2.out)). SCALXY divides by 4 in SCREEN 2 and 4 too; F's
        bits 7 and 6 in SCREEN 5-8 still differ (no rule known).
      ✅ SCANR / SCANL (2026-12-22): the open cases measured first (xsubscan3, 58 cases, the references agree), then
        written in cbios/src/sub.asm for SCREEN 2-8; xsubscan and xsubscan3 SAME on all three rows
        ([evidence/AE_xsubscan3_msx2.out](../../evidence/AE_xsubscan3_msx2.out)). xsubscan2 stays DIFFERS: A / F and its log's
        busy-wait polls.
      ✅ REDCLK / WRTCLK (2026-12-22): both replaced MODE's block bits by OR, so they reached the wrong block when MODE was
        on another one; now MODE = (MODE AND $0C) OR the block. New probe xclk2 records relations instead of the time
        of day, so it can gate: SAME on all three rows, 102 cases
        ([evidence/AE_xclk2_msx2.out](../../evidence/AE_xclk2_msx2.out)); with the old code it differs.
      ✅ NVBXLN (2026-12-22): draws over DOGRPH, corners clipped and sorted; new probe xsubbox3 logs the commands of 30 cases,
        SAME on all three rows ([evidence/AE_xsubbox3_msx2.out](../../evidence/AE_xsubbox3_msx2.out)).
      ✅ NVBXFL (2026-12-22): one LMMV from the first corner, both clipped, the VDP waited for; new probe xsubfill, 28 cases,
        SAME on all three rows ([evidence/AE_xsubfill_msx2.out](../../evidence/AE_xsubfill_msx2.out)). The MSX2 references'
        extra SRCH after the fill paints nothing and is not copied.
      ⚠️ `@portlog` without an END logs every poll of a status register: a big fill logged over all of RAM and the slot
        register, which crashed the machines. Give END whenever the call can wait for the VDP.
      ⚠️ A probe that crashes a reference can leave copied ROM in its capture. biosl_run now drops the CAP line of a
        reference run that never set DONE, before it is stored or printed; msx2stage-acceptance runs xrdres on the
        MSX2+ row only, as its header asks, and its two MSX2 records are gone from tests/recorded/biosl_run.json.
      ✅ BLTMV (2026-12-22): counts NX x NY dots instead of stopping with the command, and fills the last byte with 0; new
        probe xsubbmv, 26 cases, SAME on all three rows
        ([evidence/AE_xsubbmv_msx2.out](../../evidence/AE_xsubbmv_msx2.out)).
      ✅ BLTVM (2026-12-22): goes row by row, so a row past the edge no longer shears the next ones; CDUMMY kept; a refused
        size leaves the block alone. New probe xsubbvm, 33 cases, SAME on all three rows
        ([evidence/AE_xsubbvm_msx2.out](../../evidence/AE_xsubbvm_msx2.out)). What xsubblt still counts is scratch A / F
        and S#2 as the debugger saw it.
      ✅ GRPPRT (2026-12-22): CR, control codes, the $01 prefix, the wrap and line feed, the edges, nothing drawn in SCREEN
        2-4. New probe xsubgpp3 with a font of its own, 47 cases, SAME on all three rows
        ([evidence/AE_xsubgpp3_msx2.out](../../evidence/AE_xsubgpp3_msx2.out)).
      ✅ CLS (2026-12-22): the fill bytes of SCREEN 5-7, SCRMOD above 8, the key line, the interrupt state. New probe
        xsubcls2, 51 cases, SAME on all three rows ([evidence/AE_xsubcls2_msx2.out](../../evidence/AE_xsubcls2_msx2.out)).
      ✅ CHGCLR (2026-12-22): the sub-ROM's cuts FORCLR and BAKCLR to 4 bits outside SCREEN 8. New probe xsubcc2, 54 cases
        over both entries, SAME on all three rows ([evidence/AE_xsubcc2_msx2.out](../../evidence/AE_xsubcc2_msx2.out)).
      ✅ WRTVDP (2026-12-22), both entries: R#9 and the AV control port follow R#0's bit 0, copies of R#25-27, A and B on
        return. New probe xwv2, 194 cases, SAME on all three rows ([evidence/AE_xwv2_msx2.out](../../evidence/AE_xwv2_msx2.out)).
        xchknew could take an interrupt with SP in its table; it now waits for one first, the references' captures unchanged.
      ✅ SETPAG (2026-12-22): every mode, all the copies sent, R#9's 212-line bit. New probe xsubpag, 162 cases, SAME on all
        three rows ([evidence/AE_xsubpag_msx2.out](../../evidence/AE_xsubpag_msx2.out)).
      ✅ NRDVRM / NWRVRM (2026-12-22): the sub-ROM's follow ACPAGE in SCREEN 0-4 too. New probe xnvram, 480 cases, SAME on
        all three rows ([evidence/AE_xnvram_msx2.out](../../evidence/AE_xnvram_msx2.out)). The main ROM's ($0174 / $0177)
        ignore HL there on the references; C-BIOS's do the same since the active-page fix below.
      ✅ SETC / READC / RIGHTC / LEFTC / TDOWNC / TUPC (2026-12-22): the sub-ROM's use the multicolour form in every mode below
        SCREEN 5 and SETC applies LOGOPR; the main ROM's follow the references in SCREEN 0, 1 and 5-8 too. New probe xsubgc3,
        445 cases, SAME on all three rows ([evidence/AE_xsubgc3_msx2.out](../../evidence/AE_xsubgc3_msx2.out)); xsubmv 27 -> SAME.
        Left in the main ROM's SETC: F bits 3 and 5 follow A when A is a pattern byte (the references: 0).
      ✅ SETTXT / SETT32 / SETGRP / SETMLT (2026-12-22), both entries: one register routine with SETPAG, all copies sent. New
        probe xsubsm, 170 cases, SAME on all three rows ([evidence/AE_xsubsm_msx2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xsubsm_msx2.out)).
      ✅ CHGMOD / INITXT / INIT32 / INIGRP / INIMLT (2026-12-22), both entries: the interrupt state kept, the registers set
        before the tables (from SCREEN 7 and 8 bytes went to other places), TXTCOL := $0800, R#13 kept, the key line drawn by
        the sub-ROM. New probe xsubini, 64 cases, SAME on all three rows
        ([evidence/AE_xsubini_msx2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xsubini_msx2.out)).
      ✅ The main ROM's SCANR / SCANL in SCREEN 5-8 (2026-12-22) printed a debug message; the references' give the sub-ROM's
        results, so C-BIOS forwards there. New probe xmscan, 48 cases, SAME on all three rows
        ([evidence/AE_xmscan_msx2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xmscan_msx2.out)).
      ✅ CLRSPR (2026-12-22), both entries: the whole FORCLR byte in the colour table, ACPAGE in SCREEN 1, nothing drawn in
        SCREEN 0 on an MSX2+; and CHGMOD 1-4 fill with the colours as they were before the cut to 4 bits. New probe
        xclrspr, 74 cases, SAME on all three rows ([evidence/AE_xclrspr_msx2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xclrspr_msx2.out)).
      ✅ CLRTXT (2026-12-22), a stub until now: 24 rows of spaces at NAMBAS in every mode, the cursor, LINTTB, the key line.
        New probe xclrtxt, 78 cases, SAME on all three rows
        ([evidence/AE_xclrtxt_msx2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xclrtxt_msx2.out)).
      ✅ INIPLT, RSTPLT, GETPLT, SETPLT, CHGMDP (2026-12-22): SCREEN 0 at 40 columns used the 80-column palette table;
        GETPLT's second VRAM read came too soon and could return the first byte; numbers from $80 up wrapped. New probe
        xplt2, 113 cases, SAME on all three rows ([evidence/AE_xplt2_msx2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xplt2_msx2.out)).
      ✅ DELLNO and INSLNO (2026-12-22), missing until now, and the main ROM's EOL they end in: with H past the row's end EOL
        cleared far too much, and in SCREEN 5-8 it followed ACPAGE. New probe xdlnm, 117 cases, SAME on all three rows
        ([evidence/AE_xdlnm_msx2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xdlnm_msx2.out)).
      ✅ PUTVRM (2026-12-22), missing until now. New probe xputvr, 69 cases, SAME on all three rows
        ([evidence/AE_xputvr_msx2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xputvr_msx2.out)).
      ✅ KYKLOK and PUTCHR (2026-12-22), missing until now: they work when the main ROM's character set is Japanese and return
        at once otherwise, as the references do. New probe xkana, 35 cases, SAME on all three rows
        ([evidence/AE_xkana_msx2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xkana_msx2.out)).
      ⚠️ A VRAM checksum that only rotates and adds cannot see which byte fills a long run. Mix the address in, as xclrspr and
        xsubini do now.
      ✅ Leaving SCREEN 10-12 (2026-12-22): the mode calls and CHGMDP clear YJK, YAE, MSK and SP2 in R#25, so a program that ends
        in SCREEN 12 no longer leaves the next mode in YJK. New probe xyjk, 276 cases: 63 calls in SCREEN 8, 10, 11 and 12
        ([evidence/AE_xyjk_msx2.out](../../evidence/AE_xyjk_msx2.out)).
      ✅ The font of the text modes (2026-12-22), MSX1 too: INITXT, INIT32 and CHGMOD 0 and 1 load it from CGPNT, from any slot;
        C-BIOS always loaded its own. New probe xfont, 18 cases, SAME on the VG-8020 and all three rows
        ([evidence/AE_xfont_msx1.out](../../evidence/AE_xfont_msx1.out), [evidence/AE_xfont_msx2.out](../../evidence/AE_xfont_msx2.out)).
      ✅ SCREEN 10's pixels (2026-12-22): the calls that draw or read pixels work in 16 palette colours there and keep the YJK
        bits around them; C-BIOS drew SCREEN 8 bytes. GRPPRT also moves CLOC and CMASK to the character, and NVBXFL returns
        A = 0. New probe xsc10, 158 cases, SAME on all three rows
        ([evidence/AE_xsc10_msx2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xsc10_msx2.out)). That closes the SCREEN 10-12 pass over the calls
        fixed so far.
      ✅ The active page in the main ROM (2026-12-22): NSETRD, NSETWR, NRDVRM, NWRVRM, BIGFIL and FILVRM address VRAM as the
        references for every ACPAGE and mode; CLS clears in the active page; CHGMOD 4 sets ACPAGE to 0 before it writes, so its
        sprite colours no longer land in another page. New probe xacpg, 70 cases, SAME on all three rows
        ([evidence/AE_xacpg_msx2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xacpg_msx2.out)); xbf and xnvmain are SAME now. The MSX1 ROM no longer
        carries these calls, which nothing there reached.
      ✅ NEWPAD, VDPSTA, CHKNEW (2026-12-22): NEWPAD fetches a device for 12 and 16 only and returns with interrupts on; VDPSTA
        returns with them off; CHKNEW keeps A. A and the interrupt state match in all 373 NEWPAD calls
        ([evidence/AE_xsubpads_c.out](../../evidence/AE_xsubpads_c.out)); F and scratch registers stay different.
      ✅ BEEP and the clock chip's defaults (2026-12-22): start-up writes the region's settings to the clock chip when they are not
        valid, as measured on all three references ([evidence/AE_xclkboot_msx2.out](../../evidence/AE_xclkboot_msx2.out)); BEEP plays
        the sound SET BEEP stored, from both ROMs, with the same PSG writes. New probe xbeepq, SAME on all three rows.
      ✅ The MSX1 ROM holds MSX1 code only (2026-12-22): VDPSTA, CHKNEW and the 128 KB VRAM calls were in it, reached by nothing;
        164 bytes are free below $0B18 now, 8 before. `make basic-reloc` checks it (tools/check_cbios_dead.py).
      ✅ PROMPT, SDFSCR and SETSCR (2026-12-22), no-ops before: the settings, the prompt and the interrupt state match all three
        references in every case ([evidence/AE_xsubscr_c.out](../../evidence/AE_xsubscr_c.out),
        [evidence/AE_xsubpmt_c.out](../../evidence/AE_xsubpmt_c.out)). The start-up also sets VDP registers 20-22 (colour burst): a
        `ret` in front of that code had kept it from running.
      ✅ The start-up applies the clock chip's settings (2026-12-22), at the moments measured on all three references: the screen adjust
        before the cartridges, the rest after them ([evidence/AE_xbootset_msx2.out](../../evidence/AE_xbootset_msx2.out)).
      ✅ The BLT calls in SCREEN 10-12 (2026-12-22) move plain bytes, as in SCREEN 8, on the reference and on C-BIOS: nothing to fix.
        New probe xbltyjk, 37 cases, SAME on all three rows ([evidence/AE_xbltyjk_msx2.out](../../evidence/AE_xbltyjk_msx2.out)).
      ✅ CHKSLZ stays as it is (2026-12-22): one reference returns after 18 s, one crashes, one starts up again, so there is no
        behaviour to match ([docs/msx2/main/CHKSLZ.md](../../docs/msx2/main/CHKSLZ.md)).
      ✅ BLTVD, BLTDV, BLTMD and BLTDM (2026-12-22), stubs until now: the sub-ROM moves the data, blt_file in the MSX2 main ROM does the
        file calls through the BDOS, and the FCB and buffer are on the caller's stack, so no RAM is claimed. 38 cases, the saved files
        included, match all three references ([evidence/AE_xsubbltd_msx2_decoded.out](../../evidence/AE_xsubbltd_msx2_decoded.out));
        msx2stage-acceptance runs them now.
      ⚠️ biosl_run gave our MSX2 machines no disk, a rule from before they had a drive. An `@disk` probe there measured nothing.
      ✅ KNJPRT (2026-12-22), a stub until now: measured first in every screen mode, at the edges and for every row of codes, with our own
        test font in all six machines. All 96 cases match on the three rows; the MSX1 ROMs are unchanged.
      ✅ RAM across a soft reset (2026-12-22): the start-up logo of the MSX2 and MSX2+ builds overwrote $C000-$EA7F, which all five
        machines measured keep; it puts the RAM back now ([docs/msx2/concepts/start-up-ram.md](../../docs/msx2/concepts/start-up-ram.md)).
        New probe xramkeep; xf4reset gives a reading now and differs in the boot time only.
      ✅ Every biosl_run run starts with an empty clock chip (2026-12-22). openMSX kept its memory from run to run, so colours set by one
        probe reached the next: xsubbltd's recording held such a colour and differed on the CI machine, and the byte counts moved
        from run to run. Two runs give the same counts now, and xmode's are the CI machine's.
      ✅ CLOSED 2026-12-22: no published MSX2 / MSX2+ call is a stub any more. The rows still DIFFERS differ in registers and flags the
        call does not define (SCALXY's F bits 6 and 7 among them: no rule found), in timing, or in something chosen; each call's
        docs/msx2 page says which. The fixes are offered to C-BIOS.
