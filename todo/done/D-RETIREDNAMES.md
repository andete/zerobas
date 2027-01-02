- [x] **D-RETIREDNAMES — comments and tools still name two retired things: `sub2` and the `H_ZKEY` hook**
      (Found 2026-12-08 by D-DOCSREF slice 6.)
      🎚️ OTHER — comment and tool-model drift; no ROM byte.
      📏 The second sub ROM (`sub2`, slot 3-3) is retired, yet about 25 comments in basic/, sub/ and disk/
        still say "sub2's scr_key", "zerobas-sub2 page 0", "nested under sub2's CALSLT frame" for code that
        now lives in the one sub ROM (`git grep -n sub2 -- '*.asm' '*.inc'`). The `$FFCF` `H_ZKEY` hook and
        `zkey_hook` are gone, yet tools/z80flow (program_zerobas.py, run_zerobas.py), tools/check_dead_code.py
        and tools/check_tenant_closure.py still model or explain it.
      ➡️ Reword each `sub2` comment to "the sub ROM" (check each site: some describe history, and
        docs/archive/spec-sub2-p0cb.md is a spec name, not a ROM). Drop the z80flow `H_ZKEY` far-call (it is inert:
        guarded by `"zkey_hook" in byname`) and the two docstring examples, after showing each tool's output
        unchanged. ROMs byte-identical.
      🤖 **AUTONOMOUS** — comments and tool models only; the ROMs must stay byte-identical.
      ✅ **DONE 2026-12-12:** every `sub2` naming the ROM now says "the sub ROM" (basic/aliases-early.inc, files.asm,
        interp.asm, program.asm, save.asm, screen.asm, trapstmt.asm, sub/loadsave.asm); docs/archive/spec-sub2-p0cb.md stays a
        file name. H_ZKEY / zkey_hook: the z80flow far-call and its Opaque dropped (program_zerobas.py), the hook-policy
        sentence (run_zerobas.py), and the examples in check_dead_code.py, check_tenant_closure.py and carve_scout.py.
        Shown unchanged: tenant closure and dead-code reports identical; z80flow's report.json identical, report.md
        differs only in the policy sentence. All seven build/*.rom byte-identical.
