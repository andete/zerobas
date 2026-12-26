- [ ] **D-FNAMEODD — two odd file names: `":"` without a disk, and `"A B"` with one**

  🎚️ TIER 6 — nothing real uses such a name.

  🤖 **AUTONOMOUS** — both answers are measured.

  1. Without a disk the VG-8020 takes `":"` as the cassette with no name: `OPEN ":" FOR OUTPUT AS #9` is
     error 52 and `SAVE ":"` saves. zerobas answers 56, as it does (rightly) for `":A"` and `"::"`.
  2. With a disk `OPEN "A B" FOR OUTPUT AS #9` is 52 on the CF-3300 and 56 here. On channel 1 both give 56. BASIC's own
     parse of the name allows a blank inside it, and only the disk ROM refuses it. Ours does both in one go
     (basic/fcbname-body.inc); `dev_name` in basic/program.asm is the reference's first step.

  Rows: evidence/before_error_files.rows and .out (the disk row with DISK=1).

  2026-12-26 ([`oldedges_probe.out`](../../evidence/oldedges_probe.out)): the first one agrees now, error 52 on both; the second is left.
