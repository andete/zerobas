- [ ] **D-DOCFMBIOS — The FM BIOS's calls for machine code are on no page**
      🎚️ TIER 5 — a machine-code program that plays FM music needs them.
      🤖 **AUTONOMOUS** — text only. The music ROM has the seven calls of MSX-MUSIC (`WRTOPL`, `INIOPL`, `MSTART`, `MSTOP`, `RDDATA`, `OPLDRV`, `TSTBGM`) from `$4110`; [fm-music.md](../../docs/concepts/fm-music.md) has only the BASIC side.
      Wanted: how a program finds the ROM, the work area it gives, each call's registers and the form of the music data, from the MSX Datapack and [fmbios.asm](../../cbios/src/fmbios.asm).
