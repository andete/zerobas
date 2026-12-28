- [x] **D-DOS2NAMEEND — with our MSX-DOS 2 ROM, `BASIC HELLO.BAS FOO` is `Bad file name`**

  🎚️ TIER 5 — a program name with words behind it, on a turbo R or with the MSX-DOS 2 ROM only.

  🤖 **AUTONOMOUS** — the FS-A1GT's answers are measured.

  Typed at `A>` of an MSX-DOS 1 disk. FS-A1GT: [`dosbasic_name_gt.out`](../../evidence/dosbasic_name_gt.out).

  | Typed | FS-A1GT | ours (zerobas_MSXTR_JP_DISK) |
  |---|---|---|
  | `BASIC HELLO.BAS FOO` | HELLO.BAS runs | `Bad file name` |
  | `BASIC 1234567890123456789012` | `Bad file name` | `File not found` |

  The other 13 forms are the same. To measure first: `RUN"HELLO.BAS FOO` typed in BASIC, on both, for it is probably the name's reading in the
  MSX-DOS 2 ROM's Disk BASIC and not the hand-over.

      ✅ **CLOSED 2026-12-28**: the MSX-DOS 2 ROM's Disk BASIC reads a name as 8 and 3 places now: a blank behind a full extension ends it, a name that is too
        long is `Bad file name`. 238 names and statements are as on both turbo Rs ([dos2names_probe.out](../../evidence/dos2names_probe.out)).
