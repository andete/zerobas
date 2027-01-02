#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""The T6 denominator: which errors the reference raises, per keyword form.

A keyword proves T6 ("handles the exhaustive error set") when, for each
documented syntax form, it has one row per distinct error the reference raises
for that form (wrong type, out of range, missing argument, illegal direct, ...),
each matching the reference's error code and line. The set is finite per keyword
and enumerable by probing the reference.

This file is that denominator. `tools/tier_table.py` ticks T6 for a keyword only
when:
  * the keyword is knife-proven connected (the rule every rung above T1 keeps);
  * every form `tools/kwforms.py` authors for it has an entry here (a form whose
    error set was never measured leaves the keyword unrated, not satisfied);
  * the entries hold at least one code in total (a zero denominator proves
    nothing);
  * every (form, code) pair here has a supported kwsweep row declaring
    `PROVES-T6:<code>` with that `FORM:` tag. Those rows run in `stored` mode,
    so the reference's ` in <line>` is part of what is compared.

An entry is a measurement, not an opinion. Each is written from a probe run
against the reference, never from our own handler (a keyword implemented too
simply would get a smaller denominator), and carries its provenance: the probe
and its output file.

Absence is not an empty set: a keyword missing here has no measured error set
yet and cannot reach T6.
"""
from __future__ import annotations

# keyword -> form -> the error codes the reference raised for that form, and
# where that was measured (PROVENANCE); only a probe run writes an entry.
# Batch 1: ten one-form functions. Per argument: wrong type, missing, one extra,
# and the range edges named in the probe. Measured: zerobas matched the reference
# on all 48 cases.
ERRSETS: dict[str, dict[str, frozenset[int]]] = {
    "ABS": {"magnitude": frozenset({2, 13})},
    "SGN": {"sign": frozenset({2, 13})},
    "INT": {"floor": frozenset({2, 13})},
    "SQR": {"square-root": frozenset({2, 5, 13})},
    "LOG": {"logarithm": frozenset({2, 5, 13})},
    "EXP": {"exponential": frozenset({2, 6, 13})},
    "ASC": {"code-of": frozenset({2, 5, 13})},
    "CHR$": {"code-to-char": frozenset({2, 5, 6, 13})},
    "LEN": {"length": frozenset({2, 13})},
    "PEEK": {"address-read": frozenset({2, 6, 13})},
    # Batch 2 (t6enum_probe.py --batch=2 -> t6enum_b2.out): multi-argument
    # functions and statements, every argument faulted in turn.
    "LEFT$": {"prefix": frozenset({2, 5, 6, 13})},
    "RIGHT$": {"suffix": frozenset({2, 5, 6, 13})},
    "STRING$": {"repeat": frozenset({2, 5, 6, 13})},
    "HEX$": {"to-hex": frozenset({2, 6, 13})},
    "OCT$": {"to-octal": frozenset({2, 6, 13})},
    "BIN$": {"to-binary": frozenset({2, 6, 13})},
    "SPACE$": {"pad": frozenset({2, 5, 6, 13})},
    "STR$": {"number-to-string": frozenset({2, 13})},
    "CINT": {"to-integer": frozenset({2, 6, 13})},
    "FIX": {"truncate": frozenset({2, 13})},
    "CSNG": {"to-single": frozenset({2, 13})},
    "CDBL": {"to-double": frozenset({2, 13})},
    "SIN": {"sine": frozenset({2, 13})},
    "COS": {"cosine": frozenset({2, 13})},
    "TAN": {"tangent": frozenset({2, 6, 13})},
    "ATN": {"arctangent": frozenset({2, 13})},
    "VPEEK": {"address-read": frozenset({2, 5, 6, 13})},
    "POKE": {"address-value": frozenset({2, 5, 6, 13, 24})},
    "VPOKE": {"address-value": frozenset({2, 5, 6, 13, 24})},
    "SOUND": {"register-value": frozenset({2, 5, 13, 24})},
    # Batch 3, on the CF-3300 (the Disk BASIC oracle;
    # t6enum_probe.py --batch=3 -> t6enum_b3.out).
    "MKI$": {"int-to-string": frozenset({2, 6, 13})},
    "CVI": {"string-to-int": frozenset({2, 5, 13})},
    "MKS$": {"single-to-string": frozenset({2, 13})},
    "CVS": {"string-to-single": frozenset({2, 5, 13})},
    "MKD$": {"double-to-string": frozenset({2, 13})},
    "CVD": {"string-to-double": frozenset({2, 5, 13})},
    "DSKF": {"free-space": frozenset({2, 5, 13, 62})},
    # Batch 4 (t6enum_probe.py --batch=4 -> t6enum_b4.out): statements and
    # multi-form keywords, one-line scenarios per form.
    "INSTR": {"search": frozenset({2, 13}), "search-from": frozenset({2, 5, 6, 13})},
    "MID$": {"substring-3arg": frozenset({2, 5, 6, 13}), "substring-to-end": frozenset({2, 5, 6, 13}), "assign": frozenset({2, 5, 6, 13})},
    "NEXT": {"bare": frozenset({1}), "named": frozenset({1, 2}), "comma-list": frozenset({1})},
    "RETURN": {"bare": frozenset({3}), "line": frozenset({2, 3, 8})},
    "RESTORE": {"bare": frozenset({8}), "line": frozenset({8})},
    "GOTO": {"jump": frozenset({2, 8})},
    "READ": {"read-data": frozenset({2, 4, 6})},
    "SWAP": {"exchange": frozenset({2, 5, 9, 13})},
    "ERASE": {"free-array": frozenset({2, 5})},
    "DIM": {"one-dimensional": frozenset({2, 5, 6, 9, 10, 13}), "multi-dimensional": frozenset({5, 9, 10, 13})},
    # Batch 5 (t6enum_probe.py --batch=5 -> t6enum_b5.out).
    # INKEY$'s only code (13) is `A=INKEY$`, the assignment's type mismatch, since
    # `INKEY$(1)` reads OK on the reference: weak evidence for INKEY$ itself.
    "AND": {"bitwise-and": frozenset({6, 13, 24})},
    "OR": {"bitwise-or": frozenset({6, 13, 24})},
    "XOR": {"bitwise-xor": frozenset({6, 13, 24})},
    "EQV": {"equivalence": frozenset({6, 13, 24})},
    "IMP": {"implication": frozenset({6, 13, 24})},
    "NOT": {"bitwise-not": frozenset({6, 13, 24})},
    "MOD": {"modulo": frozenset({6, 11, 13, 24})},
    "BEEP": {"no-argument": frozenset({2})},
    "CLS": {"no-argument": frozenset({2})},
    "TRON": {"toggle": frozenset({2})},
    "TROFF": {"toggle": frozenset({2})},
    "END": {"terminate": frozenset({2})},
    "CSRLIN": {"row-read": frozenset({2})},
    "ERL": {"error-line": frozenset({2})},
    "ERR": {"error-code": frozenset({2})},
    "ERROR": {"raise": frozenset({2, 5, 6, 13, 24})},
    "GOSUB": {"call": frozenset({2, 8})},
    "INKEY$": {"poll-key": frozenset({13})},
    "INP": {"port-read": frozenset({2, 6, 13})},
    "LET": {"assign": frozenset({2, 13})},
    "OUT": {"port-value": frozenset({2, 5, 6, 13, 24})},
    "POINT": {"pixel-read": frozenset({2, 13})},
    "POS": {"column-read": frozenset({2})},
    "LPOS": {"column-read": frozenset({2})},
    "RND": {"reseeded-draw": frozenset({2, 13})},
    # Batch 6 (t6enum_probe.py --batch=6 -> t6enum_b6.out): multi-form
    # statements; RESUME is not measurable by this probe (untrappable).
    "FOR": {"ascending": frozenset({2, 13, 24}), "step": frozenset({2, 13, 24}), "negative-step": frozenset({13, 24})},
    "IF": {"then": frozenset({2, 8, 13}), "else": frozenset({8, 13}), "goto": frozenset({2, 8, 13})},
    "CLEAR": {"bare": frozenset({2}), "string-space": frozenset({5, 6, 7, 13}), "himem": frozenset({5, 13, 24})},
    "COLOR": {"foreground": frozenset({5, 13}), "background": frozenset({5, 13}), "border": frozenset({2, 5, 13})},
    "SCREEN": {"mode": frozenset({5, 13}), "sprite-size": frozenset({5, 13}), "key-click": frozenset({2, 5, 13})},
    "LOCATE": {"column": frozenset({5, 13}), "row": frozenset({5, 13}), "omitted-column": frozenset({13}), "cursor-switch": frozenset({13})},
    "TIME": {"read": frozenset({13}), "write": frozenset({6, 13, 24})},
    "DEFINT": {"single-letter": frozenset({2}), "letter-range": frozenset({2})},
    "DEFSNG": {"single-letter": frozenset({2}), "letter-range": frozenset({2})},
    "DEFDBL": {"single-letter": frozenset({2}), "letter-range": frozenset({2})},
    "DEFSTR": {"single-letter": frozenset({2}), "letter-range": frozenset({2})},
    # Batch 7: graphics statements, device functions, ON/KEY/FN, PLAY, SET.
    # CIRCLE and PAINT have three cases the batch window could not read; they were
    # read alone (evidence/t6enum_b7_rerun.out@a5bdd1314): `PAINT(1,1),1,1,1` is 2 and
    # `PAINT(1,1),1,16` completes (a slow fill, 60 s); `CIRCLE(99,99),-5` completes
    # too, after minutes (a huge circle). Neither is an error, and PAINT's border
    # form gains the 2. zerobas raises 5 on the negative radius, which is not part
    # of the reference's set.
    "CIRCLE": {"centre-radius": frozenset({2, 5, 13}), "arc": frozenset({5, 13}), "step-relative": frozenset({2, 13}), "aspect": frozenset({2, 5, 13}), "colour-default": frozenset({24})},
    "PAINT": {"flood": frozenset({2, 5, 13}), "fill-colour": frozenset({5, 13}), "border-colour": frozenset({2, 13})},
    "PSET": {"colour-explicit": frozenset({2, 5, 13}), "colour-default": frozenset({2, 24}), "step-relative": frozenset({2, 5, 13}), "mode-screen3": frozenset({5, 6, 13})},
    "PRESET": {"colour-default": frozenset({2, 5, 13}), "colour-explicit": frozenset({5, 13}), "step-relative": frozenset({2, 13}), "mode-screen3": frozenset({5, 13})},
    "LINE": {"segment": frozenset({2, 5, 13}), "box": frozenset({2, 5}), "filled-box": frozenset({2, 5}), "step-relative": frozenset({2, 13}), "omitted-start": frozenset({2, 13}), "colour-default": frozenset({2, 13, 24})},
    "DRAW": {"movement": frozenset({5, 13}), "move-absolute": frozenset({5}), "move-relative": frozenset({5}), "blank-prefix": frozenset({5}), "no-update-prefix": frozenset({5}), "colour": frozenset({5}), "scale": frozenset({5}), "angle": frozenset({5}), "substring-exec": frozenset({5, 13}), "variable-substitution": frozenset({5, 13})},
    "BASE": {"read": frozenset({2, 5, 13}), "write": frozenset({5, 6, 13, 24})},
    "VDP": {"read": frozenset({2, 5, 13}), "write": frozenset({5, 13, 24})},
    "SPRITE": {"pattern-write": frozenset({5}), "enable": frozenset({2}), "disable": frozenset({2})},
    "ON GOTO": {"index-goto": frozenset({2, 5, 8, 13})},
    "ON GOSUB": {"index-gosub": frozenset({2, 5, 8, 13})},
    "KEY": {"assign": frozenset({2, 5, 13}), "list": frozenset({2}), "display-on": frozenset({2}), "display-off": frozenset({2})},
    "STICK": {"cursor-keys": frozenset({2, 5, 13}), "joystick-port": frozenset({2, 5})},
    "STRIG": {"space-bar": frozenset({2, 5, 13}), "joystick-trigger": frozenset({2, 5})},
    "PDL": {"read": frozenset({2, 5, 13})},
    "PAD": {"touch-status": frozenset({2, 5, 13}), "coordinate": frozenset({2, 5}), "switch": frozenset({2, 5})},
    "DEF USR": {"default": frozenset({2, 6, 13}), "numbered": frozenset({2, 6, 13})},
    "DEF FN": {"numeric": frozenset({2}), "string-valued": frozenset({2})},
    "FN": {"numeric": frozenset({2, 13, 18}), "string-valued": frozenset({13, 18})},
    "STOP": {"break": frozenset({2})},
    "PLAY": {"notes": frozenset({5, 13}), "note-number": frozenset({5}), "rest": frozenset({5}), "octave": frozenset({5}), "default-length": frozenset({5}), "tempo": frozenset({5}), "volume": frozenset({5}), "envelope": frozenset({5}), "multi-voice": frozenset({2, 13}), "substring-exec": frozenset({5, 13})},
    "SET": {"refuse": frozenset({5})},
    # Batch 8: Disk BASIC statements, on the CF-3300 (NEEDS-DISK rows). RUN is not
    # here: `RUN 99` / `RUN 1,2` gave no reading. RUN disarms ON ERROR, so its
    # line form's errors are untrappable to this probe and its set is not known
    # complete.
    "OPEN": {"input": frozenset({2, 13, 52, 53, 56}), "output": frozenset({13, 54, 56, 62}), "append": frozenset({2, 53}), "random": frozenset({2, 5, 13})},
    "CLOSE": {"all": frozenset({13, 24}), "channel": frozenset({5, 13, 52})},
    "KILL": {"delete-file": frozenset({13, 24, 53, 62, 64})},
    # NAME and COPY have 64 because batch 8 never opened a file first. An open old
    # name (NAME) or an open source or destination (COPY) is `File still open` on
    # the CF-3300 (probes/disk/killopen_probe.py -> evidence/copynameopen_run.out),
    # and for NAME it outranks 65.
    "NAME": {"rename": frozenset({13, 53, 64, 65})},
    "FILES": {"bare": frozenset({2, 13}), "pattern": frozenset({53, 62})},
    "FIELD": {"bind-buffer": frozenset({2, 13, 50, 52, 59})},
    "LSET": {"left-justify": frozenset({2, 13})},
    "RSET": {"right-justify": frozenset({2, 13})},
    "EOF": {"at-end": frozenset({13, 52, 59, 61})},
    "LOC": {"position": frozenset({13, 52, 59})},
    "FPOS": {"ask-device": frozenset({5, 13, 51, 52})},
    "LOF": {"length": frozenset({13, 52, 59})},
    "MERGE": {"merge-file": frozenset({13, 24, 53})},
    "LOAD": {"plain": frozenset({13, 24, 53}), "run": frozenset({2, 53})},
    # SAVE tokenised has 2 because batch 8 never asked a junk tail, and
    # `SAVE "J.BAS" 5` is Syntax error on the CF-3300, raised before any write
    # (probes/disk/colon_probe.py junk5 -> evidence/colon_after_run.out).
    # Batch 9, on the VG-8020 (probes/basic/t6enum_probe.py --batch=9 ->
    # evidence/t6enum_b9.out): the not-yet-enumerated keywords that fit the
    # in-program shape. RESUME read nothing on either machine (a shape problem, not
    # a set) and WIDTH's same-width / PRINT's separator forms were not asked, so
    # those three keywords are not entered.
    # Batch 10, on the VG-8020 (--batch=10 -> evidence/t6enum_b10.out): editor,
    # program and device commands, error cases only. AUTO, CLOAD, LLIST and LFILES
    # are left out (they wait for input, tape or a printer); `RENUM 100,5` and
    # `CSAVE "A",2` read nothing on either machine.
    "MOTOR": {"toggle": frozenset({2}), "on": frozenset({2}), "off": frozenset({2})},
    "CMD": {"refuse": frozenset({5})},
    "IPL": {"refuse": frozenset({5})},
    "CONT": {"resume": frozenset({17})},
    "RENUM": {"renumber-all": frozenset({2}), "renumber-from": frozenset({2}),
              "renumber-partial": frozenset({5}), "renumber-increment": frozenset({2, 5})},
    "DELETE": {"delete-line": frozenset({2, 5}), "delete-range": frozenset({5}),
               "delete-to-line": frozenset({5})},
    "LIST": {"bare-list": frozenset({2}), "single-line": frozenset({2}), "range": frozenset({2})},
    "NEW": {"erase-program": frozenset({2})},
    "CSAVE": {"save-to-tape": frozenset({13, 24})},
    "FRE": {"free-ram": frozenset({2}), "free-string-space": frozenset({2})},
    "VAL": {"integer": frozenset({2, 13}), "exponent": frozenset({6}), "radix-prefix": frozenset({6}),
            "fraction": frozenset({2}), "partial-parse": frozenset({2})},
    "USR": {"default": frozenset({2}), "numbered": frozenset({2})},
    "VARPTR": {"variable": frozenset({2, 5, 9}), "file-channel": frozenset({2, 5, 13, 52})},
    "WAIT": {"port-mask": frozenset({2, 5, 6, 13, 24}), "port-mask-xor": frozenset({5, 13})},
    "DATA": {"unquoted-string": frozenset({2}), "quoted-string": frozenset({2}),
             "numeric": frozenset({6}), "empty-item": frozenset({4})},
    "SAVE": {"tokenised": frozenset({2, 13, 24, 62}), "ascii": frozenset({2})},
    "BLOAD": {"plain": frozenset({13, 24, 53}), "run": frozenset({53}), "vram": frozenset({53})},
    "BSAVE": {"range": frozenset({2, 13}), "with-entry": frozenset({2, 13})},
    "COPY": {"file-to-file": frozenset({13, 53, 64})},
    "DSKI$": {"read-sector": frozenset({2, 13, 62})},
    "DSKO$": {"write-sector": frozenset({2, 13, 62})},
    "GET #": {"fielded-record": frozenset({5, 13, 52, 59})},
    "PUT #": {"fielded-record": frozenset({5, 13, 52, 59})},
    "INPUT #": {"string-read": frozenset({52, 55, 59})},
    "PRINT #": {"channel-write": frozenset({52, 59})},
    "MAX FILES": {"set": frozenset({2, 5, 13})},
    "INPUT$": {"console": frozenset({5, 13}), "channel": frozenset({52, 55, 59})},
    "CALL": {"refuse": frozenset({2})},
}

_B1 = {"ABS", "SGN", "INT", "SQR", "LOG", "EXP", "ASC", "CHR$", "LEN", "PEEK"}
_B3 = {"MKI$", "CVI", "MKS$", "CVS", "MKD$", "CVD", "DSKF"}
_B4 = {"INSTR", "MID$", "NEXT", "RETURN", "RESTORE", "GOTO", "READ", "SWAP", "ERASE", "DIM"}
_B6 = {"FOR", "IF", "CLEAR", "COLOR", "SCREEN", "LOCATE", "TIME", "DEFINT", "DEFSNG",
       "DEFDBL", "DEFSTR"}
_B7 = {"PSET", "PRESET", "LINE", "DRAW", "CIRCLE", "PAINT", "BASE", "VDP", "SPRITE", "ON GOTO", "ON GOSUB",
       "KEY", "STICK", "STRIG", "PDL", "PAD", "DEF USR", "DEF FN", "FN", "STOP", "PLAY",
       "SET"}
_B8 = {"OPEN", "CLOSE", "KILL", "NAME", "FILES", "FIELD", "LSET", "RSET", "EOF", "LOC", "FPOS", "LOF", "MERGE", "LOAD", "SAVE", "BLOAD", "BSAVE", "COPY", "DSKI$", "DSKO$", "GET #", "PUT #", "INPUT #", "PRINT #", "MAX FILES", "INPUT$", "CALL"}
_B5 = {"AND", "OR", "XOR", "EQV", "IMP", "NOT", "MOD", "BEEP", "CLS", "TRON", "TROFF",
       "END", "CSRLIN", "ERL", "ERR", "ERROR", "GOSUB", "INKEY$", "INP", "LET", "OUT",
       "POINT", "POS", "LPOS", "RND"}
PROVENANCE: dict[str, str] = {
    k: ("probes/basic/t6enum_probe.py -> evidence/t6enum_run.out (EXP: t6enum_exp.out), VG-8020"
        if k in _B1 else
        "probes/basic/t6enum_probe.py --batch=3 -> evidence/t6enum_b3.out, CF-3300"
        if k in _B3 else
        "probes/basic/t6enum_probe.py --batch=8 -> evidence/t6enum_b8.out, CF-3300"
        if k in _B8 else
        "probes/basic/t6enum_probe.py --batch=4 -> evidence/t6enum_b4.out, VG-8020"
        if k in _B4 else
        "probes/basic/t6enum_probe.py --batch=5 -> evidence/t6enum_b5.out, VG-8020"
        if k in _B5 else
        "probes/basic/t6enum_probe.py --batch=6 -> evidence/t6enum_b6.out, VG-8020"
        if k in _B6 else
        "probes/basic/t6enum_probe.py --batch=7 -> evidence/t6enum_b7.out, VG-8020"
        if k in _B7 else
        "probes/basic/t6enum_probe.py --batch=2 -> evidence/t6enum_b2.out, VG-8020")
       + ", 2026-09-27"
    for k in ERRSETS}
for _k in ("NAME", "COPY"):
    PROVENANCE[_k] += ("; code 64 from probes/disk/killopen_probe.py -> "
                       "evidence/copynameopen_run.out, CF-3300, 2026-09-28")
for _k in ("MOTOR", "CMD", "IPL", "CONT", "RENUM", "DELETE", "LIST", "NEW", "CSAVE"):
    PROVENANCE[_k] = ("probes/basic/t6enum_probe.py --batch=10 -> evidence/t6enum_b10.out, "
                      "VG-8020, 2026-09-28")
for _k in ("FRE", "VAL", "USR", "VARPTR", "WAIT", "DATA"):
    PROVENANCE[_k] = ("probes/basic/t6enum_probe.py --batch=9 -> evidence/t6enum_b9.out, "
                      "VG-8020, 2026-09-28")
PROVENANCE["VARPTR"] += ("; file-channel codes 2 (`#` alone) and 5 (#-1, #256) from "
                         "probes/disk/varptrch_probe.py -> evidence/varptrch_run.out, "
                         "VG-8020 AND CF-3300, 2026-09-30 -- batch 9 never faulted them")
# Codes the batches never faulted (an argument past 32767, an unset or
# out-of-range operand), named by the keyword pages and verified on the VG-8020.
for _k in ("STRING$", "SPACE$", "MID$", "SWAP", "INP", "OUT", "VARPTR"):
    PROVENANCE[_k] += ("; D-KWERRSETGAP codes (6 past the int16 range; SWAP / VARPTR 5 "
                       "unset, 9 past the DIM) from probes/basic/errsetgap_probe.py -> "
                       "evidence/errsetgap_probe.out, VG-8020, 2026-10-14")
PROVENANCE["SAVE"] += ("; tokenised code 2 from probes/disk/colon_probe.py -> "
                       "evidence/colon_after_run.out, CF-3300, 2026-09-28")


def errset_for(kw: str):
    """{form: frozenset(codes)} for a keyword, or None when never measured."""
    return ERRSETS.get(kw)
