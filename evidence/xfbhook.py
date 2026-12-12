#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC (2026-12-03): what a Disk BASIC hook is entered with under a host BASIC -- black box, our own code.
A 16 KB cartridge of our own (assembled here) claims the hooks zerobas's disk ROM claims (disk/kernel.asm hook_tab),
each with the standard 5-byte CALLF stub; every entry logs the hook's id, AF / BC / DE / HL / IX / IY / SP, VALTYP
($F663), 8 bytes at HL (ONLY when HL is RAM, >= $8000: no ROM byte is read) and DAC ($F7F6, 8 B), then RETURNS. No
stack word is read (one may be a reference PC). The typed lines run, and the log and the screen are printed.
  python3 -u scratchpad/xfbhook.py [--machine Philips_VG_8020] --line 'FILES' --line 'PRINT DSKF(0)' ...
CLEAN-ROOM: the hook cells, CALLF, VALTYP and DAC are the MSX2 Technical Handbook's published interface."""
import argparse
import os
import subprocess
import tempfile

HOOKS = [("DSKF", 0xFE12), ("MKI", 0xFE30), ("MKS", 0xFE35), ("MKD", 0xFE3A), ("CVI", 0xFE3F), ("CVS", 0xFE44),
         ("CVD", 0xFE49), ("NAME", 0xFDF9), ("KILL", 0xFDFE), ("FILE", 0xFE7B), ("LSET", 0xFE21), ("RSET", 0xFE26),
         ("FIELD", 0xFE2B), ("DSKO", 0xFDEF), ("DSKI", 0xFE17), ("COPY", 0xFE08), ("ERRP", 0xFEFD), ("FORM", 0xFFAC),
         ("SYST", 0xFDF4), ("CHOUT", 0xFE85), ("CHCLOSE", 0xFE62), ("DGET", 0xFE80), ("CHIN", 0xFE8A),
         ("PHYD", 0xFFA7), ("RUNC", 0xFECB), ("FOPEN", 0xFE5D),
         # the CF-3300's other claims (docs/archive/spec-basic-nodisk.md 5.2.2, names from the MSX2 TH table)
         ("GETP", 0xFE4E), ("NOFO", 0xFE58), ("BINS", 0xFE71), ("BINL", 0xFE76), ("LOC", 0xFE99), ("LOF", 0xFE9E),
         ("EOF", 0xFEA3), ("BAKU", 0xFEAD), ("PARD", 0xFEB2), ("NODE", 0xFEB7)]
LOG, CNT, REC = 0xA000, 0x9FFF, 0x9FE0   # 64 records x 32 B; the count; the scratch record (15 B) -- below both hosts' strings and stack, above a typed-lines-only program (2026-12-03: $D000 was zerobas RAM)

ap = argparse.ArgumentParser()
ap.add_argument("--machine", default="Philips_VG_8020")
ap.add_argument("--line", action="append", default=[])
ap.add_argument("--skip", action="append", default=[], help="a hook name NOT to claim")
ap.add_argument("--at", type=float, default=12.0)
ap.add_argument("--step", type=float, default=4.0)
ap.add_argument("--finish", type=int, default=-1, help="H.FILE only: after the record, drop N stack words, page 1 := "
                "slot 0, HL := the entry HL, EI, jp NEWSTT ($4601, MSX2 TH) -- the words are never READ")
ap.add_argument("--fhook", default="FILE", help="the hook --finish / --set applies to")
ap.add_argument("--ret-a", type=int, default=None, help="--finish ret: A := this before the ret")
ap.add_argument("--ret-hladd", type=int, default=0, help="--finish: HL := entry HL + this")
ap.add_argument("--also", action="append", default=[], help="HOOK:N:A:HLADD -- another hook that leaves like "
                "--finish ret: drop N, page 1 := BASIC, HL := entry HL + HLADD, A := A (-1: as entered), ret")
ap.add_argument("--dump", default=None, help="ADDR:LEN of RAM (>= $8000) to print at the end")
ap.add_argument("--getp-table", default=None, choices=("plain", "n4"), help="H.GETP answers HL = $9E00, a RAM table "
                "of 16 words -> stubs at $9E20 + 5k that log k (count $9EA0, list $9EA1..) and ret; plain: a normal "
                "return, n4: drop 4, page 1 := BASIC, ret")
ap.add_argument("--frame", action="store_true", help="H.FILE := jp $9D00, a RAM stub: SP -> $9DF0, then RST 30h "
                "(CALLF) to the handler as a hook would -- the logged SP minus $9DF0's is the BIOS's CALLF frame")
ap.add_argument("--newstt-text", default=None, help="--fmode savstk: HL := $9F80, these HEX bytes copied there (a tokenised "
                "statement text, e.g. 3A9122512200 = ':PRINT \"Q\"'), not the entry HL")
ap.add_argument("--frmevl-text", default=None, help="the --fhook handler first CALBAS ($0159) into FRMEVL ($4C64) on "
                "these HEX bytes (tokenised text, copied to $9F60) and records VALTYP, DAC (8) and the HL it returns at $9EC0")
ap.add_argument("--frestr-after", action="store_true", help="with --frmevl-text: then TEMPPT -> $9ECB, CALBAS into FRESTR "
                "($67D0), its HL -> $9ECD, TEMPPT -> $9ECF")
ap.add_argument("--errp-text", default=None, help="H.ERRP returns normally with HL := $9E00, this text (0-terminated) "
                "copied there -- does BASIC print it?")
ap.add_argument("--errp-e", type=int, default=None, help="with --errp-text: E := this too ('|' in the text separates strings)")
ap.add_argument("--errp-at", type=lambda x: int(x, 0), default=0x9E00, help="where --errp-text goes (e.g. FBUFFR 0xF7C5)")
ap.add_argument("--errp-hl", default="0x9E00", help="with --errp-print: the HL it returns (a 0 byte there)")
ap.add_argument("--errp-keep", default="", help="with --errp-print: comma list of what to leave as OUR hk_errp does: "
                "de (D / E untouched but E := 0), b0 (B := 0), af0 (A := 0, F from `or a`)")
ap.add_argument("--errp-print", default=None, help="H.ERRP prints this text itself (CHPUT $00A2), then returns with "
                "E := 0, HL := $9E00 holding a 0 byte (an empty string for BASIC to print)")
ap.add_argument("--chrgtr-text", default=None, help="the --fhook handler first calls CHRGTR ($4666) 3 times through CALBAS "
                "from HL = $9F5F on these HEX bytes (copied to $9F60) and records [A][F][HL] after each at $9EC0")
ap.add_argument("--set", default=None, help="A,HLADD,CY: --fhook returns normally with A := A, HL += HLADD, the carry "
                "set (1) or clear (0) -- the rest as entered")
ap.add_argument("--fmode", default="newstt", choices=("newstt", "ret", "error", "savstk"), help="newstt: jp $4601; ret: a plain ret; error: E := --err, jp $406F (ERROR, MSX2 TH)")
ap.add_argument("--err", type=int, default=53)
ap.add_argument("--dac-str", default=None, help="before leaving: a string of these HEX bytes -- FRETOP -= len, the bytes "
                "there, a descriptor (len, addr) at (TEMPPT), TEMPPT += 3, DAC+2 := it, VALTYP := 3 (published cells)")
ap.add_argument("--gc", action="store_true", help="--dac-str: when FRETOP - len < STKTOP, CALBAS ($0159) into FRMEVL "
                "($4C64) on a tokenised FRE(\"\") in RAM (FF 8F 28 22 22 29 00, read from a typed line), then again; "
                "still short -> error 14 via $406F")
ap.add_argument("--cvi", action="store_true", help="the CVI answer: the string argument's first two bytes as an "
                "integer (DAC+2 = its descriptor), VALTYP := 2")
ap.add_argument("--frestr", action="store_true", help="--cvi: first CALBAS ($0159) into FRESTR ($67D0, MSX2 TH)")
ap.add_argument("--dac-int", type=int, default=None, help="before leaving: VALTYP := 2, DAC+2 := this integer")
a = ap.parse_args()
hooks = [h for h in HOOKS if h[0] not in a.skip]

asm = [f"LOG equ ${LOG:04X}", f"CNT equ ${CNT:04X}", f"REC equ ${REC:04X}", "VALTYP equ $F663", "DAC equ $F7F6",
       "  org $4000", '  db "AB"', "  dw init", "  ds 12, 0",
       "init:", "  xor a", "  ld (CNT), a", "  ld ($9EA0), a",
       "  in a, ($A8)", "  rrca", "  rrca", "  and 3", "  ld c, a        ; our slot (slot 1, not expanded on this host)"]
for i, (name, cell) in enumerate(hooks):
    asm += [f"  ld hl, ${cell:04X}", f"  ld de, e{i}", "  call claim"]
if a.frame:
    fi = [h[0] for h in hooks].index("FILE")
    asm += ["  ld a, c", "  push af", "  ld hl, fstub", "  ld de, $9D00", "  ld bc, fstub_end - fstub", "  ldir",
            "  pop af", "  ld ($9D00 + fslot - fstub), a",   # (C = our slot, set above)
            "  ld hl, $FE7B", "  ld (hl), $C3", "  inc hl", "  ld (hl), $00", "  inc hl", "  ld (hl), $9D"]
asm += ["  ret",
        "claim:", "  ld (hl), $F7", "  inc hl", "  ld (hl), c", "  inc hl", "  ld (hl), e", "  inc hl", "  ld (hl), d",
        "  inc hl", "  ld (hl), $C9", "  ret"]
for i, (name, cell) in enumerate(hooks):
    asm += [f"e{i}:", "  push af", f"  ld a, {i}", "  jp rec"]
if a.frame:
    asm += ["fstub:", "  ld ($9DF0), sp", "  rst $30", "fslot:", "  db 0", f"  dw e{fi}", "  ret", "fstub_end:"]
asm += ["rec:",
        "  ld (REC), a", "  pop af", "  ld (REC + 7), hl", "  push af", "  pop hl", "  ld (REC + 1), hl",
        "  ld (REC + 3), bc", "  ld (REC + 5), de", "  ld (REC + 9), ix", "  ld hl, ($F6B1)", "  ld (REC + 11), hl",
        "  ld (REC + 13), sp",   # (REC + 11: SAVSTK $F6B1 -- IY inside a CALLF is the BIOS's, not the caller's)
        "  ld a, (CNT)", "  cp 64", "  jr nc, rdone",
        "  ld l, a", "  ld h, 0", "  add hl, hl", "  add hl, hl", "  add hl, hl", "  add hl, hl", "  add hl, hl",
        "  ld de, LOG", "  add hl, de", "  ex de, hl", "  inc a", "  ld (CNT), a",
        "  ld hl, REC", "  ld bc, 15", "  ldir",
        "  ld a, (VALTYP)", "  ld (de), a", "  inc de",
        "  ld hl, (REC + 7)", "  ld a, h", "  cp $80", "  jr c, rnoram", "  ld bc, 8", "  ldir", "  jr rdac",
        "rnoram:", "  ld b, 8", "  xor a", "rz:", "  ld (de), a", "  inc de", "  djnz rz",
        "rdac:", "  ld hl, DAC", "  ld bc, 8", "  ldir",
        "rdone:"] + ([f"  ld a, (REC)", f"  cp {[h[0] for h in hooks].index(a.fhook)}", "  jp z, fin"] if a.finish >= 0 else []) + [
        "  ld bc, (REC + 3)", "  ld de, (REC + 5)", "  ld hl, (REC + 1)", "  push hl", "  pop af",
        "  ld hl, (REC + 7)", "  ret"]
for k, spec in enumerate(a.also):
    parts = spec.split(":")
    hn, n, av, ha = parts[:4]
    store = len(parts) > 4 and parts[4] == "blk"     # (HL)+0 := E (the mode), (HL)+4 := D (the device)
    i = asm.index("rdone:") + 1
    asm[i:i] = ["  ld a, (REC)", f"  cp {[h[0] for h in hooks].index(hn)}", f"  jp z, also{k}"]
    asm += [f"also{k}:", f"  ld hl, at{k}", "  ld de, $9F00", f"  ld bc, at{k}_end - at{k}", "  ldir", "  jp $9F00",
            f"at{k}:"] + (["  ld hl, (REC + 7)", "  ld de, (REC + 5)", "  ld (hl), e", "  inc hl", "  inc hl",
                            "  inc hl", "  inc hl", "  ld (hl), d"] if store else []) + ["  ld hl, (REC + 13)", f"  ld de, {2 * int(n)}", "  add hl, de", "  ld sp, hl",
            "  in a, ($A8)", "  and $F3", "  out ($A8), a", "  ld hl, (REC + 7)", f"  ld de, {int(ha)}",
            "  add hl, de", "  ld bc, (REC + 3)", "  ld de, (REC + 5)"] + \
           ([f"  ld a, {int(av)}"] if int(av) >= 0 else ["  ld a, (REC + 2)"]) + ["  ei", "  ret", f"at{k}_end:"]
if a.getp_table:
    gi = [h[0] for h in hooks].index("GETP")
    i = asm.index("rdone:") + 1
    asm[i:i] = ["  ld a, (REC)", f"  cp {gi}", "  jp z, gtab"]
    # build the RAM table + stubs + logger, then answer
    asm += ["gtab:", "  ld hl, $9E00", "  ld de, $9E20", "  ld b, 16", "gt1:", "  ld (hl), e", "  inc hl",
            "  ld (hl), d", "  inc hl", "  push hl", "  ex de, hl", "  ld (hl), $3E", "  inc hl", "  ld a, 16",
            "  sub b", "  ld (hl), a", "  inc hl", "  ld (hl), $C3", "  inc hl", "  ld (hl), $70", "  inc hl",
            "  ld (hl), $9E", "  inc hl", "  ex de, hl", "  pop hl", "  djnz gt1",
            "  ld hl, glog", "  ld de, $9E70", "  ld bc, glog_end - glog", "  ldir"]
    if a.getp_table == "plain":
        asm += ["  ld bc, (REC + 3)", "  ld de, (REC + 5)", "  ld hl, (REC + 1)", "  push hl", "  pop af",
                "  ld hl, $9E00", "  ret"]
    else:
        asm += ["  ld hl, gfin", "  ld de, $9F00", "  ld bc, gfin_end - gfin", "  ldir", "  jp $9F00",
                "gfin:", "  ld hl, (REC + 13)", "  ld de, 8", "  add hl, de", "  ld sp, hl", "  in a, ($A8)",
                "  and $F3", "  out ($A8), a", "  ld bc, (REC + 3)", "  ld de, (REC + 5)", "  ld a, (REC + 2)",
                "  ld hl, $9E00", "  ei", "  ret", "gfin_end:"]
    # the logger at $9E70 (each stub: ld a,k / jp $9E70): count at $9EA0, list from $9EA1
    asm += ["glog:", "  push hl", "  push de", "  ld e, a", "  ld hl, $9EA0", "  ld a, (hl)", "  inc (hl)",
            "  ld hl, $9EA1", "  add a, l", "  ld l, a", "  ld (hl), e", "  pop de", "  pop hl", "  ret", "glog_end:"]
if a.errp_text is not None:
    ei = [h[0] for h in hooks].index("ERRP")
    i = asm.index("rdone:") + 1
    asm[i:i] = ["  ld a, (REC)", f"  cp {ei}", "  jp z, etext"]
    asm += ["etext:", "  ld hl, etxt", f"  ld de, {a.errp_at}", "  ld bc, etxt_end - etxt", "  ldir",
            "  ld bc, (REC + 3)", "  ld de, (REC + 5)", "  ld hl, (REC + 1)", "  push hl", "  pop af",
            ] + ([f"  ld e, {a.errp_e}"] if a.errp_e is not None else []) + [f"  ld hl, {a.errp_at}", "  ret",
            "etxt:"] + [f"  db {b}" for b in a.errp_text.replace("|", "\0").encode("latin1")] + ["  db 0", "etxt_end:"]
if a.errp_print is not None:
    ei2 = [h[0] for h in hooks].index("ERRP")
    i = asm.index("rdone:") + 1
    asm[i:i] = ["  ld a, (REC)", f"  cp {ei2}", "  jp z, eprint"]
    asm += ["eprint:", "  ld hl, eptxt", "ep_lp:", "  ld a, (hl)", "  or a", "  jr z, ep_done", "  push hl",
            "  call $00A2", "  pop hl", "  inc hl", "  jr ep_lp",
            "ep_done:", f"  ld ({a.errp_hl}), a", "  ld bc, (REC + 3)", "  ld hl, (REC + 1)", "  push hl", "  pop af"] + \
           (["  ld de, (REC + 5)", "  ld e, 0"] if "de" in a.errp_keep else ["  ld de, 0"]) + \
           (["  ld b, 0"] if "b0" in a.errp_keep else []) + (["  xor a", "  or a"] if "af0" in a.errp_keep else []) + \
           [f"  ld hl, {a.errp_hl}", "  ret",
            "eptxt:"] + [f"  db {b}" for b in a.errp_print.encode("latin1")] + ["  db 0"]
if a.set is not None:
    sa, sh, sc = (int(x, 0) for x in a.set.split(","))
    i = asm.index("rdone:") + 1
    asm[i:i] = ["  ld a, (REC)", f"  cp {[h[0] for h in hooks].index(a.fhook)}", "  jr nz, rnset",
                "  ld bc, (REC + 3)", "  ld de, (REC + 5)", "  ld hl, (REC + 7)", f"  ld a, {sa}",
                f"  push de", f"  ld de, {sh}", "  add hl, de", "  pop de",
                "  scf" if sc else "  or a", "  ret", "rnset:"]
if a.finish >= 0:
    # the trampoline runs from RAM ($9F00): it switches page 1, which holds this code
    if a.newstt_text:
        nb = bytes.fromhex(a.newstt_text)
        asm += ["ntext:"] + [f"  db {b}" for b in nb] + ["ntext_end:"]
    if a.frmevl_text:
        fb = bytes.fromhex(a.frmevl_text)
        asm += ["ftext:"] + [f"  db {b}" for b in fb] + ["ftext_end:"]
    if a.chrgtr_text:
        cb = bytes.fromhex(a.chrgtr_text)
        asm += ["ctext:"] + [f"  db {b}" for b in cb] + ["ctext_end:"]
    asm += ["fin:"] + (["  ld hl, ctext", "  ld de, $9F60", "  ld bc, ctext_end - ctext", "  ldir",
                        "  ld hl, $9F5F", "  ld de, $9EC0"] + sum([["  push de", "  ld ix, $4666", "  call $0159",
                        "  pop de", "  push af", "  ld a, (hl)", "  pop af", "  ex de, hl", "  ld (hl), a", "  inc hl",
                        "  push af", "  pop bc", "  ld (hl), c", "  inc hl", "  ld (hl), e", "  inc hl", "  ld (hl), d",
                        "  inc hl", "  ex de, hl"] for _ in range(3)], []) if a.chrgtr_text else []) + (["  ld hl, ftext", "  ld de, $9F60", "  ld bc, ftext_end - ftext", "  ldir",
                        "  ld hl, $9F60", "  ld ix, $4C64", "  call $0159",
                        "  ld ($9EC9), hl", "  ld a, ($F663)", "  ld ($9EC0), a",
                        "  ld hl, DAC", "  ld de, $9EC1", "  ld bc, 8", "  ldir"] if a.frmevl_text else []) + (
                       ["  ld hl, ($F678)", "  ld ($9ECB), hl", "  ld ix, $67D0", "  call $0159", "  ld ($9ECD), hl",
                        "  ld hl, ($F678)", "  ld ($9ECF), hl"] if a.frestr_after else []) + (["  ld hl, ntext", "  ld de, $9F80", "  ld bc, ntext_end - ntext", "  ldir"] if a.newstt_text else []) + ["  ld hl, tramp", "  ld de, $9F00", "  ld bc, tramp_end - tramp", "  ldir", "  jp $9F00",
            "tramp:"] + (["  ld hl, ($F6B1)", "  ld sp, hl"] if a.fmode == "savstk" else
                         ["  ld hl, (REC + 13)", f"  ld de, {2 * a.finish}", "  add hl, de", "  ld sp, hl"]) + [
            "  in a, ($A8)", "  and $F3", "  out ($A8), a",
            "  ld hl, $9F80" if a.newstt_text else "  ld hl, (REC + 7)", f"  ld de, {a.ret_hladd}",
            "  add hl, de"] + ([f"  ld a, {a.ret_a}"] if a.ret_a is not None else []) + ["  ei",
            {"newstt": "  jp $4601", "savstk": "  jp $4601", "ret": "  ret", "error": f"  ld e, {a.err}\n  jp $406F"}[a.fmode], "tramp_end:"]
    if a.dac_str is not None:
        bs = bytes.fromhex(a.dac_str)
        i = asm.index("fin:") + 1
        gc = []
        if a.gc:
            gc = ["  call room", "  jr nc, haveroom",
                  "  ld hl, fretxt", "  ld de, $9F40", "  ld bc, 7", "  ldir",
                  "  ld hl, $9F40", "  ld ix, $4C64", "  call $0159",
                  "  call room", "  jr nc, haveroom",
                  "  ld hl, errtail", "  ld de, $9F50", "  ld bc, 12", "  ldir",
                  "  ld hl, (REC + 13)", "  ld de, 10", "  add hl, de", "  ld sp, hl", "  jp $9F50",
                  "haveroom:"]
            asm += ["room:", "  ld hl, ($F69B)", f"  ld de, -{len(bs)}", "  add hl, de", "  ld de, ($F674)",
                    "  or a", "  sbc hl, de", "  ret      ; Cy: FRETOP - len < STKTOP",
                    "fretxt:", "  db $FF, $8F, $28, $22, $22, $29, 0",
                    "errtail:   ; runs at $9F50: page 1 := BASIC, EI, E := 14, jp $406F (12 B)",
                    "  db $DB, $A8, $E6, $F3, $D3, $A8, $FB, $1E, 14, $C3, $6F, $40"]
        asm[i:i] = gc + ["  ld hl, ($F69B)", f"  ld de, -{len(bs)}", "  add hl, de", "  ld ($F69B), hl",
                    "  push hl", "  ex de, hl", "  ld hl, sbytes", f"  ld bc, {len(bs)}", "  ldir", "  pop de",
                    "  ld hl, ($F678)", f"  ld (hl), {len(bs)}", "  inc hl", "  ld (hl), e", "  inc hl", "  ld (hl), d",
                    "  inc hl", "  ld de, ($F678)", "  ld ($F678), hl", "  ld (DAC + 2), de",
                    "  ld a, 3", "  ld (VALTYP), a"]
        asm += ["sbytes:"] + [f"  db {b}" for b in bs]
    if a.cvi:
        i = asm.index("fin:") + 1
        asm[i:i] = ["  ld hl, (DAC + 2)", "  push hl"] + (["  ld ix, $67D0", "  call $0159"] if a.frestr else []) + [
                    "  pop hl", "  inc hl", "  ld e, (hl)", "  inc hl", "  ld d, (hl)", "  ex de, hl",
                    "  ld e, (hl)", "  inc hl", "  ld d, (hl)", "  ld (DAC + 2), de", "  ld a, 2", "  ld (VALTYP), a"]
    if a.dac_int is not None:
        i = asm.index("fin:") + 1
        asm[i:i] = ["  ld a, 2", "  ld (VALTYP), a", f"  ld hl, {a.dac_int}", "  ld (DAC + 2), hl"]
asm += ["  ds $8000 - $, $FF"]
tmp = tempfile.mkdtemp(prefix="xfbhook_")
src, rom, tcl, out = (os.path.join(tmp, n) for n in ("h.asm", "h.rom", "s.tcl", "out.txt"))
open(src, "w").write("\n".join(asm) + "\n")
r = subprocess.run(["pasmo", src, rom], capture_output=True, text=True)
if r.returncode:
    raise SystemExit("pasmo: " + r.stderr + r.stdout)
t = a.at
tl = ["set renderer none", "set sound_driver null", "set throttle off", f'set ::f [open "{out}" w]', 'fconfigure $::f -translation binary']
for k, ln in enumerate(a.line):
    esc = ln.replace("\\", "\\\\").replace("$", "\\$").replace('"', '\\"').replace("[", "\\[")
    tl.append(f'after time {t - 0.5} {{ puts $::f "MARK {k} [debug read memory 0x{CNT:04X}]" }}')
    tl.append(f'after time {t} {{ type "{esc}\\r" }}')
    t += a.step
tl.append(f'after time {t} {{ puts $::f "MARK end [debug read memory 0x{CNT:04X}]"; '
          f'puts $::f "LOG [debug read_block memory 0x{LOG:04X} 2048]"; ' + (
          f'puts $::f "DUMP [debug read_block memory {a.dump.split(":")[0]} {a.dump.split(":")[1]}]"; ' if a.dump else '') + \
          f'puts $::f "SCREEN"; puts -nonewline $::f [debug read_block VRAM 0 960]; '
          f'close $::f; exit }}')
# a callback that throws never reaches its `exit`: catch each step above (they write the file), and a fallback exit
tl[-1] = tl[-1].replace("{ puts", "{ if {[catch { puts", 1).replace("; close $::f; exit }", " } err]} { puts $::f \"TCLERR $err\" }; close $::f; exit }")
tl.append(f"after time {t + 3} {{ exit }}")
open(tcl, "w").write("\n".join(tl) + "\n")
cmd = ["/opt/homebrew/bin/openmsx", "-machine", a.machine, "-cart", rom, "-script", tcl]
print(" ".join(cmd))
subprocess.run(cmd, capture_output=True, text=True, timeout=300)
txt = open(out, "rb").read()
marks, logb, screen = [], b"", ""
for line in txt.split(b"\n"):
    if line.startswith(b"MARK"):
        marks.append(line.decode())
i = txt.index(b"LOG ") + 4
j = txt.index(b"\nSCREEN\n")
if b"\nDUMP " in txt:
    k = txt.index(b"\nDUMP ") + 6
    print("DUMP", a.dump, txt[k:j].hex(" "))
    j0 = txt.index(b"\nDUMP ")
else:
    j0 = j
logb = txt[i:j0]
raw = txt[j + 8:j + 8 + 960]   # SCREEN 0's name table at VRAM 0, 40 a row (get_screen threw on zerobas's machine)
screen = "\n".join(raw[r:r + 40].decode("latin1").rstrip() for r in range(0, len(raw), 40))
cnt = int(marks[-1].split()[-1])
bounds = [(int(m.split()[2]), m.split()[1]) for m in marks]
print("MARKS", marks)
for n in range(min(cnt, 64)):
    r = logb[32 * n:32 * n + 32]
    line_no = max([k for c, k in bounds if c <= n and k != "end"] or ["boot"], key=lambda x: (x != "boot", x))
    w = lambda o: r[o] | r[o + 1] << 8  # noqa: E731
    print(f"#{n:02d} line {line_no:>4} {hooks[r[0]][0]:<7} A={r[2]:02X} F={r[1]:02X} BC={w(3):04X} DE={w(5):04X} "
          f"HL={w(7):04X} IX={w(9):04X} SAVSTK={w(11):04X} SP={w(13):04X} VT={r[15]:02X} (HL)={r[16:24].hex()} "
          f"DAC={r[24:32].hex()}")
print("SCREEN")
print(screen)
