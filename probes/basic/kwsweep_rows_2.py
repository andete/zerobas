# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""basic_probe_kwsweep's SWEEP rows, part 2 of 6: literal data, in sweep order. The row format and
the rules for a row are in basic_probe_kwsweep.py, above SWEEP."""
from __future__ import annotations

ROWS: list[tuple[str, str, str | None, str, str]] = [

    # ---------------------------------------------- D-KWDRAIN step 4h (2026-09-12)
    # More words that separate through an ERROR, each measured on both machines
    # first (scratchpad/kwdrain_misc2.py). ATTR$ is the interesting one: bare use
    # raises ILLEGAL FUNCTION CALL rather than a Syntax error, which settles the
    # open question of whether it is an MSX1 BASIC token at all -- it is.
    # 🔴 `NEW` GOT NO ROW BECAUSE IT GOT AN ITEM: `10 NEW` + RUN is
    # `Syntax error in 10` here and `Ok` on the VG-8020, with `CLEAR` in the same
    # position accepted on both. That is filed as a TIER 1 defect in TODO.md, which
    # attributes the keyword far better than a permanently-divergent row would.
    # ⚠️ PDL IS STILL OUT: PDL(13) raises Illegal function call, but the STUB shape
    # also errors there (subscript out of range), so the two separate only by error
    # PHRASE. PDL(0) should separate cleanly -- measure it before writing the row.
    # 🎯 PDL USES THE VALUE, NOT THE ERROR. `PDL(0)` is out of range and raises
    # Illegal function call while a stub answers 0, which WOULD separate -- but
    # `PDL(1)` reads 255 on BOTH machines against a stub's 0, and a value
    # differential says more than an error one (scratchpad/kwdrain_pdlchk.py).
    ("pdlkw",     'a=pdl(1)',    'PRINT"[";PDL(1);"]"',       "direct",
     "D-KWDRAIN: 255 on both; an absent PDL parses as an array and reads 0"),
    ("padkw",     'a=pad(0)',    'PRINT"[";PAD(9);"]"',     "direct",
     "D-KWDRAIN: 9 is outside PAD's range -> Illegal function call; an undefined array auto-dims to 10 and answers 0"),
    # 🌾 D-KWPLUG: the rows with TEETH. `pdlkw` and `padkw` above read the IDLE
    # line of an EMPTY port, and 255 is as much a constant as 0 -- a PDL that
    # answered 255 to everything passes `pdlkw`. With a PADDLE plugged the value is
    # 128, and with an ARKANOIDPAD the touch sense is -1 and the X coordinate 255,
    # all three from `basic_probe_input_devices.py`'s own measured table (PHASE D
    # and PHASE E). openMSX offers no host paddle to TURN, so the plugged value is
    # the most a differential can reach here, and it is enough: it separates a real
    # read from every constant the idle rows admit.
    ("pdl_plug",  'a=pdl(1)',    'PRINT"[";PDL(1);"]"',      "direct",
     "NEEDS-PLUG:a,paddle SUBJECT:PDL FORM:read 128 with a paddle in port A, where "
     "the same expression reads 255 with the port EMPTY"),
    ("pad_plug",  'a=pad(0)',    'PRINT"[";PAD(0);"]"',      "direct",
     "NEEDS-PLUG:a,arkanoidpad SUBJECT:PAD FORM:touch-status -1: the pad is being "
     "touched. An empty port reads 0, and so does a stub"),
    ("pad_plug_b",'a=pad(1)',    'PRINT"[";PAD(1);"]"',      "direct",
     "NEEDS-PLUG:a,arkanoidpad SUBJECT:PAD FORM:coordinate 255: index 1 is the X "
     "COORDINATE, a different quantity from index 0's sense bit"),
    # 🪟 D-PADWIN: PAD's SWITCH, whose only input is a host mouse button on a
    # FOCUSED openMSX window -- so no exec here, and the verdict is carried from
    # scratchpad/kwsweep-window-carry.json (see _WIN_TAG). Measured windowed with
    # the rp2040 rig holding mouse button 2: the VG-8020 read PAD(3) = -1 while
    # held and 0 otherwise (scratchpad/rigfw_window_touchpad_run.out); zerobas read
    # 0 throughout until D-PADTRACE, and -1 while held after it
    # (scratchpad/rigfw_window_touchpad_zb_after_run.out).
    ("pad_win_switch", 'a=pad(3)', None, "direct",
     "NEEDS-WINDOW:switch SUBJECT:PAD FORM:switch -1 while the pen switch is held, "
     "0 released -- both machines, windowed, 2026-09-27"),
    # 🔬 D-KWHOLD: THE CONTROL FOR THE KEY-MATRIX RIG, AND IT COMES FIRST. Every
    # STICK/STRIG/PDL row in this file reads the IDLE value, which is 0 -- exactly
    # what a stub returns -- so none of them can separate. This row holds the SPACE
    # BAR (matrix row 8, bit 0) down for the whole of its RUN and waits up to 120
    # FRAMES for `STRIG(0)` to answer -1.
    # 🔴 IT IS THE CONTROL, NOT A KEYWORD ROW: it carries no `FORM:` tag and awards
    # nothing. If this ever reads `[1w 0 ]` the rig is not reaching the matrix and
    # NOTHING THAT DEPENDS ON IT MAY BE BELIEVED -- which is the whole reason it
    # was written and run before a single dependent row existed.
    # ⚠️ The wait counts FRAMES (`TIME`), never iterations, and the `IF` that reads
    # STRIG sits on its own line: a FALSE condition skips the REST OF THE LINE.
    ("strig_hold", 'a=strig(0)',
     'S=0:T=TIME:W$="WWWWWWWWWWWWWWWWWW":IF STRIG(0)THEN S=-1:V$="VVVVVVV":IF S=0 AND TIME-T<120 THEN 20:PRINT"[1w";S;"]"',
     "stored",
     "NEEDS-HOLD:8,0x01 SUBJECT:STRIG FORM:space-bar the SPACE BAR HELD DOWN: -1, "
     "where every other input-device row in this file reads the idle 0 a stub also "
     "returns. \U0001f534 IT IS ALSO THE RIG'S CONTROL, AND THAT IS NOT A CONFLICT: if it "
     "ever reads `[1w 0 ]` the matrix is not being reached and STRIG loses the form "
     "in the same breath -- one row, both jobs, and the failure is loud either way."),
    # 🕹️ D-RIGFW: THE JOYSTICK-PORT FORMS, WITH A REAL STICK. The RP2040-Zero is
    # held in the named state for the whole case (NEEDS-RIG:, see _RIG_TAG), and
    # each row polls for up to 120 FRAMES like the hold rows above. Every row
    # prints a SECOND reading that must stay idle -- STICK(0) with no key held, or
    # the OTHER trigger -- so a routine that ignored `n` and read one source for
    # all of them cannot pass.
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
    # 🌾 D-CONTROW (2026-09-24): `CONT` HAD NO ROW AT ALL -- the only level-0
    # keyword that was neither a particle, composite-only, the parked rig nor
    # waiting on Joost. It is a PROMPT verb, so the row is a RESPOND: row: the
    # program STOPs after [C1], and `CONT` typed at the prompt must resume at the
    # statement after the STOP. The reading is `[C2]` appearing at all: without a
    # working CONT the run ends at `Break in 10` (or `Can't CONTINUE`), and a
    # CONT that restarted the LINE would print [C1] and Break again.
    # 🔴 NOECHO, AND THE FIRST CUT SHOWED WHY: anchored on the `RUN` echo the
    # window ENDS at the prompt the STOP returns to, so both sides read
    # `[C1]|Break in 10` -- SUPPORTED, and blind to CONT entirely (a row that
    # agrees for the wrong reason). The marker is the LAST row carrying `[C2]`,
    # which only the resumed run prints; it is spelled `"[C"+"2]"` so the typed
    # SOURCE never contains it, and a missing [C2] reads ?nomarker -- a refusal.
    ("contkw",    'cont',        'PRINT"[C"+"1]":STOP:PRINT"[C"+"2]"', "stored",
     "NOECHO:[C2] RESPOND:CONT FORM:resume D-CONTROW: STOP breaks after [C1]; CONT typed at the prompt resumes at the next statement and prints [C2] once"),
    # 🔴 D-AKCM (2026-09-17): THIS ROW AGREES ON AN ERROR. `PRINT"[";MAX;"]"` is
    # ERR 2 on BOTH references and here -- the `[` prints, then the bare `MAX`
    # raises -- so its SUPPORTED verdict is two machines failing identically. It
    # is kept because the AGREEMENT is still worth pinning (the word tokenises
    # the same way on both), but `MAX` is NO_BARE_FORM and `tier_table` no longer
    # reads this as happy-path evidence.
    ("maxkw",     'max',               'PRINT"[";MAX;"]"',                     "direct",
     "D-KWDRAIN: bare MAX is a Syntax error on a real machine; a stub prints 0"),
    ("strigkw",   'a=strig(0)',        'PRINT"[";STRIG(5);"]"',                "direct",
     "D-KWDRAIN: 5 is out of STRIG's 0..4 range -> Illegal function call; an "
     "undefined array auto-dims and answers 0"),
    ("onkw",      'on error goto 20', 
     'ON ERROR GOTO 20:ERROR 7:END:PRINT"[R";ERR;ERL;"]":END',  "stored", "D-KWDRAIN: FORM:on-error ON in its ON ERROR form"),
    # D-KWPARTIAL: `ON ERROR GOTO 0` DISABLES trapping -- the form a program uses to
    # hand an error back to BASIC -- and only the INSTALL had a row.
    # WARNING: NO `NOECHO:` MARKER HERE, DELIBERATELY. When the disable WORKS the
    # error is untrapped and the program stops, so the marker never prints and a
    # marker-anchored capture would read ?nomarker -- a refusal, not a reading.
    # Echo-anchored, the capture holds the ERROR MESSAGE, and the failing case
    # holds `[0w1]` instead.
    # 🔴 AND THE PADDING IS `A=n`, NOT `REM`, BECAUSE **REM SWALLOWS THE REST OF
    # THE LINE**. The first cut padded with `REM ZZZ...:ERROR 7`, which commented
    # the ERROR out: no error was ever raised, execution fell through to the
    # handler line, and the row read `[0w1]` on BOTH machines -- SUPPORTED, and
    # proving nothing whatever. `troff_b` gets away with REM padding only because
    # its REMs are the LAST statement on their lines.
    ("onkw_b",   'on error goto 0',
     'ON ERROR GOTO 40:ON ERROR GOTO 0:ERROR 7:A=1:A=2:A=3:A=4:A=5:A=6:A=7:A=8:A=9:B=1:B=2:B=3:B=4:B=5:PRINT"[0w1]":END',
     "stored",
     "SUBJECT:ON_ERROR_GOTO FORM:disable the DISABLE. With it working `ERROR 7` is "
     "untrapped and the program stops with the message; with it ignored the "
     "handler on line 40 runs and prints `[0w1]`."),
    # 🌾 D-KWBREADTH batch 12: `ON` HAS THREE FORMS AND THE ROW ABOVE COVERS ONLY
    # `ON ERROR GOTO`. The INDEX-SELECTED jump -- the form a 1985 listing actually
    # uses -- had no row at all. It needs SEPARATE numbered lines as targets, and
    # `as_stored` packs statements GREEDILY into <=34-char bodies, so THE PACKING WAS
    # PRINTED BEFORE THE ROW WAS WRITTEN, exactly as `runkw`'s note prescribes:
    #     10 ON 2 GOTO 20,30:PRINT"[J00]":END
    #     20 REM ZQ:PRINT"[J77]":END
    #     30 PRINT"[J99]":END
    # 🎯 THREE DISTINCT READINGS, WHICH IS WHAT MAKES IT DISCRIMINATING: `[J99]` if
    # the INDEX is honoured, `[J77]` if the ON jumps to the FIRST target whatever
    # the index, and `[J00]` if it falls through without jumping at all.
    # ⚠️ The `REM ZQ` is load-bearing PACKING, not decoration: without it the two
    # handlers merge into one body and line 30 does not exist.
    ("ongoto",   'on 2 goto 20,30',
     'ON 2 GOTO 20,30:PRINT"[J00]":END:REM ZQ:PRINT"[J77]":END:PRINT"[J99]":END',
     "stored",
     "NOECHO:[J FORM:index-goto the INDEX-SELECTED jump. `ON 2` must reach the SECOND target: "
     "[J99]. An ON that ignores the index gives [J77], one that never jumps [J00]."),
    # 🌾 D-KWBREADTH batch 13: the GOSUB sibling. `RETURN` lands back on line 10's
    # PRINT, so the handler's value is what gets read. THE PACKING WAS SEARCHED FOR,
    # not guessed -- the greedy packer merges handlers unless the padding before
    # each one fills its body to the 34-char limit, and no padding below 22 chars
    # does it:
    #     10 ON 2 GOSUB 30,40:PRINT"[K";A;"]"
    #     20 END:REM ZZZZZZZZZZZZZZZZZZZZZZ
    #     30 A=77:RETURN:REM QQQQQQQQQQQQQQ
    #     40 A=99:RETURN
    # ⚠️ The two REM runs are LOAD-BEARING PACKING. The targets were re-written from
    # the search's 20,30 to 30,40 only because both are FIVE characters, so the
    # packing is bit-for-bit unchanged -- verified, not assumed.
    ("ongosub",  'on 2 gosub 30,40',
     'ON 2 GOSUB 30,40:PRINT"[K";A;"]":END:REM ZZZZZZZZZZZZZZZZZZZZZZ:A=77:RETURN:REM QQQQQQQQQQQQQQ:A=99:RETURN',
     "stored",
     "NOECHO:[K FORM:index-gosub the INDEX-SELECTED subroutine call. `ON 2` must reach the SECOND "
     "target and RETURN: 99. An ON that ignores the index gives 77, one that never "
     "calls leaves A at 0."),
    # 🔴 `SUBJECT:ON_INTERVAL_GOSUB` IS MANDATORY AND `ON SPRITE GOSUB`'s IS NOT:
    # `INTERVAL` IS NOT A KEYWORD TABLE ENTRY. It is a compound reserved word
    # (`iv_seq` = INT + "ER" + VAL, basic/program.asm), so `stmt_subject` cannot
    # see it in the crunch body and derived `ON GOSUB` -- crediting the INTERVAL
    # trap's readings to a statement that already had its own row. Measured, not
    # feared: the first knife run recorded them under `ON GOSUB`.
    # 🌾 D-KWONTRAP: two of `ON`'s SIX trap composites get their first rows. Both
    # are reachable from BASIC alone -- an INTERVAL fires on a timer and a SPRITE
    # collision is caused by putting two sprites on top of each other -- where
    # `ON KEY`, `ON STOP` and `ON STRIG` all need a KEY OR A TRIGGER PRESSED and
    # wait on the injection rig.
    # 🔴 THE WAIT LOOPS ARE `IF C=0 THEN <own line>` AND `IF TIME-T<30`, NEVER A
    # `FOR`: the two machines differ in interpreter speed by 2.5-3.8x, so a
    # counted loop measures the INTERPRETER and a frame count measures the FRAME.
    # And nothing may follow the `IF` on its line -- a FALSE condition skips the
    # REST OF THE LINE, not just the THEN -- so each is padded out to its own.
    # ⚠️ `C>0` and not `C`, because the number of fires before the loop exits IS
    # speed-dependent; whether any fire happened is not.
    ("oninterval", 'on interval=10 gosub 40',
     'C=0:ON INTERVAL=10 GOSUB 40:INTERVAL ON:IF C=0 THEN 20:PRINT"[1q";C>0;"]":END:W$="WWWWWW":C=C+1:RETURN',
     "stored",
     "SUBJECT:ON_INTERVAL_GOSUB FORM:arm the trap FIRED: -1. Arming is not "
     "enabling, so `INTERVAL ON` is "
     "there too; the loop exits only when the handler has run"),
    # The bare form CLEARS THE HANDLER SLOT (docs/spec-traps-t5-interval.md §1.6,
    # `R_bare_disarms`: 6 fires before, 0 after) -- and it is not the same thing as
    # `INTERVAL OFF`, which is still ON here. 30 frames is THREE periods, so a
    # `ON INTERVAL=n GOSUB` that parsed and kept the handler reads 3, not 0.
    ("oninterval_b", 'on interval=10 gosub',
     'C=0:ON INTERVAL=10 GOSUB 60:INTERVAL ON:IF C=0 THEN 20:ON INTERVAL=10 GOSUB:C=0:T=TIME:IF TIME-T<30 THEN 40:PRINT"[1r";C;"]":END:W$="WWWWWWWW":C=C+1:RETURN',
     "stored",
     "SUBJECT:ON_INTERVAL_GOSUB FORM:disarm 0 fires in THREE periods after the "
     "bare form cleared the slot"),
    # The sprite pair is the sprite-trap probe's own measured collision: ONE solid
    # 8x8 pattern, two sprites four pixels apart at (100,100) and (104,100)
    # (probes/basic/basic_probe_sprite_trap.py HIT). SCREEN 2 has no 40-column
    # text to scrape, so both rows come back to SCREEN 0 before the PRINT and
    # carry NOECHO.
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
    # 🌾 D-KWHOLD: the two trap composites that need a KEY HELD DOWN, now that the
    # matrix rig has a control that says it reaches GTTRIG (`strig_hold`). Trigger
    # 0 IS THE SPACE BAR, so every STRIG row here holds matrix row 8 bit 0; the KEY
    # rows hold F1 (row 6, $20) and F2 (row 6, $40).
    # 🎯 THE LIST ROWS ARE WHY ONE PRESS IS ENOUGH FOR THE POSITIONAL FORM: the
    # reference fires SLOT n for TRIGGER n / KEY n (spec-traps-t2-strig.md R5,
    # spec-traps-t3-key.md K8), so an implementation that armed the LAST entry, or
    # armed them all, reads the OTHER handler's value from the same single press.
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
    # 🕹️ D-RIGFW: THE TRAP FROM A REAL JOYSTICK TRIGGER. `onstrig_b`'s program with
    # `STRIG(1) ON` for `STRIG(0) ON` (same length, so lines 60 and 80 stay put):
    # trigger 1 is list SLOT 1, so the SECOND handler fires. The trigger is PULSED
    # (rigfw.Pulser): a trap needs a press inside its wait. Until the rig, triggers
    # 1..4 were reachable only by faking the PSG latch (spec-traps-t2-strig.md §7.3).
    ("onstrig_rig", 'on strig gosub 60,80',
     'C=0:ON STRIG GOSUB 60,80:STRIG(1) ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<120 THEN 40:PRINT"[3v";C;"]":END:W$="WWWWWWWWWWW":C=1:RETURN:U$="UUUUUUUUUUUUUUUUUUUUUUUUUUU":C=2:RETURN',
     "stored",
     "NEEDS-RIG:pulse+trig1 2: joystick trigger 1 takes list SLOT 1, the SECOND "
     "handler. A trap wired to the space bar only reads 0; one that took slot 0 "
     "reads 1. \U0001f534 PULSED, NOT HELD: the trap fires on a PRESS, and a trigger "
     "held since before boot read 0 on BOTH machines -- an agreeing stub value"),
    # 🔴 EVERY ON KEY ROW OPENS WITH `KEY n,""`, AND THE FIRST CUT WITHOUT IT WAS
    # `?noecho` ON THE REFERENCE AND A CLEAN READING ON ZEROBAS -- an apparatus
    # failure that reads exactly like a divergence. The hold lasts ~12 emulated
    # seconds and the program finishes in ~2.4, so the key AUTO-REPEATS at ~17 Hz
    # into the BASIC prompt for the rest of it; each repeat types the function
    # key's EXPANSION, and the reference is 2.5-3.8x faster so it gets far more of
    # them. `color ` x ~160 scrolled the marker off the screen on the reference
    # alone. An EMPTY expansion still fires the trap (spec-traps-t3-key.md \u00a71.1 R8/R9
    # -- the event is upstream of string expansion) and types nothing.
    # 🌾 D-KWSTOP: the SIXTH and last of `ON`'s trap composites, and the one that
    # needed the rig to learn a COMBO: Ctrl-STOP is CTRL row 6 bit $02 plus STOP
    # row 7 bit $10, two keys on DIFFERENT MATRIX ROWS. `@0.5/2.0` is a 2-SECOND
    # press starting after the program is already looping; the defaults blank the
    # reference's screen outright (see `_holdtime_of`, measured one variable at a
    # time in scratchpad/ctrlstop_probe.py).
    # 🔴 THE ARM ROW DOES NOT `STOP OFF` BEFORE IT PRINTS, AND THAT IS NOT TIDINESS
    # -- it is the one shape that DIVERGES. With `STOP OFF` executed while the key
    # is STILL DOWN the reference finishes normally and zerobas answers
    # `Break in 50`: the reference's break is EDGE-triggered and consumed by the
    # trap, zerobas re-breaks on the LEVEL. Filed rather than papered over, and it
    # is a TIER 3 item, not a TIER 1 one -- the happy path below is clean on both.
    ("onstop", 'on stop gosub 60',
     'C=0:ON STOP GOSUB 60:STOP ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<200 THEN 30:PRINT"[2q";C>0;"]":END:W$="WWWWWW":Y$="YYYYYYYYYYYYYYYYYYYYYYYY":C=C+1:RETURN',
     "stored",
     "NEEDS-HOLD:6,0x02+7,0x10@0.5/2.0 FORM:arm -1: Ctrl-STOP reached the HANDLER "
     "instead of breaking the program, which is what the statement is FOR. Without "
     "`STOP ON` the same program answers `Break in 30` -- arm is not enable"),
    # The bare form CLEARS the handler slot (docs/spec-traps-t4-sprite.md §1.5 says
    # T1 shipped ERR 2 here where the reference accepts it; this row is the
    # re-verification, and both machines accept it today). 🔴 AND UNLIKE SPRITE AND
    # KEY, A CLEARED SLOT WITH THE ENTRY STILL ON DOES **NOT** SWALLOW THE EVENT --
    # both machines BREAK. That is the reading: `Break in 30` where the armed row
    # reads `[2q-1 ]`, and a bare form REFUSED with ERR 2 would read
    # `Syntax error in 10` instead.
    ("onstop_b", 'on stop gosub',
     'C=0:ON STOP GOSUB 60:ON STOP GOSUB:STOP ON:T=TIME:IF C=0 AND TIME-T<200 THEN 30:PRINT"[2r";C;"]":END:W$="WWWWWWWW":Y$="YYYYYYYYYYYYYYYYYYYYYYYY":C=C+1:RETURN',
     "stored",
     "NEEDS-HOLD:6,0x02+7,0x10@0.5/2.0 FORM:disarm the handler slot is CLEARED, so "
     "the program breaks where the armed row services"),
    ("onkey", 'on key gosub 60',
     'KEY 1,"":C=0:ON KEY GOSUB 60:KEY(1) ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<120 THEN 40:PRINT"[2a";C>0;"]":END:W$="WWWWWWWWW":C=C+1:RETURN',
     "stored",
     "NEEDS-HOLD:6,0x20 FORM:arm F1 held: the trap fires. A trapped key is DIVERTED "
     "(spec-traps-t3-key.md \u00a71.2), so its expansion never reaches the screen"),
    ("onkey_b", 'on key gosub 60,80',
     'KEY 2,"":C=0:ON KEY GOSUB 60,80:KEY(2) ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<120 THEN 40:PRINT"[2b";C;"]":END:W$="WWWWWWWWWWW":C=1:RETURN:U$="UUUUUUUUUUUUUUUUUUUUUUUUUUU":C=2:RETURN',
     "stored",
     "NEEDS-HOLD:6,0x40 FORM:list-positional 2, not 1: F2 takes the SECOND slot "
     "(spec-traps-t3-key.md K8). Only `KEY(2)` is enabled, so the first slot cannot "
     "fire even if it were armed"),
    ("onkey_c", 'on key gosub ,60',
     'KEY 1,"":C=0:ON KEY GOSUB 60:ON KEY GOSUB ,60:KEY(1) ON:T=TIME:V$="VVVVVVVVVVVVVVVVVVVVVVVV":IF C=0 AND TIME-T<120 THEN 40:PRINT"[2c";C;"]":END:W$="WWWWWWWW":C=C+1:RETURN',
     "stored",
     "NEEDS-HOLD:6,0x20 FORM:empty-slot-clears 0 fires with F1 held: the empty slot "
     "cleared the handler. \u26a0\ufe0f the key is STILL SWALLOWED -- diversion follows "
     "the entry STATE, not the handler (spec-traps-t3-key.md T5) -- which is why "
     "no F1 expansion appears on the screen this row scrapes"),
    ("errorkw",   'error 7',          
     'ON ERROR GOTO 20:ERROR 7:END:PRINT"[R";ERR;ERL;"]":END',  "stored", "FORM:raise D-KWDRAIN: ERROR 7 is what raises it"),
    # 🌾 D-KWBREADTH batch 20 — AXIS (g): counted across the file, EVERY `ERROR`
    # raised is code 7, six times over, so every other code's own path is
    # unexercised and an implementation that ignored the operand and always raised
    # 7 would pass all six. 53 is `File not found`, unmistakably not 7.
    # The packing is the same shape as the row above (line 10 raises, line 20
    # handles) and was PRINTED before this row was written.
    # 🎯 BOTH `ERR` AND `ERL` ARE READ, so the row separates "the right error" from
    # "an error at the right line" -- either alone would agree for the wrong reason.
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
    # 🌾 D-KWRETRES: RESUME's other two destinations. All three forms continue in a
    # DIFFERENT place, so each needs a reading no other form can produce, and both
    # rows below need EXACT NUMBERED LINES -- verified with `omsx_repl.as_stored`
    # first, padded with long assignments because `REM` swallows the rest of its line.
    #   bare: the handler REPAIRS the cause (B=9) and RESUME re-runs the statement
    #   that failed, so `SQR(B)` succeeds the second time and A is 3. RESUME NEXT
    #   would skip it and print 0 -- the value an unassigned A already has, which is
    #   exactly why the repaired value has to be a NON-ZERO one.
    ("resumekw_b", 'resume',
     'ON ERROR GOTO 40:B=-1:W$="WWWWWWW":A=SQR(B):Y$="YYYYYYYYYYYYYYYYYYYY":PRINT"[1n";A;"]":END:V$="VVVVVVVV":B=9:RESUME',
     "stored",
     "SUBJECT:RESUME FORM:bare 3 means SQR(9) RAN: the failing statement was re-entered, not skipped"),
    #   line: the handler names line 40, which is the PRINT. Line 30's `A=8` sits
    #   between the failure and that PRINT, so RESUME NEXT reads 8 and only an
    #   honoured LINE NUMBER reads the 7 assigned before the error.
    ("resumekw_c", 'resume 40',
     'ON ERROR GOTO 50:A=7:W$="WWWWWWWW":ERROR 7:Y$="YYYYYYYYYYYYYYYYYYYYY":A=8:U$="UUUUUUUUUUUUUUUUUUUUUUUUU":PRINT"[1o";A;"]":END:V$="VVVVVVVV":RESUME 40',
     "stored",
     "SUBJECT:RESUME FORM:line 7 not 8 -- control resumed AT line 40 and skipped the line in between"),
    ("defintkw",  'defint a',         
     'DEFINT A:A=1.7:PRINT"[";A;"]"',                           "direct", "FORM:single-letter D-KWDRAIN: 1, not 1.7 -- a DEFINT that parses and does nothing still prints 1.7"),
    # 🌾 D-KWBATCH6: `ex_deftype` (basic/usr.asm@cdc29e8:210) parses a comma-list of
    # `letter` OR `letter-letter` RANGE items and rejects a reversed range, so the
    # range is a second behaviour and not a second input. Each of the four rows
    # below proves the range reached a letter the single-letter form never names.
    ("defint_b", 'defint a-c',
     'DEFINT A-C:C=1.7:PRINT"[";C;"]"',               "direct",
     "FORM:letter-range the RANGE form -- `C` is covered only if `A-C` was expanded, "
     "so `[ 1 ]` where an unexpanded range leaves C single-precision and prints 1.7."),

    # ---------------------------------------------- D-KWDRAIN step 4i (2026-09-12)
    # 🔴 NEW GETS A ROW *BECAUSE ITS DEFECT WAS FIXED*, which is not as odd as it
    # sounds. Attribution comes from OPEN items, so the moment D-NEWSTMT closed, the
    # keyword fell straight back into "no known gap" -- the table cannot tell
    # "investigated and now correct" from "nobody ever looked". A row is what holds
    # the ground a fix won.
    # The exec is the defect's own shape: before the fix it printed [A] and then
    # `Syntax error in 10`; now it prints [A] and stops, like the reference.

    # ---------------------------------------------- D-KWDRAIN step 4j (2026-09-12)
    # The program verbs, written from shapes ALREADY MEASURED on both machines in
    # the D-NEWSTMT sweep (scratchpad/kwdrain_progverbs.py) rather than guessed.
    # ⚠️ AND TWO OF THAT SWEEP'S VERBS GET NO ROW, because agreeing with the
    # reference is not the same as being SEEN by a row:
    #   LLIST -- both machines print only [A] (the printer output goes to the log,
    #            not the screen), so an LLIST that did nothing would pass too.
    #   RENUM -- both print [A] then Ok, and in a ONE-LINE program renumbering 10
    #            to 10 changes nothing observable. It needs a two-line program and
    #            a LIST read-back; measure that before writing the row.
    ("listkw",    'list',       
     'PRINT"[A]":LIST',                                     "stored",
     "FORM:bare-list D-KWDRAIN: the LISTING itself is the discriminator -- a LIST that did nothing would leave only [A] on the screen"),
    # 🌾 D-KWLISTSEL: LIST's two SELECTING forms. The bare row prints everything,
    # so it cannot see a LIST that ignored a line number and printed the lot.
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
    # 🔴 `AUTO` HAS NO ROW, AND THE ATTEMPT DAMAGED EVERY ROW AFTER IT. A row
    # `PRINT"[A]":AUTO` scored the verb correctly -- both machines print [A] then
    # the `10*` line-entry prompt -- but AUTO LEAVES THE MACHINE IN LINE-ENTRY
    # MODE, so it swallowed the input of the cases that followed: the sweep went
    # from 0 divergent to DIVERGENT=22 + UNREADABLE=1, twenty-one of them
    # collateral. A row is not free of the session it runs in
    # [[the-apparatus-is-part-of-the-measurement]]. Attributing AUTO needs a form
    # that exits line-entry mode, or a case of its own at the END of the sweep.
    # 🟢 D-KWEDIT (2026-09-16): `DELETE` AND `RENUM` WERE CLOSED AS UNRATEABLE AND
    # THE REASON WAS THE MODE, NOT THE VERB. Measured from INSIDE a running
    # program, `DELETE 20` stops the run -- so every range form has the same
    # observable, nothing -- and `RENUM 100` breaks the execution pointer, so its
    # only reading is `Undefined line 100 in 20`, a TIER 5 reading wearing a TIER
    # 1 label. Both are DIRECT-MODE EDITOR COMMANDS. At the prompt there is no run
    # to stop and no pointer to break, and the PROGRAM TEXT AFTERWARDS separates
    # every form exactly. The readout is the printer log, not the screen: a
    # listing is not bounded by 40 columns there.
    # ⚠️ The `deletekw` row above stays -- it is the ERROR class (a line that does
    # not exist), a different question from which lines a range selects.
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
    # 🌾 D-KWBARS: `DATA` had no row either -- `readkw`/`restorekw` USE it, and
    # their subject is the statement that consumes it. Four forms, and three of
    # them are about where an ITEM ENDS: a numeric constant, a QUOTED string (whose
    # `,` and `:` do NOT terminate it -- docs/spec-basic-datacolon.md found the
    # missing quote state twice), an UNQUOTED string (which keeps internal spaces
    # and is trimmed at the edges), and an EMPTY item, which reads as 0.
    ("datakw",   'data 42',
     'DATA 42:READ A:PRINT"[";A;"]"',                         "stored",
     "FORM:numeric a numeric constant read back as a number. "
     "\U0001f534 THE `DATA` COMES FIRST, AND THAT IS THE CONNECTEDNESS: with it after "
     "the `END` the statement is NEVER EXECUTED -- READ finds the text by SCANNING "
     "the program -- so cutting DATA's stmt_table entry moved nothing and the knife "
     "read BLIND. Here the DATA statement is stepped over on the way to the READ, "
     "so its handler is on the path [[a-shared-tail-is-not-a-decision]]."),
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
    # 🌾 D-KWRETRES: the LINE forms of RESTORE and RETURN, each the second of two
    # authored forms. Both need EXACT NUMBERED LINE TARGETS, and `as_stored` packs
    # `:`-joined statements greedily into <=34-char bodies -- so the padding here is
    # not decoration, it is what puts `DATA 11` on line 50 and the PRINT on line 40.
    # Verified with `omsx_repl.as_stored` BEFORE the rows were written (the first cut
    # of both LIST rows listed nothing because the line they named did not exist).
    # Padding is long ASSIGNMENTS, never `REM`, which swallows the rest of its line.
    #   restore: READ Q takes the first DATA (7, line 30); `RESTORE 50` then makes the
    #   second READ take line 50's 11. A BARE RESTORE would read 7 again and no
    #   RESTORE at all would read 9 -- so 11 is reachable only by honouring the LINE.
    ("restorekw_b", 'restore 50',
     'READ Q:RESTORE 50:READ R:PRINT"[1k";Q;R;"]":END:W$="WWWWWW":Y$="YYYYYYYYYYYYYYYYYYYYYY":DATA 7:V$="VVVVVVVVVVVVVVVVVVVVVV":DATA 9:DATA 11',
     "stored",
     "SUBJECT:RESTORE FORM:line the DATA pointer moves to line 50, not to the start (7) and not onwards (9)"),
    #   return: GOSUB 50 lands on `A=5:RETURN 40`, and line 40 is the PRINT. A bare
    #   RETURN would resume after the GOSUB -- line 20's padding, then line 30's
    #   `A=A+1` -- and print 6. 5 is reachable only by honouring the LINE.
    ("returnkw_b", 'return 40',
     'A=0:GOSUB 50:Z$="XXXXXXXXXXXXXXXXXXXXXXXX":A=A+1:Y$="YYYYYYYYYYYYYYYYYYYYYYY":PRINT"[1l";A;"]":END:W$="WWWWWWWW":A=5:RETURN 40',
     "stored",
     "SUBJECT:RETURN FORM:line RETURN 40 skips the increment on line 30 that a bare RETURN would run"),
    ("psetkw",   'pset(1,1)',      
     'SCREEN2:PSET(1,1),15:A=POINT(1,1):SCREEN0:PRINT"[S";A;"]"',   "stored",
     "NOECHO:[S FORM:colour-explicit PSET draws, POINT reads it back: 4 blank vs 15 drawn"),
    # 🌾 D-KWBREADTH batch 11: the row above uses colour 15, the default foreground,
    # so a PSET that IGNORED its colour argument and drew in the current foreground
    # passes it. 7 is neither the foreground nor the blank 4, so this reads the
    # COLOUR ARGUMENT rather than "something was drawn".
    ("psetkw_b", 'pset(2,2),7',
     'SCREEN2:PSET(2,2),7:A=POINT(2,2):SCREEN0:PRINT"[H";A;"]"',    "stored",
     "NOECHO:[H FORM:colour-explicit a NON-DEFAULT colour -- 7. ⚠️ THE SAME FORM AS "
     "`psetkw`: both drive `PSET(x,y),c` and differ only in WHICH colour, which is "
     "precisely why the tier table counts DISTINCT FORMS and not rows. "
     "The `psetkw` row draws in 15, which is "
     "also what a PSET that discarded its colour argument would leave."),
    # 🌾 D-KWBREADTH batch 18 — AXIS (g): A READING THAT SAMPLES ONE POINT OF A
    # RANGE. Measured across the whole row set: the graphics rows use SCREEN 0, 1
    # and 2 and **never SCREEN 3**, so every pixel verb is scored in one bitmap mode
    # only. SCREEN 3 is MULTICOLOUR (64x48) with a different VRAM layout, which is
    # exactly where a mode-specific address calculation would go wrong.
    # 🔴 THE CRUNCH BODY, NOT THE ROW KEY, DECIDES WHICH KEYWORD A ROW IS ABOUT.
    # This was written as `'screen 3'` and `tier_table.stmt_keyword` therefore
    # credited it to SCREEN -- a row named `psetkw_c`, testing PSET, scored for a
    # different keyword entirely and was invisible when PSET's forms were counted.
    ("psetkw_c", 'pset(10,10),15',
     'SCREEN3:PSET(10,10),15:A=POINT(10,10):SCREEN0:PRINT"[X";A;"]"',  "stored",
     "NOECHO:[X FORM:mode-screen3 the SAME verb in a DIFFERENT screen mode -- SCREEN 3 is multicolour "
     "with its own VRAM layout, so the plot and the read-back both go through a "
     "different address calculation. 15 on BOTH machines, MEASURED before this "
     "sentence was written."),
    # 🎚️ D-KWTIER1 (2026-09-14, Joost's rule: connected + N forms + no open item,
    # N by the keyword's own complexity). PSET's form set is FOUR: an explicit
    # colour, the DEFAULT colour, a STEP-relative coordinate, and a second screen
    # mode. The two rows above cover explicit-colour TWICE and screen 3 once; these
    # two close the remaining forms.
    # `COLOR 11` first, so the default is read against a foreground that is NOT the
    # 15 the other rows use -- a PSET that hard-coded 15 would pass otherwise.
    # ⚠️ COLOR is restored AFTER the readout, not before it (the `MAXFILES` lesson:
    # a restore placed ahead of the PRINT destroys the value it was protecting).
    ("psetkw_d", 'pset(5,5)',
     'SCREEN2:COLOR 11:PSET(5,5):A=POINT(5,5):SCREEN0:PRINT"[A";A;"]":COLOR 15',
     "stored",
     "NOECHO:[A FORM:colour-default the colour argument OMITTED, so the CURRENT "
     "foreground must be used: 11, MEASURED on both machines before this sentence "
     "was written. A PSET that hard-coded 15 would read 15."),
    # STEP is RELATIVE to the last point plotted, so the pixel lands 5 right of
    # (10,10). A PSET that parsed STEP and then treated the pair as ABSOLUTE would
    # plot at (5,0) and leave (15,10) blank.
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
    # 🌾 D-KWBREADTH batch 14: the row above gives PRESET NO colour, so it scores
    # only "PRESET erases". `PRESET(x,y),c` draws in colour c -- 9 is neither the
    # background 4 nor the foreground 15, so this reads the COLOUR ARGUMENT and a
    # PRESET that always erased would give 4.
    ("presetkw_b", 'preset(3,3),9',
     'SCREEN2:PRESET(3,3),9:A=POINT(3,3):SCREEN0:PRINT"[M";A;"]"',  "stored",
     "NOECHO:[M FORM:colour-explicit PRESET with an explicit COLOUR -- 9. The `presetkw` row omits it "
     "and can only see that PRESET erases."),
    # 🎚️ D-KWTIER1: PRESET's remaining two forms. Its syntax mirrors PSET's --
    # `PRESET [STEP](x,y)[,colour]` -- so N is 4: the two above plus STEP and a
    # second screen mode.
    # ⚠️ DIGIT MARKERS, because every single-letter NOECHO marker A-Z is taken and a
    # letter marker would be a PREFIX of any two-letter one (`marker_tail` matches
    # by SUBSTRING, so `[A` would find a row printing `[AA`).
    # 🎯 BOTH ROWS READ TWO PIXELS, one the verb must CHANGE and one it must LEAVE:
    # `4` alone cannot tell "PRESET erased it" from "PSET never drew it".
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
    # 🌾 D-KWBREADTH batch 15 — AXIS (f): `PAINT` and `PUT SPRITE` had NO ROW AS
    # SUBJECT anywhere in the sweep. They appeared only inside other rows' setup
    # lines, so kwcover counted them EXERCISED, the tier table credited the other
    # keyword, and the knife could not reach them at all (it re-runs a keyword's OWN
    # row). These give each one a row it is the SUBJECT of.
    # PAINT: a box drawn with `LINE ,B` bounds the flood, and (15,15) is INTERIOR --
    # a pixel only a FILL sets. Blank is 4.
    ("paintkw",  'paint(15,15),15',
     'SCREEN2:LINE(10,10)-(20,20),15,B:PAINT(15,15),15:A=POINT(15,15):SCREEN0:PRINT"[U";A;"]"',
     "stored",
     "NOECHO:[U the FLOOD -- (15,15) is inside the box and is set by nothing but "
     "FORM:flood PAINT, so 15 filled against 4 blank."),
    # ✅ D-KWPAINT2 CLOSED 2026-09-24 -- PAINT's OTHER TWO FORMS, measured first
    # by an isolated probe with its OWN timing (scratchpad/paintforms_probe.py:
    # the program writes a completion mark and the capture waits for it). The
    # sweep's earlier `?nomarker` on BOTH machines was two different things:
    # ⚠️ in SCREEN 2 a border that differs from the fill is NOT a boundary at all
    # -- eight pixels share one colour pair, so painting 11 recolours the
    # 15-border's own blocks and the flood runs away on BOTH machines -- so the
    # BORDER form is measured in SCREEN 3 (multicolour, each 4x4 block its own
    # colour), where it stops the flood on both: `[5q 11 4]`.
    # ❌ A "HANG" THE ISOLATED PROBE SEEMED TO FIND WAS WITHDRAWN THE SAME DAY
    # (D-PAINTHANG): its captures passed `cap_gap`, which does not delay the
    # capture after RUN. Timed with marks, every flood is 1.73x, any shape.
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
    # PUT SPRITE: the SCREEN 2 sprite ATTRIBUTE table is at $1B00 (6912) and its
    # first byte is the sprite's Y coordinate, so the write is read straight back
    # out of VRAM. `spritekw` only round-trips SPRITE$, which is the PATTERN table.
    ("putsprite", 'put sprite 0,(100,50),15,0',
     'SCREEN2:SPRITE$(0)=STRING$(8,255):PUT SPRITE 0,(100,50),15,0:A=VPEEK(6912):SCREEN0:PRINT"[V";A;"]"',
     "stored",
     "NOECHO:[V the ATTRIBUTE write -- VPEEK($1B00) is the sprite's Y. `spritekw` "
     "FORM:position round-trips SPRITE$, which is the PATTERN table and a different store."),
    # D-KWPARTIAL: the attribute entry is four bytes -- y, x, PATTERN, COLOUR --
    # and the row above reads only the first. These are DIFFERENT bytes of the same
    # entry, so a handler that wrote the position and dropped the rest passes there
    # and fails here.
    ("putsprite_b", 'put sprite 0,(100,50),13,1',
     'SCREEN2:SPRITE$(1)=STRING$(8,255):PUT SPRITE 0,(100,50),13,1:A=VPEEK(6914):B=VPEEK(6915):SCREEN0:PRINT"[0x";A;B;"]"',
     "stored",
     "NOECHO:[0x FORM:colour-and-pattern the PATTERN number and the COLOUR, bytes 2 "
     "and 3 of plane 0's attribute entry ($1B00 = 6912). `[0x 1  13 ]`."),
    ("pointkw",  'a=point(1,1)',   
     'SCREEN2:PSET(1,1),15:A=POINT(1,1):SCREEN0:PRINT"[T";A;"]"',   "stored",
     "NOECHO:[T FORM:pixel-read POINT as the subject: a stub parses as an array and "
     "reads 0, not 15"),
    # 🌾 D-KWBATCH4: THE ROW ABOVE READS ONLY A PIXEL THAT WAS SET, so a POINT that
    # answered 15 to everything passes it. The second reading is a pixel nothing
    # drew, which is the difference between "reads the plane" and "returns the
    # colour it was just given".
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
    # 🌾 D-KWBREADTH batch 9: the row above draws a plain segment; the `,B` BOX form
    # is untested. (9,1) is the box's TOP-RIGHT CORNER -- on the rectangle, and NOT
    # on the diagonal a `,B`-ignoring LINE would draw between the same two points.
    # So a LINE that parses `,B` and discards it reads 4 (blank) where a real box
    # reads 15.
    ("linekw_b", 'line(1,1)-(9,9),15,b',
     'SCREEN2:LINE(1,1)-(9,9),15,B:A=POINT(9,1):SCREEN0:PRINT"[P";A;"]"', "stored",
     "NOECHO:[P FORM:box the BOX form -- (9,1) is a corner of the rectangle but not "
     "a point on the diagonal, so a discarded `,B` reads 4 instead of 15"),
    # 🌾 D-KWBATCH4: the remaining FOUR of LINE's six forms. Grammar
    # (basic/graphics.asm `pt_return`): `LINE [[STEP](x1,y1)] - [STEP](x2,y2) [,[c][,B|BF]]`.
    # 🎯 EVERY ONE READS A PIXEL IT MUST DRAW **AND** ONE IT MUST NOT, and the second
    # reading is chosen to be where the WRONG interpretation would have drawn --
    # not merely somewhere blank, which only proves the screen is not all 15.
    # ⚠️ (7,3), NOT (5,5). The interior point has to be off the DIAGONAL as well as
    # inside the rectangle, or a plain segment reads 15 there too and the row
    # separates BF from `,B` but not from no box suffix at all.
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
    # 🎚️ D-KWTIER1: COLOR is `COLOR [fg][,bg][,border]`, so its three forms are the
    # three POSITIONS -- and the interesting part is the OMISSION: the parser has to
    # skip a position rather than shift the argument left. FORCLR/BAKCLR/BDRCLR are
    # all declared ($F3E9/$F3EA/$F3EB), so each lands somewhere readable.
    # 🎯 EACH ROW READS THE CELL IT MUST CHANGE **AND** FORCLR, WHICH IT MUST LEAVE:
    # a parser that shifted `COLOR ,5` into the foreground would write 5 where 7
    # must still stand, and reading only the changed cell could not see it.
    # ⚠️ Restored to the MSX default `COLOR 15,4,4` AFTER the readout.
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
    # ⚠️ `SCREEN` AND `KEY` ARE NOT HERE YET, each for a stated reason rather
    # than an oversight. SCREEN: the only value that discriminates is a mode
    # CHANGE, and `SCREEN 1` is 32 columns while this capture parses a 40-column
    # screen -- the row would break the reader it depends on. KEY: the natural
    # readback is the function-key buffer, whose address (FNKSTR) is NOT in
    # basic/sysvars.inc, and guessing the standard $F87F would be building on an
    # unverified constant. Both need a measurement first.
    ("clskw",    'cls',        'CLS:PRINT"[C";CSRLIN;"]"',            "direct",
     "NOECHO:[C FORM:no-argument CLS erases the echo by definition -- the exact row the old "
     "echo-anchored capture could never hold. 🔴 AND IT READS CSRLIN BACK ON "
     "PURPOSE: the first cut printed a bare [C1], which a CLS that PARSED AND "
     "DID NOTHING would have printed just as happily -- scoring the parse and "
     "calling it the behaviour. After a real CLS the cursor is home, so the "
     "row reads 0; leave the screen alone and it reads wherever the echo left "
     "it. absent => syntax error, no marker at all."),
]
