- [x] **D-FNAMEODD — two odd file names: `":"` without a disk, and `"A B"` with one**

  🎚️ TIER 6 — nothing real uses such a name.

  🤖 **AUTONOMOUS** — both answers are measured.

  1. Without a disk the VG-8020 takes `":"` as the cassette with no name: `OPEN ":" FOR OUTPUT AS #9` is
     error 52 and `SAVE ":"` saves. zerobas answers 56, as it does (rightly) for `":A"` and `"::"`.
  2. With a disk `OPEN "A B" FOR OUTPUT AS #9` is 52 on the CF-3300 and 56 here. On channel 1 both give 56. BASIC's own
     parse of the name allows a blank inside it, and only the disk ROM refuses it. Ours does both in one go
     (basic/fcbname-body.inc); `dev_name` in basic/program.asm is the reference's first step.

  Rows: evidence/before_error_files.rows@3934b4f4d and .out (the disk row with DISK=1).

  2026-12-26 ([`oldedges_probe.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/oldedges_probe.out)): the first one agrees now, error 52 on both; the second is left.

  2026-12-28: `"A B"` agrees too by now. A check of every character at four places in a name (1,024 names, three originals) found
  something real behind it: a `"` or a `CHR$(0)` in a name ended it here, so `KILL "A"+CHR$(34)+"B"` deleted the file `A`; the originals
  refuse the name (56). `SAVE` and `OPEN` took a `"` into the name, and character 255 was refused where the originals allow it.

      ✅ **CLOSED 2026-12-28**: all 1,024 names and 68 odd ones in `KILL`, `FILES`, `NAME`, `COPY`, `SAVE`, `BSAVE` and `OPEN` give the same as on the originals.
      The end of a name is a place in memory now, no character. The disk sweep has 34 of these statements (probes/disk/disksweep_cases.py, `sectors`).
      One difference stays: a `:` behind 129 characters or more is `File not found` on the originals, `Bad file name` here.
