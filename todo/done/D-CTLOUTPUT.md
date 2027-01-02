- [x] **CTRL-C / CTRL-S DURING CONSOLE OUTPUT, AND THE LINE-EDITING KEYS THROUGH BASIC's $F37D -- NOT MEASURED (D-CTLOUTPUT,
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
      📏 **(1) MEASURED (2026-12-02; [ctlout_probe.py](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/ctlout_probe.py) -- a 200-line BIG.TXT, `TYPE BIG.TXT` at
      A>, keys injected 1 s into it; [AE_ctlout1.out](../../evidence/AE_ctlout1.out), [AE_ctlout2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_ctlout2.out)):** the CF-3300 checks the keyboard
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
      ([AE_ctlout_fix2.out](../../evidence/AE_ctlout_fix2.out)): Ctrl-C both stop at 9.50 s; Ctrl-S + SPACE pause ~3 s on
      both (CF 33.5 / 30.5 s, zerobas 22.25 / 19.5 s); the resuming `x` eaten on both; a typed `x` kept (`A>x`) on both.
      🔮 all four HIT. With the keys at 1 s (during the file READ) zerobas still loses them -- its disk reads mask
      interrupts, D-FDCDI's class ([AE_ctlout_fix1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_ctlout_fix1.out)); not this item. New gate `make ctlout-acceptance`
      ([disk_probe_ctlout.py](../../probes/disk/disk_probe_ctlout.py): ctrlc / ctrlsx / letter, each machine's outcome classed, the
      classes compared): every row SAME ([AE_ctlout_gate1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_ctlout_gate1.out)); 🔪 KNIFED -- the `call co_ctl` removed (disk ROM
      hash moved): ctrlc and ctrlsx DIVERGE, letter (the control) SAME ([AE_ctlout_knife.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_ctlout_knife.out)).
      docs/bdos/CONOUT.md §3 written. LEFT: (2) BASIC's $F37D path, the STOP key, STROUT per character.
      📏 **(2) MEASURED (2026-12-02; [f37dbufin_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/f37dbufin_probe.py) -- an AUTOEXEC.BAS calls $F37D's BUFIN ($0A) through USR with a
      10-character buffer; at 30 s `AB`, the key, `CD`, Enter; [AE_f37dbufin1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_f37dbufin1.out), [AE_f37dbufin2.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_f37dbufin2.out)):** under Disk BASIC the
      CF-3300 applies the SAME line-editing keys as under MSX-DOS (D-BUFINCTL's table); zerobas stores every one as a
      character (cinl_ctl's "BASIC: stored, as before") and echoes none of them:
        key     CF-3300                                              zerobas
        ^C      the program is LEFT: `Ok` at once (no `^C`, no       RETURNED 5: A B $03 C D
                "Break"); the `CD` typed after is a direct line
        ^X      RETURNED 3: A B D (itself and the next key go)        RETURNED 5: A B $18 C D
        ^E      RETURNED 5: A B $05 C D, echoed `^E`                  RETURNED 5, the same bytes, no echo
        ^S      RETURNED 5: A B $13 C D, echoed `^S`                  RETURNED 5, the same bytes, no echo
        ^U      RETURNED 2: C D (the line erased)                     RETURNED 5: A B $15 C D
        ^P      LEFT: the printer echo turned on, no printer          RETURNED 5: A B $10 C D
                plugged -- it waits on the printer (`ABC` shown)
      ➡️ FIX (not built): cinl_ctl's BASIC branch takes the MSX-DOS rules (^X / ^U / ESC / ^R / ^N / ^P, the caret echo
      of a stored control key); ^C under BASIC goes to BASIC's `Ok` -- what zerobas offers for that (BREAKV $F325, main's
      warm start) must be READ first: D-BUFINCTL's ^C path (cc_break: `^C` + jp $0000) is MSX-DOS's warm boot and is
      wrong under BASIC, and zerobas has NO READYR / warm-start entry ($409B on an MSX) -- a main-ROM design question.
      ESC / ^R / ^N / ^H not measured here.
      🔨 **(2) FIXED BUT ^C (2026-12-02):** cinl_ctl under Disk BASIC takes the MSX-DOS rules for every key but ^C, and
      cinl_echo shows a stored control key as caret + letter there too (disk/kernel.asm). [AE_f37dbufin_fix1.out](../../evidence/AE_f37dbufin_fix1.out):
      ^X, ^E, ^S, ^U now SAME as the CF-3300 (the buffers and the `^E` / `^S` echo); ^P LEFT on both (the printer echo,
      no printer) -- the CF-3300 shows `ABC` before it waits, zerobas `AB` (conout_not_dispatch prints to the printer
      BEFORE the screen; not changed); 🔮 all five HIT. ^C still DIVERGES (stored) by design:
      🙋 **FOR JOOST:** under Disk BASIC the CF-3300's ^C at a $F37D BUFIN leaves the program to BASIC's `Ok`. zerobas
      has no published way back to the prompt: an MSX BASIC's is READYR, $409B (MSX2 TH ch. 2), which D-BASICPUB's
      ruling builds "as needed" when a measured title calls it -- here the caller would be our own disk ROM. Options:
      (a) pin READYR at $409B in the main ROM (a `jp repl`; carve 3 B there) and have the disk ROM go through it -- the
      published route, portable to any MSX BASIC; (b) the disk ROM calls zerobas's own `repl` directly -- not portable;
      (c) leave ^C stored under BASIC (today's), the rest fixed.
      📏 Disk corpus after (2)'s fix (e339fa243, [AE_f37d2_diskcorpus.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_f37d2_diskcorpus.out)): every row as after D-DOSDRVBX (AE_dbx) -- 🔮 HIT.
      🏗️ **RULED (Joost 2026-12-02): "Pin READYR at $409B"** -- the main ROM gets READYR at its published $409B (a jump
        to zerobas's prompt routine, room carved there), and the disk ROM's ^C under Disk BASIC goes through it to `Ok`,
        as the CF-3300. The published route (MSX2 TH ch. 2), so the disk ROM stays portable.
      🔨 **READYR PINNED (2026-12-02):** basic/interp.asm -- `jr bh_himem` over it, `ds $409B - $`, `readyr: jp repl` at $409B
        (7 B of main page 1: pin pads 640 -> 633). repl is the right target: entered by `jp` only, it rebuilds the
        stack, returns to direct mode and prints the prompt. Green: unit-test, nodisk, programs, diskbasic 35/35
        (evidence/AE_rr_*.out). The CF-3300's screen for ^C there: the typed `AB`, then `Ok` on a new line -- NO `^C`
        echo (evidence/AE_f37dbufin_fix1.out). ➡️ The disk side: cinl_ctl's BASIC ^C -> a CALSLT to the main ROM's
        $409B (`ld iy,(EXPTBL-1) / ld ix,$409B / jp CALSLT`, 11 B -- the slot from EXPTBL, portable to an expanded slot
        0); no pad of 11 B is free today -- after the compaction pass (Joost 2026-12-02: "I prefer both").
      ✅ **(2)'s ^C FIXED -- D-CTLOUTPUT CLOSED (2026-12-02).** cinl_ctl's BASIC branch: ^C -> cc_basic (disk/kernel.asm, 11 B in
        the room the second compaction pass made): `ld iy,(EXPTBL-1) / ld ix,$409B / jp CALSLT` -- READYR in the main
        ROM's slot. 🔮 "both LEFT, the typed CD at the prompt on both": HIT ([`AE_rr3_ctlc.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_rr3_ctlc.out)): the CF-3300 `AB` /
        `Ok` / `CD` / `Syntax error` / `Ok`, zerobas the same lines with its `ZB` prompt (the documented prompt choice).
