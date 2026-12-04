"""D-FOREIGNBASIC step 3 (move 4): LOAD's post-read line walk leaves disk.rom for a sub page-1 tenant.
Anchored on text; refuses on a missing or non-unique anchor. Writes sub/loadwalk.asm (refuses if it exists)."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rd(p):
    return open(os.path.join(ROOT, p)).read()


def wr(p, s):
    open(os.path.join(ROOT, p), "w").write(s)


def sub1(s, a, b, f):
    n = s.count(a)
    if n != 1:
        sys.exit(f"REFUSE {f}: anchor x{n}: {a[:70]!r}")
    return s.replace(a, b)


# ---- 1. disk/kernel.asm: cut hdl_walk .. hw_ok, keep it as the tenant's body --------------------
K = "disk/kernel.asm"
k = rd(K)
start = k.index("; hdl_walk -- D-LOADDIRECT's second half")
end_m = "hw_ok:          jp      hdl_ok\n"
if k.count(end_m) != 1 or k.count("; hdl_walk -- D-LOADDIRECT's second half") != 1:
    sys.exit("REFUSE kernel: walk bounds")
end = k.index(end_m) + len(end_m)
walk = k[start:end]
body = walk[walk.index("hdl_walk:\n"):]
k = k[:start] + k[end:]

old_end = """hd_end:         ld      (FREAD_OFF),de      ; END (the stream's cell is free now)
                ld      hl,(CLPTR)
                                            ; falls into hdl_walk
"""
new_end = """hd_end:         ld      (CLPTR),de          ; END, for main's walk (lw_tenant, sub/loadwalk.asm,
                jp      hdl_ok              ; which starts at TXTTAB)
"""
k = sub1(k, old_end, new_end, K)
k = sub1(k, "; last partial sector through FAT_DBUF, then END into FREAD_OFF and the walk.\n",
         "; last partial sector through FAT_DBUF, then END into CLPTR; the walk is main's\n"
         "; (sub/loadwalk.asm lw_tenant, D-FOREIGNBASIC step 3, 2026-12-04: ~150 B out of disk.rom).\n", K)
k = sub1(k, "                                            ; whole file in place, then hdl_walk\n",
         "                                            ; whole file in place; main walks it\n", K)
wr(K, k)

# ---- 2. disk/driver.asm: tok_payload's only disk caller was the walk -----------------------------
D = "disk/driver.asm"
d = rd(D)
d = sub1(d, '                include "basic/tokpay-body.inc"   ; tok_payload (D-LOADBASE)\n',
         "; (tok_payload left with the post-LOAD walk: sub/loadwalk.asm, D-FOREIGNBASIC step 3.)\n", D)
wr(D, d)

# ---- 3. disk/runtime.asm: the header's "the walk below" --------------------------------------------
R = "disk/runtime.asm"
r = rd(R)
r = sub1(r, "; outcome is a function of the bytes alone -- and the walk below applies the\n",
         "; outcome is a function of the bytes alone -- and the walk (main's, after the\n"
         "; answer: sub/loadwalk.asm) applies the\n", R)
r = sub1(r, "; (hd_last / hd_end continue in disk/kernel.asm, in front of hdl_walk: this\n",
         "; (hd_last / hd_end continue in disk/kernel.asm: this\n", R)
wr(R, r)

# ---- 4. sub/loadwalk.asm: the tenant ------------------------------------------------------------
L = "sub/loadwalk.asm"
if os.path.exists(os.path.join(ROOT, L)):
    sys.exit("REFUSE: sub/loadwalk.asm exists")
ren = {"hdl_walk": "lw_walk", "hw_link": "lw_link", "hw_cmp": "lw_cmp", "hw_scan": "lw_scan",
       "hw_sl": "lw_sl", "hw_tok": "lw_tok", "hw_eof": "lw_eof", "hw_ok": "lw_ok"}
for a, b in ren.items():
    body = re.sub(r"\b%s\b" % a, b, body)
body = sub1(body, "lw_ok:          jp      hdl_ok\n", "lw_ok:          pop     hl                  ; drop END\n                ret\n", L)
body = sub1(body, """                ex      de,hl
                ld      hl,(FREAD_OFF)
""", """                ex      de,hl
                pop     hl
                push    hl                  ; HL = END
""", L)
body = sub1(body, "                ld      de,(FREAD_OFF)\n", "                pop     de\n                push    de                  ; DE = END\n", L)
body = sub1(body, "lw_eof:         ld      hl,(FREAD_OFF)\n", "lw_eof:         pop     hl\n                push    hl                  ; HL = END\n", L)
if "FREAD_OFF" in body.split("lw_walk:")[1]:
    sys.exit("REFUSE: FREAD_OFF left in the body")
body = body.replace("lw_walk:\n", "lw_walk:\n", 1)
hdr = """; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; --- lw_tenant: LOAD's line walk over a program read in place (sub page 1, index 36) ----
; D-FOREIGNBASIC step 3 (2026-12-04, move 4 of the D-FOREIGNCHAN classification): MOVED
; from disk/kernel.asm hdl_walk, unchanged but for its exit. disk.rom (hk_dpload ->
; hdl_direct, disk/runtime.asm) reads the file into place and answers 0 with END in
; CLPTR; main's dpl_walk (basic/cload.asm) calls this before the commit. The walk is
; zerobas BASIC's own bookkeeping -- a foreign BASIC never takes this LOAD -- so it lives
; with the BASIC, and the disk ROM, the hard 16 KB budget, keeps only the disk work.
; tok_payload is this ROM's copy (sub/casmatch.asm).
; The walk applies the old byte stream's line rules to the file IN PLACE (D-LOADDIRECT):
; link deltas, the first line (and a $FFFF delta) scanned to its $00 over tok_payload.
;   in:  CLPTR = END (disk.rom's hd_end), TXTTAB = the start, CLINK = 0 (hk_dpload's seed);
;        END rides the stack through the walk (no RAM cell of disk.rom's is read)
;   out: CLPTR where the stream's last store would have left it -- at a line's start for an
;        EOF inside its link or for the $0000 link, at END for any other EOF; CLINK the last
;        link. AF / BC / DE / HL clobbered.
lw_tenant:
                ld      hl,(CLPTR)          ; END
                push    hl
                ld      hl,(TXTTAB)         ; the first line
"""
wr(L, hdr + body)

# ---- 5. sub/sub.asm: table entry 36 + the include ------------------------------------------------
S = "sub/sub.asm"
s = rd(S)
s = sub1(s, """                jp      paint_tenant            ; index 35 (SUBROM_IDX_PAINT): the BIOS's
                                                ;   PNTINI / SCANR / SCANL (sub/paintbios.asm,
                                                ;   D-BIOSRUNG), C = the op.
""", """                jp      paint_tenant            ; index 35 (SUBROM_IDX_PAINT): the BIOS's
                                                ;   PNTINI / SCANR / SCANL (sub/paintbios.asm,
                                                ;   D-BIOSRUNG), C = the op.
                jp      lw_tenant               ; index 36 (SUBROM_IDX_LOADWALK): LOAD's line
                                                ;   walk over a file disk.rom read in place
                                                ;   (sub/loadwalk.asm; D-FOREIGNBASIC step 3).
""", S)
s = sub1(s, '                include "paintbios.asm"         ; D-BIOSRUNG: PNTINI / SCANR / SCANL\n',
         '                include "paintbios.asm"         ; D-BIOSRUNG: PNTINI / SCANR / SCANL\n'
         '                include "loadwalk.asm"          ; D-FOREIGNBASIC step 3: LOAD\'s line walk\n', S)
wr(S, s)

# ---- 6. basic/sysvars.inc: the index ---------------------------------------------------------------
V = "basic/sysvars.inc"
v = rd(V)
v = sub1(v, """                                ; stub bios_scanr (basic/biosfnk.asm). PAGE 1. D-BIOSRUNG.
""", """                                ; stub bios_scanr (basic/biosfnk.asm). PAGE 1. D-BIOSRUNG.
SUBROM_IDX_LOADWALK  equ 36     ; lw_tenant (sub/loadwalk.asm): LOAD's line walk over a file
                                ; disk.rom read in place, from main's dpl_walk
                                ; (basic/cload.asm). PAGE 1. D-FOREIGNBASIC step 3.
""", V)
wr(V, v)

# ---- 7. basic/cload.asm: dpl_walk in front of the commit ------------------------------------------
C = "basic/cload.asm"
c = rd(C)
c = sub1(c, "                jp      z,dpl_done          ; 0 = loaded -> relink and commit\n",
         "                jp      z,dpl_walk          ; 0 = read in place -> walk, relink, commit\n", C)
c = sub1(c, """; --- load_commit_prog: COMMIT A FRESHLY LOADED PROGRAM -----------------------
""", """; --- dpl_walk: the disk LOAD's line walk, then the commit (D-FOREIGNBASIC step 3) --
; disk.rom answered 0 with the file in place and END in CLPTR; the walk that sets
; CLPTR / CLINK is the sub ROM's lw_tenant (sub/loadwalk.asm; it was disk.rom's hdl_walk).
dpl_walk:
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_LOADWALK)
                                            ; falls into the commit
; --- load_commit_prog: COMMIT A FRESHLY LOADED PROGRAM -----------------------
""", C)
wr(C, c)
print("edited: disk/kernel.asm disk/driver.asm disk/runtime.asm sub/sub.asm basic/sysvars.inc basic/cload.asm; "
      "wrote sub/loadwalk.asm")
