<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no answers="PRINT 1/0|PRINT ERR;ERL" -->

# Errors — codes, messages and `ON ERROR`

> **Status (2026-10-27):** every error code and every message is the
> reference's, letter for letter, and trapping, `ERR`, `ERL`, `RESUME` and the
> error hook `H.ERRO` match the VG-8020 in every case measured. Open: a few rare
> failure paths still print zerobas's own `load error` instead of raising a
> trappable code (D-LOADERRRET, TIER 3).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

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

The messages below were read off both reference machines by raising each code
with `ERROR n`; zerobas prints the same text, capitals included
([msgexact-msx1-characterization.md](../msgexact-msx1-characterization.md)).
Codes 1 to 25 belong to BASIC itself and read the same on both machines:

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

Code 26 has no message on either machine; zerobas prints `Unprintable error`
for everything from 26 to 49. From 50 up are the file and disk codes, and the
measurement corrected an assumption: the diskless VG-8020 prints 50 to 59
itself, so only 60 and up belong to the disk ROM.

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

50–59 print the same on both machines. 60–71 belong to the disk ROM: a
VG-8020 with no disk interface prints `Unprintable error` for every one of
them, and with a disk interface (a Philips NMS 1200) all twelve print -- the
ones above, plus 67 `Too many files` and 71 `Rename across disk`
([readings](../../evidence/AE_errtexts_vg.out)). zerobas's disk ROM prints
all twelve since 2026-12-03, under zerobas's BASIC and under a foreign one;
the diskless zerobas build prints `Unprintable error` for them, as the
diskless VG-8020 does ([readings](../../evidence/AE_errtexts_zb.out)).
Code 72 has no text on either.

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
- **zerobas keeps them in the documented work-area cells** `ERRFLG`
  (`&HF414`) and `ERRLIN` (`&HF6B3`); the handler is `ONELIN` and `ONEFLG`.

### `ON ERROR GOTO`, `RESUME` and `ERROR`

`ON ERROR GOTO 0` disarms the handler; inside an active handler it also hands
the error back, and BASIC stops with the original message and line. `RESUME`
retries the failing statement, `RESUME NEXT` continues after it, `RESUME
<line>` jumps; a handler that runs off the end of the program is `No RESUME`
(21). `RUN`, `NEW`, `CLEAR`, `MAXFILES` and editing a line disarm the handler.
The full rules are on the [`RESUME`](../keywords/RESUME.md) page.

### Which errors can be trapped

In every case measured, an error raised by a running program goes to an armed
handler — syntax, file and disk errors included. Two measured exceptions: an
error inside the handler, before its `RESUME`, stops the program with that
second message; and `ON ERROR GOTO A` (no line number) is a `Syntax error` the
current handler does not catch. A handler armed by a program also catches an
`ERROR 7` typed at the prompt after the program stopped (both references);
other errors typed at the prompt have not been measured.

### Errors at the prompt

A typed statement that fails prints the bare message and sets `ERL` to
65535. `Break` (from Ctrl-STOP or `STOP`), `?Redo from start` and
`?Extra ignored` are messages without an error code.

### The first fault in a statement is the one reported

When one statement goes wrong in two ways, you get the first:
`FOR I=0*(1/0) STEP 2` is `Division by zero`, not `Syntax error`, and
`SCREEN 0*(1/0)` is `Division by zero` without changing the mode. The
references stop at the first fault; zerobas records a fault found inside an
expression and raises it when the statement ends (*How zerobas does it*).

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

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_errors.out`](../../evidence/kwdoc_errors.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

- **A few failure paths still print `load error` and carry on** (D-LOADERRRET,
  TIER 3): zerobas's own text, with no code and no trap. The ones left include
  a disk read failing inside `GET` and a failing tape header write; no test
  row reaches them yet.
- **`ERROR 60` to `ERROR 64` on the diskless build** print the CF-3300's disk
  messages; the VG-8020 prints `Unprintable error` (D-NODISKERRTXT, TIER 6,
  [`errtext6064_run.out`](../../evidence/errtext6064_run.out)). Code 65 is
  held in the same table.

## What we found, and how

- **Some faults were noted and reported later, where the VG-8020 stops at
  once** (the first family fixed 2026-10-27, D-DEFERRSTUDY; Joost ruled
  *"convert, family by family"*). Division by zero (`/`, `\`, `MOD`, `0^-1`),
  `SQR` and `LOG` of a bad value, `(-2)^.5` and `ASC("")` now stop the
  expression where they are found: in `A=1/0+USR(0)` the `USR` call no longer
  runs, as on the reference
  ([`deferr_side_run.out`](../../evidence/deferr_side_run.out)). The error
  message was already the same; only what ran before it differed.
  Since 2026-10-28 every `Overflow` inside an expression stops at once too --
  `EXP`, `VAL`, a too-long `&B` number, `CINT`, the operands of `AND`, `OR`,
  `XOR`, `NOT` and `\`, a float multiply or divide, and a power that
  overflows (`10^1000`, `.5^-2000`,
  [`deferr4_run.out`](../../evidence/deferr4_run.out))
  ([`deferr2_run.out`](../../evidence/deferr2_run.out),
  [`deferr2b_run.out`](../../evidence/deferr2b_run.out)); an overflow when
  the value is stored (`A%=40000`) comes after the expression on both
  machines. So does a `Syntax error` inside an expression -- `SQR()`, a bare
  `USR`, `VAL("&")` -- since the same day
  ([`deferr3_run.out`](../../evidence/deferr3_run.out)), and `EOF` on a
  screen or printer channel, `Illegal function call`
  ([`deferr5_run.out`](../../evidence/deferr5_run.out)). Other faults are
  still noted and reported a moment later
  ([spec](../spec-basic-deferr-study.md)).
- **The value type an error hook sees differed for five faults** (fixed
  2026-10-27, D-ERRVALTYP, with the family above). At the moment of the error
  `VALTYP` (`&HF663`) holds the type of whatever the reference last evaluated:
  `SQR(-1)`, `LOG(0)`, `/` and `(-2)^.5` 8, `ASC("")` 3, `\` and `0^-1` 2
  ([`herro_run2.out`](../../evidence/herro_run2.out); zerobas now
  [`deferr1_herro.out`](../../evidence/deferr1_herro.out)). Machine code in
  `H.ERRO` can read it; nothing in BASIC itself can.
- **The error hook `H.ERRO` was never called** (fixed 2026-10-27, D-HERRO).
  The VG-8020 calls the published hook at `&HFFB1` once for every error,
  trapped or not, before `ERR` is set, with the code in register E, and takes
  the code back from E afterwards: a hook that puts 5 there turns `ERROR 7`
  into `Illegal function call`
  ([`herro2_run.out`](../../evidence/herro2_run.out), from
  [`herro2_probe.py`](../../evidence/herro2_probe.py)). zerobas never called
  it, so machine code that watches for errors saw nothing. Every error now goes
  through it.
- **A malformed `ERROR` argument was always error 5** (fixed 2026-10-24,
  D-ERRORARG); see [`ERROR`](../keywords/ERROR.md).
- **An untrapped error did not stop a program** (fixed 2026-07-18, with the
  ` in <line>` suffix: [spec-basic-error-handling.md](../spec-basic-error-handling.md));
  syntax errors became trappable on 2026-07-22.
- **Messages were in a lowercase house style**, and fourteen codes had none,
  until 2026-08-02 (D-MSGEXACT, D-MSGSUB). Measuring both machines showed that
  the published message table is wrong about code 17 (`Can't CONTINUE`, not
  `Can't continue`), and that the VG-8020 itself prints 50–59.
- **A fault could vanish at the end of a statement** (fixed 2026-08-09,
  D-STMTPEND): `SCREEN 0*(1/0)` and `FOR I=0*(1/0) TO 3` reported nothing
  ([spec-basic-stmtpend.md](../spec-basic-stmtpend.md)).
- **A line refused by the editor left `ERL` stale** (fixed 2026-08-30,
  D-ERLENTRY); both references read 65535.
- **"`Bad file number` is not trappable" was a confound**: the test typed
  `MAXFILES` between arming the handler and the error, and `MAXFILES` disarms
  it. Measured without that, codes 52 and 59 trap like any other.
- **The disk codes moved into the disk ROM** (2026-09-11, D-DISKERR): an empty
  drive is now `Disk offline` (70), trapped, where zerobas printed `load error`
  and ran on ([spec-basic-diskerr.md](../spec-basic-diskerr.md)).

## How zerobas does it

Every error goes through `raise_error` in
[basic/interp.asm](../../basic/interp.asm): it calls the error hook `H.ERRO`
with the code in E and takes the code back from E (`set_errflg`; the few
editor refusals that print their own message call it too), stores it in `ERRFLG`,
`record_errline` writes `ERL` (65535 in direct mode), and then, if a handler
is armed and none is active, it resets the stack to the run loop's anchor
(`SAVSTK` — an error can come from any depth), and jumps to the handler as `GOTO` would. Otherwise `fre_abort_low`
in [basic/arrays.asm](../../basic/arrays.asm) prints the message and
`print_in_line` the ` in <line>`.

The messages are one list, 1–25 and then 50–59, in [basic/errtext.asm](../../basic/errtext.asm); any
other code prints the text of 23, `Unprintable error`. `err_text` walks the list, as the reference
machines do. Before the walk the documented hook `H.ERRP` (`&HFEFD`) is called for every code, with the
code in E and HL at the 0 in front of the list; a handler may change both, and BASIC then prints text
number E of the list at HL. Just before the text is printed `H.ERRF` (`&HFF02`) is called with HL at it, for
an error and for `Break`; a handler that changes HL changes the text. Measured on the VG-8020 and the
NMS 8250 ([errtext_probe.out](../../evidence/errtext_probe.out)).
The message starts on a line of its own. BASIC's print column (`TTYPOS`) decides, not the cursor's place, and the new line comes before
`H.ERRP`, so what a disk ROM prints there stands directly in front of ` in 10`
([freshline_probe.out](../../evidence/freshline_probe.out), `make freshline-acceptance`).
zerobas's disk ROM claims `H.ERRP` and prints 60–71
itself (`hk_errp` in [disk/kernel.asm](../../disk/kernel.asm)), the same way
under zerobas BASIC and under a machine's own MSX BASIC. Without a disk ROM
the answer is `Unprintable error`.

Faults found inside an expression (an overflow, a division by zero, a type
mismatch) do not unwind mid-expression. `penderr_set` in
[basic/str-engine.asm](../../basic/str-engine.asm) records a code only if none
is recorded yet — so the first fault wins — and the expression carries on with
a defined value. `exec_stmt`, where every statement starts, raises any code
still pending; `record_errline` consumes it, so a trapped error's handler does
not see it again. The end of the statement is too late for a statement with a
visible side effect, so such a statement checks its argument before acting:
`SCREEN` does (D-SCRERR, [spec-basic-screenerr.md](../spec-basic-screenerr.md)).

## Related pages

- Keywords: [`ERROR`](../keywords/ERROR.md), [`ERR`](../keywords/ERR.md),
  [`ERL`](../keywords/ERL.md), [`RESUME`](../keywords/RESUME.md) (with
  `ON ERROR GOTO`), [`ON`](../keywords/ON.md), [`STOP`](../keywords/STOP.md),
  [`CONT`](../keywords/CONT.md).
- Concepts: [interrupts-and-traps.md](interrupts-and-traps.md),
  [screen-editor.md](screen-editor.md), [files-and-devices.md](files-and-devices.md),
  [disk.md](disk.md), [program-text.md](program-text.md).

## Tests that cover it

- `make error-acceptance` — untrapped errors stop, with ` in <line>`.
- `make error-trap-acceptance` — trapping, `ERR`, `ERL`, `RESUME`, nesting.
- `make onerr0-acceptance` — `ON ERROR GOTO 0`, also in direct mode.
- `make msgexact-gate` — every message against both references.
- `make stmtpend-acceptance`, `make penderr-acceptance` — first fault wins.
- `make nodiskerr-acceptance` — `Disk offline` on an empty drive.
- `make missing-acceptance` — `H.ERRO` is called once per error and can change
  the code (rows `he-count`, `he-rewrite`).
- `make unit-test` — includes the overflow ROM message-table bound check.
