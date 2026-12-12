#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FCBEXTENT, FOPEN's half (2026-12-03): FOPEN refuses an extent the file lacks -- extent EX opens when the record count
ceil(size / 128) >= EX * 128 (scratchpad/AE_fcbex_*.out: eight cases on the CF-3300). Room from a read-only reviewer's
list, each re-read against its callers: region $4C29..$4E4B -- fopen_fill_body's size copy -> hfr_copy (9 B), its first
cluster -> set_first (6 B); region $47D1..$4C29 -- din_lofloc through HL + offset (10 B), din_open through set_first /
din_take (8 B), dfl_done through set_rr (4 B), fwd_chk's `ret z` (3 B), fdc_lostwin's `dec a` range (2 B), hk_chin's
push / pop bc round dout_live (2 B), bd_parse's year (1 B). Then fx_chk (29 B, region $47D1..$4C29) and its call after
mnt_find. Anchored; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

F = "disk/fat.asm"


def edit(old, new, path=F):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


before = carve_apply.pads() if carve_apply.build() else {}
# B1 + B2: fopen_fill_body
edit("""                ; +16..19 size mirror (4-byte LE)
                push    ix
                pop     hl
                ld      bc, 16
                add     hl, bc
                ex      de, hl
                ld      hl, FAT_FILESIZE
                call    copy4
""", """                ; +16..19 size mirror (4-byte LE)
                call    hfr_copy            ; (2026-12-03: hfr_copy is this code, 9 B)
""")
edit("""                ; +26/27 top cluster, +28/29 last cluster (fresh open: both = first)
                ld      hl, (FAT_FIRSTCLUS)
                ld      (ix+26), l
                ld      (ix+27), h
                ld      (ix+28), l""", """                ; +26/27 top cluster, +28/29 last cluster (fresh open: both = first)
                call    set_first           ; +26 / +27, HL = it (2026-12-03, 6 B)
                ld      (ix+28), l""")
# the call: after mnt_find
edit("""                call    mnt_find            ; HL = &matched dirent (a miss -> fren_miss)
                call    fcb_dirloc""", """                call    mnt_find            ; HL = &matched dirent (a miss -> fren_miss)
                call    fx_chk              ; D-FCBEXTENT: an extent the file lacks -> ds_none (HL kept)
                call    fcb_dirloc""")
# A1: din_lofloc
edit("""din_lofloc:
                call    dout_live           ; IX = the row (C survives)
                bit     1, c                ; 6 = %0110 LOF, 8 = %1000 LOC
                jr      z, dll_loc
                ld      l, (ix+16)
                ld      h, (ix+17)
                ld      e, (ix+18)
                ld      d, (ix+19)          ; DE:HL = the size
                ret
dll_loc:
                ld      l, (ix+33)
                ld      h, (ix+34)
                ld      e, (ix+35)
                ld      d, (ix+36)          ; DE:HL = the random record (32 bits,
                                            ; D-RECBIG; dout_open zeroes +36)
                ret
""", """din_lofloc:
                call    dout_live           ; IX = HL = the row (C survives)
                ld      de, 33              ; LOC: +33..36, the random record (32 bits, D-RECBIG)
                bit     1, c                ; 6 = %0110 LOF, 8 = %1000 LOC
                jr      z, dll_add
                ld      e, 16               ; LOF: +16..19, the size
dll_add:
                add     hl, de              ; (2026-12-03: one read for both, 10 B)
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                push    de
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                pop     hl                  ; DE:HL
                ret
""")
# A2: din_open
edit("""din_open:
                ld      hl, (FAT_FIRSTCLUS)
                ld      (ix+26), l
                ld      (ix+27), h
                call    hfr_copy            ; the size into +16..19 (kernel.asm)
                call    din_held
                ld      (hl), 0             ; nothing held""", """din_open:
                call    set_first           ; +26 := the first cluster (2026-12-03: with din_take, 8 B)
                call    hfr_copy            ; the size into +16..19 (kernel.asm)
                call    din_take            ; nothing held (HL = its cell)""")
# A4: dfl_done
edit("""dfl_done:
                ex      de, hl              ; HL = the count
                ld      a, (ix+33)
                add     a, l
                ld      (ix+33), a
                ld      a, (ix+34)
                adc     a, h
                ld      (ix+34), a
                jr      nc, dfl_set""", """dfl_done:
                ld      l, (ix+33)
                ld      h, (ix+34)
                add     hl, de              ; the random record += the count (DE)
                call    set_rr              ; (keeps F; 2026-12-03, 4 B)
                ex      de, hl              ; HL = the count
                jr      nc, dfl_set""")
# A5: fwd_chk's ret z; fwd_ok goes -- fx_chk takes its place
edit("""                and     ST_NOTRDY + ST_RNF + ST_CRC + ST_LOST
                jr      z, fwd_ok
                ld      b, a            ; keep the error bits""", """                and     ST_NOTRDY + ST_RNF + ST_CRC + ST_LOST
                ret     z               ; A = 0, Cy = 0 (2026-12-03: fwd_ok's `or a / ret`, 3 B)
                ld      b, a            ; keep the error bits""")
edit("""fwn_e:
                scf
                ret
fwd_ok:
                or      a               ; A = 0, Cy = 0
                ret
""", """fwn_e:
                scf
                ret
; fx_chk -- D-FCBEXTENT (2026-12-03): FOPEN refuses an extent the file lacks. Extent EX (+12) opens when the record count
; ceil(size / 128) >= EX * 128, i.e. (size + 127) >> 14 >= EX -- the CF-3300's, eight cases (scratchpad/AE_fcbex_*.out:
; 16256 bytes refused, 16257 opened at EX 1). A refusal drops the return and answers as a miss (ds_none: A $FF, HL
; $00FF, Cy). EX 0: nothing. Keeps HL (the entry); clobbers A, F.
fx_chk:
                ld      a, (ix+12)
                or      a
                ret     z
                push    hl
                ld      hl, (FAT_FILESIZE + 1)  ; HL = size >> 8
                ld      a, (FAT_FILESIZE)
                add     a, 127
                jr      nc, fxc_n
                inc     hl                  ; HL = (size + 127) >> 8
fxc_n:
                add     hl, hl
                add     hl, hl              ; H = (size + 127) >> 14
                ld      a, h
                pop     hl
                cp      (ix+12)
                ret     nc                  ; records >= EX * 128: it opens
                pop     af                  ; fopen_fill_body's return: dropped
                jp      ds_none
""")
# A6: fdc_lostwin
edit("""                ld      a, (FDC_IFF)
                or      a
                jr      z, flw_no
                cp      1 + 2 * FDC_WINMAX
                jr      nc, flw_no
                add     a, 2
                ld      (FDC_IFF), a""", """                ld      a, (FDC_IFF)
                dec     a                   ; 1 .. 2 * FDC_WINMAX -> 0 .. (0 wraps high: 2026-12-03, 2 B)
                cp      2 * FDC_WINMAX
                jr      nc, flw_no
                add     a, 3                ; = the old + 2
                ld      (FDC_IFF), a""")
# A7: hk_chin's push / pop bc (dout_live keeps BC)
edit("""                push    bc
                call    dout_live           ; IX = the row
                pop     bc
                ld      a, c
                cp      4""", """                call    dout_live           ; IX = the row (BC kept: dout_row / dout_slot0 use A, DE, HL, IX; 2 B)
                ld      a, c
                cp      4""")
# A9: the year
edit("""                ld      bc, 2000            ; 00..79: 20xx""", """                ld      c, low 2000         ; 00..79: 20xx (B = 7 for 1900 and 2000 both; 1 B)""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): (before.get(k), p.get(k)) for k in p if before.get(k) != p.get(k)})
