#!/usr/bin/env python3
"""Slice C (D-FOREIGNBASIC) + D-BIOSFORMAT: H_FORM's handler on a host that is NOT zerobas BASIC (a foreign BASIC's
BIOS FORMAT, or a BASIC-less C-BIOS) runs the dialogue instead of refusing -- keys through our own CHGET body, the
work area from $8000 (measured on the CF-3300: the track buffer $8000-$98FF; todo/open/D-BIOSFORMAT.md). The gate
moves beside fmt_dos (same $607B..$75A5 run) so it reaches fmt_dos's tail with a `jr`. Anchored; refuses on a
missing / non-unique anchor."""
import sys

P = "disk/kernel.asm"
s = open(P).read()

OLD_GATE = """hk_format_gate:                             ; H_FORM's row (hook_tab), in front of hk_format
                ; C-BIOS integration step 1 (2026-11-27, scratchpad/abireach_probe.py): H_FORM is ALSO C-BIOS's BIOS
                ; FORMAT ($0147: `call H_FORM`), and what follows needs zerobas BASIC -- main's key source through
                ; calbak, BASIC's STREND. With no zerobas BASIC host (its marker, ZB_HOST) refuse at once, Cy = 1:
                ; no crash, nothing written. (fmt_dos is no target: its work area is the TPA from $0100 -- the
                ; CALLER there. A BIOS FORMAT for a BASIC-less host: todo D-BIOSFORMAT.)
                ; CLEAN-ROOM: our own marker cell (MSX2 TH ch.5 sec.7 SLTWRK) and C-BIOS's published source.
                call    zb_host_cmp
                scf
                ret     nz
                jp      hk_format
"""
NEW_GATE_STUB = "; (hk_format_gate -- MOVED by D-FOREIGNBASIC slice C (2026-12-04) beside fmt_dos, whose tail it shares.)\n"

OLD_DOS = """fmt_dos:
                ld      hl,innoe_body
                ld      de,$0100
                ld      bc,$1E00
"""
NEW_DOS = """; hk_format_gate -- H_FORM's row (hook_tab). H_FORM is CALL FORMAT under zerobas BASIC, and ALSO the BIOS's
; FORMAT ($0147: `call H_FORM` on C-BIOS and on a foreign MSX1 BIOS). zerobas BASIC hosting (its marker, ZB_HOST):
; hk_format, keys through main. Any other host -- a foreign BASIC, or no BASIC at all -- gets the dialogue with keys
; through our own CHGET body and the work area from $8000: the CF-3300's BIOS FORMAT, measured from an MSX-DOS program,
; ran the same dialogue and wrote its track buffer at $8000-$98FF, returning A = 0, Cy = 0 (D-BIOSFORMAT; it REFUSED
; here, Cy = 1, from 2026-11-27 until D-FOREIGNBASIC slice C, 2026-12-04). Page 2 is RAM on every host that runs a
; program; not the TPA from $0100, which is the CALLER there.
; CLEAN-ROOM: our own marker cell (MSX2 TH ch.5 sec.7 SLTWRK), C-BIOS's published source, and RAM write addresses only.
hk_format_gate:
                call    zb_host_cmp
                jp      z,hk_format
                ld      de,$8000            ; page 2: the track buffer, as the CF-3300's
                jr      fmt_wk
fmt_dos:
                ld      de,$0100
fmt_wk:
                ld      hl,innoe_body
                ld      bc,$1E00
"""
for old, new in ((OLD_GATE, NEW_GATE_STUB), (OLD_DOS, NEW_DOS)):
    n = s.count(old)
    if n != 1:
        sys.exit(f"REFUSING: anchor found {n}x: {old[:70]!r}")
    s = s.replace(old, new)
open(P, "w").write(s)
print(f"{P}: 2 edits")
