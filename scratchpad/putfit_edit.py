#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FULLWRITE (3) (2026-12-02): BASIC's PUT checks the clusters it needs BEFORE extending (frl_fits), as the
CF-3300 does -- plus the room: fopen_fill_body's record count (the read-only reviewer's row 1, re-read here) and
hr_rdmain moved from the $46E6 region to the $4EDE pad. Each step anchored on text, refusing on a missing or
non-unique anchor; a real build after each (scratchpad/carve_apply.py's build / pads), the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

FAT, KER = "disk/fat.asm", "disk/kernel.asm"


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: the anchor occurs {s.count(old)} times: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


def step(name, edits):
    for path, old, new in edits:
        edit(path, old, new)
    if not carve_apply.build():
        sys.exit(f"BUILD FAILED after {name}")
    p = carve_apply.pads()
    print(f"{name}: $4E4B {p.get(0x4E4B)}  $46E6 {p.get(0x46E6)}  $4EDE {p.get(0x4EDE)}  $75A5 {p.get(0x75A5)}")


assert carve_apply.build()
p = carve_apply.pads()
print(f"start: $4E4B {p.get(0x4E4B)}  $46E6 {p.get(0x46E6)}  $4EDE {p.get(0x4EDE)}  $75A5 {p.get(0x75A5)}")

step("fopen_fill_body's record count", [(FAT, """                ld      hl, (FAT_FILESIZE)
                ld      a, l
                and     $7F
                ld      b, a
                add     hl, hl              ; D-DISKREREAD (2026-11-26): HL >> 7 as
                ld      l, h                ; (HL << 1) >> 8, bit 15 back in through
                ld      h, 0                ; the carry -- not a 7-pass loop: 3 B
                rl      h
                ld      a, b
                or      a
                jr      z, ffb_noround
                inc     hl
ffb_noround:
                ; 🔴 D-FOPENRC (2026-10-01): the cap tested L alone, so a count of
                ; 256 ($0100, a 32 KB file) stored $00 where the CF-3300 stores $80
                ; (disk_probe_wrblk_alt.py --seek's FCB dump), and a size >= 64 KB
                ; lost its high word entirely. ANY high bit caps.
                ld      a, (FAT_FILESIZE + 2)
                ld      b, a
                ld      a, (FAT_FILESIZE + 3)
                or      b
                or      h
                ld      a, $80
                jr      nz, ffb_rcok
                ld      a, l
                cp      $81
                jr      c, ffb_rcok
                ld      a, $80
ffb_rcok:
""", """                ; 🔴 D-FOPENRC (2026-10-01): the cap tested L alone, so a count of
                ; 256 ($0100, a 32 KB file) stored $00 where the CF-3300 stores $80
                ; (disk_probe_wrblk_alt.py --seek's FCB dump), and a size >= 64 KB
                ; lost its high word entirely. ANY high bit caps.
                ; D-DISKCARVE (2026-12-02): ceil(size / 128) as (size + 127) >> 7 with every carry capping --
                ; the same counts (0 -> 0, $4000 -> $80, $4001 / $7F81 / $FF81 / >= 64 KB -> $80), 12 B. B / DE are
                ; reloaded below (`ld bc,16`, `ex de,hl`).
                ld      hl, (FAT_FILESIZE + 2)
                ld      a, h
                or      l
                jr      nz, ffb_cap         ; >= 64 KB
                ld      hl, (FAT_FILESIZE)
                ld      de, 127
                add     hl, de
                jr      c, ffb_cap          ; size >= $FF81
                add     hl, hl              ; H = (size + 127) >> 7
                jr      c, ffb_cap          ; size + 127 >= $8000
                ld      a, h
                cp      $81
                jr      c, ffb_rcok
ffb_cap:
                ld      a, $80
ffb_rcok:
""")])

step("hr_rdmain to the $4EDE pad", [
    (FAT, """hr_rdmain:
                ld      a, (EXPTBL)         ; the main ROM's slot (MSX2 TH: EXPTBL's first byte)
                jp      RDSLT
                ds      $46E6 - $, $00""", """; (hr_rdmain moved in front of the $4EDE pin by D-DISKCARVE for D-FULLWRITE (3), 2026-12-02: frl_alloc's room)
                ds      $46E6 - $, $00"""),
    (KER, """                ld      (DBUF_TAG + 1), a
                ret
                ds      $4EDE - $, $00  ; pad to the $4EDE kernel veneer
""", """                ld      (DBUF_TAG + 1), a
                ret
; (moved here from the $46E6 region by D-DISKCARVE for D-FULLWRITE (3), 2026-12-02; reached only by its two
; `call`s in hk_rdmain's caller)
hr_rdmain:
                ld      a, (EXPTBL)         ; the main ROM's slot (MSX2 TH: EXPTBL's first byte)
                jp      RDSLT
                ds      $4EDE - $, $00  ; pad to the $4EDE kernel veneer
"""),
])

step("frl_fits + its two calls", [
    (KER, """; in: GP_CLUS = the chain's last cluster, GP_CLIDX = clusters still to add - 1.
frl_ext:
                ld      hl, (GP_CLUS)       ; Q4: from the chain's last cluster
""", """; in: GP_CLUS = the chain's last cluster, GP_CLIDX = clusters still to add - 1.
; 🔨 D-FULLWRITE (3) (2026-12-02): first, do they all fit? The CF-3300's PUT on a disk that cannot hold the
; record claims nothing (the free count unchanged, the entry's cluster 0); zerobas claimed what fitted and kept it
; (scratchpad/AE_putfull.out). frl_fits counts once; the loop is frl_xlp.
frl_ext:
                call    frl_fits
                ret     c                   ; disk full (66 pending), nothing claimed
frl_xlp:
                ld      hl, (GP_CLUS)       ; Q4: from the chain's last cluster
"""),
    (KER, """                ld      (GP_CLIDX), hl
                jr      nz, frl_ext
                jp      frl_done
""", """                ld      (GP_CLIDX), hl
                jr      nz, frl_xlp
                jp      frl_done
; frl_fits -- D-FULLWRITE (3): are GP_CLIDX + 1 clusters free? CF = no, with ERR 66 pending (fac_full's, as a
; failed fat_alloc_cluster left it). The count is wrblk_fits' tail (wf_count). Clobbers AF, BC, DE, HL.
frl_fits:
                ld      bc, (GP_CLIDX)
                inc     bc
                call    wf_count
                ret     nc
                jp      fac_full
"""),
    (FAT, """                ld      a, (GP_FLAGS)
                or      a
                scf
                ret     z
                ld      hl, (GP_CLUS)       ; Q4: from the chain's last cluster
                jp      fat_alloc_cluster
""", """                ld      a, (GP_FLAGS)
                or      a
                scf
                ret     z
                call    frl_fits            ; D-FULLWRITE (3): an empty file -- GP_CLIDX + 1 = every cluster the
                ret     c                   ; record needs; none claimed when they do not all fit
                ld      hl, (GP_CLUS)       ; Q4: from the chain's last cluster
                jp      fat_alloc_cluster
"""),
])
