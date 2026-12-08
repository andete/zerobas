#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Differential arrays probe (docs/keywords/DIM.md; the plan was docs/archive/spec-basic-arrays.md §9.7): checks that zerobas's
array slice behaves byte-for-byte like the stock VG-8020 across the §4.1
characterization matrix.

Reference: stock Philips_VG_8020 (real MSX-BASIC 1.0). zerobas: the repack build
(C-BIOS_MSX1_EU_REPACK_DISK; arrays are repack-only). Both are driven through the
KEYBUF-injection REPL harness (omsx_repl); each case compares the printed value
span or the error-message tail. Observed outputs only, no ROM disassembly.

The VG-8020 reference machine is not in the default (homebrew) openMSX machine
path; point the harness at a build that has it, e.g.:
  OPENMSX=/Users/joost/projects/openmsx/derived/aarch64-darwin-opt/bin/openmsx \\
    python3 probes/basic/basic_probe_arrays.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import omsx_repl as R  # noqa: E402

REF = "Philips_VG_8020"
ZB = os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK")
OMSX = os.environ.get("OPENMSX")  # None -> find_omsx default (must resolve REF)

# Each case: (label, mode, lines, kind). kind "value" compares the [..] span;
# "err" compares the error-message tail; "either" compares whichever the
# reference produced (some cases abort mid-line before the PRINT).
CASES = [
    ("autodim.bound10.ok",  "direct", ['A(10)=9:PRINT"[";A(10);"]"'],            "value"),
    ("autodim.11.oor",      "direct", ['A(11)=9:PRINT"[";A(11);"]"'],            "err"),
    ("autodim.touch.max",   "direct", ['A(5)=1:PRINT"[";A(10);"]"'],             "value"),
    ("dim.inclusive",       "direct", ['DIM B(5):B(5)=3:PRINT"[";B(5);"]"'],     "value"),
    ("dim.over.oor",        "direct", ['DIM B(5):B(6)=3:PRINT"[";B(6);"]"'],     "err"),
    ("base0",               "direct", ['DIM B(2):B(0)=7:PRINT"[";B(0);"]"'],     "value"),
    ("autoinit0",           "direct", ['DIM B(3):PRINT"[";B(2);"]"'],            "value"),
    ("redim",               "direct", ['DIM B(3):DIM B(3):PRINT"[ok]"'],         "err"),
    ("multidim.val",        "stored", ['DIM C(2,3):C(1,2)=5', 'PRINT"[";C(1,2);"]"'], "value"),
    ("multidim.init0",      "direct", ['DIM C(2,3):PRINT"[";C(2,3);"]"'],        "value"),
    ("multidim.wrongn.oor", "direct", ['DIM C(2,3):PRINT"[";C(1);"]"'],          "err"),
    ("typeindep",           "stored", ['A(1)=11:A%(1)=22', 'PRINT"[";A(1);",";A%(1);"]"'], "value"),
    ("neg.illegal",         "direct", ['DIM B(5):PRINT"[";B(-1);"]"'],           "err"),
    ("float.elem",          "direct", ['DIM D(3):D(1)=1.5:PRINT"[";D(1);"]"'],   "value"),
    ("multi.array.per.dim", "stored", ['DIM P(2),Q(3):P(2)=7:Q(3)=8', 'PRINT"[";P(2);Q(3);"]"'], "value"),
    ("ordering.2x2",        "stored",
        ['DIM C(1,1):C(0,0)=1:C(1,0)=2:C(0,1)=3:C(1,1)=4',
         'PRINT"[";C(0,0);C(1,0);C(0,1);C(1,1);"]"'], "value"),
    # --- variable-subscript regression class ------------------------------
    # (1) fac_to_int_strict clobbers HL on the float path only, so a VARIABLE
    # (default double) subscript/bound trashes ary_parse_subs's cursor (phantom
    # "syntax error") while literal (int) subscripts pass. (2) The shared
    # ARY_NIDX/ARY_IDX block must not be written per subscript: a nested array
    # rvalue X(X(0)) would re-entrantly clobber the outer parse's partial
    # count/values.
    ("var.subscript",       "stored", ['DIM X(3):I=1:X(I)=5', 'PRINT"[";X(I);"]"'], "value"),
    ("var.dim.bound",       "stored", ['N=4:DIM X(N):X(4)=7', 'PRINT"[";X(4);"]"'], "value"),
    ("nested.subscript",    "stored", ['DIM X(3):X(0)=2:X(2)=9', 'PRINT"[";X(X(0));"]"'], "value"),
    ("for.loop.fill",       "stored", ['DIM X(3):FOR I=0 TO 3:X(I)=I:NEXT', 'PRINT"[";X(3);"]"'], "value"),
    # DIM-then-use at MAXDIM guards the aeng_dim key-write path: a clobbered
    # ARY_KEY hides every DIM'd descriptor, so small bounds fall through to
    # auto-dim and 4-dim shows a phantom auto-dim OOM.
    ("dim.then.use.4d",     "stored", ['DIM C(1,1,1,1):C(1,1,1,1)=6', 'PRINT"[";C(1,1,1,1);"]"'], "value"),
    # error-surface casing: DIM OOM is reference-verbatim "Out of memory";
    # DIM with a negative bound is "Illegal function call" (tenant-side check)
    ("dim.oom.casing",      "direct", ['DIM X(5000):PRINT"[x]"'],  "err"),
    ("dim.neg.illegal",     "direct", ['DIM E(-1):PRINT"[x]"'],    "err"),

    # === arrays slice 2: ERASE (docs/spec-basic-arrays-slice2-erase.md §5) =====
    # Value cases are stored (no runtime error, so both machines run to
    # completion and the "[..]" span is differential). Every error-tier case is
    # direct and under 40 chars: zerobas's stored RUN does not abort on a runtime
    # error whereas the reference's does (REF shows "... in NN" and halts, ZB
    # continues), so a stored error case's screen tail diverges; direct mode
    # aborts the whole line on both. Direct lines must fit one 40-col row or the
    # echo-anchor scrape (screen_tail) cannot find the wrapped command.
    #
    # value/behaviour (differential "[..]" span):
    ("erase.then.print",    "stored", ['DIM A(5):A(3)=7', 'ERASE A', 'PRINT"[";A(3);"]"'], "value"),
    ("erase.then.autodim",  "stored", ['DIM A(5):A(3)=7', 'ERASE A', 'A(2)=4', 'PRINT"[";A(2);A(3);"]"'], "value"),
    ("erase.preserves.other","stored",['DIM A(5),B(5):A(3)=7:B(3)=9', 'ERASE A', 'PRINT"[";B(3);"]"'], "value"),
    ("erase.middle.compacts","stored",['DIM A(5),B(5),C(5):B(3)=8:C(3)=9', 'ERASE B', 'PRINT"[";C(3);"]"'], "value"),
    ("erase.list.two",      "stored", ['DIM A(5),B(5):A(3)=7:B(3)=9', 'ERASE A,B', 'A(3)=1:B(3)=2', 'PRINT"[";A(3);B(3);"]"'], "value"),
    ("erase.type.indep",    "stored", ['DIM A(5),A%(5):A(3)=1.5:A%(3)=7', 'ERASE A', 'PRINT"[";A%(3);"]"'], "value"),
    ("erase.typed.pct",     "stored", ['DIM A%(5):A%(3)=7', 'ERASE A%', 'DIM A%(5)', 'PRINT"[";A%(3);"]"'], "value"),
    ("erase.enables.redim", "stored", ['DIM A(5)', 'ERASE A', 'DIM A(3)', 'PRINT"[ok]"'], "value"),
    ("erase.longname",      "stored", ['DIM AB(5):AB(3)=7', 'ERASE AB', 'AB(3)=1', 'PRINT"[";AB(3);"]"'], "value"),
    ("erase.redim.diffdim", "stored", ['DIM A(5)', 'ERASE A', 'DIM A(2,2):A(1,1)=3', 'PRINT"[";A(1,1);"]"'], "value"),
    ("erase.hash.matches",  "stored", ['DIM A(5):A(3)=7', 'ERASE A#', 'PRINT"[";A(3);"]"'], "value"),
    # Tier B -- Illegal function call (differential; reference-verbatim capital):
    ("undeclared.erase",    "direct", ['ERASE A'],                  "err"),
    ("double.erase",        "direct", ['DIM A(5):ERASE A:ERASE A'], "err"),
    ("erase.wrongtype",     "direct", ['DIM A(5):A(3)=7:ERASE A%'], "err"),
    ("erase.bang.matches",  "direct", ['DIM A(5):A(3)=7:ERASE A!'], "err"),
    ("erase.str.undeclared","direct", ['ERASE A$'],                 "err"),
    ("erase.bang.undecl",   "direct", ['ERASE A!'],                 "err"),
    # A `$` name must not match the numeric `A`: vnk_dollar hardcodes VARTYPE=8
    # (== default double), so keying on VARTYPE alone would free `A`. ex_erase
    # forces type=1 for a string name -> no numeric match -> IFC, A intact.
    ("erase.str.after.dim", "direct", ['DIM A(5):A(3)=7:ERASE A$'], "err"),
    # left-to-right, first-bad-name-wins (§3):
    ("erase.partial.first", "direct", ['DIM A(5):ERASE A,B'],       "err"),
    ("erase.badname.first", "direct", ['DIM B(5):ERASE Z,B'],       "err"),
    # Tier A -- syntax error, gated against zerobas's own text (ZB_SYNTAX_ERROR):
    ("erase.bare.noarg",    "direct", ['ERASE'],                    "synerr"),
    ("erase.leading.comma", "direct", ['ERASE ,A'],                 "synerr"),
    ("erase.number",        "direct", ['ERASE 5'],                  "synerr"),
    ("erase.trailing.comma","direct", ['DIM A(5):ERASE A,'],        "synerr"),
    ("erase.double.comma",  "direct", ['DIM A(5):ERASE A,,B'],      "synerr"),
    ("erase.paren.form",    "direct", ['DIM A(5):ERASE A()'],       "synerr"),
    ("erase.sub.form",      "direct", ['DIM A(5):ERASE A(1)'],      "synerr"),

    # === arrays slice 3: STRING arrays (docs/spec-basic-arrays-slice3-strings.md
    # §6) -- every semantic mirrors the numeric slice (base-0, DIM inclusive,
    # auto-dim upper 10, same four error dispositions) plus the string-value
    # additions (store/load, auto-init "", element string-ops, value-copy
    # semantics). Value cases are stored; error cases are direct (same
    # stored-RUN-doesn't-abort reason as slice 2).
    ("strarr.store.load",       "stored", ['DIM S$(3):S$(1)="HI"', 'PRINT"[";S$(1);"]"'], "value"),
    ("strarr.autodim.bound10.ok","direct",['S$(10)="Z":PRINT"[";S$(10);"]"'],            "value"),
    ("strarr.autodim.11.oor",   "direct", ['S$(11)="Z":PRINT"[";S$(11);"]"'],            "err"),
    ("strarr.autoinit.empty",   "stored", ['DIM S$(3)', 'PRINT"[";S$(2);"]"'],           "value"),
    ("strarr.autoinit.len0",    "stored", ['DIM S$(3)', 'PRINT"[";LEN(S$(2));"]"'],      "value"),
    ("strarr.dim.inclusive",    "stored", ['DIM S$(5):S$(5)="E"', 'PRINT"[";S$(5);"]"'], "value"),
    ("strarr.base0",            "stored", ['DIM S$(2):S$(0)="Z"', 'PRINT"[";S$(0);"]"'], "value"),
    ("strarr.dim.over.oor",     "direct", ['DIM S$(5):S$(6)="X":PRINT"[x]"'],            "err"),
    ("strarr.redim",            "direct", ['DIM S$(3):DIM S$(3):PRINT"[ok]"'],           "err"),
    ("strarr.neg.illegal",      "direct", ['DIM S$(5):PRINT"[";S$(-1);"]"'],             "err"),
    ("strarr.multidim.val",     "stored", ['DIM S$(2,3):S$(1,2)="HI"', 'PRINT"[";S$(1,2);"]"'], "value"),
    ("strarr.multidim.init0",   "stored", ['DIM S$(2,3)', 'PRINT"[";S$(2,3);"]"'],       "value"),
    ("strarr.multidim.wrongn.oor","direct",['DIM S$(2,3):PRINT"[";S$(1);"]"'],           "err"),
    # type-independence (S / S% / S$ coexist as distinct arrays, §2 probe #10):
    ("strarr.typeindep.dbl",    "stored", ['S(1)=11:S$(1)="Q"', 'PRINT"[";S(1);S$(1);"]"'], "value"),
    ("strarr.typeindep.pct",    "stored", ['S%(1)=5:S$(1)="Q"', 'PRINT"[";S%(1);S$(1);"]"'], "value"),
    # element string-ops (§2 probe #11 — element is a first-class rvalue):
    ("strarr.len",              "stored", ['DIM S$(3):S$(1)="ABC"', 'PRINT"[";LEN(S$(1));"]"'], "value"),
    ("strarr.mid",              "stored", ['DIM S$(3):S$(1)="ABC"', 'PRINT"[";MID$(S$(1),2);"]"'], "value"),
    ("strarr.left",             "stored", ['DIM S$(3):S$(1)="ABC"', 'PRINT"[";LEFT$(S$(1),2);"]"'], "value"),
    ("strarr.concat",           "stored", ['DIM S$(3):S$(1)="AB"', 'PRINT"[";S$(1)+"C";"]"'], "value"),
    # 3 copy directions + the no-alias case (§2 probe #12/#13: value-copy
    # semantics, elements hold copies):
    ("strarr.copy.scalar2elem", "stored", ['DIM S$(3):A$="HI":S$(1)=A$', 'PRINT"[";S$(1);"]"'], "value"),
    ("strarr.copy.elem2elem",   "stored", ['DIM S$(3):S$(1)="HI":S$(2)=S$(1)', 'PRINT"[";S$(2);"]"'], "value"),
    ("strarr.copy.elem2scalar", "stored", ['DIM S$(3):S$(1)="HI":A$=S$(1)', 'PRINT"[";A$;"]"'], "value"),
    ("strarr.noalias",          "stored", ['DIM S$(3):S$(1)="HI":S$(2)=S$(1)', 'S$(1)="XY"', 'PRINT"[";S$(2);"]"'], "value"),
    # ERASE / CLEAR free the array contents (§2 probe #14):
    ("strarr.erase.frees",      "stored", ['DIM S$(3):S$(1)="HI"', 'ERASE S$', 'PRINT"[";S$(1);"]"'], "value"),
    ("strarr.clear.frees",      "stored", ['DIM S$(3):S$(1)="HI"', 'CLEAR', 'PRINT"[";S$(1);"]"'], "value"),
    # Slice 4a (§14/§15): a string-array element is a heap-backed [len][ptr]
    # descriptor, decoupled from STRMAX (255), so a 90-char STRING$ is held in
    # full, matching the reference exactly.
    ("strarr.longstr.90",       "stored", ['DIM S$(1):S$(1)=STRING$(90,65)', 'PRINT"[";LEN(S$(1));"]"'], "value"),
    # --- adversarial: variable/nested/self-ref subscripts. The gate must
    # exercise the array idiom, not just literals; every case here is
    # reference-identical.
    ("strarr.varsub",           "stored", ['I=1:S$(I)="HI"', 'PRINT"[";S$(I);"]"'], "value"),
    ("strarr.nestsub",          "stored", ['A(0)=1:S$(A(0))="HI"', 'PRINT"[";S$(A(0));"]"'], "value"),
    ("strarr.selfconcat.var",   "stored", ['I=1:S$(I)="AB"', 'S$(I)=S$(I)+"C"', 'PRINT"[";S$(I);"]"'], "value"),
    ("strarr.two.elem.concat",  "stored", ['S$(1)="A":S$(2)="B"', 'PRINT"[";S$(1)+S$(2);"]"'], "value"),
    ("strarr.for.store",        "stored", ['DIM S$(3)', 'FORI=1TO3:S$(I)=CHR$(64+I):NEXT', 'PRINT"[";S$(1);S$(2);S$(3);"]"'], "value"),
    ("strarr.md.varsub",        "stored", ['I=1:J=2:DIM S$(2,3)', 'S$(I,J)="HI"', 'PRINT"[";S$(I,J);"]"'], "value"),
    ("strarr.if.cmp",           "stored", ['S$(1)="A"', 'IFS$(1)="A"THEN?"[Y]"ELSE?"[N]"'], "value"),
    ("strarr.dim.varbound",     "stored", ['N=4:DIM S$(N)', 'S$(N)="Z"', 'PRINT"[";S$(N);"]"'], "value"),
    # A DIM target must start with a letter: a bare `$` or a digit name is a
    # syntax error (Tier A).
    ("strarr.dim.bare.dollar",  "direct", ['DIM $(5):PRINT"[x]"'], "synerr"),
    ("strarr.dim.digit.name",   "direct", ['DIM 1(5):PRINT"[x]"'], "synerr"),
    # Slice 4a (§14/§15): with 3-byte [len][ptr] elements a big string DIM fits;
    # DIM S$(1000) succeeds on both, differential.
    ("strarr.dim.large.ok",     "stored", ['DIM S$(1000):S$(500)="Z"', 'PRINT"[";S$(500);"]"'], "value"),
    # Slice 4a DIM after heap pressure (ary_alloc's ceiling=FRETOP + GC-before-OOM
    # retry, aal_ceil_try). Churn a scalar to fill the heap with garbage (1 root
    # keeps the reference's own GC fast), then DIM a numeric array whose growth
    # meets the string-heap boundary and must reclaim before it fits; A$ and the
    # array element both survive.
    # zb-only (zbval): the reference's tiny default string space (~200 B, no
    # CLEAR) cannot hold a 250-char STRING$ ("Out of string space"), so it is not
    # an oracle for zb's whole-free-RAM heap under this churn. The result is
    # derivable-correct.
    ("strarr.dim.aftergc",      "stored",
        ['CLEAR 4000:FORI=1TO70:A$=STRING$(250,65):NEXT', 'DIM B(500):B(250)=99',
         'PRINT"[";LEN(A$);"/";B(250);"]"'], "zbval"),
    # Slice 4a GC integrity: keep only 5 live string-array elements but churn
    # them hard (15 rounds x 5 reassigns = 75 allocations of 250 B = ~18 KB),
    # orphaning the old heap bodies. That exceeds zb's ~15 KB heap, so a
    # compacting GC fires mid-churn with the 5 elements live as roots,
    # exercising array-element ptr fix-up. Only 5 roots keeps the reference's own
    # O(n^2) GC fast enough not to time out. Both machines end with S$(3) = 250
    # 'B's, GC or not (GC is unobservable).
    ("strarr.gc.churn",         "stored",
        ['CLEAR 4000:DIM S$(5):FORI=1TO5:S$(I)=STRING$(250,65):NEXT',
         'FORJ=1TO15:FORI=1TO5:S$(I)=STRING$(250,66):NEXT:NEXT',
         'PRINT"[";LEN(S$(3));LEFT$(S$(3),1);"]"'], "zbval"),

    # === arrays slice-4b: numeric SCALAR relocation into the contiguous ====
    # chain (docs/spec-basic-arrays-slice4b-scalar-reloc.md §9). Scalars live in
    # the same [PRGEND+2, FRETOP) region as arrays/strings, sharing the
    # insert-and-shift and FRETOP collision/GC-once-retry mechanism.
    #
    # Type round-trip: A%/A!/A#/default-double are four distinct chain entries.
    ("scalar.types.roundtrip",  "stored",
        ['A%=1:A!=2.5:A#=3.5:A=4',
         'PRINT"[";A%;A!;A#;A;"]"'], "value"),
    # 26 distinct default-double scalars (26*11=286 B) exceed the old fixed
    # pool's ~11-25 scalar ceiling (§0: the fixed cap is removed).
    (
        "scalar.many.overflow128", "stored",
        # 26 single-letter names in chunks of 6 (each stored line must clear the
        # KEYBUF-injection 40-byte cap, probes/lib/omsx_repl.py): A=1 .. Z=26.
        [":".join(f"{chr(ord('A') + k + j)}={k + j + 1}" for j in range(min(6, 26 - k)))
         for k in range(0, 26, 6)]
        + ['PRINT"[";A;M;Z;"]"'],
        "value",
    ),
    # Interleave scalar creation with array growth (§9's worked example), the
    # insert-shift's core hazard. Asserts array content survives (not just
    # length) across two arrays each shifted by a later scalar's insertion.
    ("scalar.array.interleave", "stored",
        ['DIM A(5):A(2)=11:B=1',
         'DIM C(5):C(3)=22:D=2:E=3',
         'PRINT"[";A(2);B;C(3);D;E;"]"'], "value"),
    # String-array element descriptors move with the array block, but the heap
    # `ptr` (and so the string content) must stay valid (§7's string-array
    # element load/store note; a plain scalar insert touches no GC root).
    ("strarr.scalar.shift.survive", "stored",
        ['DIM S$(3):S$(0)="hello":X=1:Y=2:Z=3',
         'PRINT"[";S$(0);X;Y;Z;"]"'], "value"),
    # Edit clears scalars too (§7.1, §3b Q2): storing a numbered line
    # invalidates PRGEND's downstream scalar-region base, so relink's vars_reset
    # must clear scalars, not just arrays. A%=5 in direct mode, then store a
    # numbered line, then re-read A%: must read 0 on both machines.
    ("scalar.edit.clears",      "direct",
        ['A%=5', '10 PRINT 1', 'PRINT"[";A%;"]"'], "value"),
    # VARPTR: assert the value at the returned address immediately after VARPTR
    # (§7.2); no gate can pin a moving address, since a later allocation may
    # relocate it.
    ("scalar.varptr.value",     "direct",
        ['A%=5', 'PRINT"[";PEEK(VARPTR(A%));"]"'], "value"),
    # VARPTR(A$): a `$`-suffixed name resolves (VARTYPE)=8 in vnk_dollar (the
    # DEFTBL/suffix numeric slot, not a string-ness flag), so string-ness is
    # detected via var_str_type (before var_name_key resolves VARTYPE) and type=1
    # is passed to var_alloc_or_find, selecting the same stride-6 [len][ptr]
    # entry str_set_key uses. Without that, VARPTR(B$) allocates a phantom
    # numeric B# and PEEK reads a stray byte of its value field instead of the
    # descriptor's LEN byte. Differential (B$ already exists before VARPTR,
    # satisfying the reference's "argument must already exist" requirement; see
    # the h2.* cases below). Non-vacuous (measured): without the expr.asm fix zb
    # reads ' 0 ', with it ' 2 ', matching the VG-8020 for B$="hi".
    ("scalar.varptr.str.value", "direct",
        ['B$="hi"', 'PRINT"[";PEEK(VARPTR(B$));"]"'], "value"),
    # FOR/NEXT + READ over a typed loop/target variable: the shim path
    # (var_get/var_set, vars.asm) routes through the relocated chain via
    # var_load_fac/var_store_fac's ARY-tenant glue.
    ("scalar.for.read.typed",   "stored",
        ['DATA 10,20,30', 'DIM X(3):FORI=1TO3:READV:X(I)=V:NEXT',
         'PRINT"[";X(1);X(2);X(3);"]"'], "value"),
    # zb-only (zbval; the reference's tiny default string space cannot run a
    # heap-pressure churn without CLEAR): a scalar creation that collides with a
    # tight FRETOP, GCs once, and succeeds (§3a steps 3-4), the same mechanism
    # arrays' OOM-retry uses.
    ("scalar.collision.gc.ok",  "stored",
        ['CLEAR 4000:FORI=1TO70:A$=STRING$(250,65):NEXT', 'ZZ=12345',
         'PRINT"[";LEN(A$);"/";ZZ;"]"'], "zbval"),

    # --- §13a: stale array-element address (docs/spec-basic-arrays-slice4b-
    # scalar-reloc.md §13a). ex_let_arr/ex_let_arr_str resolve the element
    # address, then eval/str_eval the RHS; an eval-time scalar allocator would
    # shift the array region mid-store and stale that address. The correction is
    # an ARYTAB before/after delta (basic/vars.asm ary_snapshot_offset/
    # ary_apply_offset*, page 1).
    #
    # Retired rows: scalar.varptr.elem, scalar.varptr.neighbor,
    # strarr.varptr.neighbor, h2.varptr.strarg.elem and h2.varptr.defstr.elem
    # forced the mid-eval ARYTAB shift through an auto-allocating VARPTR, which
    # made them zb-only (zbval): the reference's VARPTR requires its argument to
    # already exist and raises "Illegal function call" on a fresh name
    # (measured). VARPTR(<unset>) is now Illegal function call in zerobas too,
    # matching both references, so no eval-time scalar allocator exists on any
    # side and the class is unreachable by construction, not just untested.
    # The guards stay in the tree (ex_let_arr's ary_snapshot_offset/
    # ary_apply_offset and the tgt_desc correction): they are cheap and a future
    # eval-time allocator needs them. What is gone is the ability to test them
    # from BASIC, which costs K-LV5 its live detector (m.arydrift in
    # basic_probe_lvfix.py).
    # Rewriting the rows to pass was refused: with no mid-eval allocator any
    # rewrite (pre-setting the variable, say) never reaches the correction, so
    # the rows would go green while gating nothing. A vacuous row is worse than
    # an honestly retired one.
    #
    # What the retired rows covered:
    # scalar.varptr.elem: A(0)=VARPTR(B) allocates B mid-eval, shifting A's
    # element out from under the resolved store address (§13a "Repro"); without
    # the correction this corrupted memory and hung the interpreter. Asserted
    # portably (no hardcoded address): re-read VARPTR(B) (now a plain find) and
    # compare with what A(0) stored; the store must have landed at the address
    # VARPTR(B) really is.
    # scalar.varptr.neighbor: the second repro (§13a): a neighbour element (not
    # the one being stored) must survive the shift.
    # strarr.varptr.neighbor: the string sibling (ex_let_arr_str): a numeric
    # VARPTR inside the string RHS (STRING$'s charcode argument) allocates
    # mid-str_eval, exercising ary_apply_offset_hl_sub (the HL-preserving
    # variant, since str_eval leaves the cursor live in HL rather than IX).
    # MID$("XYZ",VARPTR(D),1) does not work: a fresh scalar's address is a large
    # magnitude (e.g. -32719, measured) that MID$'s position argument rejects as
    # "Illegal function call", an argument-domain error unrelated to the shift.
    # `VARPTR(D) AND 255` sidesteps that (any byte 0..255 is a valid STRING$
    # charcode) while exercising the same hazard. Asserted on the neighbour
    # S$(3), not S$(0) (whose content depends on the VARPTR byte): "world" must
    # survive.

    # === arrays slice-4c: string-scalar unification (docs/spec-basic-arrays-slice4c-string-scalar-unification.md
    # §9). String scalars are ordinary chain entries sharing [PRGEND+2, ARYTAB)
    # with numeric scalars/arrays; their descriptors are GC roots walked by
    # sg_walk_scalars (sub/strheap.asm).
    #
    # H1 battery (§6, load-bearing): A$=<source> with A$ fresh and RAM churned
    # near FRETOP, so the target alloc (A$'s own insert) can collide and trigger
    # strheap_gc mid-store. Without the H1 temp-stack source snapshot, a source
    # that is a string-array element (its descriptor moves with the insert-shift)
    # or an unsnapshotted RVDESC/temp goes stale across the shift+GC and the
    # content is silently wrong. zb-only (zbval): the reference's ~200 B default
    # string space cannot complete a 70x STRING$(250) churn (measured: it never
    # reaches the PRINT).
    ("h1.srcarrelem",  "stored",
        ['CLEAR 4000:DIM S$(1):S$(0)="hello":FORI=1TO70:Z$=STRING$(250,65):NEXT:A$=S$(0)',
         'PRINT"[";A$;"]"'], "zbval"),
    # h1.srcconcat: source = a `+` concat result. str_eval's concat spine
    # (str_concat_tail) already snapshots operand 1 into an owned temp-stack
    # entry before appending, so this shape is safe independent of the H1 fix
    # (measured with the fix disabled); kept as a standing regression guard per
    # the contract's case list (§9).
    ("h1.srcconcat",   "stored",
        ['CLEAR 4000:B$="foo":C$="bar":FORI=1TO70:Z$=STRING$(250,65):NEXT:A$=B$+C$',
         'PRINT"[";A$;"]"'], "zbval"),
    # h1.self: A$=A$ with A$ fresh (reads STR_EMPTY, then allocates); a
    # degenerate member of the battery.
    ("h1.self",        "stored",
        ['CLEAR 4000:FORI=1TO70:Z$=STRING$(250,65):NEXT:A$=A$',
         'PRINT"[";A$;"]"'], "zbval"),
    # Non-vacuous proof for h1.srcarrelem (verified by hand): without the H1
    # snapshot (str_set_key using the raw source pointer DE) the printed value
    # turns from "hello" into garbage (observed: a single stray byte "!"),
    # because the array-region shift from A$'s insert moves S$(0)'s descriptor
    # out from under the held source address. h1.srcconcat/h1.self are
    # unaffected by the same revert.
    # their own comments above).

    # H2 (§6): a mid-eval scalar allocator (VARPTR) whose argument is a string
    # variable: the §13a fix generalised to a string-triggered shift. VARPTR(B$)
    # allocates a real stride-6 string scalar (type 1), so evaluating it inside
    # the RHS opens a 6-byte hole at ARYTAB and shifts the array region up while
    # numeric element A(0) is held across the eval. This proves the 4b
    # delta-correction fires for a string-sized shift too (it keys on the ARYTAB
    # delta, stride-agnostic). Value-at-address checked like scalar.varptr.elem:
    # re-read VARPTR(B$) (a plain find) and compare. zb-only for the same reason
    # as the other auto-allocating-VARPTR cases.
    # h2.varptr.defstr.elem: the same string-triggered shift, but reaching type 1
    # through a DEFSTR-typed bare name (var_name_key -> deftbl_lookup -> type 1)
    # rather than the `$` suffix (var_str_type); covers the DEFTBL type-resolution
    # path, since the two routes exercise different key/type code in var_name_key.

    # GC-root correctness (§9): several string scalars + a string array element,
    # then a real compacting GC (70x STRING$(250) churn), then assert every
    # string scalar's content survived. Proves sg_walk_scalars enumerates the
    # chain roots at the correct entry+3 offset (entry+2 turns this case red);
    # tests/test_arrays.py Case 9c is the isolated non-emulator proof of the same
    # offset. zb-only (heap-pressure churn).
    ("gcroot.scalars.survive", "stored",
        ['CLEAR 4000:A$="alpha":B$="beta":C$="gamma":DIM S$(1):S$(0)="delta"',
         'FORI=1TO70:Z$=STRING$(250,65):NEXT',
         'PRINT"[";A$;B$;C$;S$(0);"]"'], "zbval"),

    # Edit-clears-all (§7.1/§7 deliverable 1): string scalars are chain-resident
    # and cleared by the same vars_reset a numeric-scalar edit clears through.
    # Differential (measured: the VG-8020 also clears both A$ and A on a
    # program-line store, real MSX-BASIC's own behaviour).
    ("scalar.edit.clears.str", "direct",
        ['A$="X"', 'A=5', '10 PRINT 1', 'PRINT"[";A$;A;"]"'], "value"),

    # OOM (§7.3): string-scalar count is bounded only by the shared free chain
    # region, and exhausting it must raise a surfaced "Out of memory" (matching
    # the array/numeric-scalar OOM), not silently drop the assignment. A run of
    # distinct one-letter `$` names exhausts the region deterministically. zberr
    # (zb-only: the ceiling arithmetic is zb's own chain layout, so the
    # reference's differently-shaped variable table is no oracle), asserted
    # against the reference-wording ZB_OOM literal that string arrays' OOM also
    # uses.
    #
    # Squeeze: a legal ceiling plus a big array DIM Z consumes the room. A
    # ceiling like &H8050 is ERR 7 (Out of memory) on the VG-8020 and the CF-3300
    # (below what BASIC needs for the program + string space), and the range
    # check guarantees >=678 B of headroom, so no legal ceiling can squeeze the
    # chain on its own (docs/spec-basic-himrange.md). Same code path:
    # str_set_key's scalar allocation still hits the full-region OOM; the array
    # fills the region the ceiling would otherwise deny.
    #
    # Non-vacuous (verified by hand): without the FPERR check in ex_let_str
    # (basic/interp.asm), str_set_key's chain-OOM set FPERR via ary_errmap but
    # nothing checked it, and the assignment dropped silently (no "Out of memory"
    # text anywhere in the capture).
    #
    # Geometry is pinned so the row depends only on numbers it sets itself. The
    # allocation ceiling is min(HIMEM,TXTMAX) - POOLSIZE - MAXFILES*FCH_CTXSZ,
    # less the reserve. `CLEAR 200,47872` ($BB00) pins the first two terms and
    # `MAXFILES=0` zeroes the channel-reservation term. A test whose squeeze is
    # defined by someone else's ceiling measures that ceiling, not its subject.
    # Z(1798) is sized against those pins: FCB #0 is reserved at MAXFILES=0 too
    # (267 B, as on both references), and the reserve a new scalar and DIM keep
    # below the pool top is STK_EDGE_RESERVE (116). The DIM must still fit (with
    # >= 256 B spare) while the 26-scalar chain runs out
    # (scratchpad/fcb0_full_arrays.out, scratchpad/edge_array.out). Re-measure
    # Z after any change to these reservations; the boundary moves with them.
    # Read the margin, not FRE: the reserve is taken at the array-growth check
    # (sub/arrays.asm), so FRE(0) reports the raw gap and reads higher than the
    # room an array can actually take. The reserve must not go in
    # strheap_varceil: that routine is also the pool's top (CTLTOP) and the
    # source of the text-store ceiling SL_CEIL, and taking it there refused every
    # program (txtceil's positive control read stored=0).
    # not CTL_STACK_MARGIN (256): 140 B more room, and at 1780 the 26-scalar chain
    # no longer ran out (scratchpad/edge_array.out). +18 doubles = 144 B leaves
    # 4 B LESS room than before, so the OOM can only come earlier, and the DIM,
    # which fitted with >= 256 B spare, still fits.
    ("scalar.str.chain.oom",   "direct",
        ['MAXFILES=0', 'CLEAR 200,47872', 'DIM Z(1798)']
        + [f'{c}$="1"' for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"],
        "zberr"),

    # === VARPTR of an ARRAY ELEMENT (docs/spec-basic-varptr-array-element.md).
    # ev_f_varptr reuses ary_op0_resolve (op=0 RESOLVE, auto-dim on read; the same
    # resolver ev_f_arr uses) when the char after the name is '('. As with the
    # scalar VARPTR cases, no gate pins the moving address itself: each asserts
    # the byte(s) at the returned address immediately, or the error tail.
    # Reference behaviour black-box characterised on the VG-8020 (spec §2).
    # numeric element: PEEK the value field. A%(0)=513 ($0201) -> low byte 1.
    ("arrelem.varptr.num",      "direct",
        ['A%(0)=513', 'PRINT"[";PEEK(VARPTR(A%(0)));"]"'], "value"),
    # multi-dimensional element resolves (DIM B(2,3); the default-double
    # element's first byte matches between machines).
    ("arrelem.varptr.multidim", "direct",
        ['DIM B(2,3):B(1,1)=513', 'PRINT"[";PEEK(VARPTR(B(1,1)));"]"'], "value"),
    # string element: VARPTR returns the [len][ptr] descriptor address; PEEK
    # of byte 0 is the length. S$(0)="hi" -> 2.
    ("arrelem.varptr.str",      "direct",
        ['S$(0)="hi"', 'PRINT"[";PEEK(VARPTR(S$(0)));"]"'], "value"),
    # auto-dim on read: VARPTR(GG(0)) on an undeclared array dims GG to 10
    # (read semantics), so GG(10) is then in range and reads 0 -- if VARPTR did
    # NOT auto-dim, the line would abort before the PRINT. Both machines -> 0.
    ("arrelem.varptr.autodim",  "direct",
        ['Z=VARPTR(GG(0))', 'PRINT"[";GG(10);"]"'], "value"),
    # element address is distinct from the same-named scalar's (E(0) vs E).
    ("arrelem.varptr.distinct", "direct",
        ['DIM E(3):E(0)=9:E=8', 'PRINT"[";VARPTR(E(0))<>VARPTR(E);"]"'], "value"),
    # out-of-range subscript -> the reference's "Subscript out of range"
    # (deferred FPERR, surfaced at the PRINT boundary; differential).
    ("arrelem.varptr.oor",      "direct",
        ['DIM C(2)', 'PRINT"[";VARPTR(C(5));"]"'], "err"),
    # negative subscript -> "Illegal function call" (differential).
    ("arrelem.varptr.neg",      "direct",
        ['DIM D(2)', 'PRINT"[";VARPTR(D(-1));"]"'], "err"),
    # empty subscript -> the deferred syntax error (synerr, gated against
    # ZB_SYNTAX_ERROR). A LET, so no leading bracket precedes the aborting error
    # and the tail is the bare message.
    ("arrelem.varptr.empty",    "direct",
        ['A=VARPTR(H())'], "synerr"),
    # Re-entrancy: the subscript is itself an array rvalue, so the inner ev_f_arr
    # runs the same parse machinery ary_op0_resolve does. X(0)=2, X(2)=513 ->
    # VARPTR(X(X(0)))=VARPTR(X(2)); X default-double, so PEEK of the value
    # field's first byte matches the reference.
    # ev_f_varptr must set FACTYP=2 (vptr_arr does, via set_factyp_int_ret in
    # expr.asm): it returns the address in DE, but a non-literal subscript's
    # eval() leaves FACTYP=8 with the subscript still in FAC, so PRINT/LET would
    # read FAC and ignore DE (VARPTR(X(X(0))) would evaluate to 2 and PEEK(2) is
    # 18). A literal subscript leaves FACTYP=2.
    ("arrelem.varptr.nested",   "direct",
        ['DIM X(3):X(0)=2:X(2)=513', 'PRINT"[";PEEK(VARPTR(X(X(0))));"]"'], "value"),
    # The simpler form of the same FACTYP hazard: a plain scalar-variable
    # subscript is also non-literal (V default-double). It fails independently of
    # the array-re-entrancy path; keep both so a regression in either cannot hide
    # behind the other.
    ("arrelem.varptr.varsub",   "direct",
        ['DIM X(3):X(2)=513:V=2', 'PRINT"[";PEEK(VARPTR(X(V)));"]"'], "value"),
    # malformed close: a subscript with no outer ')' (VARPTR(A(0)) missing one
    # ')'). ev_f_arr consumes the subscript's own ')', then vptr_close finds no
    # VARPTR ')' -> the checked deferred syntax error (a bare ERRMARK ev_f_err
    # reject would silently return 0). LET so no bracket precedes the abort;
    # synerr.
    ("arrelem.varptr.noparen",  "direct",
        ['DIM A(3):B=VARPTR(A(0)'], "synerr"),
]

# --- GC-stress battery (its own pass, gc_stress_check below, with a big per-case
# step: these churn 400-800 loop iterations plus real GC pauses, far longer than
# the main batch's per-case time). The GC sort buffer is DETOKBUF ($BE00), not
# the high-RAM hardware stack (which grew down through the disk resident work
# area $F242+, corruptible under DI). The path is chosen by root count: n<=256
# -> DETOKBUF sub-quadratic sort; n>256 -> gc_slow (in-place O(n^2) selection,
# no buffer). All zb-only (the reference's ~200 B default string space cannot
# hold these churns); each asserts the derivable-correct value and forces a real
# compacting GC (refill garbage + live > zb's ~15 KB heap).
# (label, lines, expected_span).
GC_STRESS = [
    # (a)+(c-high) gc_slow path: >256 live roots force the O(n^2) fallback (the
    # over-256 side of the switch). The payload is kept small so the refill fires
    # gc_slow a bounded 1-2 times: a live set near the pool ceiling makes GC fire
    # on nearly every reassign (270 * O(n^2)), which blows the capture window and
    # reads back as the typed echo, indistinguishable from a wedge.
    # Each row does a per-element content compare (F = count of elements whose
    # bytes differ from the expected string); F=0 witnesses that the heap bodies
    # survived GC. A LEN() sum is not enough: LEN lives in the descriptor,
    # untouched by a body-move bug. A pre-built reference R$ (one heap body)
    # drives the compare instead of allocating a STRING$ temp per element, which
    # would balloon the run in a near-full heap.
    #
    # Sizing: every CLEAR here reserves 11500. Boot FRE(0) is 14899 (measured),
    # and the reservations are not load-bearing: each row's expected value is
    # derived from its own data (root count x string length, or poked
    # sentinels), never from a capacity reading. A CLEAR larger than boot FRE(0)
    # cannot be satisfied and the row dies on its first line; the readout then
    # comes back as the typed echo, which is what a statement that never ran
    # looks like through an echo-anchored reader.
    #
    # The root count is the subject of every row, never the string length: 270
    # (> 256 -> gc_slow), 200 (< 256 -> the DETOKBUF fast path + sort), and the
    # 256/257 pair (the exact path switch, 2N=512 B filling DETOKBUF exactly).
    # So the payload is small: 270x20 (T 5400), 200x40 (T 8000), edge rows 20
    # chars. These rows do not prove a ~12 KB string workload runs.
    ("gc.n270.slow",
     ['CLEAR 11500:DIM S$(270):FORI=1TO270:S$(I)=STRING$(20,65):NEXT',
      'FORI=1TO270:S$(I)=STRING$(20,66):NEXT',
      'R$=STRING$(20,66):F=0:T=0:FORI=1TO270:T=T+LEN(S$(I)):IFS$(I)<>R$THENF=F+1',
      'NEXT:PRINT"[";F;T;LEFT$(S$(1),1);LEFT$(S$(270),1);"]"'],
     " 0  5400 BB"),
    # (b)+(c-low) DETOKBUF fast path, ~200 roots (under the 256 cap) -> the
    # switch's under-256 side + the DETOKBUF sort. Per-element content check.
    ("gc.n200.detok",
     ['CLEAR 11500:DIM S$(200):FORI=1TO200:S$(I)=STRING$(40,65):NEXT',
      'FORI=1TO200:S$(I)=STRING$(40,66):NEXT',
      'R$=STRING$(40,66):F=0:T=0:FORI=1TO200:T=T+LEN(S$(I)):IFS$(I)<>R$THENF=F+1',
      'NEXT:PRINT"[";F;T;LEFT$(S$(100),1);"]"'],
     " 0  8000 B"),
    # (c-boundary) pin the exact 256/257 path switch. n=256 (last DETOKBUF slot,
    # 2N=512 B fills the buffer exactly) and n=257 (first gc_slow) must both keep
    # every body intact through a forced GC; content-checked.
    ("gc.n256.edge",
     ['CLEAR 11500:DIM S$(256):FORI=1TO256:S$(I)=STRING$(20,65):NEXT',
      'FORI=1TO256:S$(I)=STRING$(20,66):NEXT',
      'R$=STRING$(20,66):F=0:FORI=1TO256:IFS$(I)<>R$THENF=F+1',
      'NEXT:PRINT"[";F;LEN(S$(256));LEFT$(S$(256),1);"]"'],
     " 0  20 B"),
    ("gc.n257.edge",
     ['CLEAR 11500:DIM S$(257):FORI=1TO257:S$(I)=STRING$(20,65):NEXT',
      'FORI=1TO257:S$(I)=STRING$(20,66):NEXT',
      'R$=STRING$(20,66):F=0:FORI=1TO257:IFS$(I)<>R$THENF=F+1',
      'NEXT:PRINT"[";F;LEN(S$(257));LEFT$(S$(257),1);"]"'],
     " 0  20 B"),
    # (e) disk-interleaved GC. Stamp sentinels into the disk resident work-area
    # cells a high-RAM stack sort buffer would trample (W50A9_WRKB $F242 / CURDRV
    # $F247 / RES_STUBS $F24E / DRVTBL $F348), force a heavy GC with ~100 array
    # roots, then read them back: intact iff GC used DETOKBUF, not the stack (a
    # 200-byte buffer at SP-200 reached $F242+). Non-vacuous: fails on the
    # stack-buffer code. Leaving the sentinels is harmless: gc_stress runs last,
    # then the next suite reboots.
    ("gc.diskcells",
     ['CLEAR 11500:POKE&HF242,111:POKE&HF247,122:POKE&HF24E,133:POKE&HF348,144',
      'DIM S$(100):FORI=1TO100:S$(I)=STRING$(100,65):NEXT',
      'FORI=1TO100:S$(I)=STRING$(100,66):NEXT',
      'PRINT"[";PEEK(&HF242);PEEK(&HF247);PEEK(&HF24E);PEEK(&HF348);"]"'],
     " 111  122  133  144 "),
    # Phantom GC root: a fresh string-scalar slot's stale [len][ptr] must not
    # survive as a root. A fresh string scalar is a stride-6
    # [name0][name1][type][len][ptr:2] entry inserted at ARYTAB (end of the
    # unified scalar chain, sub/arrays.asm scv_alloc); scv_alloc's zero-fill
    # (scva_zero_lp) of the 3-byte value field neutralizes it. The seed address
    # is VARPTR-anchored: with A$ the last scalar created, the next entry lands
    # at VARPTR(A$)+3 and its descriptor at VARPTR(A$)+6.
    # Direct mode (4th field) plus a CLEAR-shrunk heap: each direct line survives
    # the previous line's abort (an untrapped runtime error aborts the RUN), and
    # a legal CLEAR (>= TXTMAX) pins the heap ceiling (C=min(HIMEM,TXTMAX)=
    # TXTMAX, FRETOP reset to C), so no fill loop is needed.
    # The window "build a 250-byte temp, succeed at str_set_key's H1 snapshot,
    # fail op=12 sh_var_store's heap_alloc(250) with the fresh P$ entry left at
    # its zero-fill" does not exist: str_snapshot_keep returns an already-temp
    # source unchanged and sh_var_store adopts a temp's body, so from
    # str_set_key SH_SRC is a temp (adopted, cannot fail) or STR_EMPTY (len 0).
    # op=12's OOM branch is unreachable from the scalar LET path, and
    # scv_ceil_try has no GC-retry (its ceiling is the fixed pool floor, which GC
    # cannot move). The hazard is structurally absent. The zero-fill itself is
    # asserted directly by tests/test_arrays.py ("'S$' entry = [name0][name1]
    # [type=1][len=0][ptr=0] fully zero-filled 3 B"), which reads the slot right
    # after scv_alloc with no store in between.
    #
    # This case pins the surviving observable half: a fresh scalar slot must be
    # owned by the store, never left holding whatever bytes were there. The seed
    # is [200][$BAE0], with the ptr inside [FRETOP,C) so it would be a live root
    # if it survived; the readout is the descriptor's own length byte. Genuine
    # path: LEN(P$)=250 and W=250. Seed survived (slot never written): W=200 and
    # LEN would read 200 over a garbage body. Store OOM'd: LEN=0.
    # Sizing: the ceiling must be legal (an address like $82C0 is ERR 7 Out of
    # memory on the VG-8020 and the CF-3300, below the program + string space,
    # and zerobas raises it too). C = min(HIMEM,TXTMAX) = TXTMAX = $BB00 for any
    # HIMEM >= TXTMAX, so `CLEAR 400,50000` -> C=$BB00, pool [$B970,$BB00). A$
    # costs 60 (FRETOP=$BAC4), P$'s temp 250 -> 310 of 400, and the seed ptr
    # $BAE0 sits inside [FRETOP,C)=[$BAC4,$BB00).
    # Sizing: 🔴 RE-TARGETED A FOURTH TIME (D-HIMRANGE, 2026-08-24). The old
    # `CLEAR 400,&H82C0` set the ceiling to $82C0 (33472), which is now
    # **ERR 7 Out of memory on the VG-8020 AND the CF-3300** (below the program +
    # string space) -- zerobas raises it too. A legal ceiling >= TXTMAX pins the
    # pool just as deterministically, WITHOUT a magic low address: C =
    # min(HIMEM,TXTMAX) = TXTMAX = $BB00 for any HIMEM >= TXTMAX, so
    # `CLEAR 400,50000` -> C=$BB00, pool [$B970,$BB00). A$ costs 60
    # (FRETOP=$BAC4), P$'s temp 250 -> 310 of 400, and the seed ptr $BAE0 sits
    # inside [FRETOP,C)=[$BAC4,$BB00) exactly as $82A0 did in the old window.
    ("gc.bugB.phantom",
     ['CLEAR 400,50000',
      'V=0:A$=STRING$(60,66)',
      'V=VARPTR(A$):POKEV+6,200',
      'POKEV+7,&HE0:POKEV+8,&HBA',
      'P$=STRING$(250,67)',
      'W=PEEK(V+6)',
      'PRINT"[";LEN(P$);W;"]"'],
     " 250  250 ", "direct"),
]

# Bug A and bug C regression cases, direct mode (fast; the error-disposition
# ones must run direct so the abort is observable, since a stored RUN does not
# halt on a runtime error). zb behaviour (the message / in-place MID$
# overwrite), asserted against the literal.
# (label, lines, expected_span).
ABC_REGRESSION = [
    # bug A: MID$(A$,n)=RHS whose RHS pushes >=3 temps. CHR$(66)+CHR$(67) is the
    # repro: MIDS_DEST must not alias the 3rd temp slot's ptr field, or
    # sh_mid_store LDIRs through garbage. MIDS_DEST=TMISMATCH+1 ($E3E6) is clear
    # of the pool: A$ -> "BCLLO".
    ("bugA.mid3temp",
     ['A$="HELLO":MID$(A$,1)=CHR$(66)+CHR$(67)', 'PRINT A$'], "BCLLO"),
    # bug C: a '+' commits to string concat but the trailing operand is numeric:
    # a deferred Type mismatch, not a silent numeric re-drive (" 0").
    ("bugC.concat.typemis",
     ['A$="HELLO"', 'PRINT A$+5'], "Type mismatch"),
    # bug C: LEFT$/MID$/RIGHT$ with a missing 2nd arg. ev_rel restores IX (a
    # clobbered IX re-drove into ev_f and spun the print loop emitting " 0") and
    # ev_ff_strnum defers FPERR=4 -> clean syntax error.
    ("bugC.leftmiss.syntax",  ['PRINT LEFT$("AB")'],  "Syntax error"),
    ("bugC.midmiss.syntax",   ['PRINT MID$("AB")'],   "Syntax error"),
    # regression guard: the valid forms still work (no over-eager error).
    ("bugC.left.ok",          ['PRINT LEFT$("ABCDE",3)'], "ABC"),
    ("bugC.strcmp.ok",        ['A$="XY":PRINT A$="XY"'],  "-1"),
    # bug C: CVI without '(': ev_ff_cvi's missing-'(' exit must defer a syntax
    # error (a bare ev_f_err sets no FPERR -> silent " 0").
    # ref (VG-8020) = "Syntax error", and zb the same.
    ("bugC.cvi.noparen",      ['PRINT CVI'],             "Syntax error"),
    ("bugC.cvi.ok",           ['B$="XY":PRINT CVI(B$)'], "22872"),
    # Function-domain value errors must set FPERR (a bare ev_f_err sets only
    # ERRMARK -> silent " 0"). INSTR's position check goes through eval_pos_arg
    # (basic/interp.asm), whose reject path is gb_illegal -> raise_error(5) ->
    # err_msgtab[5], the capitalised string (basic/str-engine.asm documents the
    # deleted lowercase ev_f_ifc route). Illegal function call is the only
    # spelling tree-wide, so asc.empty (a genuine FPERR=3 site) reads identically
    # to the INSTR pair. A red row assumed stale measures nothing: re-check which
    # path a row asserts before expecting a spelling.
    ("ifc.instr.zero",        ['PRINT INSTR(0,"AB","A")'],   "Illegal function call"),
    ("ifc.instr.neg",         ['PRINT INSTR(-1,"AB","A")'],  "Illegal function call"),
    ("ifc.asc.empty",         ['PRINT ASC("")'],             "Illegal function call"),
    # regression guards: valid INSTR/ASC unchanged (no over-eager IFC).
    ("ifc.instr.ok",          ['PRINT INSTR(1,"AB","A")'],   "1"),
    ("ifc.instr.ok2",         ['PRINT INSTR(2,"ABAB","AB")'], "3"),
    ("ifc.asc.ok",            ['PRINT ASC("A")'],            "65"),
    # A string fn given a numeric arg is "type mismatch" (ref): ev_str_arg's
    # non-string exit -> ev_f_tmm (FPERR=10). First-error-wins splits numeric-arg
    # (type mismatch) from a nested-malformed string fn (syntax error), enabled
    # by routing str_fn_*'s structural exits through str_arg_empty.
    ("tmm.len.num",           ['PRINT LEN(5)'],              "Type mismatch"),
    ("tmm.asc.num",           ['PRINT ASC(5)'],              "Type mismatch"),
    ("tmm.val.num",           ['PRINT VAL(5)'],              "Type mismatch"),
    # regression guard: a nested malformed string fn stays "syntax error" (not
    # type mismatch), which the str_arg_empty retarget protects.
    ("tmm.len.nested.syn",    ['PRINT LEN(LEFT$("AB"))'],    "Syntax error"),
    ("tmm.rt.nested.syn",     ['PRINT LEN(RIGHT$("AB"))'],   "Syntax error"),
    # regression guard: valid nested/plain string args still compute.
    ("tmm.len.chr.ok",        ['PRINT LEN(CHR$(65))'],       "1"),
    ("tmm.len.str.ok",        ['PRINT LEN("HELLO")'],        "5"),
]

# zbval: non-differential, house-expected printed value (keyed by label), for a
# property the reference is not an oracle for: GC integrity. Whether zb's own
# compacting collector corrupts memory is a zb-internal property (the
# reference's memory behaviour differs and its slow O(n^2) collector / smaller
# RAM cannot complete the churn), so the result is asserted against the
# derivable-correct value. Spans use MSX PRINT's leading-space-for-non-negatives
# convention (observed). strarr.gc.churn: 5 elements, each finally
# STRING$(250,66) -> LEN=250 (" 250 ") + LEFT$=first char ("B") -> " 250 B".
ZBVAL_EXPECT = {
    "strarr.gc.churn": " 250 B",
    "strarr.dim.aftergc": " 250 / 99 ",
    # scalar.collision.gc.ok (§9): 70 x STRING$(250) leaves A$ holding the last
    # (LEN=250); ZZ=12345 is the scalar allocation that must collide, GC, then
    # succeed.
    "scalar.collision.gc.ok": " 250 / 12345 ",
    # §13a stale-array-element-address rows (zb-only, see the CASES comments
    # above); observed on the repack build via probes/lib/omsx_repl.py.
    "scalar.varptr.elem": "-1 ",
    "scalar.varptr.neighbor": " 22 ",
    "strarr.varptr.neighbor": "world",
    # slice-4c (§9): H1 battery + H2 + GC-root correctness.
    "h1.srcarrelem": "hello",
    "h1.srcconcat": "foobar",
    "h1.self": "",
    "h2.varptr.strarg.elem": "-1 ",
    "h2.varptr.defstr.elem": "-1 ",
    "gcroot.scalars.survive": "alphabetagammadelta",
}

# zerobas's Tier-A syntax error text; synerr rows assert the zb tail against it.
ZB_SYNTAX_ERROR = "Syntax error"

# §7 D-2: zb raises this where the reference succeeds (the memory cost of the
# slice-3 element format). Reference wording, matched against zb's own tail
# (observed on the repack build, DIM S$(1000)).
ZB_OOM = "Out of memory"

# Crunch-identity rows (§2): the exact stored-line token bytes. Checked both ways
# (zerobas == VG-8020 reference AND == this literal), the same discipline
# basic_probe_crunch.py uses for the string keywords. $A5 = ERASE, $2C = ','.
CRUNCH_CASES = [
    ("crunch.erase.a",  "ERASE A",   "a5204100"),
    ("crunch.erase.ab", "ERASE A,B", "a520412c4200"),
    # arrays slice 3 (§2): "no tokeniser/detokeniser change" pin -- DIM S$(5)
    # crunches exactly like the numeric DIM A(5) case (basic-arrays.md §5), with
    # `$`=$24 riding inside the crunched name and no new token.
    ("crunch.dim.s5",   "DIM S$(5)", "8620532428162900"),
]
TXTTAB = 0xF676  # 2-byte LE pointer to the BASIC text base (both machines)


def _last_line(mode, lines):
    """The cmdline whose echo anchors the tail scrape."""
    return lines[-1] if mode == "direct" else lines[-1]


def compare(i, ref, zb):
    label, mode, lines, kind = CASES[i]
    cmd = _last_line(mode, lines)
    if kind == "value":
        rv = R.result_span(ref) if mode == "stored" else R.result_span_after_echo(ref, cmd)
        zv = R.result_span(zb) if mode == "stored" else R.result_span_after_echo(zb, cmd)
        return rv is not None and rv == zv
    if kind == "err":
        rt = R.screen_tail(ref, cmd)
        zt = R.screen_tail(zb, cmd)
        return bool(rt) and rt == zt
    if kind == "synerr":
        # Non-differential: assert the zb tail is exactly ZB_SYNTAX_ERROR; ref is
        # ignored.
        return R.screen_tail(zb, cmd) == ZB_SYNTAX_ERROR
    if kind == "zbval":
        # Non-differential: assert zb's own printed value against the derivable-
        # correct expectation (ZBVAL_EXPECT[label]); ref is ignored (not a
        # meaningful oracle, see ZBVAL_EXPECT's comment).
        zv = R.result_span(zb) if mode == "stored" else R.result_span_after_echo(zb, cmd)
        return zv == ZBVAL_EXPECT[label]
    if kind == "zberr":
        # Non-differential the other way: zb errors where the reference succeeds
        # (§7 D-2: the memory cost of the slice-3 element format makes a big DIM
        # exhaust RAM that the reference's 3-byte [len][ptr] descriptors survive).
        # Assert zb's own error tail only; ref is ignored (it prints a value).
        return R.screen_tail(zb, cmd) == ZB_OOM
    # "either": compare value if ref printed one, else the tail
    rv = R.result_span_after_echo(ref, cmd)
    if rv is not None:
        return rv == R.result_span_after_echo(zb, cmd)
    return bool(R.screen_tail(ref, cmd)) and R.screen_tail(ref, cmd) == R.screen_tail(zb, cmd)


def _line_tokens(raw):
    """Body token bytes (hex) of a stored line: the bytes after the 4-byte
    header (link + line number), dropping the trailing 0x00. None if the line
    never stored (a crunch that errored on entry leaves the program empty)."""
    if not raw:
        return None
    b = bytes.fromhex(raw)
    return b[4:].hex() if len(b) >= 5 else None


# --- INPUT chain-OOM (arrays slice-4c §7.3). Console/LINE INPUT/INPUT# string
# store surfaces a scalar-chain OOM (str_set_key's ARY_OP=5 path, like
# ex_let_str's check; scalar.str.chain.oom in CASES) instead of swallowing it
# (basic/input.asm inpc_vstr/inpc_line, basic/files.asm inp_readvar; reuses
# check_expr_errors/check_expr_errors_popbc, interp.asm). zb-only (zberr-class):
# the tight CLEAR ceiling is zb's own chain layout. LINE INPUT is used because
# it needs no field-list bookkeeping and exercises the SP-clean-site helper
# (check_expr_errors); console INPUT's extra-word-drop helper
# (check_expr_errors_popbc) is exercised by every "multi"/"redo"/"extra" case in
# basic_probe_input.py, just never at OOM. Each LINE INPUT statement needs its
# own typed response line before the next statement can run, so this cannot fit
# the (label, mode, lines, kind) CASES shape (whose "err"/"zberr" dispositions
# anchor on lines[-1], here a response, not the command); it gets its own
# battery + check function, anchoring screen_tail on the last LINE INPUT
# statement's echo.
#
# Squeeze: a legal ceiling plus a room-filling DIM, as in scalar.str.chain.oom
# (sizing in its header). The range check guarantees >=678 B of chain headroom,
# so no legal ceiling squeezes the chain on its own; `CLEAR 200,&H8050` is
# ERR 7 Out of memory on the VG-8020 and the CF-3300.
# Non-vacuous (verified by hand): without the input.asm/files.asm fix the tail
# after the last 'LINE INPUT Z$' echo is plain '1' (the response silently
# accepted, no OOM text); with it it is '1|Out of memory'.
INPUT_OOM = [
    # Z sized as in scalar.str.chain.oom above.
    ("scalar.input.chain.oom",
     ['MAXFILES=0', 'CLEAR 200,47872', 'DIM Z(1798)'] +
     [ln for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" for ln in (f'LINE INPUT {c}$', '1')],
     "LINE INPUT Z$", "1|Out of memory"),
]


def input_oom_check():
    """INPUT chain-OOM battery (see INPUT_OOM's header comment above).
    Returns (npass, ntotal)."""
    specs = [("direct", lines) for _, lines, _cmd, _want in INPUT_OOM]
    out = R.run_cases(ZB, specs, batch=True, reset=("NEW", "CLS"),
                      step=6.0, boot=8.0, omsx=OMSX)
    npass = 0
    for (label, _lines, cmd, want), zr in zip(INPUT_OOM, out):
        got = R.screen_tail(zr, cmd)
        ok = got == want
        npass += ok
        print(f"  {'PASS' if ok else 'FAIL':4}  {label:<22} "
              f"{'' if ok else f'want={want!r} zb={got!r}'}")
    return npass, len(INPUT_OOM)


def crunch_check():
    """§2 crunch identity: prove ERASE tokenises byte-for-byte like the VG-8020
    AND matches the captured literal. Its own stored_line capture pass (crunch
    reads the stored program image, the other cases scrape the screen), so it
    runs outside run_differential. Returns (npass, ntotal)."""
    specs = [("direct", [f"1 {body}"]) for _, body, _ in CRUNCH_CASES]
    ref = R.run_cases(REF, specs, batch=True, reset=("NEW",),
                      capture=("stored_line", TXTTAB), omsx=OMSX)
    zb = R.run_cases(ZB, specs, batch=True, reset=("NEW",),
                     capture=("stored_line", TXTTAB), omsx=OMSX)
    npass = 0
    for (label, _body, want), rr, zr in zip(CRUNCH_CASES, ref, zb):
        rt, zt = _line_tokens(rr), _line_tokens(zr)
        ok = zt == want and zt == rt
        npass += ok
        tag = "PASS" if ok else "FAIL"
        detail = "" if ok else f"want={want} ref={rt} zb={zt}"
        print(f"  {tag}  {label:<22} {detail}")
    return npass, len(CRUNCH_CASES)


def gc_stress_check():
    """GC-stress battery (zb-only): heavy string-array churns that force a real
    compacting GC on both paths (n<=256 DETOKBUF sort / n>256 gc_slow) and the
    disk-work-area-intact case. Its own pass with a large per-case step.
    Non-differential (the VG-8020's ~200 B string space cannot run these),
    asserted against the derivable-correct span. Returns (npass, ntotal)."""
    # Each case runs in its own single-case batch with a large step: these
    # churns run far past the multi-case batch's per-case window (which would
    # misalign the capture), so one boot each keeps the capture clean.
    npass = 0
    for entry in GC_STRESS:
        label, lines, want = entry[0], entry[1], entry[2]
        mode = entry[3] if len(entry) > 3 else "stored"  # default stored
        # Error-dependent cases opt into "direct": a runtime error aborts the RUN,
        # so a stored program cannot observe state past its first error.
        zr = R.run_cases(ZB, [(mode, lines)], batch=True, reset=("NEW", "CLS"),
                         step=150.0, boot=8.0, omsx=OMSX)[0]
        got = R.result_span(zr)
        ok = got == want
        npass += ok
        print(f"  {'PASS' if ok else 'FAIL':4}  {label:<22} "
              f"{'' if ok else f'want={want!r} zb={got!r}'}")
    return npass, len(GC_STRESS)


def abc_regression_check():
    """Bug A/C regressions, zb-only house behaviour: direct mode so the deferred
    type-mismatch / syntax-error aborts are observable. Asserted against the
    literal span after the echoed command. Returns (npass, ntotal)."""
    specs = [("direct", lines) for _, lines, _ in ABC_REGRESSION]
    out = R.run_cases(ZB, specs, batch=True, reset=("NEW", "CLS"),
                      step=6.0, boot=8.0, omsx=OMSX)
    npass = 0
    for (label, lines, want), zr in zip(ABC_REGRESSION, out):
        cmd = lines[-1]
        # screen_tail (not result_span): the error-message cases print no '['..']'
        # bracket, so grab the raw text between the echo and the prompt.
        got = R.screen_tail(zr, cmd)
        ok = got == want
        npass += ok
        print(f"  {'PASS' if ok else 'FAIL':4}  {label:<22} "
              f"{'' if ok else f'want={want!r} zb={got!r}'}")
    return npass, len(ABC_REGRESSION)


def main():
    specs = [(m, l) for _, m, l, _ in CASES]
    verdicts, refs, zbs = R.run_differential(
        REF, ZB, specs, compare, reset=("NEW", "CLS"), omsx=OMSX)
    npass = sum(verdicts)
    for i, (label, mode, lines, kind) in enumerate(CASES):
        cmd = _last_line(mode, lines)
        rv = (R.result_span(refs[i]) if mode == "stored"
              else R.result_span_after_echo(refs[i], cmd))
        zv = (R.result_span(zbs[i]) if mode == "stored"
              else R.result_span_after_echo(zbs[i], cmd))
        rt, zt = R.screen_tail(refs[i], cmd), R.screen_tail(zbs[i], cmd)
        tag = "PASS" if verdicts[i] else "FAIL"
        detail = f"ref={rv!r}/{rt!r}  zb={zv!r}/{zt!r}" if not verdicts[i] else ""
        print(f"  {tag}  {label:<22} {detail}")
    cpass, ctotal = crunch_check()
    npass += cpass
    print("--- BUG A/B/C regressions (Fable 2026-07-17; zb house behaviour) ---")
    apass, atotal = abc_regression_check()
    npass += apass
    print("--- S6 GC-stress (zb-only; DETOKBUF sort / gc_slow / disk-cell intact) ---")
    gpass, gtotal = gc_stress_check()
    npass += gpass
    print("--- INPUT chain-OOM (post-4c Fix 1; zb-only) ---")
    ipass, itotal = input_oom_check()
    npass += ipass
    total = len(CASES) + ctotal + atotal + gtotal + itotal
    print(f"=== arrays: {npass}/{total} {'ALL PASS' if npass == total else 'SOME FAILED'} ===")
    return 0 if npass == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
