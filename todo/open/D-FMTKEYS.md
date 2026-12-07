- [ ] **D-FMTKEYS — CALL FORMAT's KEYS, MEASURED: THE REFERENCES ASK THE DRIVE AGAIN, ANSWER A BAD CHOICE "Bad parameter", AND DO NOT TAKE A TYPED-AHEAD KEY AS "STRIKE A KEY"; OURS DOES NONE OF THE THREE**
      🎚️ TIER 6 — every error (the dialogue's wrong keys; fmt_dlg's own header says "other keys ignored --
      unmeasured, TIER 6"). The wording ("and strike a key when ready" vs the CF-3300's "Strike a key when ready") is
      Joost's ruling of 2026-11-10 (disk/kernel-dskfmt.asm fmt_dlg) and not part of this item.
      🤖 **AUTONOMOUS** — measured; fix in fmt_dlg (disk/kernel.asm), from BASIC and from MSX-DOS alike.
      📏 **MEASURED (2026-12-04, scratchpad/AE_step2_format.out, rows format / fmtbad / fmt1; CF-3300, VG-8020 + NMS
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
