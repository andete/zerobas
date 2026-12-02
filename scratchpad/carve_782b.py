#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Room in the $782B..$7F7C region (2026-12-03) for D-DSKCHGFF / D-DSKCHGREGS / D-DSKCHGTIME's GETDPB half: eleven
carves from a read-only reviewer's list, each re-read against its callers before applying (items 1, 2, 4, 5, 6, 7, 9,
12, 13, 14, 15 of its report; 3, 8, 10, 11 and the two conditional ones left out). 38 B predicted. Anchored on text,
refusing a missing or non-unique anchor; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

K, R, F = "disk/kernel.asm", "disk/runtime.asm", "disk/fat.asm"


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


before = carve_apply.pads() if carve_apply.build() else {}
# 1: the unused canonical entries share ONE `ret` at $782B (10 B); k_47B2 is the `jp` that already sits at $47B2
# (block edit by lines: comments sit between the labels)
src = open(os.path.join(carve_apply.REPO, K)).read()
for old, new in (("                jp      k_782B          ; $782B\n", ""),
                 ("k_402D:         ret\n", "k_402D:                                     ; 2026-12-03: these four share k_782B's `ret` too (10 B)\n"),
                 ("k_41FD:         ret\n", "k_41FD:\n"), ("k_4558:         ret\n", "k_4558:\n"), ("k_46C8:         ret\n", "k_46C8:\n"),
                 ("k_47B2:         jp      k47b2_body          ; Tier-2 3b: divert; veneer fills the gap\n",
                  "; (k_47B2 is fat.asm's `jp` at $47B2 itself since 2026-12-03)\n")):
    if src.count(old) != 1:
        sys.exit(f"REFUSED {K}: anchor x{src.count(old)}: {old[:60]!r}")
    src = src.replace(old, new)
open(os.path.join(carve_apply.REPO, K), "w").write(src)
edit(F, """                jp      k_47B2              ; $47B2: COMMAND.COM-load kernel veneer""",
     """k_47B2:         jp      k47b2_body          ; $47B2: COMMAND.COM-load kernel veneer (Tier-2 3b: divert)""")
# 2: dirscan_match -- the name through nc_ptr first, then the label bit at entry+11 (10 B)
edit(K, """                push    hl                  ; 🔴 D-SFIRSTVOL (2026-11-08): the VOLUME LABEL
                ld      de, 11              ; (attr bit 3) is not a file -- the CF-3300's
                add     hl, de              ; SFIRST "????????.???" skips it and returns
                bit     3, (hl)             ; the first file (scratchpad/bdosx9_run3.out,
                pop     hl                  ; DTA 1); ours returned the label, and SNEXT
                jr      nz, dsm_skip        ; stayed one entry behind
                ld      de, (FAT_NAMEPTR)
                push    hl
                push    bc
                call    name_cmp            ; Z if the 8.3 name matches the pattern
                pop     bc
                pop     hl
                jr      z, dsm_found
""", """                push    hl                  ; 🔴 D-SFIRSTVOL (2026-11-08): the VOLUME LABEL (attr bit 3) is not a
                push    bc                  ; file -- the CF-3300's SFIRST "????????.???" skips it (bdosx9_run3.out)
                call    nc_ptr              ; Z if the 8.3 name matches the pattern; then HL = entry+11
                jr      nz, dsm_nm
                bit     3, (hl)             ; a match that is the label: skipped (2026-12-03: name first, 10 B)
dsm_nm:
                pop     bc
                pop     hl
                jr      z, dsm_found
""")
# 12: dirscan_match's redundant `or a` (1 B)
edit(K, """                ld      hl, FAT_MBUF
                ld      b, a
                or      a
                jr      z, dsm_athl""", """                ld      hl, FAT_MBUF
                ld      b, a                ; (Z from the `and $0F`: the loads keep it, 1 B)
                jr      z, dsm_athl""")
# 7: dsm_found's attribute byte by ldi (2 B)
edit(K, """                inc     de                  ; DE = DTA+13
                ld      a, (hl)             ; entry[11] = attribute
                ld      (de), a
""", """                inc     de                  ; DE = DTA+13
                ldi                         ; entry[11] = attribute; HL = entry+12, DE = DTA+14
""")
edit(K, """                ld      bc, 4
                add     hl, bc              ; HL = entry+15
                inc     de
                inc     de
                inc     de                  ; DE = DTA+16
""", """                inc     hl
                inc     hl
                inc     hl                  ; HL = entry+15
                inc     de
                inc     de                  ; DE = DTA+16 (2026-12-03: the ldi above, 2 B)
""")
# 6: getalloc_body's shared `ld bc,$0200 / or a / ret` (2 B)
edit(K, """                call     clr_f306   ; clear dispatcher HL-passthrough flag
                                                 ; (M20 REVISION 3 fix -- see $505D veneer)
                ld      bc, $0200                ; BC := bytes/sector (final)
                ld      a, (FAT_SECPERCLUS)      ; A := sectors/cluster (final)
                or      a                        ; Cy = 0 (success)
                ret
ga_fail:
                call     clr_f306   ; clear here too (consistent with the
                                                 ; success path; harmless -- A=0 already
                                                 ; forces free_bytes=0 either way)
                ld      bc, $0200                ; BC := 512 (belt-and-braces)
                ld      d, a                     ; DE = HL = 0 from clr_f306's A = 0 --
                ld      e, a                     ; D-DISKREREAD (2026-11-26), 2 B
                ld      h, a
                ld      l, a
                ret
""", """                call     clr_f306   ; clear dispatcher HL-passthrough flag
                                                 ; (M20 REVISION 3 fix -- see $505D veneer)
                ld      a, (FAT_SECPERCLUS)      ; A := sectors/cluster (final)
                jr      ga_bc
ga_fail:
                call     clr_f306   ; clear here too (consistent with the
                                                 ; success path; harmless -- A=0 already
                                                 ; forces free_bytes=0 either way)
                ld      d, a                     ; DE = HL = 0 from clr_f306's A = 0 --
                ld      e, a                     ; D-DISKREREAD (2026-11-26), 2 B
                ld      h, a
                ld      l, a
ga_bc:
                ld      bc, $0200                ; BC := bytes/sector (2026-12-03: one tail, 2 B)
                or      a                        ; Cy = 0 (A = 0 on the failure: xor a's flags, as before)
                ret
""")
# 9: bsw_full right after the free-cluster test (2 B)
edit(K, """                call    fat_have_free_cluster ; Cy=0 a $000 cluster exists; Cy=1 none
                jr      c, bsw_full         ; disk full -- BEFORE any buffering (A = 1, Cy = 1:
                jr      bsw_m34_buffer      ; the same 3 bytes there -- D-DISKREREAD 2026-11-26, 1 B)
""", """                call    fat_have_free_cluster ; Cy=0 a $000 cluster exists; Cy=1 none
                jr      nc, bsw_m34_buffer
bsw_full:                                   ; disk full -- BEFORE any buffering (A = 1, Cy = 1 on every way in;
                ld      a, $01              ; 2026-12-03: sited here, 2 B) -- the MSX-DOS seq-write code
                ret
""")
edit(K, """bsw_ok:
                xor     a                   ; A = $00 success
                ret
bsw_full:
                ld      a, $01              ; disk full (MSX-DOS seq-write code)
                ret
bsw_err:""", """bsw_ok:
                xor     a                   ; A = $00 success
                ret
bsw_err:""")
# 14: bsw_m34_buffer `srl a` -> `rra` (Cy = 0 after `and 3`; 1 B)
edit(K, """                call    swr_r               ; HL = R
                ld      a, l
                and     3
                srl     a
""", """                call    swr_r               ; HL = R
                ld      a, l
                and     3
                rra                         ; (Cy = 0 from the `and`: srl's result, 1 B)
""")
# 13: rrnd_position's redundant `or a` -- pop af restores the `and 3`'s flags, Cy = 0 (1 B)
edit(K, """                pop     af                  ; A = record-in-sector
                ld      (BDOS_RECIDX), a
                or      a                   ; Cy = 0 ok
                ret
rrnd_pos_drop:""", """                pop     af                  ; A = record-in-sector; F = the `and 3`'s: Cy = 0 ok (2026-12-03, 1 B)
                ld      (BDOS_RECIDX), a
                ret
rrnd_pos_drop:""")
# 4: ce_col's HOME / FF / CR as one range test (6 B)
edit(R, """                cp      $0D
                jr      z, cec_zero         ; CR
                cp      $0C
                jr      z, cec_zero         ; FF
                cp      $0B
                jr      z, cec_zero         ; HOME
                cp      $08
                jr      z, cec_dec          ; BS
                cp      $1D
                jr      nz, cec_done        ; other control codes: unchanged
""", """                cp      $08
                jr      z, cec_dec          ; BS
                sub     $0B
                cp      3
                jr      c, cec_zero         ; HOME, FF, CR ($0B .. $0D; below $0B wraps high: 2026-12-03, 6 B)
                cp      $1D - $0B
                jr      nz, cec_done        ; other control codes: unchanged
""")
# 5: install_dos_env zeroes page 0 first -- DE is loaded by the first LDIR, so no push / pop (2 B)
edit(R, """                push    de                  ; DE runs on into WA_SEG (the LDIRs below)
                ld      hl, $0000
                ld      de, $0001
                ld      bc, $003F
                ld      (hl), l
                ldir
                pop     de
""", """                ; (the zero fill is the routine's first act: 2026-12-03, its push / pop de gone, 2 B)
""")
edit(R, """install_dos_env:
                ld      hl, int_h_hiram_tmpl""", """install_dos_env:
                ld      hl, $0000           ; page 0 zeroed first (D-BOOTP0, below)
                ld      de, $0001
                ld      bc, $003F
                ld      (hl), l
                ldir
                ld      hl, int_h_hiram_tmpl""")
# 15: hd_full's `cp 2` -> `sub 2`, the result kept (1 B)
edit(R, """                ld      a,h
                cp      2
                jp      c,hd_last
                dec     h
                dec     h
""", """                ld      a,h
                sub     2
                jp      c,hd_last
                ld      h,a                 ; (2026-12-03: sub's result, 1 B)
""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): (before.get(k), p.get(k)) for k in p if before.get(k) != p.get(k)})
