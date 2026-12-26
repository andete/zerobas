- [ ] **D-FMBASIC — FM music in BASIC (`CALL MUSIC`, `PLAY #2`) is missing on MSX2+ and turbo R**
      🎚️ TIER 2 — a whole group of statements on two of the four generations (filed 2026-12-26).
      🤖 **AUTONOMOUS** — measuring first; Joost decides whether it is built before the release. It is smaller work than MSX-DOS 2.
      Measured 2026-12-26 (`evidence/fmbasic_probe.py`, `evidence/fmbasic_probe.out`): the FS-A1WX, FS-A1WSX and FS-A1GT take `CALL MUSIC`, and after it
        `CALL VOICE`, `PITCH`, `TEMPER`, `TRANSPOSE`, `BGM`, `PLAY`, `STOPM`, `AUDREG` and `PLAY #2`; before it they are a `Syntax error`.
        `CALL MUSIC` takes 807 bytes of BASIC's memory. Ours: `Syntax error` for all of them.
      Room: the statements belong in the music ROM (`cbios/src/fmbios.asm`), which has about 14 KB of its 16 KB free.
      To measure first: every statement's arguments and errors, `CALL VOICE COPY`, the music language of `PLAY #2`, the queue lengths, what stops the music,
        and whether an MSX1 or MSX2 with an MSX-MUSIC cartridge has the same.
      The voices of the references' ROM are never recorded here.
