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
      ➡️ NEXT: on the CF-3300, through BUFINX.COM (probes/disk/disk_probe_bufinctl.py's buffer view): each key with a
        template line, what the buffer and the screen get; where the template lives (BUFIN's own buffer, or a copy).
        Then a byte estimate and a choice for Joost if it does not fit.
