"""slice B room: six tail merges from a read-only Sonnet search (each re-read against the source), and fbi_add moved
into the $44F4 run."""
import sys
def ed(p, pairs):
    s = open(p).read()
    for a, b in pairs:
        if s.count(a) != 1: sys.exit(f"REFUSE {p} x{s.count(a)}: {a[:70]!r}")
        s = s.replace(a, b)
    open(p, "w").write(s)
ed("basic/fat-delete-body.inc", [("""                call    fatprim_write_sector ; the write's CY (renamed, see
                ret     c                   ; fat-prim-body.inc's write_sector header)
                jp      img_flush           ; 🔨 D-COPYSLOW step 3 S3 (2026-12-01): the freed
""", """                call    fatprim_write_sector ; the write's CY (renamed, see fat-prim-body.inc's write_sector header)
                jr      fdu_flush           ; ret c / jp img_flush (fdu_write's tail; slice B's room, 2 B) -- 🔨 D-COPYSLOW step 3 S3 (2026-12-01): the freed
""")])
ed("basic/fat-prim-body.inc", [("""                call    fdir_wrback         ; write the dir sector back (carve step 4)
                ret     c
""", """                call    fdir_wrback         ; write the dir sector back (carve step 4)
fdu_flush:                                  ; (fdl_marked's tail too, fat-delete-body.inc)
                ret     c
"""), ("""                call    fat_write_fat_entry ; HL = cluster, DE = value
                pop     hl                  ; Cy as fat_write_fat_entry's (its exits end `or a`: A / F the same as
                ret                         ; the `or a` here gave -- D-DISKCARVE 2026-12-02); HL = cluster
""", """                jp      wroe_link           ; call fat_write_fat_entry / pop hl / ret (disk/driver.asm wroe_ext's
                                            ; tail; slice B's room, 2 B): Cy as fat_write_fat_entry's; HL = cluster
""")])
ed("disk/driver.asm", [("""                ex      de, hl              ; HL = the previous cluster, DE = the new one
                call    fat_write_fat_entry ; link it (in the image)
""", """                ex      de, hl              ; HL = the previous cluster, DE = the new one
wroe_link:                                  ; (fac_claim's tail too, basic/fat-prim-body.inc)
                call    fat_write_fat_entry ; link it (in the image)
"""), ("""                pop     hl                  ; a HIT: FAT_MBUF holds it already
                inc     sp
                inc     sp                  ; past read_sector itself
                xor     a                   ; CF = 0, A = 0 (DSKIO's success)
                ret
""", """                pop     hl                  ; a HIT: FAT_MBUF holds it already
                xor     a                   ; CF = 0, A = 0 (DSKIO's success)
                jr      rhc_drop            ; past read_sector itself (inc sp keeps the flags; slice B's room, 1 B)
"""), ("""                ret     nc                  ; on to the read
                inc     sp
                inc     sp                  ; a failed write: read_sector's caller
""", """                ret     nc                  ; on to the read
rhc_drop:
                inc     sp
                inc     sp                  ; a failed write: read_sector's caller
""")])
k = "disk/kernel.asm"
s = open(k).read()
# fbi_add out of the $75A5 run, into driver.asm's
a = s.index("fbi_add:                                    ; HL = HL * 10 + (A & 15)\n")
b = s.index("                ret\n", s.index("                pop     de\n", a)) + len("                ret\n")
fbi = s[a:b]
s = s[:a] + s[b:]
open(k, "w").write(s)
ed(k, [("""                ldir                        ; the packed bytes ARE the string
                scf
                ret
""", """                jp      hkcv_ldir           ; ldir / scf / ret (hkcv_float's tail; slice B's room, 1 B)
"""), ("""                ld      de,FAC
                ldir                        ; the string's bytes ARE the packed value
""", """                ld      de,FAC
hkcv_ldir:                                  ; (hkm_copy's tail too)
                ldir                        ; the string's bytes ARE the packed value
"""), ("""dfo_done:
                pop     bc
                pop     de
                pop     hl
                ret
""", """dfo_done:
                jp      dbf_out             ; pop bc / de / hl, ret (slice B's room, 1 B)
"""), ("""                ld      de,ZB_HOST_SIG
                or      a
                sbc     hl,de
                ret
""", """                ld      de,ZB_HOST_SIG
                jp      hl_cmp_de           ; or a / sbc hl,de / ret (hl_cmp_eoc's tail; slice B's room, 1 B)
"""), ("""                ld      de, $0FF8
                or      a
""", """                ld      de, $0FF8
hl_cmp_de:                                  ; (zb_host_cmp's tail too)
                or      a
""")])
ed("disk/driver.asm", [("; (D-FOREIGNBASIC slice B: hk_dski / hk_dsko's CALBAS helpers, here for the room)\n",
                        "; (D-FOREIGNBASIC slice B: hk_dski / hk_dsko's CALBAS helpers and fb_int's digit step, here for the room)\n" + fbi)])
print("ok")
