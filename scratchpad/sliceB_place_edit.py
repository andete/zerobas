"""slice B placement: hk_dski / hk_dsko stay in the old hk_dsk hole ($53A7 region); hkd_ds + the error tails go to the
$75A5 run beside fb_int; the CALBAS helpers to the $44F4 run (disk/driver.asm). Fixes hkd_chk falling into hkd_syn."""
import sys
K, D = "disk/kernel.asm", "disk/driver.asm"
k, d = open(K).read(), open(D).read()
def cut(s, a, b):
    if s.count(a) != 1 or s.count(b) != 1: sys.exit(f"REFUSE cut {a[:40]!r} / {b[:40]!r}")
    i, j = s.index(a), s.index(b) + len(b)
    return s[:i] + s[j:], s[i:j]
# 1. hkd_ds .. hkd_raise out of the $53A7 region
k, ds_blk = cut(k, "; hkd_ds -- `d,s` at HL (CHRGTR's state)", "hkd_raise:\n                jp      hk_err_exit\n")
# 2. the CALBAS helpers out too
k, cb_blk = cut(k, "; hkd_chr -- CHRGTR ($4666, through CALBAS)", "                call    $0159               ; CALBAS\n                ei                          ; C-BIOS's CALSLT returns DI: the clock runs during the I/O\n                ret\n")
# hkd_chk must not fall into hkd_syn: reorder the tails
old_tails = """hkd_chk:                                    ; after the sector I/O: CF = failed
                ld      a, (DISKOP_ERR)     ; the mapped code (70 offline, 69 I/O, ...)
                ret     nc
hkd_syn:
                ld      a, 2                ; Syntax error
hkd_raise:
                jp      hk_err_exit
"""
new_tails = """hkd_syn:
                ld      a, 2                ; Syntax error
                jr      hkd_raise
hkd_chk:                                    ; after the sector I/O: CF = failed
                ld      a, (DISKOP_ERR)     ; the mapped code (70 offline, 69 I/O, ...)
                ret     nc
hkd_raise:
fbi_raise:
                jp      hk_err_exit
"""
if ds_blk.count(old_tails) != 1: sys.exit("REFUSE tails")
ds_blk = ds_blk.replace(old_tails, new_tails)
# fb_int's own raise tail becomes hkd_raise's alias
old_fbr = """fbi_ovf:
                ld      a, 6                ; Overflow
fbi_raise:
                jp      hk_err_exit
"""
if k.count(old_fbr) != 1: sys.exit("REFUSE fbi tail")
k = k.replace(old_fbr, """fbi_ovf:
                ld      a, 6                ; Overflow
                jr      fbi_raise           ; (hkd_raise's jp, below)
""")
# hk_dski / hk_dsko reach the tails across regions: jp
for a, b in (("                jr      nz, hkd_syn\n", "                jp      nz, hkd_syn\n"),):
    n = k.count(a)
    if n != 2: sys.exit(f"REFUSE jr hkd_syn x{n}")
    k = k.replace(a, b)
# 3. place: ds block + tails in front of fb_int; helpers in driver.asm's $44F4 run
anchor = "; fb_int -- D-FOREIGNBASIC slice B: FRMEVL's number in DAC"
if k.count(anchor) != 1: sys.exit("REFUSE fb_int anchor")
k = k.replace(anchor, ds_blk + anchor)
da = "                ds      $44F4 - $, $00      ; pad the rest of the vacated span (net-zero)\n"
if d.count(da) != 1: sys.exit("REFUSE driver pad")
d = d.replace(da, "; (D-FOREIGNBASIC slice B: hk_dski / hk_dsko's CALBAS helpers, here for the room)\n" + cb_blk + da)
open(K, "w").write(k); open(D, "w").write(d)
print("placed")
