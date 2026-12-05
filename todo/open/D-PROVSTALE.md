- [ ] **D-PROVSTALE — PROVENANCE LINES WHOSE FACTUAL PART IS NOW FALSE**
      🎚️ OTHER — the documentation deliverable; these sit on the clean-room line, so no draft edits them unasked.
      🙋 **NEEDS-JOOST** — may a provenance line's stale FACT be corrected (keeping its source statement word for
      word), or do these stay as written?
      📏 FOUND 2026-12-05 by the D-HEADERS review:
        * `basic/cload.asm`: says the tape filename is accepted and ignored; the code matches names now.
        * `basic/field.asm`: calls the side-table layout own design; that table (FLD_TAB) is gone.
        * `basic/format.asm`: its clean-room paragraph describes boot-code and OEM-name code no longer in the file.
        * `basic/input.asm`: says the re-prompt wording is lowercase, not "?Redo"; the code prints `?Redo` and
          `?Extra ignored`.
        * `basic/subromcall.asm` and `sub/sub.asm`: cite the "CD" sub-ROM signature; this sub-ROM's is "ZB" (the MSX2
          convention they name is still true in itself).
        * `basic/vars.asm`: still says "a named 16-bit cell".
        * `basic/aliases-early.inc`: says fifteen equ lines; there are 18.
        * `sub/fatprim.asm`: fixed already (the bodies it "copies" are past tense now); `tape/tape.asm`: two dead
          paths fixed (cas_decode.py, clean-room-policy.md), wording kept.
