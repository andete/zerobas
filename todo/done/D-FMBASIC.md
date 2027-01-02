- [x] **D-FMBASIC — FM music in BASIC (`CALL MUSIC`, `PLAY #2`) is missing on MSX2+ and turbo R**
      🎚️ TIER 2 — a whole group of statements on two of the four generations (filed 2026-12-26).
      🤖 **AUTONOMOUS** — measuring first; Joost decides whether it is built before the release. It is smaller work than MSX-DOS 2.
      Measured 2026-12-26 (`evidence/fmbasic_probe.py@75c35e018`, `evidence/fmbasic_probe.out@a5bdd1314`): the FS-A1WX, FS-A1WSX and FS-A1GT take `CALL MUSIC`, and after it
        `CALL VOICE`, `PITCH`, `TEMPER`, `TRANSPOSE`, `BGM`, `PLAY`, `STOPM`, `AUDREG` and `PLAY #2`; before it they are a `Syntax error`.
        `CALL MUSIC` takes 807 bytes of BASIC's memory. Ours: `Syntax error` for all of them.
      Room: the statements belong in the music ROM (`cbios/src/fmbios.asm`), which has about 14 KB of its 16 KB free.
      Measured too ([`fmstmt_probe.out`](../../evidence/fmstmt_probe.out), 377 cases on the FS-A1WSX, FS-A1GT, and the VG-8020 and NMS 8250 with an
        MSX-MUSIC cartridge): every statement's arguments and errors, `CALL VOICE COPY`, the music language of each kind of voice, which string plays what.
        An MSX1 or MSX2 with the cartridge answers as the FS-A1WSX, but for a few that depend on the moment: one implementation in the music ROM can serve
        all generations. `CALL MUSIC` clears the variables, the GOSUB and FOR frames, and lowers HIMEM by 807 bytes. The FS-A1GT takes a length of 65.
      The sound ([`fmsound_probe.out`](../../evidence/fmsound_probe.out), every write to the chip for 35 short tunes): a player on the interrupt. A note is five
        writes (key off, pitch, key off, volume, key on), at the tick its length says; the tempo is corrected for 50 Hz. Volume 0-15 is the chip's 7-0, a sharp
        or flat is a row of 12 pitches, PITCH, TRANSPOSE and TEMPER change that row. 15 voices are the chip's own, the others load its free voice.
      The price: about 2 to 2.5 KB (an estimate) in the music ROM, which has 14 KB free: the statements, the music language, the player. Our 64 voices, a player for tunes in the
        FM BIOS's form and the turbo R's statements are there to build on. The main ROM needs nothing if `PLAY #` can come in through H.PLAY ($FFC5), which it calls now.
      To measure still: the queue lengths, CTRL-STOP and an error while it plays, and PLAY and PLAY #2 at once.
      Built 2026-12-26, as Joost decided for this release: [the page](../../docs/concepts/fm-music.md), `make fmmusic-acceptance`.
      The voices of the references' ROM are never recorded here.
