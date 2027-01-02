<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no answers="PRINT 1/0|PRINT ERR;ERL" -->

# Errors — codes, messages and `ON ERROR`

> **Compared with the real machines:** every error code and message is the same, letter for letter, and so are
> trapping, `ERR`, `ERL`, `RESUME` and the hook `H.ERRO`.

## Summary

Every error in MSX BASIC has a **number**, its code, and a **message**. When a
running program hits an error it stops and prints the message followed by
` in ` and the line number — `Division by zero in 20` — and returns to the
prompt. Typed at the prompt, the same error prints just the message.

A program can catch errors instead: `ON ERROR GOTO <line>` names a handler,
which reads the code in `ERR` and the line in `ERL` and leaves with `RESUME`.
`ERROR n` raises error `n` on purpose. zerobas uses the same codes, text and
trapping rules as the Philips VG-8020; on the disk build, the disk codes are
the National CF-3300's.

## How it works

### What an untrapped error does

The message starts on a fresh line and, in a program, ends with ` in <line>`,
the line of the failing statement. A graphics screen is left for the text
screen first, as `STOP` does. The machine beeps: a `CHR$(7)` is part of the message, in
front of it on the VG-8020 and behind it, before ` in <line>`, on three MSX2 and
later machines ([`errbeep_probe.out`](../../evidence/errbeep_probe.out)). The beep also silences music still playing (a
*trapped* error does not beep and leaves it playing); [`CONT`](../keywords/CONT.md) retries the failing
statement; and `LIST .` lists the failing line.

### The codes

Codes 1 to 25 belong to BASIC itself. zerobas prints the same texts as the original machines, capitals included.

| code | message | code | message |
|---:|---|---:|---|
| 1 | `NEXT without FOR` | 14 | `Out of string space` |
| 2 | `Syntax error` | 15 | `String too long` |
| 3 | `RETURN without GOSUB` | 16 | `String formula too complex` |
| 4 | `Out of DATA` | 17 | `Can't CONTINUE` |
| 5 | `Illegal function call` | 18 | `Undefined user function` |
| 6 | `Overflow` | 19 | `Device I/O error` |
| 7 | `Out of memory` | 20 | `Verify error` |
| 8 | `Undefined line number` | 21 | `No RESUME` |
| 9 | `Subscript out of range` | 22 | `RESUME without error` |
| 10 | `Redimensioned array` | 23 | `Unprintable error` |
| 11 | `Division by zero` | 24 | `Missing operand` |
| 12 | `Illegal direct` | 25 | `Line buffer overflow` |
| 13 | `Type mismatch` | | |

Codes 26 to 49 have no text of their own and print `Unprintable error`. From 50 up are the file and disk codes:

| code | message | code | message |
|---:|---|---:|---|
| 50 | `FIELD overflow` | 60 | `Bad FAT` |
| 51 | `Internal error` | 61 | `Bad file mode` |
| 52 | `Bad file number` | 62 | `Bad drive name` |
| 53 | `File not found` | 63 | `Bad sector number` |
| 54 | `File already open` | 64 | `File still open` |
| 55 | `Input past end` | 65 | `File already exists` |
| 56 | `Bad file name` | 66 | `Disk full` |
| 57 | `Direct statement in file` | 68 | `Disk write protected` |
| 58 | `Sequential I/O only` | 69 | `Disk I/O error` |
| 59 | `File not OPEN` | 70 | `Disk offline` |

The disk ROM also has 67 `Too many files` and 71 `Rename across disk`. The texts of 60 to 71 are in the disk ROM: without one, these codes
print `Unprintable error` ([VG-8020](../../evidence/AE_errtexts_vg.out), [zerobas](../../evidence/AE_errtexts_zb.out)). 50 to 59 print on every machine.

An MSX2 without a disk ROM has texts for six of these codes, because its [RAM disk](ram-disk.md) uses them: 61, 64, 65 and 67 as above, 66
`RAM disk full` and 70 `RAM disk offline`. The turbo R's disk ROM goes on after 71: 72 `File write protected`, 73 `Directory already exists`,
74 `Directory not found`, 75 `RAM disk already exists` ([readings](../../evidence/ramdiskplace_probe.out)).

**The `Unprintable error` rule.** `ERROR n` accepts any code from 1 to 255
(`ERROR 0` and `ERROR 256` are error 5). A code with no message of its own
still sets `ERR` to `n` and prints `Unprintable error`, which is also the
literal text of code 23.

### `ERR` and `ERL`

- **`ERR` is the code of the last error, `ERL` its line.** Both are 0 on a
  machine that has had no error yet, and both survive the program stopping, so
  `PRINT ERR;ERL` at the prompt shows what went wrong.
- **An error with no line** — typed at the prompt, or a line the editor refuses
  as you type it (`70 X=1E99` is `Overflow`, `70000 X=1` is `Syntax error`) —
  sets `ERL` to 65535.
- **`RESUME` sets `ERR` back to 0 and leaves `ERL` alone.**
- **In memory** they are `ERRFLG` (`&HF414`) and `ERRLIN` (`&HF6B3`).

### `ON ERROR GOTO`, `RESUME` and `ERROR`

`ON ERROR GOTO 0` disarms the handler; inside an active handler it also hands
the error back, and BASIC stops with the original message and line. `RESUME`
retries the failing statement, `RESUME NEXT` continues after it, `RESUME
<line>` jumps; a handler that runs off the end of the program is `No RESUME`
(21). `RUN`, `NEW`, `CLEAR`, `MAXFILES` and editing a line disarm the handler.
The full rules are on the [`RESUME`](../keywords/RESUME.md) page.

### Which errors can be trapped

In every case measured, an error raised by a running program goes to an armed
handler — syntax, file and disk errors included. There are some exceptions: an
error inside the handler, before its `RESUME`, stops the program with that
second message; `ON ERROR GOTO A` (no line number) is a `Syntax error` the current handler does not catch; nor does it get the `RESUME without error` of a `RESUME`
outside a handler, or the `Undefined line number` of a `RUN` to a line that is not there, which has reset everything by then.
A `LOAD` or `MERGE` that has begun with the program's text doesn't report to a handler either: `Direct statement in file`, a wrong number in the text, or the tape stopped behind `Found:`. A handler armed by a program also catches an error typed at the prompt after the program
stopped; `ERL` is then 65535.

### Errors at the prompt

A typed statement that fails prints the bare message and sets `ERL` to
65535. `Break` (from Ctrl-STOP or `STOP`), `?Redo from start` and
`?Extra ignored` are messages without an error code.

### The first fault in a statement is the one reported

When one statement goes wrong in two ways, you get the first:
`FOR I=0*(1/0) STEP 2` is `Division by zero`, not `Syntax error`, and
`SCREEN 0*(1/0)` is `Division by zero` without changing the mode. Nothing after the first fault runs: in
`A=1/0+USR(0)` the machine code is not called.

## Example

```
10 ON ERROR GOTO 90
20 A=1/0
30 ERROR 200
40 PRINT "ERR";ERR;"ERL";ERL
50 ON ERROR GOTO 0:X=SQR(-1)
90 PRINT "Error";ERR;"in";ERL
100 RESUME NEXT
RUN
Error 11 in 20
Error 200 in 30
ERR 0 ERL 30
Illegal function call in 50
PRINT 1/0
Division by zero
PRINT ERR;ERL
 11  65535
```

Code 200 has no message but `ERR` still reads 200; line 40 shows `RESUME`
clearing `ERR` and keeping `ERL`; line 50 disarms the handler, so its error
stops the program. The last two commands are typed at the prompt.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_errors.out)).

## Differences from the reference

None known. The messages of the disk errors, 60 and up, are there only with a disk ROM; without one they are `Unprintable error`,
as on the VG-8020 ([`freemem_probe.out`](../../evidence/freemem_probe.out)).

## For machine code

Every error goes through `raise_error` in [basic/interp.asm](../../basic/interp.asm), and the texts are in [basic/errtext.asm](../../basic/errtext.asm). Three hooks let
machine code take part, on the originals and on zerobas:

| Hook | Called | It can change |
|---|---|---|
| `H.ERRO` (`$FFB1`) | once for every error, trapped or not, with the code in E | the code, by leaving another one in E |
| `H.ERRP` (`$FEFD`) | before the text is looked up, with the code in E and HL in front of the list of texts | both, so that another list is used. The disk ROM adds its texts here |
| `H.ERRF` (`$FF02`) | before the text is printed, also for `Break`, with HL at the text | the text, by leaving another address in HL |

After an error or a break in a graphics screen, all three hooks still find that screen. The text screen comes back behind `H.ERRF`, just before the text
([measured](../../evidence/errmode_probe.out) on six originals).

([Measured](../../evidence/errtext_probe.out) on the VG-8020 and the NMS 8250.) The tests are `make error-acceptance error-trap-acceptance onerr0-acceptance msgexact-gate
stmtpend-acceptance`.

## Related pages

- Keywords: [`ERROR`](../keywords/ERROR.md), [`ERR`](../keywords/ERR.md),
  [`ERL`](../keywords/ERL.md), [`RESUME`](../keywords/RESUME.md) (with
  `ON ERROR GOTO`), [`ON`](../keywords/ON.md), [`STOP`](../keywords/STOP.md),
  [`CONT`](../keywords/CONT.md).
- Concepts: [interrupts-and-traps.md](interrupts-and-traps.md),
  [screen-editor.md](screen-editor.md), [files-and-devices.md](files-and-devices.md),
  [disk.md](disk.md), [program-text.md](program-text.md).
