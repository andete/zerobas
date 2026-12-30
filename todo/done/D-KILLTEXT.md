- [x] **D-KILLTEXT — text behind `KILL` and `COPY` is an error of the statement, not of the text**
      🎚️ TIER 5 — only `RESUME` and a stray quote show it: after `KILL"A"":PRINT 1` the originals give one error more.
      🤖 **AUTONOMOUS** — ten bytes in the disk ROM.
      WHAT: six originals: with more text behind the name nothing is deleted or copied, and the statement returns; BASIC then meets the text (error 2, `RESUME`
      goes on there). Ours raises error 2 itself (`hkd_end`, called by `hk_kill` and `hk_copy` in disk/kernel-filecmd.asm).
      TO DO: there `jp nz,stmt_ret` in place of the error, behind a test that only looks; `GET`, `PUT`, `DSKO$` and `COPY` without `TO` stay as they are.
      ✅ **CLOSED 2026-12-30**: `at_end` only looks, and `KILL` and `COPY` return through `stmt_ret`. [killtext.bas](../../probes/basic/answers/killtext.bas): six originals and ours agree.
