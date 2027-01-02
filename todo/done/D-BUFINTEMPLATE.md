- [x] **D-BUFINTEMPLATE — BUFIN (0Ah) has no template editing; the references keep the last line as a template**
      (Reported 2026-12-18 by the companion DOS project, script cmd_edit; not yet measured here.)
      🎚️ TIER 3 — the command line's editing keys: RIGHT / DOWN to recall the last command are everyday use at A>.
      Ours echoes them as `^\` / `^_` and stores them in the line.
      🤖 **AUTONOMOUS** — measure each key on the CF-3300; price it before building (the disk ROM is the hard budget).
      📋 Their report (MSX2 Technical Handbook ch.3 2.1, tables 3.5-3.7; per-key measurements in their
        docs/command/command-line.md): RIGHT / ^\ (1Ch) copies one template character, DOWN / ^_ (1Fh) the rest, DEL
        skips one, ^L / CLS skips up to the next key typed, ^X / SELECT copies up to it, INS / ^R toggles insert,
        HOME / ^K makes a new template. Our [BUFIN page](../../disk/docs/bdos/BUFIN.md)'s Ctrl-X ("dropped, and the
        next key is dropped too") and Ctrl-R ("nothing") look like these keys' effects with an empty template.
      📏 **MEASURED (2026-12-18, [AE_buftmpl.out](../../evidence/AE_buftmpl.out), [buftmpl_probe.py](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/buftmpl_probe.py),
        [buftmpl.asm](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/buftmpl.asm)):** our program calls BUFIN into buf1 (ABCDEF), overwrites buf1,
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
      📏 **HOW THE REFERENCE DOES IT (2026-12-18, [AE_buftmpl_watch.out](../../evidence/AE_buftmpl_watch.out), `--watch`):**
        write watchpoints on our buf2 and on $DA40-$DA55 (the MSX-DOS kernel's copy of the caller's buffer, the DE
        its $50E0 call passes), registers only. The kernel copies the caller's buffer to $DA40 and back (one block
        copy, BC = max + 1, on both machines: Microsoft's code). Inside $50E0 the CF-3300 never writes $DA40 while
        keys are typed: it builds the line at $F459 and at Enter writes the count ($DA41), block-copies the line
        from $F459 ($DA42..) and the CR. So the template is $DA40 itself, untouched for the whole edit, and the line
        lives at $F459, in KBUF ($F41F-$F55D, BASIC's crunch buffer, idle under MSX-DOS; $F459 to BUF $F55E is 261
        B, a 255-character line). docs/ram-atlas.md already shows the references' DOS writing $F459-$F46D and ours
        nothing in $F423-$F4C4. Ours writes each key into $DA40 as it comes, over the template.
        During the edit the CF-3300 writes only the line's characters ($F459 on) to $F41F-$F4C4: the state is in
        registers (B line length, C max, D insert flag, E template length, HL the template pointer into $DA42..).
        Also open: the count = length boundary.
      📐 **DESIGN (the reference's):** conin_line_body builds the line at $F459 and leaves $DA40 alone until Enter
        (count, block copy, CR). The template is $DA40's count and characters (no template when count > max). The
        keys read the template at their own position; no collision is possible. cinl_ctl's existing ^X / ^R / ESC /
        BS arms become the general keys. RAM: the line at $F459, the reference's own address (Joost's ruling of
        2026-11-28: the reference's addresses cell by cell); the state in registers, as the reference: no cells.
      💰 PRICE: about 150 B of code, against ~25 B free: a synergy carve pass first.
      ✅ **MEASURED MORE (2026-12-18), evidence/AE_buftmpl_qrqs.out:** SELECT / CLS search from the character AFTER the
        current one (^X Q over QRQS copies QR); UP does nothing; BS backs the template up whenever insert is off,
        also after DEL and at an empty line (DEL BS DOWN gives QRQS); DEL past the end leaves nothing.
      ✅ **BUILT AND VERIFIED ON A TEST-ONLY ROM (2026-12-18):** the editor (the reference's design: the line at
        ED_LINE $F459, the template left in the caller's buffer, the state in registers B C D E HL, ED_TLEN in
        CONIN_MAX's old cell) matched the CF-3300 on all 75 rows (AE_buftmpl rows, --garbage, --tpl QRQS), and
        --watch ins shows the CF-3300's write sequence byte for byte (F459.. while typing; DA41..DA47 at Enter).
        The test ROM made room by shortening the disk-error texts and stubbing WRRND's extension and MKI$, so it
        is not shippable; the editor is parked as a patch (local scratch).
      💰 **THE REAL PRICE:** the editor is ~300 B against the ~100 B one it replaces: the runtime region ($7FC0 pin)
        runs 124 B over by scratch/measure.sh, which counts the dead FDC window as room, so ~190 B real; the whole
        ROM has ~50 B in 1-10 B pads.
      ✅ **DONE (2026-12-19):** the room came from D-BASCHANBDOS (Disk BASIC's channels on the kernel's WRBLK /
        RDBLK, the private record engine retired: ~500 B), the synergy the helicopter view found, not a carve. The
        editor is in conin_line_body; ed_put / ed_erase1 / ed_find / ed_msg moved below $607B and ms_bins (H.BINS)
        below $4E4B so the runtime region ends under the FDC window. On the real ROM: all 99 rows of
        buftmpl_probe.py (plain, --garbage, --tpl QRQS) SAME as the CF-3300; --watch ins writes the same 33
        addresses in the same order; bufinctl 11/11, dosctl, ctlout, dossession 31/31, dosbasic, BDOS acceptance,
        Disk BASIC acceptance 35/35, unit 110 pass. disk/docs/bdos/BUFIN.md describes the template keys.
        Not measured: a maximum of 0 or 255, a template count equal to the maximum.
