#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""DEF FN / FN: the measured surface of the last missing MSX1 reserved word.

`make kwsweep` reports MISSING=1 and it is `deffn`, the only reserved word of
full MSX1 BASIC still missing. This probe is the gate that says so in rows; it
is red by design until the verb ships.

  docs/deffn-scout-2026-08-22.md    what the reference stores (the crunch)
  docs/deffn-design-2026-08-22.md   what the reference does (this row set)

The `WANT` column was read off both references (Philips VG-8020 and National
CF-3300), boot-per-case, in six rounds recorded in `scratchpad/deffn_round5.out`
.. `deffn_round10.out` plus the scout's own round 3. The table was generated
from those logs, not transcribed (retyping rows by hand lets a prediction into
the result column), and the generator refused any row the two references did
not agree on, so `WANT` holds no unscored reading.

Three classes of row, not interchangeable:

  * `ctl`  positive controls: rows containing no `DEF FN` at all (`X+1`,
           `PEEK(VARPTR(X))`, `DEF USR`, a direct-mode `LET`). They are green
           on zerobas today and must stay green: they say a red subject row is
           about the verb and not about the apparatus. `--gate` fails on a
           control divergence and only on that, so this probe can run in CI
           while the verb is still missing.
  * `addr` own-design, characterization only: rows whose value is a RAM
           address. The reference's shadow parameter cell reads $F6EB and its
           variables live wherever its own TXTTAB puts them; zerobas's RAM map
           is its own (PROVENANCE.md, the same disposition as USR's calling
           convention). Gating the number would gate a layout choice, so what
           is gated is the layout-independent claim these rows exist to make:
           `o.sameaddr` must be non-zero (the formal is not the variable) and
           `z.addr2`/`z.addr2i` must be equal (the shadow does not move with
           nesting). See `PREDICATE` below.
  * `gate` everything else: the verb's actual surface (the probe prints the
           row count).

Two subject rows are a silent wrong answer today, which is why they are here.
`FNZ(1)` on an undefined name, and a `DEF` on a later unexecuted line, are
`Undefined user function` on both references and read `0` on zerobas, parsed as
an ordinary subscripted array reference. This project ranks a silent wrong
answer worse than the refusal beside it, and ERR 18 already ships
(`err_msgtab` entry 18, `sub/errmsg.asm` `em_undef_fn`).
"""
from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import omsx_repl                                                  # noqa: E402
import probe_report                                               # noqa: E402
import probe_signal                                               # noqa: E402

ZB_M = os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK")
SIDES = {
    "vg8020": dict(machine="Philips_VG_8020", boot=8.0, reset=("NEW",)),
    "cf3300": dict(machine="National_CF-3300", boot=14.0,
                   reset=("", "SCREEN 0", "NEW")),
    "zb":     dict(machine=ZB_M, boot=8.0, reset=("NEW",)),
}

# --- the rows with no DEF FN in them ---
# Ordinary expressions driven through the same fixture as the subject rows,
# so a fixture fault reddens a control before it reddens a subject.
# `o.varptr.ctl` / `o.realcell.ctl` exercise the VARPTR+PEEK machinery the
# two sharpest subject rows depend on.
CONTROLS = {"b.ctl", "o.ctl", "o.ctl2", "d.ctl", "o.varptr.ctl",
            "o.realcell.ctl", "d.defusr", "d.let",
            "o.gcroot.ctlv", "o.gcroot.ctln", "o.gcroot.ctla"}

# --- the five address-valued rows, and the claim each really makes ---
ADDR = {"z.addr", "z.addr2", "z.addr2i", "z.addr.ctl", "o.sameaddr"}
CASES = {
    'b.ctl'             : (['X=5'], 'X+1'),
    'b.forward'         : (['GOTO 60', 'DEF FNA(X)=X+1'], 'FNA(2)'),
    'b.nested'          : (['DEF FNA(X)=X+1', 'DEF FNB(X)=FNA(X)*2'], 'FNB(3)'),
    # Nesting depth 10 is the deepest chain zerobas answers; 11 is `ERR
    # 7 AT 60` while both references answer 1 at 11, 12 and 30
    # (scratchpad/fnnest4_probe.py). The divergent depths cannot go in
    # this row set (`deffn-strict` requires every subject row to match),
    # so this row is a ratchet: 10 must keep working, so the ceiling can
    # only move up.
    'b.nest10'          : (['A$="X"', 'DEF FNB$(X$)=X$'],
                           'LEN(' + 'FNB$(' * 10 + 'A$' + ')' * 10 + ')'),
    'b.noarg'           : (['DEF FNA=7'], 'FNA'),
    'b.param'           : (['X=5:DEF FNA(X)=X+1', 'Y=FNA(2)'], 'Y;X'),
    'b.paramnew'        : (['DEF FNA(Q)=Q+1', 'Y=FNA(7)'], 'Y;Q'),
    'b.recurse'         : (['DEF FNA(X)=FNA(X)'], 'FNA(1)'),
    'b.redef'           : (['DEF FNA(X)=X+1', 'DEF FNA(X)=X+2'], 'FNA(1)'),
    'b.str'             : (['DEF FNA$(X$)=X$+"!"'], 'FNA$("hi")'),
    'b.two'             : (['DEF FNA(X,Y)=X+Y'], 'FNA(2,3)'),
    'b.undef'           : ([], 'FNZ(1)'),
    'o.actualfirst'     : (['X=5:DEF FNA(X)=X*10'], 'FNA(X+1)'),
    'o.argnoarg'        : (['DEF FNA=7'], 'FNA(1)'),
    # docs/spec-deffn-gcroot.md: a string formal's shadow slot is a GC
    # root that sg_walk must visit. The subject needs three things
    # together: a formal, a collection, and an allocation after it,
    # because compaction moves live bodies upward and the dead copy is
    # the lowest allocation, so a GC alone moves everything away from
    # it. The three controls each remove one of those and must stay
    # green.
    'o.gcroot'          : (['CLEAR 400', 'B$="12345"+"67890":A$="AB"+"CD":B$=""',
                            'X$="ABCDEFGHIJ"+"KLMNOPQRST"',
                            'DEF FNA$(S$)=LEFT$(STR$(FRE(""))+X$+X$,0)+S$'],
                           'FNA$(A$)'),
    'o.gcroot.ctlv'     : (['CLEAR 400', 'B$="12345"+"67890":A$="AB"+"CD":B$=""',
                            'X$="ABCDEFGHIJ"+"KLMNOPQRST"'],
                           'LEFT$(STR$(FRE(""))+X$+X$,0)+A$'),
    'o.gcroot.ctln'     : (['CLEAR 400', 'B$="12345"+"67890":A$="AB"+"CD":B$=""',
                            'X$="ABCDEFGHIJ"+"KLMNOPQRST"',
                            'DEF FNB$(S$)=LEFT$(X$,0)+S$'], 'FNB$(A$)'),
    'o.gcroot.ctla'     : (['CLEAR 400', 'B$="12345"+"67890":A$="AB"+"CD":B$=""',
                            'X$="ABCDEFGHIJ"+"KLMNOPQRST"',
                            'DEF FNC$(S$)=LEFT$(X$+X$,0)+S$'], 'FNC$(A$)'),
    'o.aryformal'       : (['DIM B(5)', 'DEF FNA(B(1))=B(1)+1'], 'FNA(2)'),
    'o.badname'         : (['DEF FN1(X)'], '"OK"'),
    'o.barecall'        : (['DEF FNA(X)=X+1'], 'FNA'),
    'o.clearwipe.ctl'   : (['DEF FNA(X)=X+1'], 'FNA(2)'),
    'o.clearwipe3'      : (['DEF FNA(X)=X+1', 'CLEAR'], 'FNA(2)'),
    'o.ctl'             : (['X=5'], 'X+1'),
    'o.ctl2'            : (['X=5'], 'X+1'),
    'o.defint'          : (['DEFINT A-Z', 'DEF FNA(X)=X/2'], 'FNA(5)'),
    'o.defint.ctl'      : (['DEF FNA(X)=X/2'], 'FNA(5)'),
    'o.defintbang'      : (['DEFINT A-Z', 'DEF FNA!(X)=X/2'], 'FNA!(5)'),
    'o.defstr'          : (['DEFSTR A-Z', 'DEF FNA(X)=X+"!"'], 'FNA("hi")'),
    'o.dynaddr'         : (['DEFINT A-Z', 'X=5:P=VARPTR(X)', 'DEF FNB(Y)=PEEK(P)', 'DEF FNA(X)=FNB(0)'], 'FNA(2)'),
    'o.dynorder'        : (['X=5', 'DEF FNA(X)=FNB(0)', 'DEF FNB(Y)=X'], 'FNA(2)'),
    'o.dynscope'        : (['X=5', 'DEF FNB(Y)=X', 'DEF FNA(X)=FNB(0)'], 'FNA(2)'),
    'o.dynself'         : (['X=5', 'DEF FNB(Y)=X', 'DEF FNA(X)=FNB(0)+X*100'], 'FNA(2)'),
    # `o.errrestore` cannot see raise_error's FN_FEND reset: `X/0` is a
    # deferred error (fp_runtime_error's header: the float ops "have no
    # mid-expression unwind, only SET FPERR and yield a defined value
    # (0)", the abort is "realized at the statement boundary"), so
    # `Y=FNA(2)` returns normally, fn_leave restores the frame, and
    # raise_error runs with nothing stale to reset. Disabling the reset
    # left this row green.
    # The two rows below score it: an immediate `jp raise_error` from
    # inside a live frame (the tenant's ERR 18 and its ERR 13), where
    # the trap path resets SP and fn_leave never runs. Both are measured
    # on both references (scratchpad/deffn_fend_probe.out) and redden
    # when the reset is disabled, which o.errrestore does not.
    'o.errfend13'       : (['X=5:DEF FNA(X)=A$', 'ON ERROR GOTO 800', 'Y=FNA(2)'], 'X;E', ['800 E=ERR:RESUME 60']),
    'o.errfend18'       : (['X=5:DEF FNA(X)=FNZ(0)', 'ON ERROR GOTO 800', 'Y=FNA(2)'], 'X;E', ['800 E=ERR:RESUME 60']),
    'o.errrestore'      : (['X=5:DEF FNA(X)=X/0', 'ON ERROR GOTO 800', 'Y=FNA(2)'], 'X;E', ['800 E=ERR:RESUME 60']),
    # The DEF creates each plain-name formal in the variable table,
    # zero-valued, if missing: the distance from a variable made before
    # the DEF to one made after it counts the FN entry and the formals
    # (scratchpad/deffnvar_cases.out); an existing formal is not made
    # again.
    'o.defvar'          : (['DEFINT A-Z', 'Q=1:DEF FNA(X)=X:B=5'], 'VARPTR(B)-VARPTR(Q)'),
    'o.defvar2'         : (['DEFINT A-Z', 'Q=1:DEF FNA$(X$,Y!)=X$:B=5'], 'VARPTR(B)-VARPTR(Q)'),
    'o.defvarx'         : (['DEFINT A-Z', 'Q=1:X=2:DEF FNA(X)=X:B=5'], 'VARPTR(B)-VARPTR(Q)'),
    'o.fnbang'          : (['DEF FNA!(X)=X/2'], 'FNA!(5)'),
    'o.fnpct'           : (['DEF FNA%(X)=X/2'], 'FNA%(5)'),
    'o.global'          : (['Y=3:DEF FNA(X)=X+Y'], 'FNA(2)'),
    'o.ifnot'           : (['IF 0 THEN DEF FNA(X)=X+1'], 'FNA(2)'),
    'o.ifthen'          : (['IF 1 THEN DEF FNA(X)=X+1'], 'FNA(2)'),
    'o.lazybody'        : (['DEF FNA(X)=X+*2'], '"OK"'),
    'o.lazydiv'         : (['DEF FNA(X)=X/0'], '"OK"'),
    'o.namespace'       : (['A=9:DEF FNA(X)=X+1', 'Y=FNA(2)'], 'A;Y'),
    'o.nestsame'        : (['DEF FNA(X)=X', 'DEF FNB(X)=FNA(X+1)+X'], 'FNB(3)'),
    'o.noeq'            : (['DEF FNA(X) X+1'], '"OK"'),
    'o.numstr'          : (['DEF FNA$(X$)=X$+"!"'], 'FNA$(1)'),
    'o.outer.ctl'       : (['X=5', 'DEF FNA(X)=0+X'], 'FNA(2)'),
    'o.outerabs'        : (['X=5', 'DEF FNA(X)=ABS(0)+X'], 'FNA(2)'),
    'o.outerafter'      : (['X=5', 'DEF FNB(Y)=Y', 'DEF FNA(X)=FNB(0)+X'], 'FNA(2)'),
    'o.outerbefore'     : (['X=5', 'DEF FNB(Y)=Y', 'DEF FNA(X)=X+FNB(0)'], 'FNA(2)'),
    'o.outernoarg'      : (['X=5', 'DEF FNB=1', 'DEF FNA(X)=FNB+X'], 'FNA(2)'),
    'o.p10'             : (['DEF FNA(A,B,C,D,E,F,G,H,I,J)=A'], 'FNA(1,2,3,4,5,6,7,8,9,1)'),
    'o.p11'             : (['DEF FNA(A,B,C,D,E,F,G,H,I,J,K)=A'], 'FNA(1,2,3,4,5,6,7,8,9,1,2)'),
    'o.p12'             : (['DEF FNA(A,B,C,D,E,F,G,H,I,J,K,L)=A'], 'FNA(1,2,3,4,5,6,7,8,9,1,2,3)'),
    'o.p16'             : (['DEF FNA(A,B,C,D,E,F,G,H,I,J,K,L,M,N,O,P)=A'], 'FNA(1,2,3,4,5,6,7,8,9,1,2,3,4,5,6,7)'),
    'o.p3'              : (['DEF FNA(A,B,C)=A'], 'FNA(1,2,3)'),
    'o.p5'              : (['DEF FNA(A,B,C,D,E)=A'], 'FNA(1,2,3,4,5)'),
    'o.p8'              : (['DEF FNA(A,B,C,D,E,F,G,H)=A'], 'FNA(1,2,3,4,5,6,7,8)'),
    'o.p9'              : (['DEF FNA(A,B,C,D,E,F,G,H,I)=A'], 'FNA(1,2,3,4,5,6,7,8,9)'),
    'o.quotedcolon'     : (['DEF FNA$(X$)=X$+":Q"'], 'FNA$("a")'),
    'o.realcell'        : (['DEFINT A-Z', 'X=5:P=VARPTR(X)', 'DEF FNA(X)=PEEK(P)'], 'FNA(2)'),
    'o.realcell.ctl'    : (['DEFINT A-Z', 'X=5:P=VARPTR(X)'], 'PEEK(P)'),
    'o.runtwice'        : (['DEF FNA(X)=X+1', 'Y=FNA(2)'], 'Y'),
    'o.sameaddr'        : (['DEFINT A-Z', 'X=5:P=VARPTR(X)', 'DEF FNA(X)=VARPTR(X)-P'], 'FNA(2)'),
    'o.stmtcolon'       : (['DEF FNA(X)=X+1:B=9'], 'FNA(2);B'),
    'o.strnum'          : (['X=5:DEF FNA(X)=X+1'], 'FNA("hi")'),
    'o.strnumx'         : (['X=5:DEF FNA(X)=X+1', 'ON ERROR GOTO 800', 'Y=FNA("hi")'], 'X;E', ['800 E=ERR:RESUME 60']),
    'o.suffn'           : (['DEF FNA%(X)=X+1'], 'FNA%(2)'),
    'o.sufformal'       : (['DEF FNA(X%)=X%+1'], 'FNA(2)'),
    'o.toofew'          : (['DEF FNA(X,Y)=X+Y'], 'FNA(1)'),
    'o.toomany'         : (['DEF FNA(X)=X+1'], 'FNA(1,2)'),
    'o.twocalls'        : (['DEF FNA(X)=X+1', 'Y=FNA(2)+FNA(3)'], 'Y'),
    'o.twofault'        : (['DEF FN(X'], '"OK"'),
    'o.undefarg'        : ([], 'FNZ(1,2)'),
    'o.varptr'          : (['DEFINT A-Z', 'X=5:DEF FNA(X)=PEEK(VARPTR(X))'], 'FNA(2)'),
    'o.varptr.ctl'      : (['DEFINT A-Z', 'X=5'], 'PEEK(VARPTR(X))'),
    'z.addr'            : (['DEFINT A-Z', 'DEF FNA(X)=VARPTR(X)'], 'FNA(2)'),
    'z.addr.ctl'        : (['DEFINT A-Z', 'X=5'], 'VARPTR(X)'),
    'z.addr2'           : (['DEFINT A-Z', 'DEF FNA(X)=VARPTR(X)', 'DEF FNB(X)=FNA(0)*0+VARPTR(X)'], 'FNB(2)'),
    'z.addr2i'          : (['DEFINT A-Z', 'DEF FNA(X)=VARPTR(X)', 'DEF FNB(X)=FNA(0)'], 'FNB(2)'),
    'z.p10def'          : (['DEF FNA(A,B,C,D,E,F,G,H,I,J)=A'], '"OK"'),
    # An array formal is resolved at the DEF, as an ordinary element
    # reference (scratchpad/deffnary_run.out, VG-8020): it DIMs the
    # array, evaluates the subscripts, and raises what a reference
    # would.
    'o.aryform.ok'      : (['DEF FNA(C(1))=1'], '"OK"'),
    'o.aryform.dim'     : (['DEF FNA(C(1))=1', 'DIM C(5)'], '"OK"'),
    'o.aryform.bs'      : (['DEF FNA(C(11))=1'], '"OK"'),
    'o.aryform.dz'      : (['DEF FNA(C(1/0))=1'], '"OK"'),
    # docs/spec-deffn-alias.md §6/§7: every actual is evaluated in the
    # caller's scope before any formal binds. The first four rows are
    # the ones §6 held back (scratchpad/deffn_alias_probe.py); the rest
    # cover what the two-pass build had to decide, asked of the
    # references first (scratchpad/fnalias2_scout.py).
    'o.alias'           : (['DEF FNA(P,Q)=P*100+Q', 'P=3'], 'FNA(5,P)'),
    'o.alias.ctl'       : (['DEF FNA(P,Q)=P*100+Q'], 'FNA(5,7)'),
    'o.aliasnest'       : (['DEF FNA(X,Q)=X*100+Q', 'DEF FNB(X)=FNA(9,X)'], 'FNB(3)'),
    'o.aliasnest.ctl'   : (['DEF FNA(X,Q)=X*100+Q', 'DEF FNB(X)=FNA(9,7)'], 'FNB(3)'),
    # a formal named twice: the last actual wins (a store by key, not a
    # copy by position)
    'o.dupformal'       : (['DEF FNA(X,X)=X'], 'FNA(1,2)'),
    'o.dupformal3'      : (['DEF FNA(X,Y,X)=X*10+Y'], 'FNA(1,2,3)'),
    'o.dupstr'          : (['DEF FNA$(X$,X$)=X$'], 'FNA$("a","b")'),
    # nine string actuals are parked on the 10-deep temp stack while the
    # body runs: they fit with the body's own temp, and one more pending
    # temporary is ERR 16 (scratchpad/fnstrtemp_probe.py)
    'o.str9'            : (['DEF FNA$(A$,B$,C$,D$,E$,F$,G$,H$,I$)=A$+I$'],
                           'FNA$(' + ','.join(f'"{i}"+""' for i in range(1, 10)) + ')'),
    'o.str9k1'          : (['DEF FNA$(A$,B$,C$,D$,E$,F$,G$,H$,I$)=A$+I$'],
                           'MID$("Z",1)+(FNA$(' + ','.join(f'"{i}"+""' for i in range(1, 10)) + '))'),
    # ...and released when the call ends: three calls of five in one expression
    'o.tempend'         : (['DEF FNA$(A$,B$,C$,D$,E$)=A$'],
                           '+'.join(['FNA$(' + ','.join(f'"{i}"+""' for i in range(1, 6)) + ')'] * 3)),
    # the second actual collects (FRE("")) and then allocates over the
    # space a parked-but-unrooted first actual would have been compacted
    # out of
    'o.gcpark'          : (['CLEAR 400', 'B$="12345"+"67890":A$="AB"+"CD":B$=""',
                            'X$="ABCDEFGHIJ"+"KLMNOPQRST"', 'DEF FNA$(S$,N)=S$'],
                           'FNA$(A$+"",LEN(LEFT$(STR$(FRE(""))+X$+X$,0)))'),
}

DIRECT = {
    'd.ctl'             : ['X=5', 'CLS:PRINT"[";X+1;"]"'],
    'd.def'             : ['DEF FNA(X)=X+1', 'CLS:PRINT"[";FNA(2);"]"'],
    'd.defonly'         : ['CLS:DEF FNA(X)=X+1:PRINT"[OK]"'],
    'd.defrun'          : ['DEF FNA(X)=X+1', '10 CLS:PRINT"[";FNA(2);"]"', 'RUN'],
    'd.defusr'          : ['CLS:DEF USR=&HC000:PRINT"[OK]"'],
    'd.let'             : ['CLS:A=1:PRINT"[OK]"'],
    'd.sameline'        : ['CLS:DEF FNA(X)=X+1:PRINT"[";FNA(2);"]"'],
}

WANT = {
    'b.ctl'             : '6',   # scout-round3
    'b.forward'         : 'ERR 18 AT 60',   # scout-round3
    'b.nested'          : '8',   # scout-round3
    'b.nest10'          : '1',   # both refs
    'b.noarg'           : '7',   # scout-round3
    'b.param'           : '3 5',   # scout-round3
    'b.paramnew'        : '8 0',   # scout-round3
    'b.recurse'         : 'ERR 7 AT 60',   # scout-round3
    'b.redef'           : '3',   # scout-round3
    'b.str'             : 'hi!',   # scout-round3
    'b.two'             : '5',   # scout-round3
    'b.undef'           : 'ERR 18 AT 60',   # scout-round3
    'd.ctl'             : '6',   # round9
    'd.def'             : '<Undefined user function>',   # round8
    'd.defonly'         : '<Illegal direct>',   # round8
    'd.defrun'          : '<Undefined user function>',   # round8
    'd.defusr'          : 'OK',   # round9
    'd.let'             : 'OK',   # round9
    'd.sameline'        : '<Illegal direct>',   # round8
    'o.actualfirst'     : '60',   # round5
    'o.argnoarg'        : '7 1',   # round5
    'o.gcroot'          : 'ABCD',
    'o.gcroot.ctla'     : 'ABCD',
    'o.gcroot.ctln'     : 'ABCD',
    'o.gcroot.ctlv'     : 'ABCD',
    'o.aryformal'       : 'ERR 2 AT 60',   # round5
    'o.aryform.ok'      : 'OK',
    'o.aryform.dim'     : 'ERR 10 AT 30',   # C was DIMmed at the DEF
    'o.aryform.bs'      : 'ERR 9 AT 20',   # the subscript is evaluated
    'o.aryform.dz'      : 'ERR 11 AT 20',
    'o.alias'           : '503',
    'o.alias.ctl'       : '507',
    'o.aliasnest'       : '903',
    'o.aliasnest.ctl'   : '907',
    'o.dupformal'       : '2',     # fnalias2_scout.out
    'o.dupformal3'      : '32',
    'o.dupstr'          : 'b',
    'o.str9'            : '19',
    'o.str9k1'          : 'ERR 16 AT 60',   # the reference's ceiling
    'o.tempend'         : '111',
    'o.gcpark'          : 'ABCD',
    'o.badname'         : 'ERR 2 AT 20',   # round5
    'o.barecall'        : 'ERR 2 AT 60',   # round5
    'o.clearwipe.ctl'   : '3',   # round6
    'o.clearwipe3'      : '<Undefined user function>',   # round8
    'o.ctl'             : '6',   # round10
    'o.ctl2'            : '6',   # round9
    'o.defint'          : '2',   # round5
    'o.defint.ctl'      : '2.5',   # round5
    'o.defintbang'      : '2.5',   # round6
    'o.defstr'          : 'hi!',   # round5
    'o.dynaddr'         : '5',   # round9
    'o.dynorder'        : '5',   # round8
    'o.dynscope'        : '5',   # round6
    'o.dynself'         : '205',   # round8
    'o.errfend13'       : '5 13',   # deffn_fend_probe
    'o.errfend18'       : '5 18',   # deffn_fend_probe
    'o.errrestore'      : '5 11',   # round5
    'o.defvar'          : '15',   # Q 2 + FNA 5 + X 5 + B's header 3
    'o.defvar2'         : '24',   # Q 2 + FNA$ 6 + X$ 6 + Y! 7 + B's header 3
    'o.defvarx'         : '15',   # Q 2 + X 5 (existing) + FNA 5 + B's header 3
    'o.fnbang'          : '2.5',   # round6
    'o.fnpct'           : '2',   # round6
    'o.global'          : '5',   # round6
    'o.ifnot'           : 'ERR 18 AT 60',   # round5
    'o.ifthen'          : '3',   # round5
    'o.lazybody'        : 'OK',   # round5
    'o.lazydiv'         : 'OK',   # round5
    'o.namespace'       : '9 3',   # round6
    'o.nestsame'        : '7',   # round5
    'o.noeq'            : 'OK',   # round5
    'o.numstr'          : 'ERR 13 AT 60',   # round5
    'o.outer.ctl'       : '2',   # round7
    'o.outerabs'        : '2',   # round7
    'o.outerafter'      : '2',   # round7
    'o.outerbefore'     : '2',   # round7
    'o.outernoarg'      : '3',   # round7
    'o.p10'             : 'ERR 5 AT 60',   # round6
    'o.p11'             : 'ERR 5 AT 60',   # round6
    'o.p12'             : 'ERR 5 AT 60',   # round5
    'o.p16'             : 'ERR 5 AT 60',   # round5
    'o.p3'              : '1',   # round5
    'o.p5'              : '1',   # round5
    'o.p8'              : '1',   # round5
    'o.p9'              : '1',   # round6
    'o.quotedcolon'     : 'a:Q',   # round7
    'o.realcell'        : '5',   # round9
    'o.realcell.ctl'    : '5',   # round9
    'o.runtwice'        : '3',   # round7
    'o.sameaddr'        : '30327',   # round9
    'o.stmtcolon'       : '3 9',   # round7
    'o.strnum'          : 'ERR 13 AT 60',   # round5
    'o.strnumx'         : '5 13',   # round5
    'o.suffn'           : '3',   # round5
    'o.sufformal'       : '3',   # round5
    'o.toofew'          : 'ERR 2 AT 60',   # round5
    'o.toomany'         : 'ERR 2 AT 60',   # round5
    'o.twocalls'        : '7',   # round8
    'o.twofault'        : 'ERR 2 AT 20',   # round5
    'o.undefarg'        : 'ERR 18 AT 60',   # round5
    'o.varptr'          : '2',   # round8
    'o.varptr.ctl'      : '5',   # round8
    'z.addr'            : '-2325',   # round10
    'z.addr.ctl'        : '-32679',   # round10
    'z.addr2'           : '-2325',   # round10
    'z.addr2i'          : '-2325',   # round10
    'z.p10def'          : 'OK',   # round10
}

# --- what an `addr` row claims, independent of any RAM map ---
# A number that is a layout choice cannot be a gate, but the fact it was
# measured to establish can. Each entry is (readable claim, rows it reads,
# predicate over the side's own faces), evaluated on one side at a time, so
# it holds on zerobas for zerobas's addresses and on a reference for its
# own.
# Every row an entry reads must be a number before the predicate is scored
# at all; unreadable inputs score `....`, never PASS. Otherwise, when every
# DEF FN row reads `ERR 2 AT 30`, `'ERR 2 AT 30' == 'ERR 2 AT 30'` satisfies
# "the shadow does not move with nesting" and `!=` satisfies the other: a
# gate green while measuring nothing.
PREDICATE = {
    # the formal is NOT the program's variable: taking VARPTR of the name inside
    # the body and subtracting the address taken outside must not be 0
    "o.sameaddr": ("VARPTR(formal) differs from VARPTR(variable)",
                   ("o.sameaddr",),
                   lambda f: _num(f["o.sameaddr"]) != 0.0),
    # the shadow does not move with nesting: the address read one level deeper
    # is the SAME address
    "z.addr2":    ("the shadow cell does not move with nesting",
                   ("z.addr2", "z.addr2i"),
                   lambda f: _num(f["z.addr2"]) == _num(f["z.addr2i"])),
    # ...and it is not where the ordinary variable lives
    "z.addr":     ("the shadow is not the variable's own cell",
                   ("z.addr", "z.addr.ctl"),
                   lambda f: _num(f["z.addr"]) != _num(f["z.addr.ctl"])),
}


def _num(face):
    try:
        return float(face)
    except (TypeError, ValueError):
        return None


BR = re.compile(r"\[([^\]]*)\]")
# No `^` anchor: omsx_repl returns the 24 screen rows concatenated with no
# newline, so an `^`-anchored re.M message regex could only match at offset
# 0, and an untrapped error message (never in row 0) was invisible: rows
# read `<NO OUTPUT>` while the screen showed `Undefined user function in
# 60`.
# The set below is what err_msgtab prints.
ERRRE = re.compile(r"(Undefined user function|Illegal function call|"
                   r"Subscript out of range|Redimensioned array|Illegal direct|"
                   r"Out of memory|Type mismatch|Out of string space|"
                   r"String too long|Division by zero|Overflow|"
                   r"[A-Z][A-Za-z' ]{2,25} error)")


def face(cap):
    """One reading. `<NO OUTPUT>` is a missing measurement, not a value."""
    if cap is None:
        return "<NO CAPTURE>"
    txt = "".join(cap)
    m = BR.search(txt)
    if m:
        return " ".join(m.group(1).split()) or "<empty>"
    e = ERRRE.search(txt)
    return f"<{e.group(1).strip()}>" if e else "<NO OUTPUT>"


# --- capture on signal (probes/lib/probe_signal.py) ---
# Every row is its own boot (`batch=False`) with an 8 s step and a 10 s
# cap_gap, so the scheduled capture is a guess at how long a row takes. A
# stored row ends at `:END` on line 60 (the value) or line 900 (the trapped
# error), so it announces completion itself and the budget becomes a pure
# failure detector.
#
# The `DIRECT` rows are out of scope: they are not a program, have no
# terminal point to mark, and three of the seven are built to end in an
# untrapped error message (`<Illegal direct>`, `<Undefined user function>`)
# that never reaches a POKE. The `ADDR` rows are out of scope for a
# different reason; see build().
#
# `face()` reads the first `[`..`]` span and falls back to ERRRE, a closed
# set of err_msgtab messages. Neither prompt is a bracket or in ERRRE, so
# both branches are prompt-independent, and the marked rows only reach the
# bracket branch because they all carry `ON ERROR GOTO 900`.
SIG = probe_signal.Tally()


def build(label):
    """The delivered lines for one row: a stored program, or direct commands."""
    if label in DIRECT:
        return list(DIRECT[label]), False
    spec = CASES[label]
    lines, expr = spec[0], spec[1]
    extra = spec[2] if len(spec) > 2 else []
    if len(lines) > 4:
        raise SystemExit(f"{label}: {len(lines)} setup lines collide with line 60")
    body = ["10 ON ERROR GOTO 900"]
    body += [f"{20 + 10 * k} {ln}" for k, ln in enumerate(lines)]
    # The expression goes straight into the PRINT, and the CLS before it
    # is load-bearing twice: without it the line's own echo carries the
    # `[...]` fence and every row returns its own source text; and
    # assigning `60 V=<expr>` first made the harness line a syntax error
    # on any multi-value expression (`Y;X`), so both references reported
    # ERR 2 AT 60 and the row read as a DEF FN divergence.
    body += [f'60 CLS:PRINT"[";{expr};"]":END']
    body += list(extra)
    body += ['900 CLS:PRINT"[ERR";ERR;"AT";ERL;"]":END']
    # Mark both terminal points (probes/lib/probe_signal.py): line 60 is
    # the value exit and line 900 the trapped-error one, and they do not
    # converge, so marking one would leave the other half of the matrix
    # falling back to the budget.
    #
    # Except the `ADDR` rows (probe_signal's rule 3): the mark is BASIC
    # text, about 8 bytes longer per marked line, VARTAB sits directly
    # above the program text, and these rows report a `VARPTR`, an
    # address. Marking them would shift `z.addr.ctl` and `o.sameaddr` by
    # the bytes added. Neither is gated (main() prints the class as
    # `--`; PREDICATE scores the layout-independent claims), so nothing
    # would go red, but a recorded characterization number would move to
    # accommodate the instrument. They keep the budget.
    stored = label not in ADDR
    if stored:
        body = probe_signal.mark_ends(body)
    return body + ["RUN"], stored


def run_side(side, labels):
    cfg = SIDES[side]
    out = {}
    for label in labels:
        lines, marked = build(label)
        # A fresh `so` per call: each case is its own boot and every
        # boot indexes from 0, so one dict reused across the loop
        # would hold a single entry and the tally would under-count.
        so: dict = {}
        sn = probe_signal.kwargs(so) if marked else {}
        caps = omsx_repl.run_cases(
            cfg["machine"], [("direct", list(cfg["reset"]) + lines)],
            # `run_gap` is the run->capture budget. Without it
            # the budget is `step` (8 s), and `b.recurse` (`DEF
            # FNA(X)=FNA(X)` then `FNA(1)`) is captured before
            # the recursion exhausts memory, scoring `<NO
            # OUTPUT>`, "NOT MEASURED -- blank reading".
            # Measured, both runs alone so the numbers are
            # comparable (a figure from inside the parallel
            # battery is not):
            #    no run_gap   37 s   b.recurse `<NO OUTPUT>`, NOT MEASURED
            #    run_gap=25   43 s   b.recurse `ERR 7 AT 60`, matching the ref
            # So +6 s buys one row that could not be read at
            # all.
            # Only the cases that do not signal pay it: this
            # suite captures on signal (75 of 77 rows) and the
            # budget is the fallback ceiling, so raising it
            # costs only the rows that never signal.
            # The failure mode is loud, so a tight value is
            # safe: if 25 stops covering the recursion the row
            # reports "NOT MEASURED" again rather than quietly
            # agreeing.
            batch=False, reset=(), boot=cfg["boot"], step=8.0, cap_gap=10.0,
            run_gap=25.0, timeout=300.0,
            **sn)
        SIG.add(so, label=f"{side}:{label}")
        out[label] = face(caps[0])
    return out


def klass(label):
    if label in CONTROLS:
        return "ctl"
    if label in ADDR:
        return "addr"
    return "gate"



# ===========================================================================
def _score(faces_zb):
    """The report's three classifiers, over a planted zb face table.

    Factored out of main() so `--selftest` exercises the same code the real run
    does, not a re-implementation that could agree with a broken one.
    """
    labels = sorted(WANT)
    blanket, seen = set(), {}
    for l in labels:
        if klass(l) == "gate":
            seen.setdefault(faces_zb[l], []).append(l)
    blanket = {f for f, ls in seen.items()
               if sum(1 for l in ls if faces_zb[l] != WANT[l]) >= 5}
    out = dict(ctl=[], gate=[], silent=[], vacuous=[], blank=[])
    for l in labels:
        k, z, r = klass(l), faces_zb[l], WANT[l]
        if z in ("<NO OUTPUT>", "<NO CAPTURE>"):
            out["blank"].append(l)
        elif z == r:
            if k == "gate" and z in blanket:
                out["vacuous"].append(l)
        else:
            out[("ctl" if k == "ctl" else "gate")].append(l)
            if (k == "gate" and _num(z) is not None
                    and (r.startswith("<") or r.startswith("ERR "))):
                out["silent"].append(l)
    return out


def selftest() -> int:
    """Mutation-test the gate itself: a battery is the denominator.

    This probe's subject is missing, so most rows are red whatever the
    instrument does, and a real run cannot show it would detect anything. The
    classifiers and the address claims are therefore exercised against planted
    face tables: a correct implementation, several subtly wrong ones, and the
    state the tree is in. Each case names what it must produce, so a classifier
    that stops working fails a case instead of quietly agreeing.
    """
    labels = sorted(WANT)
    perfect = dict(WANT)                                   # the verb, correct
    today = {l: ("0" if l in ("b.undef", "b.forward", "o.undefarg", "o.ifnot",
                              "d.def", "d.defrun")
                 else "ERR 2 AT 20") for l in labels}
    for l in CONTROLS:                                     # controls pass today
        today[l] = WANT[l]
    cases = []
    cases.append(("a correct implementation", perfect,
                  lambda r: not r["gate"] and not r["ctl"] and not r["vacuous"]))
    cases.append(("today's tree", today,
                  lambda r: (not r["ctl"] and len(r["silent"]) == 6
                             and set(r["vacuous"]) == {"o.twofault", "o.badname"})))
    # one wrong rule at a time, each on top of a correct implementation
    muts = {
        "binds through the variable table": {"o.realcell": "2", "o.dynself": "202",
                                             "o.dynscope": "2", "o.dynaddr": "2"},
        "10 formals accepted":              {"o.p10": "1"},
        "DEF FN parses its body":           {"o.lazybody": "ERR 2 AT 20"},
        "direct mode allowed":              {"d.defonly": "OK", "d.sameline": "3"},
        "CLEAR does not erase":             {"o.clearwipe3": "3"},
        "undefined name reads 0":           {"b.undef": "0"},
        "result not coerced to FN type":    {"o.fnpct": "2.5"},
        "shadow moves with nesting":        {"z.addr2": "-99"},
        # The mutant an implementer is most likely to be.
        # z.addr2/z.addr2i say FNA's and FNB's shadows are both at
        # $F6EB (one block, reused), so a nested call must save the
        # outer frame and restore it. A single fixed block with no
        # save/restore still agrees on the addresses, the binding
        # rows and the ceiling; only these two rows move.
        #  o.nestsame  DEF FNA(X)=X : DEF FNB(X)=FNA(X+1)+X  -> FNB(3)
        #    restored 4+3 = 7 (both refs) / not restored 4+4 = 8
        #  o.outerafter X=5 : DEF FNB(Y)=Y : DEF FNA(X)=FNB(0)+X -> FNA(2)
        #    restored 0+2 = 2 (both refs) / not restored 0+0 = 0
        # Without this entry the battery could not say it would
        # catch that implementation.
        "shadow not restored after a nested call":
                                            {"o.nestsame": "8",
                                             "o.outerafter": "0"},
    }
    for name, delta in muts.items():
        f = dict(perfect); f.update(delta)
        cases.append((f"MUTANT: {name}", f,
                      lambda r, d=delta: bool(set(r["gate"]) & set(d))
                                         or bool(set(r["vacuous"]) & set(d))))
    # A mostly-correct tree with one wrong row must report no vacuous
    # rows.
    near = dict(perfect); near["o.toomany"] = "ERR 5 AT 60"
    cases.append(("one wrong row, nothing vacuous", near,
                  lambda r: r["gate"] == ["o.toomany"] and not r["vacuous"]))
    # a blank must never be scored as a divergence
    blankf = dict(perfect); blankf["o.global"] = "<NO OUTPUT>"
    cases.append(("a blank reading", blankf,
                  lambda r: r["blank"] == ["o.global"] and "o.global" not in r["gate"]))
    # ...and a broken CONTROL must be caught even when every subject row is right
    ctlf = dict(perfect); ctlf["o.ctl"] = "99"
    cases.append(("a broken positive control", ctlf, lambda r: r["ctl"] == ["o.ctl"]))

    # The WANT table's own integrity check. "Take the last round in
    # which both references agreed" is not enough: the scout's round 2
    # agreed on eleven rows while reading the program's own source text
    # (the fixture's echo carried the `[...]` fence, so `b.param`
    # returned `'";Y;X;"'` on all three sides). Agreement cannot tell a
    # correct answer from a readout blind to its subject. What separates
    # them is that a captured source fragment carries the fixture's own
    # punctuation, which no MSX BASIC value here does. The table is
    # clean (checked, not assumed); this keeps it so.
    src_like = sorted(l for l, v in WANT.items() if '"' in v or ';' in v)

    W = max(len(n) for n, _, _ in cases)
    bad = 0
    print(probe_report.row("PASS" if not src_like else "FAIL",
                           "WANT holds no source text", 34,
                           {"suspect": src_like},
                           "  a face carrying the fixture's own quotes/semicolons "
                           "is the round-2 echo bug, not a value"))
    bad += 0 if not src_like else 1
    for name, faces_zb, ok in cases:
        r = _score(faces_zb)
        held = ok(r)
        bad += 0 if held else 1
        print(probe_report.row("PASS" if held else "FAIL", name, W,
                               {"gate": len(r["gate"]), "ctl": len(r["ctl"]),
                                "silent": len(r["silent"]),
                                "vacuous": len(r["vacuous"]),
                                "blank": len(r["blank"])}))
    # the address claims, on the three planted sets the design doc records
    pf = {"o.sameaddr": "30327", "z.addr2": "-2325", "z.addr2i": "-2325",
          "z.addr": "-2325", "z.addr.ctl": "-32679"}
    wf = {"o.sameaddr": "0", "z.addr2": "-2325", "z.addr2i": "-99",
          "z.addr": "-2325", "z.addr.ctl": "-2325"}
    ef = {k: "ERR 2 AT 30" for k in pf}
    for nm, f, want in (("claims: reference-like", pf, "PASS"),
                        ("claims: planted-wrong", wf, "FAIL"),
                        ("claims: error faces", ef, "....")):
        got = set()
        for lbl, (_claim, reads, fn) in PREDICATE.items():
            if any(_num(f.get(r)) is None for r in reads):
                got.add("....")
            else:
                got.add("PASS" if fn(f) else "FAIL")
        held = got == {want}
        bad += 0 if held else 1
        print(probe_report.row("PASS" if held else "FAIL", nm, W,
                               {"verdicts": sorted(got), "want": want}))
    n = len(cases) + 4
    print(probe_report.footer(n, n,
                              f"{n - bad} of {n} instrument cases held"))
    return 0 if not bad else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", action="store_true",
                    help="exit non-zero if a POSITIVE CONTROL diverges (the "
                         "subject rows are a recorded baseline until DEF FN "
                         "ships; see --strict)")
    ap.add_argument("--strict", action="store_true",
                    help="also require every `gate` row to match the reference "
                         "-- the switch that flips when the verb lands")
    ap.add_argument("--sides", default="zb",
                    help="comma list of vg8020,cf3300,zb (default zb: the WANT "
                         "column is already measured, re-measure only to "
                         "re-verify it)")
    ap.add_argument("--only", default="")
    ap.add_argument("--selftest", action="store_true",
                    help="MUTATION-TEST THE INSTRUMENT on planted face tables "
                         "instead of booting anything -- see selftest()")
    args = ap.parse_args()
    if args.selftest:
        return selftest()

    labels = sorted(WANT)
    if args.only:
        pats = args.only.split(",")
        labels = [l for l in labels if any(p in l for p in pats)]
    sides = [s for s in args.sides.split(",") if s in SIDES]
    if not sides:
        raise SystemExit("no known side selected")

    # Floor the denominator: an emptied row set would print a clean 0/0
    # and exit 0.
    # The refusal path prints report rows deliberately:
    # `check_report_shape.py` only checks a probe's grammar when it
    # prints report rows on the exit-2 path and on another one.
    W0 = max((len(l) for l in labels), default=12)
    bad = None
    # An empty selection is a refusal, not a crash: `--only nosuchrow`
    # would otherwise reach the `max()` below over an empty sequence and
    # die with a traceback and no report, which a runner reads as a
    # probe that printed nothing.
    if not labels:
        bad = f"--only {args.only!r} selected no row"
    elif not args.only and len(labels) < 60:
        bad = f"{len(labels)} rows, expected the full measured set"
    elif not args.only and not (CONTROLS <= set(labels)):
        bad = "a positive control is missing from the row set"
    if bad:
        print(probe_report.row("....", "denominator", W0,
                               {"rows": len(labels),
                                "controls": len(CONTROLS & set(labels))},
                               f"  REFUSING: {bad}"))
        print(probe_report.footer(1, 0, "row set unusable -- NOT MEASURED"))
        return 2

    faces = {s: run_side(s, labels) for s in sides}
    print(SIG.line())
    W = max(len(l) for l in labels)

    # The blanket face: zerobas answers `Syntax error` to every `DEF FN`
    # line, so a subject row whose WANT is a syntax error at the DEF's
    # own line agrees without the tree knowing anything about DEF FN,
    # and would keep agreeing through an implementation that got the
    # rule wrong (`o.twofault`, `o.badname`, both wanting `ERR 2 AT
    # 20`). The report says which greens are worthless. A face shared
    # with 5+ rows that diverge is a blanket, not an answer.
    blanket = set()
    if "zb" in faces:
        seen = {}
        for l in labels:
            if klass(l) == "gate":
                seen.setdefault(faces["zb"][l], []).append(l)
        # It is the diverging rows that must number 5 or more, not
        # the sharing ones: five rows may legitimately share `ERR 2
        # AT 60`, and counting the sharers branded the other four
        # vacuous when one of them went red.
        blanket = {f for f, ls in seen.items()
                   if sum(1 for l in ls if faces["zb"][l] != WANT[l]) >= 5}

    def _silent(label):
        """zb hands back a value where the reference refuses: the class this
        project ranks worse than the refusal beside it."""
        if "zb" not in faces or klass(label) != "gate":
            return False
        z, r = faces["zb"][label], WANT[label]
        return (_num(z) is not None
                and (r.startswith("<") or r.startswith("ERR ")))
    printed = scored = 0
    ctl_bad, gate_bad, blank, silent, vacuous = [], [], [], [], []
    for label in labels:
        k = klass(label)
        vals = {"ref": WANT[label]}
        vals.update({s: faces[s][label] for s in sides})
        note = ""
        if any(v in ("<NO OUTPUT>", "<NO CAPTURE>") for v in vals.values()):
            # A blank is not a divergence: scoring one as `DIFF`
            # would report a missing measurement as a finding.
            tag, note = "....", "  (NOT MEASURED -- blank reading)"
            blank.append(label)
        elif k == "addr":
            tag, note = "--", "  (own-design RAM layout; see PREDICATE)"
        elif "zb" in faces and faces["zb"][label] == WANT[label]:
            tag = "PASS" if k == "ctl" else "ok"
            if faces["zb"][label] in blanket:
                note = ("  🔴 AGREES WITH THE BLANKET " 
                        f"{faces['zb'][label]!r} this tree gives every DEF FN "
                        "line -- NOT EVIDENCE")
                vacuous.append(label)
            scored += 1
        else:
            tag = "FAIL" if k == "ctl" else "DIFF"
            if _silent(label):
                note = "  🔴 SILENT WRONG ANSWER (a value where the reference refuses)"
                silent.append(label)
            scored += 1
            (ctl_bad if k == "ctl" else gate_bad).append(label)
        print(probe_report.row(tag, label, W, vals, note))
        printed += 1

    # the address rows are scored on their CLAIM, one side at a time
    pred_bad = []
    if not args.only:
        for s in sides:
            for lbl, (claim, reads, fn) in PREDICATE.items():
                vals = {f"{s}:{r}": faces[s].get(r, "<absent>") for r in reads}
                unreadable = [r for r in reads if _num(faces[s].get(r)) is None]
                if unreadable:
                    # Not a failure and not a pass: the
                    # rows this claim reads did not
                    # produce numbers on this side.
                    print(probe_report.row(
                        "....", f"claim:{lbl}", W, vals,
                        f"  NOT MEASURED -- {','.join(unreadable)} is not a "
                        f"number here ({claim})"))
                    printed += 1
                    continue
                held = fn(faces[s])
                if not held:
                    pred_bad.append(f"{s}:{lbl}")
                print(probe_report.row("PASS" if held else "FAIL",
                                       f"claim:{lbl}", W, vals, f"  {claim}"))
                printed += 1
                scored += 1

    why = (f"{len(gate_bad)} of {sum(1 for l in labels if klass(l)=='gate')} "
           f"DEF FN rows still divergent; "
           f"{len(ctl_bad)} of {len(CONTROLS)} controls failed")
    print(probe_report.footer(printed, scored, why))
    if blank:
        print(f"NOT MEASURED: {', '.join(blank)}")
    if silent:
        print(f"SILENT WRONG ANSWERS ({len(silent)}): {', '.join(silent)}")
    if vacuous:
        print(f"GREEN BUT VACUOUS ({len(vacuous)}): {', '.join(vacuous)} "
              f"-- these agree with the blanket syntax error, not with a rule")
    if gate_bad:
        print("DEF FN not implemented (expected until the verb ships): "
              + ", ".join(gate_bad))

    if args.gate and (ctl_bad or pred_bad):
        print("CONTROL FAILURE — the apparatus is not measuring; "
              "a red subject row above proves nothing")
        return 1
    if args.strict and gate_bad:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
