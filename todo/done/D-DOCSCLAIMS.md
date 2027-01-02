- [x] **D-DOCSCLAIMS — Check what the live pages say about differences against what the originals do now**
      🎚️ OTHER — a wrong statement misleads a reader.
      🤖 **AUTONOMOUS** — the originals settle it.
      Two pages said that the CF-3300 starts BASIC again at `CALL SYSTEM` when the system disk was put in later; the recording of six originals said otherwise, as ours does. 130 live pages state a difference.
      Those that are a rule of a spec page are tested. To do: run the others, those a user can see in BASIC or MSX-DOS, on the original they name and on ours; correct the pages; take old "before the fix" text out
      (`docs/bdos/CONOUT.md` has some).
      ✅ **CLOSED 2027-01-02**: of the claims that typed lines can show about forty were run again on the original they name. Gone, because both do the same: `CALL SYSTEM` after a disk swap, `PRINT #` without a disk, `END`
      after a failed `PUT`, `MKILL` with an unknown drive, two mistakes at once in `VDP(`/`BASE(`/`COLOR SPRITE(`, the Japanese question for the date, `PLAY` after an error. Made precise: `RENUM`'s two numbers, `CALL SYSTEM`
      without `MSXDOS.SYS`, `PUT SPRITE` on planes 29 to 31. Twenty-one cases are now in [knowndiff_probe.py](../../probes/basic/knowndiff_probe.py) (`knowndiff-acceptance`), which names the case when a repair changes ours.
      Not run again, each has a recording of its own from December: the tape page, the sound and kanji pages, inserting in the screen editor, `INPUT #` after the disk was out, and what only machine code can see.
