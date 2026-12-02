- [ ] **CTRL-C / CTRL-S DURING CONSOLE OUTPUT, AND THE LINE-EDITING KEYS THROUGH BASIC's $F37D -- NOT MEASURED (D-CTLOUTPUT,
      filed 2026-11-26 when D-BUFINCTL closed).**
      🎚️ TIER 3 — common errors: Ctrl-C is how a user stops a long `TYPE` or `DIR`; Ctrl-S pauses it.
      🤖 **AUTONOMOUS** — measure first, with the D-BUFINCTL harnesses.
      D-BUFINCTL fixed the keys at the LINE INPUT (BDOS $0A) under MSX-DOS. Not measured: (1) Ctrl-C and Ctrl-S typed
      WHILE output runs (`TYPE` of a long file, `DIR`): does the CF-3300 stop / pause, and through which call (CONST,
      the output path)? Ctrl-S at the PROMPT is stored, not a pause (AE_bufinctl_keys.out) -- so the pause, if any, is
      an output-side check. (2) The same keys through $F37D's BUFIN from a BASIC program: zerobas keeps storing them
      there (cinl_ctl tests DISKVE's high byte, 0 under BASIC); the CF-3300 under BASIC points BREAKV ($F325) into its
      own ROM, so it may treat Ctrl-C differently. Harnesses: probes/disk/disk_probe_bufinctl.py (BUFINX.COM's
      buffer) and disk_probe_dosctl.py (the session's screens and printer).
      📏 **(1) MEASURED (2026-12-02; [ctlout_probe.py](../../scratchpad/ctlout_probe.py) -- a 200-line BIG.TXT, `TYPE BIG.TXT` at
      A>, keys injected 1 s into it; [AE_ctlout1.out](../../scratchpad/AE_ctlout1.out), [AE_ctlout2.out](../../scratchpad/AE_ctlout2.out)):** the CF-3300 checks the keyboard
      on the OUTPUT side; zerobas does not.
        key(s) during TYPE        CF-3300                                   zerobas
        none                      the whole file, A> at 30.5 s              the whole file, A> at 18.25 s
        Ctrl-C                    stops: `^C`, A> (4.5 s)                   ignored: the whole file
        Ctrl-S, SPACE 3 s later   both keys eaten, A> clean (31.25 s)       ignored; the SPACE lands at A>
        Ctrl-S, Ctrl-C 3 s later  stops: `^C`, A> (5.5 s)                   ignored; then `A>^C` at the prompt
        `x`                       kept: `A>x` (type-ahead)                  LOST (the key typed while the disk
                                                                            read masks interrupts: D-FDCDI's class)
        Ctrl-S, `x` 3 s later     the `x` eaten (the resume key), A> clean  ignored; `A>x`
      So, as CP/M's console output: a pending ^C aborts (to A>, as the line input's ^C: cc_break); a pending ^S waits
      for the next key, and that key is consumed -- ^C then aborts; any other pending key stays in the buffer.
      🔍 Not explained: Ctrl-S + SPACE 3 s later took 31.25 s on the CF-3300 against 30.5 s -- a 0.75 s pause where
      ~3 s was expected (the key may not be seen until an output batch ends). Not relied on.
      WHERE zerobas's output goes (zerobas only, conout_body's callers by return address during the TYPE): $D88A
      (MSXDOS.SYS's dispatcher) 6889 times, $F1D3 4 -- both outside the disk ROM; the line input's echo (cinl_echo)
      calls conout_body from INSIDE it. Rule for a fix: check the keyboard in conout_body only when the caller's
      return address is >= $8000 and MSX-DOS runs (DISKVE + 1 != 0), never on the DIRIO (C = 6 at $D88A) path --
      the CF-3300 STORES ^S at the prompt (AE_bufinctl_keys.out), so the echo must not pause.
      (2) (BASIC's $F37D) still not measured.
      🔨 **(1) FIXED (2026-12-02): disk/kernel.asm `co_ctl` (+ co_ctl2), called from conout_not_dispatch** -- under
      MSX-DOS, for a caller outside the disk ROM: a pending ^C is taken and the command aborts (cc_break: `^C`, the warm
      boot -- the line input's ^C); a pending ^S is taken, the next key waited for and eaten (a ^C there aborts); any
      other key stays queued (it reads the key at GETPNT, KEY_GETPNT in disk/equates.inc, without taking it). 54 B in
      the $4F8A / $5072 holes; main / sub ROMs unchanged. MEASURED with the keys at 8 s, while the lines print
      ([AE_ctlout_fix2.out](../../scratchpad/AE_ctlout_fix2.out)): Ctrl-C both stop at 9.50 s; Ctrl-S + SPACE pause ~3 s on
      both (CF 33.5 / 30.5 s, zerobas 22.25 / 19.5 s); the resuming `x` eaten on both; a typed `x` kept (`A>x`) on both.
      🔮 all four HIT. With the keys at 1 s (during the file READ) zerobas still loses them -- its disk reads mask
      interrupts, D-FDCDI's class ([AE_ctlout_fix1.out](../../scratchpad/AE_ctlout_fix1.out)); not this item. New gate `make ctlout-acceptance`
      ([disk_probe_ctlout.py](../../probes/disk/disk_probe_ctlout.py): ctrlc / ctrlsx / letter, each machine's outcome classed, the
      classes compared): every row SAME ([AE_ctlout_gate1.out](../../scratchpad/AE_ctlout_gate1.out)); 🔪 KNIFED -- the `call co_ctl` removed (disk ROM
      hash moved): ctrlc and ctrlsx DIVERGE, letter (the control) SAME ([AE_ctlout_knife.out](../../scratchpad/AE_ctlout_knife.out)).
      docs/bdos/CONOUT.md §3 written. LEFT: (2) BASIC's $F37D path, the STOP key, STROUT per character.
