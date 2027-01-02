<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `DIRIO` (BDOS $06) — direct console output (and input)

> **Spec:** FINAL
> Input (E = $FF) has no page section yet.

## Summary

With E ≠ $FF, `DIRIO` writes E to the screen directly: no TAB expansion and no column count.
zerobas does the same.

## The specification — output

Read [CONOUT.md](CONOUT.md) first. The
evidence tags and units are the same:
- **[XM n]**: the matrix, [`evidence/XM_table.out`](../../evidence/XM_table.out); DIRIO is
  mode 1, cases 256–510 (511 is the skipped $FF; its A is the probe's own).
- **[L n]**: [`evidence/XL_table.out`](../../evidence/XL_table.out).
- **[A]**: not measured.

In: C = $06, E = the byte (any value but $FF; $FF is DIRIO's INPUT, a separate spec).

- **The logical column ($F237) is left as it was, for every byte value 0–254**, from the desynced
  start: the count stays at 3 [XM 256–510]. With the cell set to 5, a DIRIO TAB leaves it at 5
  [XM 1283]. **[A]** "Never written" versus "saved and restored inside the call".
- **A TAB moves the cursor to the screen's own next tab stop, not to the count's.** From CSRX 21 it
  ends at 25 [XM 265]; from CSRX 8 at 9, with the count at 36 [L 152].
- **[A]** Whether CHPUT receives the 9 itself, or the BDOS writes spaces counted from the cursor.
  Both give these cursors. Separating it needs an H.CHPU trace or a TAB sent as an `ESC Y`
  parameter: see [CHPUT](../bios/CHPUT.md).
- **[A]** Every other byte reaching CHPUT unchanged: as CONOUT §2.
- **A on return = E for every byte, TAB included** (A = 9 after a TAB) [XM 256–510, 1283]. CONOUT
  returns 0 after a TAB.
- Open:
  - **[A]** The other registers and the flags.
  - **[A]** Whether DIRIO-out skips the console checks (Ctrl-S / Ctrl-C / Ctrl-P / STOP) that CONOUT makes (CONOUT §3). zerobas skips them.

zerobas does the same in all of these (`conout_dirio_out` in disk/runtime.asm).
