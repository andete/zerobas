import sys
def ed(p, pairs):
    s = open(p).read()
    for a, b in pairs:
        if s.count(a) != 1: sys.exit(f"REFUSE {p} x{s.count(a)}: {a[:60]!r}")
        s = s.replace(a, b)
    open(p, "w").write(s); print("edited", p)
ed("docs/keywords/DSKI$.md", [("""- Main ROM: `str_dski` in [basic/strvar.asm](../../basic/strvar.asm) makes
  the empty-string value; `dsk_core` in
  [basic/str-engine.asm](../../basic/str-engine.asm), shared with `DSKO$`,
  hands the statement to the disk ROM through the `H_DSKI` hook (error 5 when
  no disk ROM claims it).
- The parse, the drive check and the sector read are `hk_dsk` in the disk
  ROM, [disk/kernel.asm](../../disk/kernel.asm); it calls back into the main
  ROM to evaluate each argument (the read since 2026-10-15, the parse since
  2026-10-20; it was a sub-ROM tenant before).
""", """- Main ROM: `str_dski` in [basic/strvar.asm](../../basic/strvar.asm) calls
  the `H_DSKI` hook at the `DSKI$` token, as MS-BASIC does (error 5 when no
  disk ROM claims it), and makes the empty-string value.
- The parse, the drive check and the sector read are `hk_dski` in the disk
  ROM, [disk/kernel.asm](../../disk/kernel.asm). It reads `(d,s)` through
  MS-BASIC's published `CHRGTR` and `FRMEVL`, so the same code serves a
  foreign BASIC such as the VG-8020's (since 2026-12-04; it called back into
  zerobas's own evaluator before).
""")])
ed("docs/keywords/DSKO$.md", [("""- Main ROM: `ex_dsko` and `dsk_core` in
  [basic/str-engine.asm](../../basic/str-engine.asm) hand the statement to the
  disk ROM through the `H_DSKO` hook (error 5 when no disk ROM claims it).
- The parse, the drive check and the sector write are `hk_dsk` in the disk
  ROM, [disk/kernel.asm](../../disk/kernel.asm), which calls back into the main
  ROM to evaluate each argument (the write since 2026-10-15, the parse since
  2026-10-20; it was a sub-ROM tenant before).
""", """- Main ROM: `ex_dsko` in
  [basic/str-engine.asm](../../basic/str-engine.asm) calls the `H_DSKO` hook
  as MS-BASIC calls a statement hook (error 5 when no disk ROM claims it).
- The parse, the drive check and the sector write are `hk_dsko` in the disk
  ROM, [disk/kernel.asm](../../disk/kernel.asm). It reads `d,s` through
  MS-BASIC's published `FRMEVL` and returns through `NEWSTT`, so the same code
  serves a foreign BASIC such as the VG-8020's (since 2026-12-04; it called
  back into zerobas's own evaluator before).
""")])
ed("basic/files.asm", [("""                ; the hook cells chan_gate_bare's callers load: FIELD (LSET / RSET), GET / PUT,
                ; CALL FORMAT, and dsk_core's DSKO$ / DSKI$
                ; z80flow: targets H_FIELD H_LSET H_RSET H_DGET H_FORM H_DSKO H_DSKI""",
"""                ; the hook cells chan_gate_bare's callers load: FIELD (LSET / RSET), GET / PUT,
                ; CALL FORMAT (DSKO$ / DSKI$ call their hooks MS-BASIC's way since D-FOREIGNBASIC slice B)
                ; z80flow: targets H_FIELD H_LSET H_RSET H_DGET H_FORM"""),
 ("; disk.rom's hk_dsk instead.)", "; disk.rom's hk_dsk instead -- hk_dski / hk_dsko, on MS-BASIC's hooks, since D-FOREIGNBASIC slice B.)")])
ed("docs/concepts/disk.md", [("now [`hk_dsk`](../../disk/kernel.asm))", "now [`hk_dski` / `hk_dsko`](../../disk/kernel.asm))")])
