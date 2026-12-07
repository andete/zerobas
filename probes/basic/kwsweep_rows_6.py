# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""basic_probe_kwsweep's SWEEP rows, part 6 of 6: literal data, in sweep order. The row format and
the rules for a row are in basic_probe_kwsweep.py, above SWEEP."""
from __future__ import annotations

ROWS: list[tuple[str, str, str | None, str, str]] = [

    # ------------------------------------------------ D-KWINP (2026-09-13)
    # 🟢 `INPUT` IS THE SECOND WORD IN THIS LIST FOR ITS NAME RATHER THAN A GAP,
    # after `GET`. It sat with `INKEY$` as though it shared the keyboard blocker;
    # `INPUT #n, var` reads a FILE and needs no keystroke at all. The fixture's own
    # `HI.TXT` holds `Hello from zerobas-disk!` + CRLF, so the length is 24 on both
    # machines and the same row with the `INPUT#` removed reads 0
    # (scratchpad/kwdrain_inputauto2.out).
    # ⚠️ THE KEYBOARD FORM IS STILL UNSCORED and this row does not pretend
    # otherwise — `INPUT "prompt";A$` blocks, and that is the injector-timing
    # group's problem, shared with `INKEY$`.
    ("inputkw",  "input#1,a$",
     'OPEN"HI.TXT"FOR INPUT AS#1:INPUT#1,A$:CLOSE#1:PRINT"[I";LEN(A$);"]"',
     "stored",
     "NEEDS-DISK: " "SUBJECT:INPUT_# FORM:string-read the FILE form: 24 = the "
     "fixture line's length, 0 without it"),
    ("input_b",  "input#1,a$",
     'OPEN"HI.TXT"FOR INPUT AS#1:INPUT#1,A$:CLOSE#1:PRINT"[";LEFT$(A$,5);"]"',
     "stored",
     "NEEDS-DISK: " "SUBJECT:INPUT_# FORM:string-read the BYTES, not the COUNT. "
     "`inputkw` scores LEN(A$)=24, which "
     "a read returning 24 BLANKS passes just as well as the real line; HI.TXT is "
     "\"Hello from zerobas-disk!\" (tools/make_test_dsk.py), so this reads Hello."),
    # 🔴 D-INPNUM (2026-09-29): INPUT # read STRING targets only -- `INPUT #1,X` was
    # Type mismatch for every number, and INPUT #'s form list had only
    # `string-read`, so nothing asked. 1.5 and 40000 are the two values the old
    # integer-only readers got wrong (a fraction; past int16), and `;` puts them on
    # ONE line, so the blank between them is what separates the two items.
    ("inputnum", "input#1,x",
     'OPEN"N.TXT"FOR OUTPUT AS#1:PRINT#1,1.5;40000:CLOSE#1:OPEN"N.TXT"FOR INPUT AS#1:INPUT#1,X,Y:CLOSE#1:PRINT"[N";X;Y;"]"',
     "stored", "NEEDS-DISK: SUBJECT:INPUT_# FORM:numeric-read two numbers written on "
     "one line and read back as numbers (D-INPNUM)"),
    # 🔴 D-CHANSWITCH (2026-09-29): what a numeric item CONSUMES. " 1 " + CR, then
    # "XY": the CF-3300 eats the blank, the CR and the LF with the number, so the
    # LINE INPUT reads XY. D-INPNUM's first cut left " \r\n" and read "" here.
    ("inputnum2", "input#1,x",
     'OPEN"N2.TXT"FOR OUTPUT AS#1:PRINT#1,1:PRINT#1,"XY":CLOSE#1:OPEN"N2.TXT"FOR INPUT AS#1:INPUT#1,X:LINE INPUT#1,A$:CLOSE#1:PRINT"[M";X;A$;"]"',
     "stored", "NEEDS-DISK: SUBJECT:INPUT_# FORM:numeric-read the number takes its "
     "trailing blank and CR-LF with it (D-CHANSWITCH)"),
    # 🔴 D-CHANSWITCH: two OUTPUT channels switched inside a FOR loop. sh_chan_addr
    # derived the channel block from strheap_varceil, whose CSP clamp put channel
    # 1's block ON the FOR frame, so the switch's save wrote over the loop: NO
    # READING here, both files on the CF-3300. MAXFILES=1 goes back after the PRINT.
    ("chanfor", "open\"c1.txt\"for output as#1",
     'MAXFILES=2:OPEN"C1.TXT"FOR OUTPUT AS#1:OPEN"C2.TXT"FOR OUTPUT AS#2:FOR I=1 TO 3:PRINT#1,I:PRINT#2,I*10:NEXT:CLOSE:OPEN"C1.TXT"FOR INPUT AS#1:OPEN"C2.TXT"FOR INPUT AS#2:INPUT#1,A,B,C:INPUT#2,D,E,F:CLOSE:PRINT"[C";A;B;C;D;E;F;"]":MAXFILES=1',
     "stored", "NEEDS-DISK: SUBJECT:OPEN FORM:output two channels switched inside a "
     "FOR loop (D-CHANSWITCH)"),
    # 🔴 D-INPSTR (2026-09-29): a STRING field's leading blanks are not data. A
    # number written by PRINT #1 is " 5 "; the CF-3300 reads it back as "5 " (LEN 2)
    # and this read " 5 " (LEN 3). Console INPUT shares the field reader.
    ("inputstr", "input#1,a$",
     'OPEN"S2.TXT"FOR OUTPUT AS#1:PRINT#1,5:CLOSE#1:OPEN"S2.TXT"FOR INPUT AS#1:INPUT#1,A$:CLOSE#1:PRINT"[S";LEN(A$);A$;"]"',
     "stored", "NEEDS-DISK: SUBJECT:INPUT_# FORM:string-read a number read back as a "
     "string sheds its leading blank (D-INPSTR)"),
    # 🔴 D-INPQUOTE (2026-09-30): a QUOTED field is taken verbatim, its comma and
    # blanks included -- `"A, B"` reads A, B (LEN 4) on the CF-3300; here it split at
    # the comma and kept the quote (scratchpad/inpquote_run.out).
    ("inputquote", "input#1,a$",
     'OPEN"S3.TXT"FOR OUTPUT AS#1:PRINT#1,CHR$(34)+"A, B"+CHR$(34):CLOSE#1:OPEN"S3.TXT"FOR INPUT AS#1:INPUT#1,A$:CLOSE#1:PRINT"[Q";LEN(A$);MID$(A$,3,2);"]"',
     "stored", "NEEDS-DISK: SUBJECT:INPUT_# FORM:string-read a quoted field keeps its "
     "comma and blank: LEN 4, and ' B' after the comma (D-INPQUOTE)"),
    # D-INPNUM, the console half: `INPUT A` answered 1.5 was ?Redo and 40000 became
    # -25536 (input_num_field was a 16-bit integer validator).
    ("input_flt", 'input za', 'INPUT ZA:INPUT ZB:PRINT"[F";ZA;ZB;"]"', "stored",
     "RESPOND:1.5|40000 FORM:no-prompt a fraction and a value past int16, typed "
     "(D-INPNUM)"),
    # ⌨️ D-KWRESPOND: THE CONTROL ROW, AND IT COMES FIRST ON PURPOSE. Apparatus
    # inside a measurement is where this session kept getting bitten, so before any
    # row DEPENDS on the response channel, one row proves the channel itself
    # delivers: `INKEY$` reads a single character straight out of the keyboard
    # buffer, so if the trailing line never arrives this reads the empty string and
    # the row says so instead of a later row failing for a reason nobody can see.
    # 🔴 AND THE FIRST CONTROL ROW WAS THE WRONG SHAPE, WHICH IS WHY IT RAN FIRST.
    # Written with `INKEY$` it read `[0y]` on the reference and `[0y]|ZBZ|Syntax
    # error` on zerobas: INKEY$ DOES NOT BLOCK, so the program finished before the
    # trailing line was typed and BASIC then tried to EXECUTE the response as a
    # command. The channel works only while a read is WAITING -- which is the whole
    # mechanism `basic_probe_input` relies on and the thing this row exists to pin.
    # 🎯 `INPUT$(1)` BLOCKS FOR EXACTLY ONE CHARACTER, so it holds the program open
    # until the response arrives. `INPUT$` is not in the keyword table, so this row
    # scores for NOBODY -- which is what a control row should do.
    # 🔴 AND ON ITS FIRST USE THE CHANNEL FOUND A MISSING FORM. `inputdol` above is
    # CRUNCH-ONLY -- exec `None`, note "BLOCKS waiting for a keypress" -- because
    # nothing could type a response, so `INPUT$(n)` had never been executed at all.
    # Executed, the reference reads `[0yZ]` and zerobas answers `Syntax error`:
    # `str_inputd` (basic/strvar.asm `str_inputd`) requires `,#f` -- "file form requires
    # '#f'" -- and falls to `str_eval_no` without it, so the CONSOLE form of
    # `INPUT$` is not implemented here.
    # 🎯 THIS ROW DOUBLES AS THE CHANNEL'S CONTROL ON THE REFERENCE SIDE: `INPUT$`
    # is not `INPUT`, so `[0yZ]` proves the trailing line reaches a blocked read
    # INDEPENDENTLY of the statement the console-INPUT rows below are measuring.
    ("inputdol_b", 'a$=input$(1)',
     'A$=INPUT$(1):PRINT"[0y";A$;"]"',                 "stored",
     "NOECHO:[0y RESPOND:Z SUBJECT:INPUT$ FORM:console the CONSOLE form of "
     "`INPUT$`, measurable for the first time once a response could be typed. "
     "✅ SHIPPED 2026-09-16 (D-INPDCON): it was the LAST MISSING keyword in this "
     "sweep -- `str_inputd` required `,#f` and fell to str_eval_no without it, so "
     "`A$=INPUT$(1)` answered Syntax error where both references read a key. Both "
     "sides now read `[0yZ]`. One Z, from the PRINT: an ECHOING INPUT$ would put a "
     "second before the `[`, which is how `no echo` is a reading here and not an "
     "assumption."),
    # 🎯 THE CHANNEL FORM, WHICH HAD NO ROW OF ITS OWN. `INPUT$(n,#f)` was
    # exercised only INSIDE printhash below, where it is the INSTRUMENT that reads
    # PRINT #'s bytes back -- so it scored `PRINT_#` and INPUT$ got nothing for it.
    # A form measured only as another verb's instrument is a form with no row.
    ("inputdol_c", 'a$=input$(3,#1)',
     'OPEN"IDL.TXT"FOR OUTPUT AS#1:PRINT#1,"ABC":CLOSE#1:OPEN"IDL.TXT"FOR INPUT AS#1:A$=INPUT$(3,#1):CLOSE#1:PRINT"[";A$;"]"',
     "stored",
     "NEEDS-DISK: " "SUBJECT:INPUT$ FORM:channel the CHANNEL form -- n bytes out "
     "of an open file rather than off the keyboard. Written and read back in one "
     "program so the row cannot pass on a file some earlier case left behind: "
     "`[ABC]`."),
    # ⌨️ D-KWRESPOND: bare CONSOLE INPUT, which has NEVER had a row -- both of
    # INPUT's rows drive the FILE form and now belong to `INPUT #`.
    ("inputcon", 'input a$',
     'INPUT A$:PRINT"[0z";A$;"]"',                     "stored",
     "NOECHO:[0z RESPOND:HELLO SUBJECT:INPUT FORM:no-prompt the CONSOLE form, "
     "reading a string typed at the keyboard rather than out of a channel. "
     "`[0zHELLO]`."),
    ("inputcon_b", 'input "n";a',
     'INPUT "N";A:PRINT"[1a";A;"]"',                   "stored",
     "NOECHO:[1a RESPOND:42 SUBJECT:INPUT FORM:prompt the PROMPT form -- the "
     "literal is printed before the read, which the promptless form cannot "
     "exercise. `[1a 42 ]`."),
    ("inputcon_c", 'input a,b',
     'INPUT A,B:PRINT"[1b";A;B;"]"',                   "stored",
     "NOECHO:[1b RESPOND:3,4 SUBJECT:INPUT FORM:multi-variable ONE typed line "
     "split on the comma into TWO variables. `[1b 3  4 ]` -- a handler that read "
     "the whole line into the first leaves B at 0."),
    # ⌨️ D-KWRESPOND: `LINE INPUT` is a COMPOSITE and its whole point is that it
    # does NOT split: commas and leading spaces are kept.
    ("lineinput", 'line input a$',
     'LINE INPUT A$:PRINT"[1c";A$;"]"',                "stored",
     "NOECHO:[1c RESPOND:_A,B_C SUBJECT:LINE_INPUT FORM:whole-line the WHOLE line "
     "including its commas AND its leading space, where `INPUT` would have split "
     "at the comma and eaten the space. `[1c A,B C]`."),
    ("lineinput_b", 'line input "q";a$',
     'LINE INPUT "Q";A$:PRINT"[1d";A$;"]"',            "stored",
     "NOECHO:[1d RESPOND:_X,Y SUBJECT:LINE_INPUT FORM:prompt the PROMPT form, "
     "which prints the literal before the read. `[1d X,Y]` -- and the leading "
     "space is still kept, so the prompt did not eat it."),

    # ------------------------------------------------ D-KWGET (2026-09-13)
    # 🟢 `GET` IS NOT A KEYBOARD VERB, and the name is the whole reason it sat
    # unattributed: MSX1's `GET` is the RANDOM-FILE record read (`GET #n[,record]`).
    # `PUT` already ships and the disk rig is mounted, so the round trip fits one
    # row — and the BLIND SHAPE is inside the same reading rather than beside it.
    # 🔴 THE BUFFER IS OVERWRITTEN BETWEEN THE PUT AND THE GET, and BOTH values are
    # printed: 90 is the "Z" that overwrote it, 66 is the "B" the GET brought back
    # off the disk. A `GET` that parsed and did nothing reads `90 90` — measured,
    # that is exactly what the same row without the GET gives on both machines
    # (scratchpad/kwdrain_getcall.out).
    ("getkw",    "get#1,1",
     'OPEN"R.DAT"AS#1:FIELD#1,4 AS A$:LSET A$="B":PUT#1,1:LSET A$="Z":A=ASC(A$):GET#1,1:B=ASC(A$):CLOSE#1:PRINT"[G";A;B;"]"',
     "stored",
     "NEEDS-DISK: " "SUBJECT:GET_# FORM:fielded-record a PUT/GET round trip "
     "through a FIELDed record: 90 then 66, "
     "where a GET that did nothing reads 90 then 90."),
    # D-KWSTMTDEN: `PUT #` IS ITS OWN STATEMENT AND `getkw` CANNOT SPEAK FOR IT.
    # That row does a PUT/GET round trip on record 1 only, so a PUT # that ignored
    # the record number entirely would pass it. This writes TWO records with
    # DIFFERENT values and reads BOTH back, so the record number is part of the
    # reading and not an assumption.
    ("puthash", 'put#1,2',
     'OPEN"Q.DAT"AS#1:FIELD#1,4 AS A$:LSET A$="K":PUT#1,1:LSET A$="Z":PUT#1,2:GET#1,1:A=ASC(A$):GET#1,2:B=ASC(A$):CLOSE#1:PRINT"[";A;B;"]"',
     "stored",
     "NEEDS-DISK: " "SUBJECT:PUT_# FORM:fielded-record `[ 75  90 ]` -- K in record "
     "1 and Z in record 2, each read back from the record it was written to. A "
     "PUT # that ignored the record number writes both to the same place and both "
     "readings become Z."),
    # D-KWSTMTDEN: `PRINT #` likewise -- Joost ruled bare PRINT, PRINT # and
    # PRINT USING three different functions, and only the last two had any row.
    ("printhash", 'print#1,"abc"',
     'OPEN"P.TXT"FOR OUTPUT AS#1:PRINT#1,"ABC":CLOSE#1:OPEN"P.TXT"FOR INPUT AS#1:A$=INPUT$(3,#1):CLOSE#1:PRINT"[";A$;"]"',
     "stored",
     "NEEDS-DISK: " "SUBJECT:PRINT_# FORM:channel-write the BYTES that reached the "
     "channel, read back through a second OPEN -- `[ABC]`. A PRINT # that wrote "
     "nothing leaves an empty file and the read fails instead."),
    # 🔴 `CALL` SCORES RESERVEDNESS AND NOTHING MORE, and that limit is the row.
    # The obvious form is blind: `CALL ZZQ`, bare `CALL` and the ABSENT-keyword
    # shape `ZZQQ ZZQ` ALL answer `Syntax error` on zerobas, the CF-3300 and the
    # VG-8020 alike, so an unknown extension cannot separate a machine that has
    # the verb from one that does not. What separates them is D-DONOTHING3's
    # trick: a RESERVED word cannot be a variable. `CALL=1` is a Syntax error on
    # all three machines while the stub shape `ZZQQ=1` assigns and prints
    # (scratchpad/kwdrain_callres.out).
    # ⚠️ SO THE ROW CANNOT SEE WHETHER ANY EXTENSION WORKS. The two that exist on
    # this hardware are `CALL SYSTEM` and `CALL FORMAT` — one exits to DOS and one
    # formats the disk — so neither is invokable from a sweep, and saying that is
    # better than a row that passes for the wrong reason
    # [[a-case-that-agrees-can-agree-for-the-wrong-reason]].
    # 🎯 NOT A DISK ROW: `CALL` is reserved on the diskless VG-8020 too, which is
    # what makes the VG-8020 its proper oracle.
    # 🔴 D-AKCM (2026-09-17): SO DOES THIS ONE, AND IT IS WHY `CALL` IS NOW A
    # REFUSE-ON-SIGHT WORD. `CALL FOO`, the `_FOO` shorthand and a bare `CALL` are
    # ERR 2 on both references -- `CALL <name>` dispatches to an EXTENSION ROM and
    # a bare MSX1 has none. The word has no happy path on this machine.
    ("callkw",   "call zzq",  'CALL=1:PRINT"[C1]"',   "stored",
     "D-KWGET: reservedness only — Syntax error on all three machines where the "
     "stub shape assigns and prints. 🔴 DELIBERATELY CARRIES NO `FORM:` TAG: this "
     "row is about the word being RESERVED, and reservedness is on this tree's "
     "do-not-award list. `CALL`'s one form is the row below."),
    # 🎚️ D-TIER1REF (Joost, 2026-09-17): *"works correctly in the happy path,
    # unless there is no happy path in which case it works correctly in the normal
    # failing path"*. `CALL <name>` dispatches to an EXTENSION ROM and a bare MSX1
    # has none, so the refusal IS the normal path -- and the bar is that the error
    # MATCHES. It is ERR 2 here, not the ERR 5 the other four refuse-on-sight
    # words give, which is exactly why the bar cannot be written as "raises 5".
    # Measured on three spellings (`CALL FOO`, the `_FOO` shorthand, bare `CALL`),
    # all ERR 2 on both machines (scratchpad/akcm_probe.py); the shorthand is the
    # same behaviour by another spelling, so it is not a second form.
    ("callkw_b", "call foo",  'CALL FOO:PRINT"[C2]"',  "stored",
     "FORM:refuse `CALL FOO` is Syntax error on both references and here -- no "
     "extension ROM to dispatch to. The `PRINT` never runs, which is what "
     "separates a refusal from a CALL that silently did nothing"),

    # 🎯 `runkw` IS NOT A DISK ROW and is deliberately not tagged: `RUN` is plain
    # MSX BASIC and the VG-8020 is its proper oracle. It sat in "no known gap"
    # because RUN CLEARS VARIABLES, so no expression can carry a count across the
    # restart — the flag has to live in RAM, and $E001 is the cell next to the one
    # `pokekw` already writes. Pass 1 increments 0 -> 1 and takes the branch; pass 2
    # increments to 2 and prints it. A RUN that did nothing prints 1.
    # ⚠️ `RUN 20` NAMES A LINE `as_stored` CHOSE. The packing was printed before the
    # row was written (10 POKE 0 / 20 increment / 30 IF..THEN RUN 20 / 40 PRINT),
    # and it is the same dependence the `gosub` and `resume` rows already carry.
    ("runkw",   "run 20",
     'POKE&HE001,0:POKE&HE001,PEEK(&HE001)+1:IF PEEK(&HE001)<2 THEN RUN 20:PRINT"[";PEEK(&HE001);"]"',
     "stored", "FORM:line D-KWDISK"),
    # 🌾 D-KWRUNBARE: the BARE form RESTARTS, and seeing that needs state that
    # SURVIVES a RUN. Variables do not -- RUN clears them, which is half of what
    # the statement IS -- but VRAM does, and `VPEEK(4096)` reads **0 on BOTH
    # machines at boot** (measured; 4096 is outside every table SCREEN 0 uses, and
    # 8192 reads 244 on both, so this is a real zero and not an unset read).
    # Pass 1 finds 0, writes 99 and RUNs; pass 2 finds 99 and prints.
    # 🎯 A `RUN` THAT DID NOTHING PRINTS NOTHING AT ALL -- the program would fall
    # off the end of line 30 on its first and only pass -- so the marker is the
    # RESTART itself and not merely that the word parsed.
    ("runkw_b", "run",
     'A=VPEEK(4096):IF A=99 THEN PRINT"[2x]":END:VPOKE 4096,99:RUN',
     "stored", "FORM:bare the RESTART: only a second pass can see the 99 the "
     "first one wrote"),

    # --------------------------------- D-KWDISK, the pre-existing rows (2026-09-12)
    # Disk-BASIC surface, EXECUTED at last. Every "needs a disk fixture" note
    # below was true of the probe, not of the tree: the fixture has existed and
    # been mounted by other gates for months, and this file simply never named
    # it. The rows now run against a private copy of disk/test720.dsk on BOTH
    # sides (see DISK_TEST_DSK), so the reference and zerobas hold the SAME disk.
    # 🎯 ORDER IS PART OF THE ROW SET, not presentation: `dsko` rewrites the first
    # byte of the root directory and `kill` deletes a file, so every row that
    # READS the fixture is placed ahead of every row that changes it, and the two
    # sides walk the identical sequence [[apparatus-is-part-of-the-measurement]].
    # 🔴 STORED MODE THROUGHOUT, and not for width: a DIRECT-mode `BLOAD` eats the
    # rest of its line (measured — `BLOAD"PROG.BIN":A=PEEK(&HC000):PRINT…` printed
    # nothing at all), so the readback has to be on a LATER numbered line. The
    # packing is `as_stored`'s, checked before each row was written.
    ("dski",    'a$=dski$(0,0)',
     'A$=DSKI$(0,7):B=PEEK(&HF351)+256*PEEK(&HF352):A=PEEK(B):PRINT"[";A;"]"', "stored",
     "NEEDS-DISK: " "raw sector READ: sector 7 is the root directory, whose first "
     "entry is TEST.BIN, so the buffer's first byte is ASC(\"T\") = 84. The buffer "
     "ADDRESS is read through $F351 rather than pinned — it is $EB95 on the "
     "CF-3300 and $E5C0 on zerobas BY DESIGN (docs/spec-basic-dskio.md). Control: "
     "FORM:read-sector the same read WITHOUT the DSKI$ gives 254, so the row moves."),
    ("dsko",    "dsko$0,0",
     'A$=DSKI$(0,7):B=PEEK(&HF351)+256*PEEK(&HF352):POKE B,88:DSKO$0,7:A$=DSKI$(0,0):A$=DSKI$(0,7):A=PEEK(B):PRINT"[";A;"]"', "stored",
     "NEEDS-DISK: " "raw sector WRITE, and it is a ROUND TRIP: poke the buffer to "
     "\"X\", write sector 7, read a DIFFERENT sector to flush the buffer, read 7 "
     "back. 88 only if the bytes reached the disk. DESTRUCTIVE to the root "
     "FORM:write-sector directory, which is why it is the LAST reading row in this block."),
    ("copy",    'copy"a:x"to"a:y"',
     'COPY"HI.TXT" TO "H2.TXT":OPEN"H2.TXT"FOR INPUT AS#1:A=LOF(1):CLOSE#1:PRINT"[";A;"]"', "stored",
     "NEEDS-DISK: " "the COPY's own length read back through a channel: 26, HI.TXT's "
     "FORM:file-to-file size. A COPY that created an empty file reads 0."),
    ("set",     'set password',  "SET PASSWORD", "stored",
     "NEEDS-DISK: " "FORM:refuse ERR 5 on every machine with a disk ROM and on the diskless "
     "VG-8020 too (D-DONOTHING3) — the handler refuses ON SIGHT. That IS the "
     "differential: an absent SET parses `SET PASSWORD` as a variable and a name, "
     "which is a Syntax error, not an Illegal function call."),
    ("attr",    'a$=attr$(0)',   None, "direct", "NEEDS-DISK: " "MSX-DOS2-era; measured for the record"),
    ("ipl",     "ipl",           "IPL", "stored",
     "NEEDS-DISK: " "FORM:refuse MEASURED, not assumed to be destructive: `IPL` is Illegal "
     "function call on the CF-3300 as well as on zerobas — the boot-sector write "
     "the old note feared needs MSX-DOS2, and this machine refuses the word on "
     "sight. Same Syntax-error differential as `set`."),
    ("cmd",     'cmd"x"',        'CMD"X"',      "stored",
     "NEEDS-DISK: " "FORM:refuse the third refuse-on-sight word; ERR 5 on both references."),
    # 🟢 THE FIRST TWO-TAG ROW, and D-DFEND is what earned it: `LFILES` walks a
    # DISK and prints to a PRINTER, which is why `_row_rigs` returns a tuple.
    # 🎯 AND IT HOLDS THE GROUND A FIX WON. `LFILES` did not zero LPTPOS, so with
    # the head PARKED mid-line this read 2 where the CF-3300 read 0 (and R-LP16
    # then put two extra bytes on the printer). Closing that item would hand the
    # keyword straight back to the unattributed pile -- attribution comes from OPEN
    # items -- so the row carries the defect's own shape
    # [[a-row-written-off-as-out-of-scope-leaves-the-bookkeeping]].
    # ⚠️ THE `LPRINT` IS NOT DECORATION: with the head already at 0, LPOS reads 0
    # whether or not LFILES touches it, which is the blind row this replaced.
    ("lfiles",  "lfiles",
     'LPRINT"AB";:LFILES:PRINT"[P";LPOS(0);"]"',     "stored",
     "NEEDS-DISK: " "NEEDS-PRINTER: " "FORM:catalogue-to-printer the printer head goes back to column 0 "
     "because every entry ended its own line -- 0 on both machines since D-DFEND, "
     "2 before it. A no-match LFILES must NOT zero it (both machines leave the "
     "head parked and let R-LP16 flush), which is why the store is conditional."),
    ("loc",     "a=loc(1)",
     'OPEN"HI.TXT"FOR INPUT AS#1:A$=INPUT$(10,#1):A=LOC(1):CLOSE#1:PRINT"[";A;"]"', "stored",
     "NEEDS-DISK: " "26 on BOTH machines — LOC answers in BYTES here, and it "
     "answers the same after 10 bytes as after none, so the row scores the "
     "FORM:position FUNCTION and not a position. An absent LOC auto-dims an array and reads 0."),
    # 🌾 D-KWBREADTH batch 16 — AXIS (f): `OPEN` had NO ROW AS SUBJECT. It carries
    # `inputkw`, `lof`, `save` and the row above as APPARATUS, so kwcover counted it
    # EXERCISED, the tier table credited the OTHER keyword, and the knife could not
    # reach it at all. Every existing use is `FOR INPUT`; this drives the untested
    # `FOR OUTPUT` form and reads the file back.
    # 🔴 PLACEMENT IS THE HARD PART, NOT THE ROW. This CREATES a file, and the
    # D-KWDISK rule is that every row which READS the fixture sits ahead of every
    # row that CHANGES it. `files` and `lfiles` LIST the directory and `dskf` reads
    # FREE SPACE, so a new file would move all three -- which is why this sits after
    # `loc`, the LAST disk row, and not beside the other writers
    # [[apparatus-is-part-of-the-measurement]].
    ("openkw",  'open"o.txt"for output as#1',
     'OPEN"O.TXT"FOR OUTPUT AS#1:PRINT#1,"AB":CLOSE#1:OPEN"O.TXT"FOR INPUT AS#1:A=LOF(1):CLOSE#1:PRINT"[";A;"]"',
     "stored",
     "NEEDS-DISK: " "FORM:output the FOR OUTPUT form, which every other use of OPEN in this "
     "file lacks: create, write \"AB\", close, reopen FOR INPUT and read LOF. "
     "🔴 THE READING IS 5, NOT THE 4 THIS NOTE FIRST CLAIMED -- \"AB\" plus CRLF "
     "is four bytes and the file measures five on BOTH machines. The fifth is "
     "consistent with the $1A EOF marker Disk BASIC appends on CLOSE, but that "
     "byte has NOT been read back, so it is named as the likely cause and not as "
     "a measured fact. What IS measured is 5, and an OPEN that created nothing "
     "cannot be reopened at all."),
    # 🌾 D-KWBREADTH batch 17 — AXIS (f), THE LAST OF THE FOUR: `FIELD` had no row
    # as subject either. RANDOM-access disk: `OPEN ... AS#1` with NO `FOR` clause,
    # `FIELD` binds a buffer slice to a string variable, `LSET` fills it, `PUT`
    # writes the record and `GET` reads it back. Placed here, after `loc` and
    # `openkw`, because it CREATES a file and `files`/`lfiles`/`dskf` must read the
    # fixture first.
    # 🌾 D-KWOSK: `OPEN`'s other two modes. `openkw` opens FOR OUTPUT and `openkw_b`
    # FOR INPUT; APPEND and the FOR-less RANDOM mode had no row of their own --
    # the random-access rows above USE it, but their subject is FIELD / GET # /
    # PUT #. Both of these WRITE, so they sit with the writers: a reader placed
    # after them reads a fixture that has moved.
    # 🌾 D-KWMOTOR: `NAME` had no row at all. One behaviour -- rename -- and the
    # reading is that the NEW name carries the OLD file's bytes: create NM.TXT with
    # `AB`, rename it, reopen under the new name and read LOF. A NAME that parsed
    # and did nothing leaves NM2.TXT absent and the reopen raises File not found.
    ("namekw",  'name"nm.txt" as "nm2.txt"',
     'OPEN"NM.TXT"FOR OUTPUT AS#1:PRINT#1,"AB":CLOSE#1:NAME"NM.TXT" AS "NM2.TXT":OPEN"NM2.TXT"FOR INPUT AS#1:A=LOF(1):CLOSE#1:PRINT"[2p";A;"]"',
     "stored",
     "NEEDS-DISK: " "FORM:rename 5 bytes under the NEW name: `AB`+CRLF plus the "
     "sequential end marker, the same count `open_c` measures"),
    ("open_c",  'open"oa.txt"for append as#1',
     'OPEN"OA.TXT"FOR OUTPUT AS#1:PRINT#1,"AB":CLOSE#1:OPEN"OA.TXT"FOR APPEND AS#1:A=LOF(1):PRINT#1,"CD":CLOSE#1:PRINT"[2f";A;"]"',
     "stored",
     "NEEDS-DISK: " "SUBJECT:OPEN FORM:append 5: `LOF` on the APPEND channel sees "
     "the `AB`+CRLF+$1A that is ALREADY there. An APPEND that TRUNCATED -- which is "
     "exactly what FOR OUTPUT does to an existing file -- reads 0. "
     "\U0001f534 TWO OPENS, NOT THREE, AND THAT IS NOT TIDINESS: the three-open cut read "
     "9 correctly on its own and came back with a BLANK REFERENCE SCREEN inside the "
     "full disk batch. A case slower than the batch's `step` has its SUCCESSOR "
     "typed into a still-running program, and the CF-3300 is slow enough on three "
     "open/close cycles to cross it."),
    ("open_d",  'open"or.dat"as#1',
     'OPEN"OR.DAT"AS#1:FIELD#1,4 AS A$:LSET A$="PQRS":PUT#1,1:GET#1,1:PRINT"[2e";A$;"]":CLOSE#1',
     "stored",
     "NEEDS-DISK: " "SUBJECT:OPEN FORM:random the FOR-LESS form, which is RANDOM "
     "access and not a defaulted INPUT: `PUT`/`GET` are legal on it and a "
     "sequential channel refuses them"),
    ("fieldkw", 'field#1,4 as a$',
     'OPEN"F.DAT"AS#1:FIELD#1,4 AS A$:LSET A$="WXYZ":PUT#1,1:GET#1,1:PRINT"[";A$;"]":CLOSE#1',
     "stored",
     "NEEDS-DISK: " "FORM:bind-buffer the random-access round trip -- FIELD binds, LSET fills, PUT "
     "writes record 1 and GET reads it back: [WXYZ], MEASURED on both machines "
     "before this sentence was written. A FIELD that bound nothing leaves A$ "
     "empty, and the four verbs are load-bearing TOGETHER -- the reading fails if "
     "any one of them does."),
    # 🔴 D-KWSAVE: LAST OF THE DISK ROWS, AND IT WAS NOT AT FIRST. Placed up
    # beside `bsave` it sat UPSTREAM of every reader, and `open_c` -- green on
    # its own and green in the batch before this row existed -- came back with a
    # BLANK REFERENCE SCREEN, echo and all. A writer goes LAST; that is the
    # ordering rule `openkw_b`'s note already carries, and this is the second
    # time it has been paid for.
    # 🌾 THE OPTIONAL ENTRY ADDRESS, read straight out of the file
    # HEADER rather than by running anything. A BSAVE image is
    # `$FE,start:2,end:2,entry:2` little-endian, so byte 7 is the entry's HIGH
    # byte. 🔴 THE ENTRY IS &HC900 AND THE RANGE IS &HC800, AND THAT GAP IS THE
    # WHOLE ROW: the three-argument form writes an entry too -- it DEFAULTS to the
    # start -- so an entry equal to &HC800 would read 200 either way and separate
    # nothing. 201 is reachable only by honouring the fourth argument.
    ("bsave_b", 'bsave"x",0,1,2',
     'POKE&HC800,99:BSAVE"O2.BIN",&HC800,&HC800,&HC900:OPEN"O2.BIN"FOR INPUT AS#1:B$=INPUT$(7,#1):CLOSE#1:PRINT"[2t";ASC(MID$(B$,7,1));"]"',
     "stored",
     "NEEDS-DISK: " "FORM:with-entry 201 = $C9, the ENTRY's high byte in the file "
     "header, where the three-argument form defaults it to the start and reads 200"),
    # 🌾 D-KWBLOADR: `BLOAD"x",R` LOADS **AND EXECUTES**, and the only way to see
    # the difference from a plain load is to make the loaded bytes DO something.
    # Six bytes of Z80 are POKEd, BSAVEd with `&HC800` as the entry, and the
    # landmark cell is cleared before the load: `3E 2A` = LD A,42, `32 06 C8` =
    # LD (&HC806),A, `C9` = RET -- so a plain `BLOAD` reads 0 and only the `,R`
    # form reads 42. The RET is what brings control back to BASIC.
    # ⚠️ LAST of the disk rows, beside `bsave_b`, because it WRITES: a writer
    # upstream of a reader blanked `open_c`'s reference screen once already.
    ("bload_b", 'bload"x",r',
     'POKE&HC800,&H3E:POKE&HC801,42:POKE&HC802,&H32:POKE&HC803,6:POKE&HC804,&HC8:POKE&HC805,&HC9:BSAVE"R.BIN",&HC800,&HC805,&HC800:POKE&HC806,0:BLOAD"R.BIN",R:A=PEEK(&HC806):PRINT"[2v";A;"]"',
     "stored",
     "NEEDS-DISK: " "FORM:run 42: the loaded bytes RAN. A plain BLOAD loads the "
     "same six bytes and reads 0, because nothing calls them"),
    # 🌾 D-KWBLOADR: and `,S` loads into **VRAM** instead of RAM. The file's own
    # header addresses are used as VRAM addresses, and &HC800 = 51200 wraps into a
    # 16 KB VRAM at 2048 -- which in SCREEN 0 is the start of the PATTERN
    # GENERATOR table, ordinary writable VRAM that nothing on screen is using.
    # The cell is cleared with VPOKE before the load, so 77 can only come from the
    # file.
    ("bload_c", 'bload"x",s',
     'POKE&HC800,77:BSAVE"V.BIN",&HC800,&HC800:VPOKE 2048,0:BLOAD"V.BIN",S:A=VPEEK(2048):PRINT"[2w";A;"]"',
     "stored",
     "NEEDS-DISK: " "FORM:vram 77 read back with VPEEK, not PEEK: the `,S` form "
     "puts the bytes in VIDEO memory, where a plain BLOAD would leave VRAM at 0"),
    # 🔴 D-KWSAVEEND: **THE LAST DISK ROW, AND THAT PLACEMENT IS THE ROW.** An
    # ASCII save ENDS THE RUN -- that is the whole form -- so the program stops
    # MID-LINE, and a case that ends mid-line leaves the machine somewhere the
    # NEXT case cannot be typed into. An earlier cut of this row read cleanly on
    # both sides and blanked `namekw` and `open_c` behind it. At the end of the
    # group there is no successor to poison.
    # 🎯 `[2s]` ALONE IS THE READING: both machines print it and NEITHER reaches
    # the `[2u]` after the SAVE. Before the fix this tree printed both.
    ("save_b",  'save"x",a',
     'PRINT"[2s]":SAVE"SA.BAS",A:PRINT"[2u]"',                "stored",
     "NEEDS-DISK: " "FORM:ascii the ASCII save ENDS THE RUN, so the statement after "
     "it is never reached -- the same shape `LIST` inside a program has, and the "
     "reason is the same: this path drives the LIST walk"),
    # 🌾 D-KWRUNFILE: the two rows the FIXTURE was blocking, not the machine.
    # `RUN"<file>"` and `LOAD"<f>",R` REPLACE the running program, so the row that
    # typed them has nothing left to print with -- the only witness is output from
    # the LOADED program, and `PROG.BAS`/`PROG2.BAS` both only POKE. `PROG3.BAS`
    # is `10 PRINT"[3h]"` (Joost ruled 2026-09-15: add a second `.BAS`, leave
    # `PROG.BAS` alone), appended LAST in the image so no earlier file moves.
    # ⚠️ BOTH ROWS END THE TYPED PROGRAM, so they sit at the very END of the disk
    # group beside `save_b` for the same reason it does: a case that leaves
    # nothing of itself running must have no successor to poison.
    ("runkw_c", 'run"prog3.bas"',
     'RUN"PROG3.BAS"',                                        "stored",
     "NEEDS-DISK: " "FORM:file `[3h]` comes from the LOADED program, which is the "
     "only thing that can speak once ours has been replaced"),
    ("loadkw",  'load"prog3.bas",r',
     'LOAD"PROG3.BAS",R',                                     "stored",
     "NEEDS-DISK: " "FORM:run the same witness through `LOAD`'s own execute "
     "option -- the loaded program speaks for itself"),
    # 🟢 D-LOADPLAIN (2026-09-23): THE PLAIN FORM, AND THE NOTE THAT SAID IT
    # COULD NOT HAVE ONE WAS STALE. This row's own predecessor read "the PLAIN
    # `LOAD` has NO row and cannot get one with this instrument: it replaces the
    # program and runs nothing, so the reading would be an ABSENCE both machines
    # produce". True when written, and answered four months later by machinery
    # this file already carries: `NEEDS-LOG:` + `RESPOND:LLIST` (D-KWLOG) puts a
    # LISTING in a host file, so the program does not have to run to be read.
    # Joost had already ruled the principle -- "just validate the program in ram
    # or llist it" -- and `DELETE`/`RENUM` were built on it; nobody came back to
    # `LOAD` [[a-justification-parenthesis-is-an-unrun-claim]].
    # 🎯 THE READOUT IS TWO-SIDED ON PURPOSE. `PROGRAM:` plants `10 REM ZQ9`
    # and `PROG3.BAS` is `10 PRINT"[3h]"`, so the log reads ONE or the OTHER: the
    # loaded text proves the load happened AND that it REPLACED, while a `LOAD`
    # that did nothing leaves `ZQ9` behind and is not an absence either side can
    # produce by accident. An empty log is a third, distinguishable outcome.
    # ⚠️ Two rigs, and they compose -- `lfiles` already carries
    # NEEDS-DISK + NEEDS-PRINTER, and `_rig_kwargs` unions them.
    ("load_b",  'load"prog3.bas"',
     'LOAD"PROG3.BAS"',                                       "direct",
     "NEEDS-DISK: " "NEEDS-LOG: PROGRAM:10_REM_ZQ9 RESPOND:LLIST "
     "FORM:plain load WITHOUT `,R` -- the listing afterwards is the witness, "
     "since the loaded program is never run"),
    ("bin",     "a$=bin$(5)",
     'PRINT"[";BIN$(5);"]"',                         "direct",
     "FORM:to-binary absent => syntax error; real => 101"),

    # Keyboard INPUT$(n) — blocks for n keypresses. Crunch-only; the channel form
    # INPUT$(n,#f) already ships.
    ("inputdol", 'a$=input$(1)', None, "direct", "BLOCKS waiting for a keypress"),

    # ========================================================================
    # 🔴 `auto` IS LAST IN THIS LIST AND MUST STAY LAST. IT IS NOT SORTED HERE,
    # IT IS PLACED HERE. `AUTO` leaves the machine in LINE-ENTRY MODE, which
    # swallows whatever is typed next: when it sat mid-list it scored ITSELF
    # correctly and took TWENTY-ONE unrelated rows down with it (D-KWDRAIN step
    # 4j, DIVERGENT=22 + UNREADABLE=1, all but one pure collateral). Anything
    # appended after this line inherits that [[apparatus-is-part-of-the-measurement]].
    # 🟢 AND THE FILED BLOCKER WAS THE POISONING, WHICH POSITION SOLVES. What
    # actually stood in the way is that line-entry mode prints NO CLOSING PROMPT,
    # so the ordinary tail runs to the bottom of the screen and collects the
    # CF-3300's function-key display — hence `NOFURN:` and `screen_tail_nofurn`.
    # 🎯 THE READING IS THE LINE-ENTRY PROMPT ITSELF: both machines answer `100`,
    # the number AUTO was asked to start at. An absent `AUTO` parses `AUTO 100` as
    # a name followed by a number and answers `Syntax error`; an `AUTO` that
    # parsed and did nothing prints no prompt at all.
    # ========================================================================
    ("auto",    "auto 100",     "AUTO 100",     "stored",
     "NEEDS-BOOT: " "NOFURN: " "FORM:start the line-entry prompt `100` on both "
     "machines. 🟢 NO LONGER LAST BY PLACEMENT (D-KWAUTO): it still leaves the "
     "machine in line-entry mode, but `NEEDS-BOOT:` gives it a boot of its own, "
     "which is what lets the two rows below exist at all."),
    # 🟢 D-KWAUTO: THE OTHER TWO FORMS, NOW THAT MORE THAN ONE `AUTO` ROW CAN
    # COEXIST. ⚠️ The increment is invisible on the FIRST prompt -- `AUTO 100` and
    # `AUTO 100,5` both open at `100` -- so the step form has to ENTER A LINE and
    # read the SECOND prompt. `RESPOND:` already types lines after the run.
    ("auto_bare", "auto",         "AUTO",         "stored",
     "NEEDS-BOOT: " "NOFURN: " "FORM:bare the default start, prompt `10` -- which "
     "is what separates it from the `start` row's `100`"),
    ("auto_step", "auto 100,5",   "AUTO 100,5",   "stored",
     "NEEDS-BOOT: " "NOFURN: " "RESPOND:REM_Z "
     "FORM:start-increment enter one line at the `100` prompt and the NEXT prompt "
     "is `105`. The first prompt cannot tell this form from `start`; the second "
     "is the only place the increment is observable"),
]
