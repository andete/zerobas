#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-P1NONEXP's room (2026-12-03): tail merges into identical existing tails, one jp -> jr, and get_rr (two sites).
Candidates from a read-only review, each re-read against its callers here:
  $75A5: wrrnd_extend's compare-and-store -> dout_write's (dwr_szcmp; dwr_lof is `xor a / ret`; the no-extension exit
         now answers A = 0, Cy = 0 -- the sole caller tests `jr c` and wrrnd_ok reloads A); the banner's pops -> wfk_pops.
  $7F7C: fdel_ok / wrrnd_zero -> fw_hl0 (A = 0, HL = 0, $F306 = 0, an `xor a`'s flags, as rrnd_finish's push / pop
         kept them); fmt_key_nl's CR LF -> dsb_nl; rrnd_position's / wrrnd_ext's RR loads -> get_rr.
  $44F4: dta_80's `jp dta_set` -> `jr`.
  $4E4B pad: get_rr itself (7 B)."""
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


K, R, D = "disk/kernel.asm", "disk/runtime.asm", "disk/driver.asm"
before = carve_apply.pads()

# $75A5: wrrnd_extend -> dwr_szcmp
edit(K, """                call      set_rr          ; the random record (64 KB: the size
                                            ; field's high word stays 0, as below)
                ld      e, (ix+16)
""", """                call      set_rr          ; the random record (64 KB: the size
                                            ; field's high word stays 0, as below)
dwr_szcmp:                                  ; (wrrnd_extend's compare too, D-P1NONEXP's room: HL = the new size)
                ld      e, (ix+16)
""")
edit(K, """                call    hl_x128            ; HL = (r0+1)*RECSIZE = newsize (<= 32768)
                ld      e, (ix+16)
                ld      d, (ix+17)          ; DE = oldsize (low word; high word already 0 here)
                ex      de, hl              ; HL = oldsize, DE = newsize
                or      a
                sbc     hl, de              ; Cy iff newsize > oldsize
                ret     nc                  ; newsize <= oldsize -- no extension, Cy = 0 (NOT an error)
                ; --- extending: DE = newsize; store into ix+16..17 (+18/+19 are 0 already) ---
                ld      (ix+16), e
                ld      (ix+17), d
                xor     a                   ; Cy = 0
                ret
""", """                call    hl_x128            ; HL = (r0+1)*RECSIZE = newsize (<= 32768)
                jp      dwr_szcmp           ; D-P1NONEXP's room (2026-12-03): dout_write's own size := max(size,
                                            ; HL), then `xor a / ret` -- A = 0, Cy = 0 on both exits now (it kept A
                                            ; on the no-extension one; the caller tests only Cy and reloads A)
""")
# $75A5: the banner's pops -> wfk_pops
edit(K, """                pop     hl
                pop     de
                pop     bc
                pop     af
                ret
disk_banner:""", """                jp      wfk_pops            ; pop hl / de / bc / af, ret (D-P1NONEXP's room)
disk_banner:""")
edit(R, """                call    wfk_cache           ; +28/29 := it, +30/31 := spc_div(WRBLK_CURSEC)
                pop     hl
""", """                call    wfk_cache           ; +28/29 := it, +30/31 := spc_div(WRBLK_CURSEC)
wfk_pops:                                   ; (the disk banner's exit too, D-P1NONEXP's room)
                pop     hl
""")
# $7F7C: fdel_ok, wrrnd_zero -> fw_hl0
edit(R, """                jp      z, fren_miss        ; nothing matched: $FF
                call     clr_f306   ; M20 dispatcher-flag rule
""", """                jp      z, fren_miss        ; nothing matched: $FF
fw_hl0:                                     ; (fdel_ok's and wrrnd_zero's exit too, D-P1NONEXP's room)
                call     clr_f306   ; M20 dispatcher-flag rule
""")
edit(K, """fdel_ok:                                    ; (fdel_body's success exit too)
                call     clr_f306   ; M20 dispatcher-flag rule
                ld      h, a
                ld      l, a                ; HL = $0000 on success (pinned exit value)
                ret
""", """fdel_ok:                                    ; (fdel_body's success exit too)
                jp      fw_hl0              ; $F306 := 0, A = HL = 0 (pinned exit value) -- D-P1NONEXP's room
""")
edit(K, """wrrnd_zero:                                 ; (RDRND's success exit too)
                xor     a
                ld      h, a
                ld      l, a                ; HL = $0000 (pinned exit value, success)
                jr      rrnd_finish
""", """wrrnd_zero:                                 ; (RDRND's success exit too)
                jp      fw_hl0              ; A = HL = 0, $F306 := 0, an `xor a`'s flags: rrnd_finish's own
                                            ; result for these (D-P1NONEXP's room)
""")
# $7F7C: fmt_key_nl -> dsb_nl
edit(K, """                call    innoe_body
                ld      hl, dsl_text_nl
                jp      fmt_pr
                ds      $5C11 - $, $00""", """                call    innoe_body
dsb_nl:                                     ; (fmt_key_nl's CR LF too, D-P1NONEXP's room)
                ld      hl, dsl_text_nl
                jp      fmt_pr
                ds      $5C11 - $, $00""")
edit(R, """                call    fmt_key
                ld      hl, dsl_text_nl
                jp      fmt_pr
gdp_ext:""", """                call    fmt_key
                jp      dsb_nl              ; CR LF (D-P1NONEXP's room)
gdp_ext:""")
# $7F7C: get_rr at two sites; the helper in the $4E4B pad
edit(K, """rrnd_position:                              ; (its `call seq_dirty`: gone, D-COPYSLOW S3)
                ld      l, (ix+33)
                ld      h, (ix+34)          ; HL = the record (r0 / r1 -- D-RRND256)
""", """rrnd_position:                              ; (its `call seq_dirty`: gone, D-COPYSLOW S3)
                call    get_rr              ; HL = the record (r0 / r1 -- D-RRND256)
""")
edit(K, """                ld      (ix+15), a          ; record size 0 = 128
                ld      l, (ix+33)
                ld      h, (ix+34)
                push    hl                  ; RR (r0 / r1: the record WRRND names)
""", """                ld      (ix+15), a          ; record size 0 = 128
                call    get_rr
                push    hl                  ; RR (r0 / r1: the record WRRND names)
""")
edit(K, """kc_put:
                ld      (RDBLK_DST), de
                ret
                ds      $4E4B - $, $00""", """kc_put:
                ld      (RDBLK_DST), de
                ret
; get_rr -- HL := the FCB copy's random record r0 / r1 (+33 / +34). Flags kept. (D-P1NONEXP's room, 2026-12-03)
get_rr:
                ld      l, (ix+33)
                ld      h, (ix+34)
                ret
                ds      $4E4B - $, $00""")
# $44F4: dta_80
edit(D, """                ld      hl, DTA_DEFAULT
                jp      dta_set
                ds      $44F4 - $, $00""", """                ld      hl, DTA_DEFAULT
                jr      dta_set             ; (jr: D-P1NONEXP's room)
                ds      $44F4 - $, $00""")

ok = carve_apply.build()
after = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED")
for k in sorted(set(before) | set(after)):
    if before.get(k) != after.get(k):
        print(hex(k), before.get(k), "->", after.get(k))
