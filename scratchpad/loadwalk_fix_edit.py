import sys
E = {
 "Makefile": [
  ("              basic/sv-diskwr.inc basic/sv-savdisk.inc basic/sv-bsvdisk.inc \\\n              basic/tokpay-body.inc\n",
   "              basic/sv-diskwr.inc basic/sv-savdisk.inc basic/sv-bsvdisk.inc\n"),
  ("sub2/scrstmt.asm sub2/pgmedit.asm sub/beep.asm sub/paintbios.asm \\\n",
   "sub2/scrstmt.asm sub2/pgmedit.asm sub/beep.asm sub/paintbios.asm sub/loadwalk.asm \\\n")],
 "basic/cload.asm": [
  ("; load_commit_prog (below, shared with the disk LOAD as dpl_done), dpl_dio /",
   "; load_commit_prog (below, shared with the disk LOAD through dpl_walk), dpl_dio /"),
  ("; (LOAD \"file\") reaches it as `dpl_done`, which is an ALIAS of this label and not\n; a second copy -- its whole body was these ten instructions, byte for byte.\n",
   "; (LOAD \"file\") falls into it from dpl_walk (the alias `dpl_done` it used until\n; 2026-12-04 was one name for this label, never a second copy).\n"),
  ("; What stays: dpl_done (the shared commit), dpl_err, dpl_oom and ascii_load --",
   "; What stays: the shared commit (load_commit_prog, via dpl_walk), dpl_err, dpl_oom and ascii_load --"),
  ("""; dpl_done — program fully read; no Close, the read side has no dirty state.
; D-NGRAM12: an ALIAS, not a second copy. This body WAS ten instructions
; byte-identical to do_tape_prog's completion tail; they are one routine now,
; `load_commit_prog`, which carries the comment. The NAME and its call site
; survive so the disk face still reads as its own.
dpl_done        equ     load_commit_prog
""", """; (dpl_done, D-NGRAM12's alias of load_commit_prog, went with its last reference: the disk
; LOAD reaches the commit through dpl_walk since D-FOREIGNBASIC step 3, 2026-12-04.)
""")],
 "sub2/tapeprog.asm": [("; load_commit_prog, shared with the disk LOAD (dpl_done). CF clear.",
                        "; load_commit_prog, shared with the disk LOAD (dpl_walk). CF clear.")],
}
for f, pairs in E.items():
    s = open(f).read()
    for a, b in pairs:
        if s.count(a) != 1: sys.exit(f"REFUSE {f}: x{s.count(a)} {a[:60]!r}")
        s = s.replace(a, b)
    open(f, "w").write(s); print("edited", f)
