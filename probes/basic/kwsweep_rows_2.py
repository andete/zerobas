# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""basic_probe_kwsweep's SWEEP rows, part 2 of 6: literal data, in sweep order. The row format and
the rules for a row are in basic_probe_kwsweep.py, above SWEEP."""
from __future__ import annotations

ROWS: list[tuple[str, str, str | None, str, str]] = [

    # More words that separate through an error, each measured on both machines first
    # (scratchpad/kwdrain_misc2.py). Bare ATTR$ raises Illegal function call rather than a
    # Syntax error, so it is an MSX1 BASIC token.
    # `NEW` has no row: `10 NEW` + RUN is `Syntax error in 10` here and `Ok` on the VG-8020,
    # with `CLEAR` in the same position accepted on both. That is filed as a defect in
    # TODO.md, which attributes the keyword better than a permanently divergent row would.
    # PDL(13) is not used: it raises Illegal function call, but the stub shape also errors
    # there (subscript out of range), so the two separate only by error phrase. PDL uses the
    # value instead: `PDL(0)` is out of range and raises while a stub answers 0, but `PDL(1)`
    # reads 255 on both machines against a stub's 0, and a value differential says more than
    # an error one (scratchpad/kwdrain_pdlchk.py).
    ("pdlkw",     'a=pdl(1)',    'PRINT"[";PDL(1);"]"',       "direct",
     "D-KWDRAIN: 255 on both; an absent PDL parses as an array and reads 0"),
    ("padkw",     'a=pad(0)',    'PRINT"[";PAD(9);"]"',     "direct",
     "D-KWDRAIN: 9 is outside PAD's range -> Illegal function call; an undefined array auto-dims to 10 and answers 0"),
    # Rows with teeth. `pdlkw` and `padkw` above read the idle line of an empty port, and 255
    # is as much a constant as 0: a PDL that answered 255 to everything passes `pdlkw`. With a
    # PADDLE plugged the value is 128, and with an ARKANOIDPAD the touch sense is -1 and the X
    # coordinate 255, all from `basic_probe_input_devices.py`'s measured table (PHASE D and
    # PHASE E). openMSX offers no host paddle to turn, so the plugged value is the most a
    # differential can reach here; it separates a real read from every constant the idle rows
    # admit.
    ("pdl_plug",  'a=pdl(1)',    'PRINT"[";PDL(1);"]"',      "direct",
     "NEEDS-PLUG:a,paddle SUBJECT:PDL FORM:read 128 with a paddle in port A, where "
     "the same expression reads 255 with the port EMPTY"),
    ("pad_plug",  'a=pad(0)',    'PRINT"[";PAD(0);"]"',      "direct",
     "NEEDS-PLUG:a,arkanoidpad SUBJECT:PAD FORM:touch-status -1: the pad is being "
     "touched. An empty port reads 0, and so does a stub"),
    ("pad_plug_b",'a=pad(1)',    'PRINT"[";PAD(1);"]"',      "direct",
     "NEEDS-PLUG:a,arkanoidpad SUBJECT:PAD FORM:coordinate 255: index 1 is the X "
     "COORDINATE, a different quantity from index 0's sense bit"),
    # PAD's switch, whose only input is a host mouse button on a focused openMSX window, so
    # there is no exec here and the verdict is carried from
    # scratchpad/kwsweep-window-carry.json (see _WIN_TAG). Measured windowed with the rp2040
    # rig holding mouse button 2: the VG-8020 read PAD(3) = -1 while held and 0 otherwise
    # (scratchpad/rigfw_window_touchpad_run.out); zerobas read 0 throughout before the PAD
    # trace fix, and -1 while held after it
    # (scratchpad/rigfw_window_touchpad_zb_after_run.out).
    ("pad_win_switch", 'a=pad(3)', None, "direct",
     "NEEDS-WINDOW:switch SUBJECT:PAD FORM:switch -1 while the pen switch is held, "
     "0 released -- both machines, windowed, 2026-09-27"),
    # The control for the key-matrix rig; it comes first. Every STICK/STRIG/PDL row in this
    # file reads the idle value, 0, which is what a stub returns, so none of them can
    # separate. This row holds the space bar (matrix row 8, bit 0) down for the whole RUN and
    # waits up to 120 frames for `STRIG(0)` to answer -1.
    # It is the control, not a keyword row: it carries no `FORM:` tag and awards nothing. If it
    # reads `[1w 0 ]` the rig is not reaching the matrix and nothing that depends on it may be
    # believed.
    # The wait counts frames (`TIME`), never iterations, and the `IF` that reads STRIG sits on
    # its own line: a false condition skips the rest of the line.
    ("strig_hold", 'a=strig(0)',
     'S=0:T=TIME:W$="WWWWWWWWWWWWWWWWWW":IF STRIG(0)THEN S=-1:V$="VVVVVVV":IF S=0 AND TIME-T<120 THEN 20:PRINT"[1w";S;"]"',
     "stored",
     "NEEDS-HOLD:8,0x01 SUBJECT:STRIG FORM:space-bar the SPACE BAR HELD DOWN: -1, "
     "where every other input-device row in this file reads the idle 0 a stub also "
     "returns. \U0001f534 IT IS ALSO THE RIG'S CONTROL, AND THAT IS NOT A CONFLICT: if it "
     "ever reads `[1w 0 ]` the matrix is not being reached and STRIG loses the form "
     "in the same breath -- one row, both jobs, and the failure is loud either way."),
    # The joystick-port forms, with a real stick. The RP2040-Zero is held in the named state
    # for the whole case (NEEDS-RIG:, see _RIG_TAG), and each row polls for up to 120 frames
    # like the hold rows above. Every row prints a second reading that must stay idle
    # (STICK(0) with no key held, or the other trigger), so a routine that ignored `n` and
    # read one source for all of them cannot pass.
    ("stick_rig", 'a=stick(1)',
     'S=0:T=TIME:W$="WWWWWWWWWWWWWWWWWW":IF STICK(1)THEN S=STICK(1):V$="VVVVVVV":IF S=0 AND TIME-T<120 THEN 20:PRINT"[3s";S;STICK(0);"]"',
     "stored",
     "NEEDS-RIG:upright SUBJECT:STICK FORM:joystick-port 2 = UP-RIGHT, off port A's "
     "direction LINES (the PSG), with STICK(0) -- the cursor keys, nothing held -- "
     "still 0 beside it. A direction CODE, not a flag: a stub or a keyboard read "
     "cannot produce `2 0`"),
    ("stick_rig_b", 'a=stick(1)',
     'S=0:T=TIME:W$="WWWWWWWWWWWWWWWWWW":IF STICK(1)THEN S=STICK(1):V$="VVVVVVV":IF S=0 AND TIME-T<120 THEN 20:PRINT"[3w";S;"]"',
     "stored",
     "NEEDS-RIG:downleft SUBJECT:STICK 6 = DOWN-LEFT: the other diagonal, two "
     "different lines, so `stick_rig`'s 2 is a decode and not a constant"),
    ("strig_rig", 'a=strig(1)',
     'S=0:T=TIME:W$="WWWWWWWWWWWWWWWWWW":IF STRIG(1)THEN S=-1:V$="VVVVVVV":IF S=0 AND TIME-T<120 THEN 20:PRINT"[3t";S;STRIG(3);STRIG(0);"]"',
     "stored",
     "NEEDS-RIG:trig1 SUBJECT:STRIG FORM:joystick-trigger -1: port A's trigger A "
     "is down, and beside it STRIG(3) (port A's trigger B) and STRIG(0) (the space "
     "bar) stay 0"),
    ("strig_rig_b", 'a=strig(3)',
     'S=0:T=TIME:W$="WWWWWWWWWWWWWWWWWW":IF STRIG(3)THEN S=-1:V$="VVVVVVV":IF S=0 AND TIME-T<120 THEN 20:PRINT"[3u";S;STRIG(1);"]"',
     "stored",
     "NEEDS-RIG:trig2 SUBJECT:STRIG -1 0: trigger B alone reads through n=3, and "
     "n=1 stays 0 -- the index picks the BUTTON, not just the port"),
    ("attrkw",    'a$=attr$',    'PRINT"[";ATTR$;"]"',      "direct",
     "FORM:refuse D-KWDRAIN: bare ATTR$ raises Illegal function call -- so the word IS a token here; an undefined string variable prints empty instead"),
    ("stopkw",    'stop',        'PRINT"[T1]":STOP',        "stored",
     "FORM:break D-KWDRAIN: prints then Break in 10 on both machines; without STOP there is no Break"),
    # `CONT` is a prompt verb, so the row is a RESPOND: row. The program STOPs after [C1], and
    # `CONT` typed at the prompt must resume at the statement after the STOP. The reading is
    # `[C2]` appearing at all: without a working CONT the run ends at `Break in 10` (or
    # `Can't CONTINUE`), and a CONT that restarted the line would print [C1] and Break again.
    # NOECHO: anchored on the `RUN` echo, the window ends at the prompt the STOP returns to,
    # so both sides read `[C1]|Break in 10`, which is SUPPORTED and blind to CONT (a row that
    # agrees for the wrong reason). The marker is the last row carrying `[C2]`, which only the
    # resumed run prints; it is spelled `"[C"+"2]"` so the typed source never contains it, and
    # a missing [C2] reads ?nomarker, a refusal.
    ("contkw",    'cont',        'PRINT"[C"+"1]":STOP:PRINT"[C"+"2]"', "stored",
     "NOECHO:[C2] RESPOND:CONT FORM:resume D-CONTROW: STOP breaks after [C1]; CONT typed at the prompt resumes at the next statement and prints [C2] once"),
    # This row agrees on an error. `PRINT"[";MAX;"]"` is ERR 2 on both references and here
    # (the `[` prints, then the bare `MAX` raises), so its SUPPORTED verdict is two machines
    # failing identically. It is kept because the agreement is worth pinning (the word
    # tokenises the same way on both), but `MAX` is NO_BARE_FORM and `tier_table` does not
    # read this as happy-path evidence.
    ("maxkw",     'max',               'PRINT"[";MAX;"]"',                     "direct",
     "D-KWDRAIN: bare MAX is a Syntax error on a real machine; a stub prints 0"),
    ("strigkw",   'a=strig(0)',        'PRINT"[";STRIG(5);"]"',                "direct",
     "D-KWDRAIN: 5 is out of STRIG's 0..4 range -> Illegal function call; an "
     "undefined array auto-dims and answers 0"),
    ("onkw",      'on error goto 20', 
     'ON ERROR GOTO 20:ERROR 7:END:PRINT"[R";ERR;ERL;"]":END',  "stored", "D-KWDRAIN: FORM:on-error ON in its ON ERROR form"),
    # `ON ERROR GOTO 0` disables trapping, the form a program uses to hand an error back to
    # BASIC; only the install had a row.
    # No `NOECHO:` marker here, deliberately. When the disable works the error is untrapped
    # and the program stops, so the marker never prints and a marker-anchored capture would
    # read ?nomarker, a refusal. Echo-anchored, the capture holds the error message, and the
    # failing case holds `[0w1]` instead.
    # The padding is `A=n`, not `REM`, because REM swallows the rest of the line: padding with
    # `REM ZZZ...:ERROR 7` comments the ERROR out, no error is raised, execution falls through
    # to the handler line, and the row reads `[0w1]` on both machines, proving nothing.
    # `troff_b` gets away with REM padding only because its REMs are the last statement on
    # their lines.
    ("onkw_b",   'on error goto 0',
     'ON ERROR GOTO 40:ON ERROR GOTO 0:ERROR 7:A=1:A=2:A=3:A=4:A=5:A=6:A=7:A=8:A=9:B=1:B=2:B=3:B=4:B=5:PRINT"[0w1]":END',
     "stored",
     "SUBJECT:ON_ERROR_GOTO FORM:disable the DISABLE. With it working `ERROR 7` is "
     "untrapped and the program stops with the message; with it ignored the "
     "handler on line 40 runs and prints `[0w1]`."),
    # `ON` has three forms and the row above covers only `ON ERROR GOTO`. The index-selected
    # jump, the form a 1985 listing uses, needs separate numbered lines as targets, and
    # `as_stored` packs statements greedily into <=34-char bodies, so the packing is printed
    # before the row is written, as `runkw`'s note prescribes:
    #     10 ON 2 GOTO 20,30:PRINT"[J00]":END
    #     20 REM ZQ:PRINT"[J77]":END
    #     30 PRINT"[J99]":END
    # Three distinct readings make it discriminating: `[J99]` if the index is honoured,
    # `[J77]` if the ON jumps to the first target whatever the index, and `[J00]` if it falls
    # through without jumping.
    # The `REM ZQ` is load-bearing packing: without it the two handlers merge into one body
    # and line 30 does not exist.
    ("ongoto",   'on 2 goto 20,30',
     'ON 2 GOTO 20,30:PRINT"[J00]":END:REM ZQ:PRINT"[J77]":END:PRINT"[J99]":END',
     "stored",
     "NOECHO:[J FORM:index-goto the INDEX-SELECTED jump. `ON 2` must reach the SECOND target: "
     "[J99]. An ON that ignores the index gives [J77], one that never jumps [J00]."),
    # The GOSUB sibling. `RETURN` lands back on line 10's PRINT, so the handler's value is
    # what gets read. The greedy packer merges handlers unless the padding before each one
    # fills its body to the 34-char limit, and no padding below 22 chars does it (found by
    # search):
    #     10 ON 2 GOSUB 30,40:PRINT"[K";A;"]"
    #     20 END:REM ZZZZZZZZZZZZZZZZZZZZZZ
    #     30 A=77:RETURN:REM QQQQQQQQQQQQQQ
    #     40 A=99:RETURN
    # The two REM runs are load-bearing packing. The targets are 30,40 rather than the
    # searched 20,30 only because both are five characters, so the packing is bit-for-bit
    # unchanged (verified).
    ("ongosub",  'on 2 gosub 30,40',
     'ON 2 GOSUB 30,40:PRINT"[K";A;"]":END:REM ZZZZZZZZZZZZZZZZZZZZZZ:A=77:RETURN:REM QQQQQQQQQQQQQQ:A=99:RETURN',
     "stored",
     "NOECHO:[K FORM:index-gosub the INDEX-SELECTED subroutine call. `ON 2` must reach the SECOND "
     "target and RETURN: 99. An ON that ignores the index gives 77, one that never "
     "calls leaves A at 0."),
    # `SUBJECT:ON_INTERVAL_GOSUB` is mandatory and `ON SPRITE GOSUB`'s is not: `INTERVAL` is
    # not a keyword table entry. It is a compound reserved word (`iv_seq` = INT + "ER" + VAL,
    # basic/program.asm), so `stmt_subject` cannot see it in the crunch body and derives
    # `ON GOSUB`, crediting the INTERVAL trap's readings to a statement that already has its
    # own row (measured: a knife run recorded them under `ON GOSUB`).
    # Two of `ON`'s six trap composites get their first rows here. Both are reachable from
    # BASIC alone (an INTERVAL fires on a timer, a SPRITE collision is caused by putting two
    # sprites on top of each other), where `ON KEY`, `ON STOP` and `ON STRIG` need a key or
    # trigger pressed and wait on the injection rig.
    # The wait loops are `IF C=0 THEN <own line>` and `IF TIME-T<30`, never a `FOR`: the two
    # machines differ in interpreter speed by 2.5-3.8x, so a counted loop measures the
    # interpreter and a frame count measures the frame. Nothing may follow the `IF` on its
    # line (a false condition skips the rest of the line, not just the THEN), so each is
    # padded out to its own.
    # `C>0` and not `C`, because the number of fires before the loop exits is speed-dependent;
    # whether any fire happened is not.
    ("oninterval", 'on interval=10 gosub 40',
     'C=0:ON INTERVAL=10 GOSUB 40:INTERVAL ON:IF C=0 THEN 20:PRINT"[1q";C>0;"]":END:W$="WWWWWW":C=C+1:RETURN',
     "stored",
     "SUBJECT:ON_INTERVAL_GOSUB FORM:arm the trap FIRED: -1. Arming is not "
     "enabling, so `INTERVAL ON` is "
     "there too; the loop exits only when the handler has run"),
    # The bare form clears the handler slot (docs/spec-traps-t5-interval.md §1.6,
    # `R_bare_disarms`: 6 fires before, 0 after); it is not the same as `INTERVAL OFF`, which
    # is still ON here. 30 frames is three periods, so an `ON INTERVAL=n GOSUB` that parsed
    # and kept the handler reads 3, not 0.
    ("oninterval_b", 'on interval=10 gosub',
     'C=0:ON INTERVAL=10 GOSUB 60:INTERVAL ON:IF C=0 THEN 20:ON INTERVAL=10 GOSUB:C=0:T=TIME:IF TIME-T<30 THEN 40:PRINT"[1r";C;"]":END:W$="WWWWWWWW":C=C+1:RETURN',
     "stored",
     "SUBJECT:ON_INTERVAL_GOSUB FORM:disarm 0 fires in THREE periods after the "
     "bare form cleared the slot"),
    # The sprite pair is the sprite-trap probe's measured collision: one solid 8x8 pattern,
    # two sprites four pixels apart at (100,100) and (104,100)
    # (probes/basic/basic_probe_sprite_trap.py HIT). SCREEN 2 has no 40-column text to scrape,
    # so both rows come back to SCREEN 0 before the PRINT and carry NOECHO.
    ("onsprite", 'on sprite gosub 70',
     'SCREEN2:SPRITE$(0)=STRING$(8,255):C=0:ON SPRITE GOSUB 70:SPRITE ON:PUTSPRITE0,(100,100),15,0:PUTSPRITE1,(104,100),15,0:IF C=0 THEN 50:W$="WWWWWWWWWWWWWW":SCREEN0:PRINT"[1s";C>0;"]":END:C=C+1:RETURN',
     "stored",
     "NOECHO:[1s FORM:arm two overlapping sprites collide and the handler runs: -1"),
    ("onsprite_b", 'on sprite gosub',
     'SCREEN2:SPRITE$(0)=STRING$(8,255):C=0:ON SPRITE GOSUB 90:SPRITE ON:PUTSPRITE0,(100,100),15,0:PUTSPRITE1,(104,100),15,0:IF C=0 THEN 50:W$="WWWWWWWWWWWWWW":ON SPRITE GOSUB:C=0:T=TIME:IF TIME-T<30 THEN 70:V$="VVVVVVVV":SCREEN0:PRINT"[1t";C;"]":END:W1=55:C=C+1:RETURN',
     "stored",
     "NOECHO:[1t FORM:disarm the sprites are STILL COLLIDING and SPRITE is still "
     "ON -- 0 fires in 30 frames is the HANDLER SLOT being cleared "
     "(docs/spec-traps-t4-sprite.md §1.4 `R_bare_disarms`), which a trap that "
     "fires once per colliding frame makes unmissable: it would read ~30"),
    # The two trap composites that need a key held down, now that the matrix rig has a control
    # that says it reaches GTTRIG (`strig_hold`). Trigger 0 is the space bar, so every STRIG
    # row here holds matrix row 8 bit 0; the KEY rows hold F1 (row 6, $20) and F2 (row 6, $40).
    # The list rows are why one press is enough for the positional form: the reference fires
    # slot n for trigger n / key n (spec-traps-t2-strig.md R5, docs/concepts/interrupts-and-traps.md), so an
    # implementation that armed the last entry, or armed them all, reads the other handler's
    # value from the same single press.
    ("onstrig", 'on strig gosub 60',
     'C=0:ON STRIG GOSUB 60:STRIG(0) ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<120 THEN 40:PRINT"[1x";C>0;"]":END:W$="WWWWWWWWW":C=C+1:RETURN',
     "stored",
     "NEEDS-HOLD:8,0x01 FORM:arm the SPACE BAR held: the trap fires and the handler "
     "runs. Arming is not enabling, so `STRIG(0) ON` is there too"),
    ("onstrig_b", 'on strig gosub 60,80',
     'C=0:ON STRIG GOSUB 60,80:STRIG(0) ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<120 THEN 40:PRINT"[1y";C;"]":END:W$="WWWWWWWWWWW":C=1:RETURN:U$="UUUUUUUUUUUUUUUUUUUUUUUUUUU":C=2:RETURN',
     "stored",
     "NEEDS-HOLD:8,0x01 FORM:list-positional 1, not 2: TRIGGER 0 takes SLOT 0. A "
     "list that armed its last entry would read 2 from the same press"),
    ("onstrig_c", 'on strig gosub ,60',
     'C=0:ON STRIG GOSUB 60:ON STRIG GOSUB ,60:STRIG(0) ON:T=TIME:IF C=0 AND TIME-T<120 THEN 40:PRINT"[1z";C;"]":END:W$="WWWWWWWWW":C=C+1:RETURN',
     "stored",
     "NEEDS-HOLD:8,0x01 FORM:empty-slot-clears an EMPTY slot 0 clears the handler "
     "armed one statement earlier (spec-traps-t2-strig.md S3), so 0 fires in 120 "
     "frames with the space bar held down the whole time"),
    # The trap from a real joystick trigger: `onstrig_b`'s program with `STRIG(1) ON` for
    # `STRIG(0) ON` (same length, so lines 60 and 80 stay put). Trigger 1 is list slot 1, so
    # the second handler fires. The trigger is pulsed (rigfw.Pulser), since a trap needs a
    # press inside its wait. Triggers 1..4 are otherwise reachable only by faking the PSG
    # latch (spec-traps-t2-strig.md §7.3).
    ("onstrig_rig", 'on strig gosub 60,80',
     'C=0:ON STRIG GOSUB 60,80:STRIG(1) ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<120 THEN 40:PRINT"[3v";C;"]":END:W$="WWWWWWWWWWW":C=1:RETURN:U$="UUUUUUUUUUUUUUUUUUUUUUUUUUU":C=2:RETURN',
     "stored",
     "NEEDS-RIG:pulse+trig1 2: joystick trigger 1 takes list SLOT 1, the SECOND "
     "handler. A trap wired to the space bar only reads 0; one that took slot 0 "
     "reads 1. \U0001f534 PULSED, NOT HELD: the trap fires on a PRESS, and a trigger "
     "held since before boot read 0 on BOTH machines -- an agreeing stub value"),
    # Every ON KEY row opens with `KEY n,""`; without it the reference gave `?noecho` while
    # zerobas read cleanly, an apparatus failure that looks like a divergence. The hold lasts
    # ~12 emulated seconds and the program finishes in ~2.4, so the key auto-repeats at ~17 Hz
    # into the BASIC prompt for the rest of it; each repeat types the function key's
    # expansion, and the reference is 2.5-3.8x faster so it gets far more of them. `color ` x
    # ~160 scrolled the marker off the screen on the reference alone. An empty expansion still
    # fires the trap (docs/concepts/interrupts-and-traps.md: the event is upstream of string
    # expansion) and types nothing.
    # The sixth of `ON`'s trap composites needs a combo: Ctrl-STOP is CTRL row 6 bit $02 plus
    # STOP row 7 bit $10, two keys on different matrix rows. `@0.5/2.0` is a 2-second press
    # starting after the program is already looping; the defaults blank the reference's screen
    # outright (see `_holdtime_of`, measured one variable at a time in
    # scratchpad/ctrlstop_probe.py).
    # The arm row does not `STOP OFF` before it prints; that is the one shape that diverges.
    # With `STOP OFF` executed while the key is still down the reference finishes normally and
    # zerobas answers `Break in 50`: the reference's break is edge-triggered and consumed by
    # the trap, zerobas re-breaks on the level. Filed rather than papered over, as a tier 3
    # item; the happy path below is clean on both.
    ("onstop", 'on stop gosub 60',
     'C=0:ON STOP GOSUB 60:STOP ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<200 THEN 30:PRINT"[2q";C>0;"]":END:W$="WWWWWW":Y$="YYYYYYYYYYYYYYYYYYYYYYYY":C=C+1:RETURN',
     "stored",
     "NEEDS-HOLD:6,0x02+7,0x10@0.5/2.0 FORM:arm -1: Ctrl-STOP reached the HANDLER "
     "instead of breaking the program, which is what the statement is FOR. Without "
     "`STOP ON` the same program answers `Break in 30` -- arm is not enable"),
    # The bare form clears the handler slot (docs/spec-traps-t4-sprite.md §1.5 says T1 shipped
    # ERR 2 here where the reference accepts it; both machines accept it now). Unlike SPRITE
    # and KEY, a cleared slot with the entry still on does not swallow the event: both
    # machines break. That is the reading: `Break in 30` where the armed row reads `[2q-1 ]`,
    # and a bare form refused with ERR 2 would read `Syntax error in 10` instead.
    ("onstop_b", 'on stop gosub',
     'C=0:ON STOP GOSUB 60:ON STOP GOSUB:STOP ON:T=TIME:IF C=0 AND TIME-T<200 THEN 30:PRINT"[2r";C;"]":END:W$="WWWWWWWW":Y$="YYYYYYYYYYYYYYYYYYYYYYYY":C=C+1:RETURN',
     "stored",
     "NEEDS-HOLD:6,0x02+7,0x10@0.5/2.0 FORM:disarm the handler slot is CLEARED, so "
     "the program breaks where the armed row services"),
    ("onkey", 'on key gosub 60',
     'KEY 1,"":C=0:ON KEY GOSUB 60:KEY(1) ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<120 THEN 40:PRINT"[2a";C>0;"]":END:W$="WWWWWWWWW":C=C+1:RETURN',
     "stored",
     "NEEDS-HOLD:6,0x20 FORM:arm F1 held: the trap fires. A trapped key is DIVERTED "
     "(docs/concepts/interrupts-and-traps.md), so its expansion never reaches the screen"),
    ("onkey_b", 'on key gosub 60,80',
     'KEY 2,"":C=0:ON KEY GOSUB 60,80:KEY(2) ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<120 THEN 40:PRINT"[2b";C;"]":END:W$="WWWWWWWWWWW":C=1:RETURN:U$="UUUUUUUUUUUUUUUUUUUUUUUUUUU":C=2:RETURN',
     "stored",
     "NEEDS-HOLD:6,0x40 FORM:list-positional 2, not 1: F2 takes the SECOND slot "
     "(docs/concepts/interrupts-and-traps.md). Only `KEY(2)` is enabled, so the first slot cannot "
     "fire even if it were armed"),
    ("onkey_c", 'on key gosub ,60',
     'KEY 1,"":C=0:ON KEY GOSUB 60:ON KEY GOSUB ,60:KEY(1) ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<120 THEN 40:PRINT"[2c";C;"]":END:W$="WWWWWWWW":C=C+1:RETURN',
     "stored",
     "NEEDS-HOLD:6,0x20 FORM:empty-slot-clears 0 fires with F1 held: the empty slot "
     "cleared the handler. \u26a0\ufe0f the key is STILL SWALLOWED -- diversion follows "
     "the entry STATE, not the handler (docs/concepts/interrupts-and-traps.md) -- which is why "
     "no F1 expansion appears on the screen this row scrapes"),
    ("errorkw",   'error 7',          
     'ON ERROR GOTO 20:ERROR 7:END:PRINT"[R";ERR;ERL;"]":END',  "stored", "FORM:raise D-KWDRAIN: ERROR 7 is what raises it"),
    # Counted across the file, every `ERROR` raised is code 7, six times over, so every other
    # code's own path is unexercised and an implementation that ignored the operand and always
    # raised 7 would pass all six. 53 is `File not found`, unmistakably not 7.
    # The packing is the same shape as the row above (line 10 raises, line 20 handles) and was
    # printed before this row was written.
    # Both `ERR` and `ERL` are read, so the row separates "the right error" from "an error at
    # the right line"; either alone would agree for the wrong reason.
    ("errorkw_b", 'error 53',
     'ON ERROR GOTO 20:ERROR 53:END:PRINT"[I";ERR;ERL;"]":END',  "stored",
     "D-KWDRAIN: a DIFFERENT error code, where all six existing rows raise 7 -- "
     "`[I 53  10 ]`, MEASURED on both machines before this sentence was written. "
     "ERR returns 53 and not 7, so the OPERAND is honoured rather than a fixed "
     "FORM:raise code being raised; ERL pins it to line 10, the line that raised it."),
    ("errkw",     'a=err',            
     'ON ERROR GOTO 20:ERROR 7:END:PRINT"[R";ERR;ERL;"]":END',  "stored", "FORM:error-code D-KWDRAIN: ERR reads 7, the code raised"),
    ("erlkw",     'a=erl',            
     'ON ERROR GOTO 20:ERROR 7:END:PRINT"[R";ERR;ERL;"]":END',  "stored", "FORM:error-line D-KWDRAIN: ERL reads 10, the line that raised"),
    ("resumekw",  'resume next',      
     'ON ERROR GOTO 30:ERROR 7:PRINT"[U";A;"]":END:A=5:RESUME NEXT', "stored", "FORM:next D-KWDRAIN: the handler RESUMEs NEXT and control reaches the PRINT; without it nothing prints"),
    # RESUME's other two destinations. All three forms continue in a different place, so each
    # needs a reading no other form can produce, and both rows below need exact numbered lines
    # (verified with `omsx_repl.as_stored`, padded with long assignments because `REM`
    # swallows the rest of its line).
    #   bare: the handler repairs the cause (B=9) and RESUME re-runs the statement that
    #   failed, so `SQR(B)` succeeds the second time and A is 3. RESUME NEXT would skip it and
    #   print 0, the value an unassigned A already has, which is why the repaired value must
    #   be non-zero.
    ("resumekw_b", 'resume',
     'ON ERROR GOTO 40:B=-1:W$="WWWWWWW":A=SQR(B):Y$="YYYYYYYYYYYYYYYYYYYY":PRINT"[1n";A;"]":END:V$="VVVVVVVV":B=9:RESUME',
     "stored",
     "SUBJECT:RESUME FORM:bare 3 means SQR(9) RAN: the failing statement was re-entered, not skipped"),
    #   line: the handler names line 40, which is the PRINT. Line 30's `A=8` sits between the
    #   failure and that PRINT, so RESUME NEXT reads 8 and only an honoured line number reads
    #   the 7 assigned before the error.
    ("resumekw_c", 'resume 40',
     'ON ERROR GOTO 50:A=7:W$="WWWWWWWW":ERROR 7:Y$="YYYYYYYYYYYYYYYYYYYYY":A=8:U$="UUUUUUUUUUUUUUUUUUUUUUUUU":PRINT"[1o";A;"]":END:V$="VVVVVVVV":RESUME 40',
     "stored",
     "SUBJECT:RESUME FORM:line 7 not 8 -- control resumed AT line 40 and skipped the line in between"),
    ("defintkw",  'defint a',         
     'DEFINT A:A=1.7:PRINT"[";A;"]"',                           "direct", "FORM:single-letter D-KWDRAIN: 1, not 1.7 -- a DEFINT that parses and does nothing still prints 1.7"),
    # `ex_deftype` (basic/usr.asm@cdc29e8:210) parses a comma-list of `letter` or
    # `letter-letter` range items and rejects a reversed range, so the range is a second
    # behaviour and not a second input. Each of the four rows below proves the range reached a
    # letter the single-letter form never names.
    ("defint_b", 'defint a-c',
     'DEFINT A-C:C=1.7:PRINT"[";C;"]"',               "direct",
     "FORM:letter-range the RANGE form -- `C` is covered only if `A-C` was expanded, "
     "so `[ 1 ]` where an unexpanded range leaves C single-precision and prints 1.7."),

    # ---------------------------------------------- step 4i
    # NEW gets a row because its defect was fixed. Attribution comes from open items, so once
    # the defect closed the keyword fell back into "no known gap"; the table cannot tell
    # "investigated and now correct" from "nobody ever looked". A row holds the ground a fix
    # won.
    # The exec is the defect's own shape: before the fix it printed [A] and then
    # `Syntax error in 10`; now it prints [A] and stops, like the reference.

    # ---------------------------------------------- step 4j
    # The program verbs, written from shapes already measured on both machines
    # (scratchpad/kwdrain_progverbs.py) rather than guessed.
    # Two of that sweep's verbs get no row, because agreeing with the reference is not the same
    # as being seen by a row:
    #   LLIST -- both machines print only [A] (printer output goes to the log, not the
    #            screen), so an LLIST that did nothing would pass too.
    #   RENUM -- both print [A] then Ok, and in a one-line program renumbering 10 to 10
    #            changes nothing observable. It needs a two-line program and a LIST
    #            read-back.
    ("listkw",    'list',       
     'PRINT"[A]":LIST',                                     "stored",
     "FORM:bare-list D-KWDRAIN: the LISTING itself is the discriminator -- a LIST that did nothing would leave only [A] on the screen"),
    # LIST's two selecting forms. The bare row prints everything, so it cannot see a LIST that
    # ignored a line number and printed the lot.
    ("listkw_b", 'list 20',
     'PRINT"[A]":Z$="XXXXXXXXXXXXXXXXXXXXXXXX":Y$="YYYYYYYYYYYYYYYYYYYY":LIST 20',
     "stored",
     "FORM:single-line ONE line only. The row's own program has several, so a "
     "LIST that ignored the argument prints them all and the compared text "
     "differs."),
    ("listkw_c", 'list 20-30',
     'PRINT"[A]":Z$="XXXXXXXXXXXXXXXXXXXXXXXX":Y$="YYYYYYYYYYYYYYYYYYYY":LIST 20-30',
     "stored",
     "FORM:range a RANGE, which the single-line form cannot exercise: the "
     "endpoints have to be read as a pair."),
    ("deletekw",  'delete 99',  
     'PRINT"[A]":DELETE 99',                                "stored",
     "D-KWDRAIN: Illegal function call in 10 on both (line 99 does not exist); an absent DELETE is a Syntax error, a different class"),
    # `AUTO` has no row. A row `PRINT"[A]":AUTO` scored the verb correctly (both machines
    # print [A] then the `10*` line-entry prompt), but AUTO leaves the machine in line-entry
    # mode, so it swallowed the input of the cases that followed: the sweep went from 0
    # divergent to DIVERGENT=22 + UNREADABLE=1, twenty-one of them collateral. A row is not
    # free of the session it runs in. Attributing AUTO needs a form that exits line-entry
    # mode, or a case of its own at the end of the sweep.
    # `DELETE` and `RENUM` were closed as unrateable, but the reason was the mode, not the
    # verb. Measured from inside a running program, `DELETE 20` stops the run, so every range
    # form has the same observable (nothing), and `RENUM 100` breaks the execution pointer, so
    # its only reading is `Undefined line 100 in 20`, a tier 5 reading wearing a tier 1 label.
    # Both are direct-mode editor commands. At the prompt there is no run to stop and no
    # pointer to break, and the program text afterwards separates every form exactly. The
    # readout is the printer log, not the screen: a listing is not bounded by 40 columns there.
    # The `deletekw` row above stays: it is the error class (a line that does not exist), a
    # different question from which lines a range selects.
    ("del_line",  "delete 20",
     "DELETE 20",                                            "direct",
     "NEEDS-LOG: PROGRAM:10_REM_Z1|20_REM_Z2|30_REM_Z3 RESPOND:LLIST "
     "FORM:delete-line one line goes, its neighbours stay -- the listing reads Z1 Z3"),
    ("del_range", "delete 20-30",
     "DELETE 20-30",                                         "direct",
     "NEEDS-LOG: PROGRAM:10_REM_Z1|20_REM_Z2|30_REM_Z3 RESPOND:LLIST "
     "FORM:delete-range an inclusive span goes -- Z1 alone is left, which is what "
     "separates this from the single-line form"),
    ("del_head",  "delete -20",
     "DELETE -20",                                           "direct",
     "NEEDS-LOG: PROGRAM:10_REM_Z1|20_REM_Z2|30_REM_Z3 RESPOND:LLIST "
     "FORM:delete-to-line the open-ended LEFT form, everything up to and including "
     "20 -- Z3 alone is left. Whether the reference ACCEPTS this spelling is what "
     "the row measures; a refusal here is a reading, not a failure"),
    ("del_tail",  "delete 20-",
     "DELETE 20-",                                           "direct",
     "NEEDS-LOG: PROGRAM:10_REM_Z1|20_REM_Z2|30_REM_Z3 RESPOND:LLIST "
     "🔴 MEASURED 2026-09-16 AND IT IS NOT A FORM: the open-ended RIGHT spelling is "
     "REFUSED -- `Illegal function call` on both machines, where `DELETE -20` is "
     "accepted. So MSX1 DELETE takes `<line>`, `<from>-<to>` and `-<to>` and NOT "
     "`<from>-`. The row stays because the asymmetry is worth holding pinned, and it "
     "carries NO `FORM:` tag on purpose: its reading is the same `Illegal function "
     "call` the `deletekw` row already gets for a line that does not exist, and a "
     "second row agreeing on the SAME ERROR would inflate the bar without testing "
     "anything new."),
    ("newkw",     'new',
     'PRINT"[A]":NEW',                                       "stored",
     "D-KWDRAIN: the D-NEWSTMT shape -- [A] then a clean stop; before the fix "
     "FORM:erase-program this row would have carried `Syntax error in 10` on the zb side"),
    ("gosubkw",   'gosub 20',     
     'A=0:GOSUB 20:PRINT"[G";A;"]":END:A=7:RETURN',         "stored", "FORM:call D-KWDRAIN: the subroutine sets A=7; no GOSUB, no output"),
    ("returnkw",  'return',       
     'A=0:GOSUB 20:PRINT"[H";A;"]":END:A=7:RETURN',         "stored", "FORM:bare D-KWDRAIN: A is 7 only because RETURN came back to the PRINT"),
    ("endkw",     'end',          
     'A=0:GOSUB 20:PRINT"[J";A;"]":END:A=7:RETURN',         "stored", "FORM:terminate D-KWDRAIN: END keeps the subroutine from being fallen into"),
    # `readkw`/`restorekw` use `DATA`, but their subject is the statement that consumes it.
    # Four forms, three of them about where an item ends: a numeric constant, a quoted string
    # (whose `,` and `:` do not terminate it; docs/spec-basic-datacolon.md found the missing
    # quote state twice), an unquoted string (which keeps internal spaces and is trimmed at
    # the edges), and an empty item, which reads as 0.
    ("datakw",   'data 42',
     'DATA 42:READ A:PRINT"[";A;"]"',                         "stored",
     "FORM:numeric a numeric constant read back as a number. "
     "\U0001f534 THE `DATA` COMES FIRST, AND THAT IS THE CONNECTEDNESS: with it after "
     "the `END` the statement is NEVER EXECUTED -- READ finds the text by SCANNING "
     "the program -- so cutting DATA's stmt_table entry moved nothing and the knife "
     "read BLIND. Here the DATA statement is stepped over on the way to the READ, "
     "so its handler is on the path."),
    ("datakw_b", 'data "x,y"',
     'DATA "X,Y":READ A$:PRINT"[";A$;"]"',                    "stored",
     "FORM:quoted-string `[X,Y]`: the COMMA inside the quotes did not end the item. "
     "A body scan with no quote state reads `X`, and the `:` AFTER the closing quote "
     "still ends the statement"),
    ("datakw_c", 'data a b',
     'DATA A B:READ A$:PRINT"[";LEN(A$);A$;"]"',              "stored",
     "FORM:unquoted-string LEN 3: an unquoted item keeps its INTERNAL space and is "
     "trimmed only at the edges -- a scan that split on whitespace reads LEN 1, and "
     "one that ran past the `:` read the whole rest of the line, TOKENS and all"),
    ("datakw_d", 'data 1,,3',
     'DATA 1,,3:READ A,B,C:PRINT"[";A;B;C;"]"',               "stored",
     "FORM:empty-item the middle item is EMPTY and reads 0, and the THIRD still "
     "reads 3 -- a scan that skipped the empty slot would read 3 into B"),
    ("readkw",    'read q',       
     'READ Q:RESTORE:READ R:PRINT"[E";Q+R;"]":END:DATA 3',  "stored", "FORM:read-data D-KWDRAIN: reads 3 from the DATA on the second line"),
    ("restorekw", 'restore',      
     'READ Q:RESTORE:READ R:PRINT"[F";Q+R;"]":END:DATA 3',  "stored", "FORM:bare D-KWDRAIN: 6 needs the pointer RESET: without RESTORE the second READ runs out of DATA"),
    # The line forms of RESTORE and RETURN, each the second of two authored forms. Both need
    # exact numbered line targets, and `as_stored` packs `:`-joined statements greedily into
    # <=34-char bodies, so the padding puts `DATA 11` on line 50 and the PRINT on line 40
    # (verified with `omsx_repl.as_stored`; a LIST row naming a nonexistent line lists
    # nothing). Padding is long assignments, never `REM`, which swallows the rest of its line.
    #   restore: READ Q takes the first DATA (7, line 30); `RESTORE 50` then makes the
    #   second READ take line 50's 11. A bare RESTORE would read 7 again and no RESTORE at
    #   all would read 9, so 11 is reachable only by honouring the line.
    ("restorekw_b", 'restore 50',
     'READ Q:RESTORE 50:READ R:PRINT"[1k";Q;R;"]":END:W$="WWWWWW":Y$="YYYYYYYYYYYYYYYYYYYYYY":DATA 7:V$="VVVVVVVVVVVVVVVVVVVVVV":DATA 9:DATA 11',
     "stored",
     "SUBJECT:RESTORE FORM:line the DATA pointer moves to line 50, not to the start (7) and not onwards (9)"),
    #   return: GOSUB 50 lands on `A=5:RETURN 40`, and line 40 is the PRINT. A bare RETURN
    #   would resume after the GOSUB (line 20's padding, then line 30's `A=A+1`) and print 6.
    #   5 is reachable only by honouring the line.
    ("returnkw_b", 'return 40',
     'A=0:GOSUB 50:Z$="XXXXXXXXXXXXXXXXXXXXXXXX":A=A+1:Y$="YYYYYYYYYYYYYYYYYYYYYYY":PRINT"[1l";A;"]":END:W$="WWWWWWWW":A=5:RETURN 40',
     "stored",
     "SUBJECT:RETURN FORM:line RETURN 40 skips the increment on line 30 that a bare RETURN would run"),
    ("psetkw",   'pset(1,1)',      
     'SCREEN2:PSET(1,1),15:A=POINT(1,1):SCREEN0:PRINT"[S";A;"]"',   "stored",
     "NOECHO:[S FORM:colour-explicit PSET draws, POINT reads it back: 4 blank vs 15 drawn"),
    # The row above uses colour 15, the default foreground, so a PSET that ignored its colour
    # argument and drew in the current foreground passes it. 7 is neither the foreground nor
    # the blank 4, so this reads the colour argument rather than "something was drawn".
    ("psetkw_b", 'pset(2,2),7',
     'SCREEN2:PSET(2,2),7:A=POINT(2,2):SCREEN0:PRINT"[H";A;"]"',    "stored",
     "NOECHO:[H FORM:colour-explicit a NON-DEFAULT colour -- 7. ⚠️ THE SAME FORM AS "
     "`psetkw`: both drive `PSET(x,y),c` and differ only in WHICH colour, which is "
     "precisely why the tier table counts DISTINCT FORMS and not rows. "
     "The `psetkw` row draws in 15, which is "
     "also what a PSET that discarded its colour argument would leave."),
    # A reading that samples one point of a range. Across the row set the graphics rows use
    # SCREEN 0, 1 and 2 and never SCREEN 3, so every pixel verb is scored in one bitmap mode
    # only. SCREEN 3 is multicolour (64x48) with a different VRAM layout, exactly where a
    # mode-specific address calculation would go wrong.
    # The crunch body, not the row key, decides which keyword a row is about: written as
    # `'screen 3'`, `tier_table.stmt_keyword` credited the row to SCREEN, so a row named
    # `psetkw_c` testing PSET was scored for a different keyword and invisible when PSET's
    # forms were counted.
    ("psetkw_c", 'pset(10,10),15',
     'SCREEN3:PSET(10,10),15:A=POINT(10,10):SCREEN0:PRINT"[X";A;"]"',  "stored",
     "NOECHO:[X FORM:mode-screen3 the SAME verb in a DIFFERENT screen mode -- SCREEN 3 is multicolour "
     "with its own VRAM layout, so the plot and the read-back both go through a "
     "different address calculation. 15 on BOTH machines, MEASURED before this "
     "sentence was written."),
    # Rule: connected + N forms + no open item, N by the keyword's own complexity. PSET's form
    # set is four: an explicit colour, the default colour, a STEP-relative coordinate, and a
    # second screen mode. The two rows above cover explicit-colour twice and screen 3 once;
    # these two close the remaining forms.
    # `COLOR 11` first, so the default is read against a foreground that is not the 15 the
    # other rows use; a PSET that hard-coded 15 would pass otherwise.
    # COLOR is restored after the readout, not before it: a restore placed ahead of the PRINT
    # destroys the value it was protecting (the `MAXFILES` lesson).
    ("psetkw_d", 'pset(5,5)',
     'SCREEN2:COLOR 11:PSET(5,5):A=POINT(5,5):SCREEN0:PRINT"[A";A;"]":COLOR 15',
     "stored",
     "NOECHO:[A FORM:colour-default the colour argument OMITTED, so the CURRENT "
     "foreground must be used: 11, MEASURED on both machines before this sentence "
     "was written. A PSET that hard-coded 15 would read 15."),
    # STEP is relative to the last point plotted, so the pixel lands 5 right of (10,10). A
    # PSET that parsed STEP and then treated the pair as absolute would plot at (5,0) and
    # leave (15,10) blank.
    ("psetkw_e", 'pset step(5,0),15',
     'SCREEN2:PSET(10,10),15:PSET STEP(5,0),15:A=POINT(15,10):SCREEN0:PRINT"[B";A;"]"',
     "stored",
     "NOECHO:[B FORM:step-relative the STEP form -- coordinates relative to the "
     "last point: the pixel lands at (15,10), five right of (10,10), and reads 15. "
     "MEASURED on both machines. An absolute reading would plot at (5,0) and "
     "leave (15,10) blank at 4."),
    ("presetkw", 'preset(1,1)',    
     'SCREEN2:PSET(1,1),15:PRESET(1,1):A=POINT(1,1):SCREEN0:PRINT"[R";A;"]"', "stored",
     "NOECHO:[R FORM:colour-default PRESET must UNDO the PSET: 15 if it does nothing, 4 if it works"),
    # The row above gives PRESET no colour, so it scores only "PRESET erases".
    # `PRESET(x,y),c` draws in colour c; 9 is neither the background 4 nor the foreground 15,
    # so this reads the colour argument and a PRESET that always erased would give 4.
    ("presetkw_b", 'preset(3,3),9',
     'SCREEN2:PRESET(3,3),9:A=POINT(3,3):SCREEN0:PRINT"[M";A;"]"',  "stored",
     "NOECHO:[M FORM:colour-explicit PRESET with an explicit COLOUR -- 9. The `presetkw` row omits it "
     "and can only see that PRESET erases."),
    # PRESET's remaining two forms. Its syntax mirrors PSET's, `PRESET [STEP](x,y)[,colour]`,
    # so N is 4: the two above plus STEP and a second screen mode.
    # Digit markers, because every single-letter NOECHO marker A-Z is taken and a letter
    # marker would be a prefix of any two-letter one (`marker_tail` matches by substring, so
    # `[A` would find a row printing `[AA`).
    # Both rows read two pixels, one the verb must change and one it must leave: `4` alone
    # cannot tell "PRESET erased it" from "PSET never drew it".
    ("presetkw_c", 'preset step(10,0)',
     'SCREEN2:PSET(20,10),15:PSET(10,10),15:PRESET STEP(10,0):A=POINT(20,10):B=POINT(10,10):SCREEN0:PRINT"[1";A;B;"]"',
     "stored",
     "NOECHO:[1 FORM:step-relative the STEP form -- the last point is (10,10), so "
     "`STEP(10,0)` must erase (20,10) and leave (10,10) alone: `[1 4  15 ]`, "
     "MEASURED on both machines before this sentence was written."),
    ("presetkw_d", 'preset(10,10)',
     'SCREEN3:PSET(10,10),15:PSET(12,10),15:PRESET(10,10):A=POINT(10,10):B=POINT(12,10):SCREEN0:PRINT"[2";A;B;"]"',
     "stored",
     "NOECHO:[2 FORM:mode-screen3 the same erase in SCREEN 3, whose multicolour "
     "VRAM layout takes a different address calculation: `[2 4  15 ]`, MEASURED "
     "on both machines before this sentence was written."),
    # `PAINT` and `PUT SPRITE` had no row as subject anywhere in the sweep. They appeared only
    # inside other rows' setup lines, so kwcover counted them exercised, the tier table
    # credited the other keyword, and the knife could not reach them (it re-runs a keyword's
    # own row). These give each one a row it is the subject of.
    # PAINT: a box drawn with `LINE ,B` bounds the flood, and (15,15) is interior, a pixel
    # only a fill sets. Blank is 4.
    ("paintkw",  'paint(15,15),15',
     'SCREEN2:LINE(10,10)-(20,20),15,B:PAINT(15,15),15:A=POINT(15,15):SCREEN0:PRINT"[U";A;"]"',
     "stored",
     "NOECHO:[U the FLOOD -- (15,15) is inside the box and is set by nothing but "
     "FORM:flood PAINT, so 15 filled against 4 blank."),
    # PAINT's other two forms, measured first by an isolated probe with its own timing
    # (scratchpad/paintforms_probe.py: the program writes a completion mark and the capture
    # waits for it). The sweep's earlier `?nomarker` on both machines was two different
    # things.
    # In SCREEN 2 a border that differs from the fill is not a boundary at all: eight pixels
    # share one colour pair, so painting 11 recolours the 15-border's own blocks and the flood
    # runs away on both machines. The border form is therefore measured in SCREEN 3
    # (multicolour, each 4x4 block its own colour), where it stops the flood on both:
    # `[5q 11 4]`.
    # The isolated probe's apparent hang was withdrawn: its captures passed `cap_gap`, which
    # does not delay the capture after RUN. Timed with marks, every flood is 1.73x, any
    # shape.
    ("paintkw_b", 'paint(15,15),11',
     'SCREEN2:LINE(10,10)-(20,20),11,B:PAINT(15,15),11:A=POINT(15,15):B=POINT(5,5):SCREEN0:PRINT"[5p";A;B;"]"',
     "stored",
     "NOECHO:[5p FORM:fill-colour a fill colour other than the foreground: the "
     "box is drawn in 11, the border DEFAULTS to the fill colour, so the flood "
     "stops at it -- `[5p 11  4 ]`, inside filled, outside blank."),
    ("paintkw_c", 'paint(60,60),11,15',
     'SCREEN3:LINE(40,40)-(80,80),15,B:PAINT(60,60),11,15:A=POINT(60,60):B=POINT(20,20):SCREEN0:PRINT"[5q";A;B;"]"',
     "stored",
     "NOECHO:[5q FORM:border-colour a BORDER that differs from the fill, in SCREEN "
     "3 where that is a real boundary: the 15-box stops an 11-fill -- `[5q 11  4 ]`. "
     "A handler that ignored the border would flood past it."),
    # PUT SPRITE: the SCREEN 2 sprite attribute table is at $1B00 (6912) and its first byte is
    # the sprite's Y coordinate, so the write is read straight back out of VRAM. `spritekw`
    # only round-trips SPRITE$, which is the pattern table.
    ("putsprite", 'put sprite 0,(100,50),15,0',
     'SCREEN2:SPRITE$(0)=STRING$(8,255):PUT SPRITE 0,(100,50),15,0:A=VPEEK(6912):SCREEN0:PRINT"[V";A;"]"',
     "stored",
     "NOECHO:[V the ATTRIBUTE write -- VPEEK($1B00) is the sprite's Y. `spritekw` "
     "FORM:position round-trips SPRITE$, which is the PATTERN table and a different store."),
    # The attribute entry is four bytes (y, x, pattern, colour) and the row above reads only
    # the first. A handler that wrote the position and dropped the rest passes there and fails
    # here.
    ("putsprite_b", 'put sprite 0,(100,50),13,1',
     'SCREEN2:SPRITE$(1)=STRING$(8,255):PUT SPRITE 0,(100,50),13,1:A=VPEEK(6914):B=VPEEK(6915):SCREEN0:PRINT"[0x";A;B;"]"',
     "stored",
     "NOECHO:[0x FORM:colour-and-pattern the PATTERN number and the COLOUR, bytes 2 "
     "and 3 of plane 0's attribute entry ($1B00 = 6912). `[0x 1  13 ]`."),
    ("pointkw",  'a=point(1,1)',   
     'SCREEN2:PSET(1,1),15:A=POINT(1,1):SCREEN0:PRINT"[T";A;"]"',   "stored",
     "NOECHO:[T FORM:pixel-read POINT as the subject: a stub parses as an array and "
     "reads 0, not 15"),
    # The row above reads only a pixel that was set, so a POINT that answered 15 to everything
    # passes it. The second reading is a pixel nothing drew, the difference between "reads the
    # plane" and "returns the colour it was just given".
    ("pointkw_b", 'a=point(20,20)',
     'SCREEN2:PSET(1,1),15:A=POINT(1,1):B=POINT(20,20):SCREEN0:PRINT"[0m";A;B;"]"',
     "stored",
     "NOECHO:[0m FORM:pixel-read `[0m 15  4 ]` -- the pixel that WAS set and one "
     "that was not. A POINT returning a constant, or the last colour written, "
     "passes `pointkw` and fails here."),
    ("linekw",   'line(1,1)-(5,1)',
     'SCREEN2:LINE(1,1)-(5,1),15:A=POINT(3,1):SCREEN0:PRINT"[L";A;"]"', "stored",
     "NOECHO:[L FORM:segment reads a pixel in the MIDDLE of the span, so an "
     "endpoint-only LINE fails too"),
    # The row above draws a plain segment; the `,B` box form is untested. (9,1) is the box's
    # top-right corner: on the rectangle, and not on the diagonal a `,B`-ignoring LINE would
    # draw between the same two points. So a LINE that parses `,B` and discards it reads 4
    # (blank) where a real box reads 15.
    ("linekw_b", 'line(1,1)-(9,9),15,b',
     'SCREEN2:LINE(1,1)-(9,9),15,B:A=POINT(9,1):SCREEN0:PRINT"[P";A;"]"', "stored",
     "NOECHO:[P FORM:box the BOX form -- (9,1) is a corner of the rectangle but not "
     "a point on the diagonal, so a discarded `,B` reads 4 instead of 15"),
    # The remaining four of LINE's six forms. Grammar (basic/graphics.asm `pt_return`):
    # `LINE [[STEP](x1,y1)] - [STEP](x2,y2) [,[c][,B|BF]]`.
    # Every row reads a pixel it must draw and one it must not, the second chosen where the
    # wrong interpretation would have drawn, not merely somewhere blank, which only proves the
    # screen is not all 15.
    # (7,3), not (5,5): the interior point has to be off the diagonal as well as inside the
    # rectangle, or a plain segment reads 15 there too and the row separates BF from `,B` but
    # not from no box suffix at all.
    ("linekw_c", 'line(1,1)-(9,9),15,bf',
     'SCREEN2:LINE(1,1)-(9,9),15,BF:A=POINT(7,3):B=POINT(20,20):SCREEN0:PRINT"[0n";A;B;"]"',
     "stored",
     "NOECHO:[0n FORM:filled-box `BF` FILLS where `,B` draws the outline only. "
     "(7,3) is INSIDE the rectangle, off its edges AND off the diagonal: `[0n 15  4 ]` "
     "for a fill, 4 for a `,B` outline, and 4 for a bare segment -- so one reading "
     "separates BF from BOTH."),
    ("linekw_d", 'line step(0,0)-step(5,0),15',
     'SCREEN2:PSET(10,10),15:LINE STEP(0,0)-STEP(5,0),15:A=POINT(13,10):B=POINT(3,0):SCREEN0:PRINT"[0o";A;B;"]"',
     "stored",
     "NOECHO:[0o FORM:step-relative both coordinates RELATIVE -- the first to the "
     "last point (10,10), the second to the first. The span is (10,10)-(15,10), so "
     "(13,10) is on it. `[0o 15  4 ]`: an ignored STEP draws (0,0)-(5,0) instead, "
     "which puts 15 at (3,0) and leaves (13,10) blank -- BOTH readings move."),
    ("linekw_e", 'line -(20,10),15',
     'SCREEN2:PSET(10,10),15:LINE -(20,10),15:A=POINT(15,10):B=POINT(15,7):SCREEN0:PRINT"[0p";A;B;"]"',
     "stored",
     "NOECHO:[0p FORM:omitted-start the OMITTED first coordinate, which continues "
     "from the last point (GRPAC) -- here (10,10), so the span is horizontal and "
     "(15,10) is on it. `[0p 15  4 ]`: a start defaulting to (0,0) would draw the "
     "diagonal (0,0)-(20,10), which passes through (15,7) and misses (15,10)."),
    ("linekw_f", 'line(1,1)-(5,1)',
     'SCREEN2:COLOR 11:LINE(1,1)-(5,1):A=POINT(3,1):B=POINT(3,10):SCREEN0:PRINT"[0q";A;B;"]":COLOR 15',
     "stored",
     "NOECHO:[0q FORM:colour-default the OMITTED colour, which must come from "
     "FORCLR -- `COLOR 11` first, so `[0q 11  4 ]` proves the span took the "
     "foreground colour and not a hardcoded 15."),
    ("colorkw",  'color 7',    'COLOR 7:PRINT"[O";PEEK(-3095);"]"',              "direct",
     "NOECHO:[O FORM:foreground COLOR repaints the whole screen, echo included. Reads FORCLR "
     "($F3E9 = -3095) back, and uses 7 rather than the DEFAULT 15 on purpose: "
     "a COLOR that parsed and did nothing would leave 15 there and the row "
     "would pass on the default. absent => syntax error, no marker."),
    # COLOR is `COLOR [fg][,bg][,border]`, so its three forms are the three positions; the
    # interesting part is the omission, where the parser has to skip a position rather than
    # shift the argument left. FORCLR/BAKCLR/BDRCLR are declared ($F3E9/$F3EA/$F3EB), so each
    # lands somewhere readable.
    # Each row reads the cell it must change and FORCLR, which it must leave: a parser that
    # shifted `COLOR ,5` into the foreground would write 5 where 7 must still stand, and
    # reading only the changed cell could not see it.
    # Restored to the MSX default `COLOR 15,4,4` after the readout.
    ("colorkw_b", 'color ,5',
     'COLOR 7:COLOR ,5:A=PEEK(&HF3EA):B=PEEK(&HF3E9):PRINT"[3";A;B;"]":COLOR 15,4,4',
     "stored",
     "NOECHO:[3 FORM:background the BACKGROUND with the foreground OMITTED: "
     "`[3 5  7 ]` -- background 5, and FORCLR still 7, so the omitted position was "
     "SKIPPED and not shifted. MEASURED on both machines before this was written."),
    ("colorkw_c", 'color ,,3',
     'COLOR 7:COLOR ,,3:A=PEEK(&HF3EB):B=PEEK(&HF3E9):PRINT"[4";A;B;"]":COLOR 15,4,4',
     "stored",
     "NOECHO:[4 FORM:border the BORDER with BOTH earlier positions omitted: "
     "`[4 3  7 ]` -- border 3, FORCLR still 7. MEASURED on both machines."),
    # `SCREEN` and `KEY` are not here yet, each for a stated reason. SCREEN: the only value
    # that discriminates is a mode change, and `SCREEN 1` is 32 columns while this capture
    # parses a 40-column screen, so the row would break the reader it depends on. KEY: the
    # natural readback is the function-key buffer, whose address (FNKSTR) is not in
    # basic/sysvars.inc, and guessing the standard $F87F would build on an unverified
    # constant. Both need a measurement first.
    ("clskw",    'cls',        'CLS:PRINT"[C";CSRLIN;"]"',            "direct",
     "NOECHO:[C FORM:no-argument CLS erases the echo by definition -- the exact row the old "
     "echo-anchored capture could never hold. 🔴 AND IT READS CSRLIN BACK ON "
     "PURPOSE: the first cut printed a bare [C1], which a CLS that PARSED AND "
     "DID NOTHING would have printed just as happily -- scoring the parse and "
     "calling it the behaviour. After a real CLS the cursor is home, so the "
     "row reads 0; leave the screen alone and it reads wherever the echo left "
     "it. absent => syntax error, no marker at all."),
]
