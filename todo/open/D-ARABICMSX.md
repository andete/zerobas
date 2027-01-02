- [ ] **D-ARABICMSX — Arabic MSX machines: the rest of the statements, the printer and the cartridge entries**
      🎚️ TIER 4 — wanted by Joost after the release.
      🙋 **NEEDS-JOOST** — the base and the typing are built; whether to build the rest is his choice.
      The page: [Arabic MSX machines](../../docs/concepts/arabic-msx.md). Measured: [the statements, keys and codes](../../evidence/arabicmsx_probe.out), [text and the editor](../../evidence/arabictext_probe.out).
      Joost approved on 2026-12-31: steps 1 and 2 for MSX1 and MSX2; the Arabic ROM in slot 0-1; the published flags for its state, and only cells the originals use themselves; the four sources in
        [allowed-sources.md](../../docs/allowed-sources.md).
      Built: [arabic.asm](../../cbios/src/arabic.asm), about 10 of its 16 KB used, and the machines `zerobas_MSX1_AR` and `zerobas_MSX2_AR`, each also with `_DISK`.
        `python3 probes/bios/arabictext_probe.py --check` compares them with the originals; no CI target runs it yet.
      Not built:
      - Step 3: `CALL GPRINT`, Arabic on the printer, `ASTR`, `ESTR`, `PRESORT`, `PRESEND`, `COMPRESS`, and `HCOPY`, `CHCOPY`, `SPAINT`.
      - Step 4: the entries `$4010` to `$401F`, for the few cartridges that call them. `$4010`, `$4016` and `$4019` are clear enough, and `$401F` as the Bawareth has it; `$4013` and `$401C` are not.
      Not measured: what `H.KEYC` gives on an original. Hooks were outside the rules of the work; ours follows its published description.
      The nine Arabic machines of openMSX all start here. The AX200 and the AX230 start in their menu and were not compared.
      Clean-room traps:
      - These machines send Arabic letters to the printer as pictures. Never show raw printer data of an original; the probe names only its kind. The same holds for `CALL HCOPY`, `CHCOPY` and `SPAINT`.
      - The entries: Joost allowed calling them on an original, registers only (2026-12-31): one value in, and only the registers looked at after the return. He also allowed looking at the bytes `$401C` and `$401F`
        send to the printer. The screen after such a call is not allowed.
