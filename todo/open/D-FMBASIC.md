- [ ] **D-FMBASIC — FM music in BASIC (`CALL MUSIC`, `PLAY #2`) is missing on MSX2+ and turbo R**
      🎚️ TIER 2 — a whole group of statements on two of the four generations (filed 2026-12-26).
      🤖 **AUTONOMOUS** — measuring first; Joost decides whether it is built before the release. It is smaller work than MSX-DOS 2.
      Measured 2026-12-26 (`evidence/fmbasic_probe.py`, `evidence/fmbasic_probe.out`): the FS-A1WX, FS-A1WSX and FS-A1GT take `CALL MUSIC`, and after it
        `CALL VOICE`, `PITCH`, `TEMPER`, `TRANSPOSE`, `BGM`, `PLAY`, `STOPM`, `AUDREG` and `PLAY #2`; before it they are a `Syntax error`.
        `CALL MUSIC` takes 807 bytes of BASIC's memory. Ours: `Syntax error` for all of them.
      Room: the statements belong in the music ROM (`cbios/src/fmbios.asm`), which has about 14 KB of its 16 KB free.
      Measured too ([`fmstmt_probe.out`](../../evidence/fmstmt_probe.out), 377 cases on the FS-A1WSX, FS-A1GT, and the VG-8020 and NMS 8250 with an
        MSX-MUSIC cartridge): every statement's arguments and errors, `CALL VOICE COPY`, the music language of each kind of voice, which string plays what.
        An MSX1 or MSX2 with the cartridge answers as the FS-A1WSX, but for a few that depend on the moment: one implementation in the music ROM can serve
        all generations. `CALL MUSIC` clears the variables, the GOSUB and FOR frames, and lowers HIMEM by 807 bytes. The FS-A1GT takes a length of 65.
      To measure still: what sounds (the chip's registers over time for a tune), the queue lengths, what stops the music, and two statements at once.
      The voices of the references' ROM are never recorded here.
