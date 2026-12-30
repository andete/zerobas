<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no run=LIST answers="RUN" -->

# Program text — how a typed line becomes a program line

> **Compared with the real machines:** a typed line is stored as the same bytes at the same address, and listed back
> the same way, in every case measured. How much program fits in memory: [`memory-map.md`](memory-map.md).

## Summary

When you press RETURN on a line that starts with a number, BASIC does not run
it: it **stores** it as a program line under that number. Lines are kept in
number order whatever order you type them in. Typing a line with a number that
already exists **replaces** that line; typing a number on its own **deletes**
it.

The line is not stored as the text you typed. It is first **crunched**
("tokenised"): every keyword becomes a one- or two-byte token, numbers become
binary constants, and letters outside strings and comments become upper case.
[`LIST`](../keywords/LIST.md) turns the tokens back into text, so what it shows
is the program's own spelling, not necessarily yours: `?` comes back as
`PRINT`, `goto 1 0` as `GOTO 10`.

## How it works

### Is it a program line?

After the [screen editor](screen-editor.md) has read the line, leading blanks are
skipped. If the first character is a digit, the line is a program line;
otherwise it is executed at once ("direct mode").

- **The line number** runs from 0 to **65529**. A larger number is
  `Syntax error` (error 2) and nothing is stored.
- **Blanks inside the number do not count**: `2 0 REM X` is line 20, and a
  bare `2 0` deletes line 20.
- **One blank after the number** separates it from the line; any further
  blanks are kept as part of the line. (After line number 0 no blank is taken.)
- **An empty rest deletes**: the number alone removes that line. If there is
  no line of that number, it is `Undefined line number` (error 8) and nothing
  else happens.
- **Storing or deleting prints no prompt**; only a command or an error does.

Every store, replacement or deletion is a **program edit**: all variables are
cleared, any `FOR` loops and `GOSUB`s still open are forgotten (a `NEXT` or
`RETURN` typed afterwards is `NEXT without FOR` / `RETURN without GOSUB`), `ON
ERROR` is switched off, `CONT` can no longer continue, and `.` (the "current
line" used by `LIST .`, `DELETE .` and others) becomes the number just typed. Every open file is closed too; `RENUM` leaves them open ([measured](../../evidence/typededit_probe.out)).

### Crunching

| typed | stored as |
|---|---|
| a statement keyword (`PRINT`, `GOTO`, `END`, …) | one byte, from `$81` up (`END` `$81`, `GOTO` `$89`, `PRINT` `$91`) |
| a function keyword (`PEEK`, `HEX$`, …) | two bytes: `$FF` and a second byte (`PEEK` = `$FF $97`) |
| an operator (`>` `=` `<` `+` `-` `*` `/` `^` `AND` `OR` … `\`) | one byte, `$EE` to `$FC` (`=` is `$EF`, `+` is `$F1`) |
| `?` | the `PRINT` token |
| `'` | `:` + `REM` + `$E6` |
| `ELSE` | `:` + `$A1` |
| a variable name | its letters, upper-cased |
| a string `"…"`, a `REM` or `'` comment, a `DATA` list, a `CALL` name | the characters as typed, case included |

Keywords are recognised **anywhere**, even inside a name: `SCORE` is stored as
`SC`, `OR`, `E`, so it cannot be used as a variable name the way it reads.

Numbers become constants, so `LIST` always shows them in one standard form:

| constant | stored as |
|---|---|
| 0 to 9 | one byte, `$11` to `$1A` |
| 10 to 255 | `$0F` + one byte |
| 256 to 32767 | `$1C` + two bytes, low byte first |
| a larger or fractional number | `$1D` + 4 bytes (single precision) or `$1F` + 8 bytes (double) |
| `&H…` / `&O…` | `$0C` / `$0B` + two bytes |
| `&B…` | kept as text, read when the line runs |

Blanks inside a decimal number are ignored here too: `A=1 0` stores the
constant 10 and `A=1 . 5` the constant 1.5. Inside an `&H` number they are not.

**Characters that are not part of BASIC** are kept as they are only in strings, comments and `DATA`. Anywhere else, without an error:

| in the line | stored as |
|---|---|
| a graphic character: 1 and a letter | nothing |
| codes from 128 up (accented letters, kana) | nothing: `10 PRI`, such a character, `NT` is stored as `PRINT` |
| TAB and line feed, in a listing loaded from a file | themselves; they end a name, where a blank does not |
| other codes below 32, in a loaded listing | a blank |

They do end a number: `GOTO 1`, such a character, `2` has two line numbers, 1 and 2 ([measured](../../evidence/tokraw_probe.out) on five machines).

### Line numbers inside a line

After fourteen words — `GOTO`, `GOSUB`, `THEN`, `ELSE`, `RUN`, `RESTORE`,
`RESUME`, `RETURN`, `LIST`, `LLIST`, `DELETE`, `AUTO`, `RENUM` and `ERL` — a
number is stored as a **line reference**: `$0E` and the line number in two
bytes. That is what lets `RENUM` find and rewrite every reference. Behind `ERL` the number may come after `=`, `<` or `>`. The list is
just a list: `IF`, `ERROR` and `ERR`, whose tokens sit right next to these, do
not do it. A reference larger than 65529 is split: `GOTO 99999` stores the
references 9999 and 9.

### The length limits

- **254 characters typed.** Anything past that is dropped without an error,
  and the shortened line is stored.
- **314 bytes crunched.** Crunching can make a line longer (a `#` constant
  takes nine bytes); past 314 the line is refused with `Line buffer overflow`
  (error 25), and nothing is stored or run.
- A number too large for a constant (`A=1E99`) is `Overflow` (error 6) at
  entry, again with nothing stored. After such an entry error `ERL` reads
  65535.
- When the program would not fit in memory the line is refused with
  `Out of memory` (error 7).

### How it sits in memory

The program starts at the address in `TXTTAB` (`$F676`), which is `&H8001` on
the VG-8020 and on zerobas. A program may move it: with the byte just before
the new start set to 0, `POKE &HF676,1:POKE &HF677,&HC0:NEW` puts the next
program at `&HC001`, and `NEW`, `LOAD` and `RUN "file"` keep it there. Loaders
use this to make room below the program. Each line is

```
[address of the next line: 2 bytes] [line number: 2 bytes] [crunched text] [0]
```

with two-byte values low byte first, and a "next line" address of 0 ends the
program. The variables start right after that end marker; `VARTAB` (`$F6C2`)
holds the address.

A line reference has a second form, `$0D` plus an address: that of the byte
before the line. The first time a jump is taken (`GOTO`, `GOSUB`, `THEN` or
`ELSE` with a number, `RETURN`, `RESUME` and `RUN` with one, the entry an `ON`
list uses) its number in the program is replaced by that address, so the next
time needs no search, however far away the line is. `PTRFLG` (`$F6A9`) is 13
while the program holds such addresses, else 0. Adding or removing a line,
`DELETE`, `RENUM`, `CSAVE` and a tokenised `SAVE` first turn them all back into
numbers, so a saved program holds none.

A saved program keeps the line addresses of the machine that saved it. That does no harm: it can be loaded at any
start, whatever start it was saved from.

### Back to text: LIST

`LIST` walks the lines in order and prints each one's number, a blank, and its
text: tokens become their keywords (in upper case), constants are printed in
decimal (`&H` and `&O` ones in their own base; a `$1D` / `$1F` one the way
`PRINT` shows it, without the leading blank, then `#` for a double and `!` for a single without a point, and no mark in `E`
form), `:` + `REM` + `$E6` comes back
as `'` and `:` + `$A1` as `ELSE`. Everything stored as text — names, strings,
comments, the blanks you typed — comes back as stored. `LLIST` and an ASCII
`SAVE "…",A` produce the same text. A line read from an ASCII file by `LOAD`
or `MERGE` goes through the same crunch and store as a typed one, but it may be one character longer, and a number past 65529 at its start is cut
([`LOAD`](../keywords/LOAD.md)).

### AUTO, RENUM, DELETE

[`AUTO`](../keywords/AUTO.md) types the line numbers for you,
[`RENUM`](../keywords/RENUM.md) rewrites the numbers and every `$0E` reference,
[`DELETE`](../keywords/DELETE.md) removes a range and, unlike `RENUM`, counts as
a program edit.

## Example

Lines typed out of order, one replaced, one added and deleted again:

```
30 ?"C";PEEK(&H8003);PEEK(&H8004)
10 print "a";:rem lower
20 PRINT "B"
20 print "b":goto 3 0
25 X=1
25
LIST
10 PRINT "a";:REM lower
20 PRINT "b":GOTO 30
30 PRINT"C";PEEK(&H8003);PEEK(&H8004)
RUN
ab
C 10  0
```

The listing is in number order, keywords and the variable are upper case, the
string and the comment keep their lower case, `?` is `PRINT` and `3 0` is `30`.
`PEEK(&H8003)` and `PEEK(&H8004)` read the first line's number out of the
stored program: 10, low byte first. The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_program-text.out)).

## Differences from the reference

One: what is stored for a graphic character in the name behind `CALL`.

## In zerobas

[basic/program.asm](../../basic/program.asm) decides what a typed line is, [basic/tokenise.asm](../../basic/tokenise.asm) crunches it into `KBUF` (`$F41F`),
[basic/linestore.asm](../../basic/linestore.asm) puts it in the program and [basic/list.asm](../../basic/list.asm) turns it back into text. The words and their tokens are in
[basic/kwtable.inc](../../basic/kwtable.inc), one list for both directions.

`LIST` makes the text of a line in `BUF` (`$F55E`), which has room for 255 characters. The listing of a longer line is cut there, on the originals too
([measured](../../evidence/listlong_probe.out)).

Hooks are called at the same places as on the originals: `H.CRUN` for the line, `H.CRUS` for each word, `H.ISRE` and `H.NTFN` for a keyword, `H.NOTR` for a letter of a name, and
`H.FINI` and `H.FINE` before and after the line is stored.

The tests are `make lnblank-acceptance lnblank-say-acceptance linemax-acceptance jumpaddr-acceptance listflt-acceptance editverb-acceptance sessions-acceptance txtceil-acceptance`.

## Related pages

- [`screen-editor.md`](screen-editor.md) — how the line is read first.
- [`LIST`](../keywords/LIST.md), [`LLIST`](../keywords/LLIST.md),
  [`AUTO`](../keywords/AUTO.md), [`RENUM`](../keywords/RENUM.md),
  [`DELETE`](../keywords/DELETE.md), [`NEW`](../keywords/NEW.md),
  [`REM`](../keywords/REM.md), [`DATA`](../keywords/DATA.md),
  [`CONT`](../keywords/CONT.md), [`SAVE`](../keywords/SAVE.md),
  [`LOAD`](../keywords/LOAD.md), [`MERGE`](../keywords/MERGE.md).
- [`numbers.md`](numbers.md), [`variables.md`](variables.md),
  [`memory-map.md`](memory-map.md), [`errors.md`](errors.md).
- More keywords: [`END`](../keywords/END.md), [`GOTO`](../keywords/GOTO.md).
