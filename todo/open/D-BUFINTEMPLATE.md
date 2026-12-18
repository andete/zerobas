- [ ] **D-BUFINTEMPLATE — BUFIN (0Ah) has no template editing; the references keep the last line as a template**
      (Reported 2026-12-18 by the companion DOS project, script cmd_edit; not yet measured here.)
      🎚️ TIER 3 — the command line's editing keys: RIGHT / DOWN to recall the last command are everyday use at A>.
      Ours echoes them as `^\` / `^_` and stores them in the line.
      🤖 **AUTONOMOUS** — measure each key on the CF-3300; price it before building (the disk ROM is the hard budget).
      📋 Their report (MSX2 Technical Handbook ch.3 2.1, tables 3.5-3.7; per-key measurements in their
        docs/command/command-line.md): RIGHT / ^\ (1Ch) copies one template character, DOWN / ^_ (1Fh) the rest, DEL
        skips one, ^L / CLS skips up to the next key typed, ^X / SELECT copies up to it, INS / ^R toggles insert,
        HOME / ^K makes a new template. Our [BUFIN page](../../disk/docs/bdos/BUFIN.md)'s Ctrl-X ("dropped, and the
        next key is dropped too") and Ctrl-R ("nothing") look like these keys' effects with an empty template.
      📏 **MEASURED (2026-12-18, [AE_buftmpl.out](../../evidence/AE_buftmpl.out), [buftmpl_probe.py](../../evidence/buftmpl_probe.py),
        [buftmpl.asm](../../evidence/buftmpl.asm)):** our program calls BUFIN into buf1 (ABCDEF), overwrites buf1,
        then calls BUFIN into buf2, which arrives holding count 3 "QRS". On the CF-3300:
        - The template is the CALLER'S BUFFER as it arrives (DOWN gives QRS, not ABCDEF): no system copy of the
          last line. A count above the buffer's length ($EE in a 20-byte buffer) is no template (DOWN gives "").
        - RIGHT / ^\ copies one template character, DOWN / ^_ the rest (stops at its end); a typed key overwrites:
          it uses up one template position (RR x DOWN: QRx).
        - DEL skips one (RS). INS / ^R toggles insert; inserted keys use no position (R INS xy DOWN: QxyRS;
          R INS x INS y DOWN: QxyS); at the end it appends (DOWN INS xy: QRSxy).
        - SELECT / ^X c copies up to the first c, not including it (SELECT S: QR; ^X R: Q); c absent: nothing.
        - CLS / ^L c skips up to it (CLS R DOWN: RS; ^L S DOWN: S); c absent: nothing skipped.
        - HOME / ^K: echoes @, a new line; the line typed so far becomes the template (xyz HOME DOWN: xyz).
        - ESC starts the line over at template position 0 (RR ESC xy: xy). BS / LEFT back up line AND template
          (RR BS DOWN: QRS).
        - Each copied character is echoed as typed; Enter echoes CR only. Max length kept; a full buffer has no CR.
        Not measured: where the CF-3300 keeps its working copy (it must keep one: an insert runs the line past
        the template position, and the template is still intact). A RAM search for it was refused here; the
        design below does not need the address. Also open: the count = length boundary.
      📐 **DESIGN (synergy first):** cinl_ctl already dispatches ^X (drop the next key), ^R (nothing), ESC / ^U
        (erase), BS: each is that key's empty-template case, so the template generalises the existing editor.
        State: template position, template length, insert flag (3 B of RAM: Joost's call). The working copy:
        A) a RAM copy of the template (up to the buffer's length, 255 max) -- exact; a 256-B area, Joost's call;
        B) zero extra RAM: at entry the template moves to the END of the caller's buffer; the line grows from the
           start; exact except when inserts push the line into the unconsumed template (count + inserted > max),
           where ours loses template characters the CF-3300 would have kept (then truncated anyway past max).
      💰 PRICE: about 150 B of code (entry check and move, a shared "next template char", nine keys, two of them
        with a search; ~4 B of dispatch each), against ~25 B free in the disk ROM: a synergy carve pass first.
      ➡️ NEXT: Joost: A or B and the RAM cells; then a synergy carve for ~150 B, then build against AE_buftmpl.out.
