- [x] **D-DOS2NAMEEND — with our MSX-DOS 2 ROM, `BASIC HELLO.BAS FOO` is `Bad file name`**

  🎚️ TIER 5 — a program name with words behind it, on a turbo R or with the MSX-DOS 2 ROM only.

  🤖 **AUTONOMOUS** — the FS-A1GT's answers are measured.

  Typed at `A>` of an MSX-DOS 1 disk. FS-A1GT: [`dosbasic_name_gt.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/dosbasic_name_gt.out).

  | Typed | FS-A1GT | ours (zerobas_MSXTR_JP_DISK) |
  |---|---|---|
  | `BASIC HELLO.BAS FOO` | HELLO.BAS runs | `Bad file name` |
  | `BASIC 1234567890123456789012` | `Bad file name` | `File not found` |

  The other 13 forms are the same. To measure first: `RUN"HELLO.BAS FOO` typed in BASIC, on both, for it is probably the name's reading in the
  MSX-DOS 2 ROM's Disk BASIC and not the hand-over.

      ✅ **CLOSED 2026-12-28**: the MSX-DOS 2 ROM's Disk BASIC reads a name as 8 and 3 places. What may follow a full extension differs: the turbo R lets a
        blank end the name and refuses more letters, kernel 2.20 cuts letters off and refuses the blank. Ours does as the machine's own. 238 names and
        statements are the same on both ([turbo R](../../evidence/dos2names_probe.out), [2.20](../../evidence/dos2names_220.out)).
