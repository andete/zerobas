- [ ] **D-FMTKEYS — CALL FORMAT's keys: the references re-ask the drive and answer Bad parameter; zerobas does not**
      🎚️ TIER 6 — every error (the dialogue's wrong keys; fmt_dlg's own header says "other keys ignored --
      unmeasured, TIER 6"). The wording ("and strike a key when ready" vs the CF-3300's "Strike a key when ready") is
      Joost's ruling of 2026-11-10 (disk/kernel-dskfmt.asm fmt_dlg) and not part of this item.
      🤖 **AUTONOMOUS** — measured; fix in fmt_dlg (disk/kernel.asm), from BASIC and from MSX-DOS alike.
      📏 **MEASURED (2026-12-04, evidence/AE_step2_format.out, rows format / fmtbad / fmt1; CF-3300, VG-8020 + NMS
        1200, zerobas DISK):** (1) drive key `C`: both references print "Drive name? (A,B)" again; ours echoes C and
        shows the menu (and formats A). (2) choice `9`: both references echo it, print "Strike a key when ready", take a
        key, then "Bad parameter" and Ok (the disk untouched: DSKF 706 after); ours ignores 9 (and A) and waits for 1..4.
        (3) the choice typed as `2` + Enter: both references wait for a further key at "Strike a key when ready" (the
        Enter is not it); ours takes the Enter as the key and formats at once -- so a line typed after it reaches BASIC.
        The happy path agrees: "Format complete", DSKF 354 (choice 2) / 351 (choice 1) on ours and the CF-3300.
      ➡️ **STEPS:** (1) whether the references FLUSH the key buffer before "Strike a key" (KILBUF) or skip an Enter only
        -- type `2` then two keys; (2) the drive prompt: which keys re-ask (lower case? B on one drive?); (3) fmt_dlg:
        re-ask, "Bad parameter" (which ERR, if any: under ON ERROR), the flush; price it in the disk ROM (D-FOREIGNBASIC's
        room rules: carve main, not here).
      📋 **CTRL-C, reported 2026-12-18 by the companion DOS project (scripts cmd_format2 / cmd_open_wp; CF-3300, VG-8020 +
        HBD-F1, NMS 8250):** under MSX-DOS, Ctrl-C at FORMAT's drive question and at "Strike a key when ready" both
        print "Aborted" and return to A> with the disk untouched. Ours echoes it at the drive question (`{03}`) and
        shows the menu, taking it as a drive; at "strike a key" ours takes it as the key and formats. (The key prompt's
        wording is Joost's ruling; only the key is in question.) Their cmd_format2 is judged on our ROM only once (1)
        and this match. A DOS item: first under the 12-18 focus whatever its tier.

