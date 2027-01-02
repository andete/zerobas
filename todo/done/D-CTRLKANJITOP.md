- [x] **D-CTRLKANJITOP — CTRL at power-on, `CALL KANJI`, `CALL SYSTEM`: 768 bytes less for a program**
      🎚️ TIER 5 — everything works; only the size differs, after a rare start.
      🤖 **AUTONOMOUS** —
      The word at `$0006` is `$D606` on the FS-A1WX and FS-A1WSX, `$D306` on our MSX2+ and turbo R ([dosmem_probe.out](../../evidence/dosmem_probe.out)). The originals take the lower of the reserved top (`$F349`) and its value without CTRL; `dos_top` in disk/kernel-hooks.asm takes `$600` off.
      Taking the lower one there is as short, but then the block of `install_bridges` comes to lie on BASIC's stack, which `CALL SYSTEM` still uses (it was tried: MSX-DOS doesn't start). The stack has to go elsewhere first in `hsy_end`, as INIT does: about 11 bytes.
      ✅ **CLOSED 2027-01-02**: `dos_top` takes `$DF93` when CTRL has the top higher, and `CALL SYSTEM` first moves the stack out of the way ([dosmem_probe.out](../../evidence/dosmem_probe.out)).
