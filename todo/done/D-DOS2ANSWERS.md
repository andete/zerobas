- [x] **D-DOS2ANSWERS — MSX-DOS 2: 13 programs of our answers folder that kernel 2.20 answers otherwise**
      🎚️ TIER 4 — reason: ordinary statements (LFILES, BLOAD, OPEN, GET, INPUT$, APPEND) under MSX-DOS 2.
      🤖 **AUTONOMOUS** — each one: find the difference, see whether it is documented, fix ours or write it down; then take it out of `LEFT_DOS2`.
      Found by running all programs of [answers](../../probes/basic/answers.py) with the MSX-DOS 2 kernel (`--dos2`): farrecord, file_fractions, file_position, fileblock, filebuf, filesedges, kanjifcb,
      kanjitable, killtext, lfilesrow, open_length, record_fraction, renamedevice. The MSX2+ and turbo R were not tried.
      ✅ **CLOSED 2026-12-31**: seven of the 13 answer as kernel 2.20 now. Found and repaired on the way: after `LFILES` the next `PRINT` went to the printer; `BSAVE "A.BIN",R,S` with variables whose
        names begin with R or S was a `Syntax error`; record numbers with a fraction above 32767; `PUT` of a record past the disk's end; `OPEN "CRT:" ... LEN=`; text behind the name of `KILL` and `COPY`. The
        other six (farrecord, file_position, fileblock, filebuf, kanjifcb, kanjitable) are described in [disk-basic.md](../../disk2/docs/disk-basic.md): only a `PEEK` into a file's block, a record
        past 1 GB or a table filled by hand shows them. The MSX2+ and turbo R were not tried.
