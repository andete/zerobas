#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-SWAPCRLF (2026-12-03): the drive-swap prompt as the CF-3300 prints it -- CR LF FIRST (even at column 1), the text,
the WAIT with the cursor after "ready", then ONE CR LF (scratchpad/AE_xd_snext_scr.out, AE_swcr_basic_scr.out,
AE_swcr_basic_key_scr.out). dsl_text_2 ends at "ready" (+1 B, $4462 region); dsel_bdos (MSX-DOS) waits, then CR LF
(dsb_key, 9 B in front of $5C11); dsl_prompt (BASIC) prints its first CR LF always (-4 B); DSKFMT, which prints
`dsl_text_2 + 1` too, gets its CR LF after its key (fmt_key_nl, 9 B in front of $7F7C). Anchored; a real build."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


K, D, R = "disk/kernel.asm", "disk/driver.asm", "disk/runtime.asm"
before = carve_apply.pads() if carve_apply.build() else {}
edit(D, """dsl_text_2:     db      ":",13,10,"and strike a key when ready"
dsl_text_nl:    db      13,10,0""", """dsl_text_2:     db      ":",13,10,"and strike a key when ready",0     ; D-SWAPCRLF: the wait comes BEFORE the CR LF
dsl_text_nl:    db      13,10,0""")
edit(K, """                ld      hl, dsl_text_2
                call    fmt_pr              ; ":" CR LF "and strike a key when ready" CR LF
                jp      innoe_body          ; the key, no echo""", """                ld      hl, dsl_text_2
                call    fmt_pr              ; ":" CR LF "and strike a key when ready"
                jp      dsb_key             ; the key, no echo, THEN CR LF (D-SWAPCRLF)""")
edit(K, """                ld      a,(CSRX)
                dec     a
                ld      hl,dsl_text_nl      ; mid-line: a fresh line first
                call    nz,hke_pr""", """                ld      hl,dsl_text_nl      ; CR LF first, at column 1 too (D-SWAPCRLF: the CF-3300's blank row)
                call    hke_pr""")
edit(K, """                ld      hl,dsl_text_2 + 1   ; CR LF, "and strike a key when ready", CR LF -- the same stream the two
                call    fmt_pr              ; prints (dsl_text_nl, then dsl_text_2 + 3) gave (D-DISKCARVE 2026-12-02)
                call    fmt_key             ; not echoed""", """                ld      hl,dsl_text_2 + 1   ; CR LF, "and strike a key when ready" -- the same stream the two
                call    fmt_pr              ; prints (dsl_text_nl, then dsl_text_2 + 3) gave (D-DISKCARVE 2026-12-02)
                call    fmt_key_nl          ; not echoed; then CR LF (D-SWAPCRLF: the text stops at "ready")""")
edit(K, """                jp      dskio
dxw_bad:
                pop     af
                ld      a, 2
                scf
                ret
""", """                jp      dskio
dxw_bad:
                pop     af
                ld      a, 2
                scf
                ret
; dsb_key -- dsel_bdos's tail under MSX-DOS: the key (no echo), THEN CR LF -- D-SWAPCRLF (2026-12-03): the CF-3300 waits
; with the cursor after "ready" (scratchpad/AE_xd_snext_scr.out). A: fmt_pr's (no caller reads the key).
dsb_key:
                call    innoe_body
                ld      hl, dsl_text_nl
                jp      fmt_pr
""")
edit(R, """gdp_ext:
                push    hl""", """; fmt_key_nl -- DSKFMT's "strike a key" wait, then CR LF (D-SWAPCRLF, 2026-12-03: dsl_text_2 stops at "ready").
fmt_key_nl:
                call    fmt_key
                ld      hl, dsl_text_nl
                jp      fmt_pr
gdp_ext:
                push    hl""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): (before.get(k), p.get(k)) for k in p if before.get(k) != p.get(k)})
