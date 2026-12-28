<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no verify=no reason="AUTO is an interactive line-entry mode that only CTRL+STOP ends" -->

# `AUTO` — number the lines for you while you type

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

## Summary

`AUTO` puts the machine in line-entry mode: it prints a line number, you type the rest of the line and press RETURN, and
it prints the next number. CTRL+STOP ends it.

## Syntax

```
AUTO [<start>][,<increment>]
```

## Details

- **`AUTO`** starts at 10 and counts in tens; **`AUTO 55`** starts at 55,
  still in tens; **`AUTO 100,5`** gives 100, 105, 110, ….
- **With the comma form, an absent start is 0**: `AUTO ,7` prompts 0, then 7.
  (Bare `AUTO`'s 10 applies only when there is no argument at all. `RENUM ,,5`
  starts at 10 — the sibling verb answers the same question the other way; see
  [`RENUM`](RENUM.md).)
- **A `*` after the number warns that the line already exists**: `10*` means
  whatever you type replaces line 10. The `*` is only on the screen; the stored
  line is ordinary.
- **Pressing RETURN on an empty line stores nothing**, and the next number
  comes up anyway.
- **CTRL+STOP (or CTRL+C) leaves `AUTO`** and returns to command mode,
  without printing `Ok`: the cursor just moves to a fresh line, where the next
  command is typed.
- **`AUTO` ends the line and the program**: in `AUTO 10:B=9`, `B=9` never runs.
  It also works as a program statement.
- **A comma without an increment counts on in the last steps**: after
  `AUTO 100,5`, `AUTO 20,` gives 20, 25, 30, …. The first time there is no last
  step yet, and it is refused like an increment of 0.
- **An increment of 0 is refused**: `AUTO 10,0` is `Illegal function call`
  (error 5).
- **The number is part of the line.** Rub it out and type another, and `AUTO`
  goes on from there. Rub it out and type a command, and the command runs and
  `AUTO` ends.
- **A mistake does not end `AUTO`**: a line it cannot store, such as `A=1E99`
  (`Overflow`), gives the error and `Ok`, and the same number comes again.
- **After 65529 it stops by itself**, without `Ok`.

## Example

With `10 REM OLD` already in the program, type `AUTO 5,5`, enter two lines,
and press CTRL+STOP at the `15` prompt; then `LIST`:

```
10 REM OLD
AUTO 5,5
5 REM FIRST
10*REM SECOND
15
LIST
5 REM FIRST
10 REM SECOND
```

This example is not run by the example checker, because `AUTO` waits for
typed lines and only CTRL+STOP ends it. Every rule it shows — the start and
step, the `*` on an existing line, the replaced line, CTRL+STOP — is measured and on zerobas by `make editverb-acceptance` (the
`aut-` rows), and the three forms by `make kwsweep`. The exact screen around
the break is compared, step by step, by a typed session
(`make sessions-acceptance`, [S1_editor](../../probes/sessions/S1_editor.ses)),
which ends an `AUTO` with CTRL+C.

## Differences from the reference

None known.

## Related concepts

- [Program text](../concepts/program-text.md) — how a typed line becomes a program line
- [The screen editor](../concepts/screen-editor.md) — typing, fixing and re-entering lines

## In zerobas

- `ex_auto` in [basic/auto.asm](../../basic/auto.asm) reads the start and the step and sets `AUTFLG` ($F6AA), `AUTLIN` ($F6AB)
  and `AUTINC` ($F6AD), as MS-BASIC does. The line numbers are read by `prg_num` in
  [basic/linerange.asm](../../basic/linerange.asm), which `LIST`, `DELETE` and `RENUM` use too.
- While `AUTFLG` is set the prompt shows a number before it reads
  a line: `auto_num` in [basic/program.asm](../../basic/program.asm).

The tests are `make editverb-acceptance kwsweep kwram`.
