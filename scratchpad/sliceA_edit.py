"""D-FOREIGNBASIC slice A: RUN"AUTOEXEC.BAS at BUF+10 on a foreign BASIC; the line text "ZB Disk BASIC 1.0"."""
import sys
K = "disk/kernel.asm"
s = open(K).read()
def r(a, b):
    global s
    if s.count(a) != 1:
        sys.exit(f"REFUSE x{s.count(a)}: {a[:70]!r}")
    s = s.replace(a, b)
# 1. hk_auto's decision as a callable
r("""hka_probe:
                call    auto_find           ; CF: no disk / bad BPB / not found
                ld      a,1                 ; (flags kept) 1 = skip, silently
                jr      c,hka_done
""", """hka_probe:
                call    auto_decide
hka_done:
                jp      hk_claim_status
; auto_decide -- the AUTOEXEC.BAS rule (disk/docs/autoexec-bas-spec.md §2), shared by hk_auto (zerobas's main
; asks) and hrunc_tail (a foreign BASIC's hand-over, D-FOREIGNBASIC slice A): A = 0 run it; nonzero skip --
; absent, empty, no disk, a bad boot sector.
auto_decide:
                call    auto_find           ; CF: no disk / bad BPB / not found
                ld      a,1                 ; (flags kept) 1 = skip, silently
                ret     c
""")
r("""                sbc     a,a                 ; $FF = empty: skip; 0 = run it
hka_done:
                jp      hk_claim_status
""", """                sbc     a,a                 ; $FF = empty: skip; 0 = run it
                ret
""")
# 2. the hand-over: the template carries RUN"AUTOEXEC.BAS, cut to RUN when there is nothing to run
r("""                ldir                        ; BUF+9: 0,"RUN",0, the trampoline behind it (BASIC reads to the 0)
                jp      LINEBUF + 9 + (ho_tramp - ho_tpl)
ho_tpl:         db      0, "RUN", 0
""", """                ldir                        ; BUF+9: 0,'RUN"AUTOEXEC.BAS',0, the trampoline behind it (BASIC reads to the 0)
                call    auto_decide         ; slice A: the NMS 1200 runs a present AUTOEXEC.BAS here
                or      a                   ; (AE_step2_basic.out: "AUTO 23413" under its line)
                jr      z, ho_go
                xor     a
                ld      (LINEBUF + 9 + 4), a ; none to run: `RUN` (the references cut it so, AE_banner_target2_ref.out)
ho_go:          jp      LINEBUF + 9 + (ho_tramp - ho_tpl)
ho_tpl:         db      0, "RUN\\"AUTOEXEC.BAS", 0
""")
r("""; BASIC's version line through CALBAS, ours under it, then BASIC runs BUF+10 (`RUN`; step 2: RUN"AUTOEXEC.BAS).""",
  """; BASIC's version line through CALBAS, ours under it, then BASIC runs BUF+10 (RUN"AUTOEXEC.BAS, or `RUN` when
; auto_decide says skip -- slice A, 2026-12-04).""")
# 3. the text
r('                db      "zerobas Disk BASIC"\n',
  '                db      "ZB Disk BASIC 1.0"  ; Joost 2026-12-03 (D-FOREIGNBASIC); both hosts print it\n')
open(K, "w").write(s)
P = "probes/disk/foreignbasic_acceptance.py"
p = open(P).read()
a = 're.compile(r"zerobas Disk BASIC|Disk BASIC version 1\\.0")'
if p.count(a) != 1: sys.exit("REFUSE probe NORM")
p = p.replace(a, 're.compile(r"ZB Disk BASIC 1\\.0|Disk BASIC version 1\\.0")')
open(P, "w").write(p)
print("edited", K, P)
