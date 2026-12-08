- [x] **D-ASMWARN — A clean build prints about 1,060 assembler warnings; a real one drowns**
      🎚️ OTHER — efficiency: D-TIGHTEN rank 7. The first step is correctness, not noise: do it whenever.
      🤖 **AUTONOMOUS** — filed on Joost's go-ahead, 2026-12-05.
      On 2026-12-05 (recount, don't quote): 1,054 "Var X is never used", 4 "looks like a non existent
      instruction", 3 "Switching to 3 pass mode". Plan: (1) read the four instruction warnings -- each is either
      a bug or a construct to rewrite; (2) unused labels: delete the dead ones, keep entry points and pins the
      dead-code check knows about; (3) end state: a clean build prints no warning, and a check keeps it so.
      Step 1 done 2026-12-08: the four "non existent instruction" warnings were two lines in basic/float-arith.asm,
      `add a,(low DIVREM) - (low DIVPAD)`: pasmo reads the leading parenthesis as a memory operand and warns, but
      assembles the immediate. Rewritten as `add a,0 + (...)`; every built image byte-identical. The three
      "3 pass mode" warnings are forward references in equates (basic/sysvars.inc, disk/equates.inc,
      sub/equates.inc), noise, left for the end-state step.
      ✅ **DONE 2026-12-08:** a clean build prints no warning, and `make asm-warn-check` (a STATIC unit) keeps it
      so. The build writes each image's pasmo output to build/<image>.asmlog and prints only warnings that
      [tools/asm-warn-allow.txt](../../tools/asm-warn-allow.txt) does not accept; the check is red on a new
      warning or an entry that no longer warns (mutation-checked: a planted unused equate goes red). Step 2
      deleted nothing: of the ~1,040 unused names, ~720 are the work-area map, the rest interface constants
      (enum members, struct offsets, BIOS entries, a build switch) and labels naming fall-through points or
      pins; none is unreachable code (make deadcode). The unused names of the generated import tables are
      accepted by file. A warning the item did not count, `Var S14GA_... is never defined`, came from a
      sysvars.inc guard evaluated while BUFTX was still a forward reference: LINEBUF, BUFTX, WSTX,
      DISKOP_STATUS, CAS_WANT and TKDCOUNT now sit above their first use, and the warning is gone (shipped
      images byte-identical; basic-full.bin starts 8 bytes later, which split_islands pads). Main still
      needs 3 passes for the label aliases in basic/aliases-early.inc, which must stay above every use.
