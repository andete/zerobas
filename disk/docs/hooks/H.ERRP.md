<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.ERRP ($FEFD) — print an error

Lets the disk ROM print the text of its own error codes.

**Called by:** MS-BASIC; MS-BASIC, before it prints any error message, with E = the code.

## Behaviour

Codes 60 to 71 are the disk ROM's; BASIC has no text for them and would print "Unprintable error". For one
of its codes the handler puts the text at `$F605`, in the end of BASIC's line buffer, with a zero before and
behind it. It returns with **E = 1** and HL at the first of these zeros (`$F604`). BASIC takes that for a list of texts,
finds the first one in it and prints it, with "in 10" behind it when the error came from a program. So
H.ERRF sees a disk error's text as any other. For
any other code the handler returns with E and HL untouched. E = 0 hangs the VG-8020 after the text.

| Code | Text |
|---|---|
| 60 | Bad FAT |
| 61 | Bad file mode |
| 62 | Bad drive name |
| 63 | Bad sector number |
| 64 | File still open |
| 65 | File already exists |
| 66 | Disk full |
| 67 | Too many files |
| 68 | Disk write protected |
| 69 | Disk I/O error |
| 70 | Disk offline |
| 71 | Rename across disk |

## Errors

None.

## Our implementation

`hk_errp` in [disk/kernel-errtext.asm](../../kernel-errtext.asm).

## Differences from the reference

None found.

## Evidence

[The texts on the VG-8020](https://github.com/andete/zerobas/blob/cf7944b0b44b/scratchpad/AE_errtexts_vg.out) · [the exit registers](https://github.com/andete/zerobas/blob/f222c7872a58/scratchpad/AE_fberr2_variants.out), [the hang with E = 0](https://github.com/andete/zerobas/blob/f222c7872a58/scratchpad/AE_fberr2_bisect.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
