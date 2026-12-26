<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no run=LIST answers="RUN" -->

# Program text — how a typed line becomes a program line

> **Status (2026-11-06):** a typed line is crunched to the same bytes as on the
> VG-8020 and the CF-3300, stored in the same format at the same address, and
> listed back the same way, in every case measured. No TIER 1–3 item is open.
> How much program fits in memory is a RAM-usage question (TIER 4), covered on
> [`memory-map.md`](memory-map.md).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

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
line" used by `LIST .`, `DELETE .` and others) becomes the number just typed.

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

They do end a number: `GOTO 1`, such a character, `2` has two line numbers, 1 and 2. In 23 typed cases the VG-8020, NMS 8250, FS-A1WSX, FS-A1GT and
CF-3300 store the same bytes, and in 32 loaded listings the CF-3300 is the model; zerobas differs in one, a graphic character in a `CALL` name
([`tokraw_probe.py`](../../evidence/tokraw_probe.py), [`tokraw_probe.out`](../../evidence/tokraw_probe.out); `make linemax-acceptance`).

### Line numbers inside a line

After fourteen words — `GOTO`, `GOSUB`, `THEN`, `ELSE`, `RUN`, `RESTORE`,
`RESUME`, `RETURN`, `LIST`, `LLIST`, `DELETE`, `AUTO`, `RENUM` and `ERL` — a
number is stored as a **line reference**: `$0E` and the line number in two
bytes. That is what lets `RENUM` find and rewrite every reference. The list is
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
  65535 (measured for errors 2 and 6).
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
numbers, so a saved program holds none. Both machines do the same in every case
measured (`make jumpaddr-acceptance`).

A saved program keeps the line addresses of the machine that saved it. Both
machines load it at their own start whatever start it was saved from.

### Back to text: LIST

`LIST` walks the lines in order and prints each one's number, a blank, and its
text: tokens become their keywords (in upper case), constants are printed in
decimal (`&H` and `&O` ones in their own base; a `$1D` / `$1F` one the way
`PRINT` shows it, without the leading blank, then `#` for a double and `!` for
a single that would otherwise read back as an integer, and no mark in `E`
form), `:` + `REM` + `$E6` comes back
as `'` and `:` + `$A1` as `ELSE`. Everything stored as text — names, strings,
comments, the blanks you typed — comes back as stored. `LLIST` and an ASCII
`SAVE "…",A` produce the same text. A line read from an ASCII file by `LOAD`
or `MERGE` goes through the same crunch and store as a typed one.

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
stored program: 10, low byte first. Run on the VG-8020 and on zerobas on
2026-10-09; both print exactly this
([`kwdoc_program-text.out`](../../evidence/kwdoc_program-text.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known in what is stored or listed. Not yet measured on the reference:
the `$0D` form above.

## What we found, and how

- **An edit kept the open `FOR` loops and `GOSUB`s, and a `NEXT` then jumped
  into the middle of another line** (fixed 2026-11-06, D-EDITCLR; found by a
  typed session). After a program stopped inside a loop, typing a new line and
  then `GOTO` to the `NEXT` went on looping here, resuming at an address the
  new line had moved, so it ran part of the inserted line. On the VG-8020 an
  edit forgets every open loop and `GOSUB`, and the `NEXT` is
  `NEXT without FOR`. The same session found that typing the number of a line
  that does not exist is `Undefined line number` there (and an `ON ERROR`
  still set catches it), where zerobas cleared the variables and said nothing
  ([session](../../probes/sessions/S3_editclear.ses)).

- **A moved program start was put back, and a program saved from another start
  loaded as junk** (fixed 2026-10-22, D-TXTTAB and D-LOADBASE). A disk game's
  first line moves `TXTTAB` and runs its loader unless it is already moved;
  zerobas reset `TXTTAB` to `&H8001` at every `NEW` and `LOAD`, so the check
  never passed and the loader ran for ever. With a program of our own the
  CF-3300 runs at `&HC001` (`TXTTAB` `C001`, `VARTAB` `C026`,
  `FRE(0)` 7011, [`txttab_move.out`](../../evidence/txttab_move.out)), and
  zerobas now gives the same three values
  ([`txttab_move_zb.out`](../../evidence/txttab_move_zb.out)). Loading took
  the first line's length from an assumed `&H8001`; it now reads that line to
  its end ([the LOAD page](../keywords/LOAD.md)).
- **The keyword tokens were read off the reference, not copied from a table.**
  Each was found by crunching the keyword on a VG-8020 and reading the stored
  bytes; published token tables were only a cross-check (`AUTO`, `DELETE`,
  `RENUM` and `LLIST` last, D-KWGAP4, 2026-08-01).
- **A blank inside a line number used to end it**, so `20 0#` was line 20 here
  and line 200 on the reference — and an unguarded ceiling stored `99999 REM`
  as line 34463 without a word. Both fixed on 2026-07-31 (D-LNBLANK), after the
  two references were found to agree on all 54 measured shapes. The rule is the
  decimal-number scanner's, not the line number's: `A=1 0` is 10 too.
- **Crunching could overrun its buffer** (D-LINEMAX, 2026-07-29). A line of
  `0#0#0#…` only 27 characters long expanded past the old 96-byte buffer, and
  after a longer one zerobas could no longer run `B=7`. The reference refuses
  such a line with `Line buffer overflow`; zerobas now does the same, and the
  typed limit went from 95 characters to the reference's 254.
- **…and it still could, on a longer line** (D-TOKOVF, 2026-10-12). The 2026-07
  fix checked the length only once the whole line was crunched. A 253-character
  `10 A=0#+0#+…` crunches to about 829 bytes, and wrote about 253 of them past
  the buffer into zerobas's own working memory before being refused. The refusal
  was right; the damage behind it was not. The crunch now stops as soon as the
  line is too long. Found while measuring which buffers can be shared with the
  reference's own (the RAM-usage work).
- **Line references were missing after eight words** (D-LNREF, 2026-08-01).
  Walking all 162 reserved words on both references found fourteen that store
  a `$0E` reference, not the six zerobas had. One was a live defect:
  `IF 0 THEN 20 ELSE 30` was `Syntax error` here.
- **Fractional and large constants listed as garbage** (fixed 2026-10-11,
  D-LISTFLT; reported by Vampier): the listing had no rule for the `$1D` /
  `$1F` constants and printed their stored bytes, so an ASCII save of such a
  program was garbage too. The spelling rule was measured on the VG-8020.
- **zerobas printed its prompt after every stored line**, so typing a program
  scrolled the screen twice as fast. The reference prompts only after a command
  or an error (D-OKSTORE, 2026-09-24).

## How zerobas does it

`dispatch_line` in [basic/program.asm](../../basic/program.asm) decides what a
line is: `lineno_read` in [basic/vars.asm](../../basic/vars.asm) reads the number (blanks inside it included) and stops at
65529; then `tokenise` in [basic/tokenise.asm](../../basic/tokenise.asm) crunches the line into `KBUF`
(`$F41F`), the buffer the references use. It takes the line from left to right. At every letter
`match_kw` ([basic/keyword.asm](../../basic/keyword.asm)) looks for a keyword; a digit, a point or
`&H` / `&O` goes to the number reader in [basic/number.asm](../../basic/number.asm), which also serves
`VAL`, `INPUT` and `READ`. Whether a digit belongs to a name, is a number or is a line
number is one byte, `DONUM` (`$F665`): `$FF` inside a name, 0 for a number, 1 behind `GOTO` and its
kind. These are the references' own cell and values
([evidence](../../evidence/crunchflow_probe.out)). The hooks are called where the references
call them: `H.CRUN` for the line, `H.CRUS` for each word, then `H.ISRE` and
`H.NTFN` for a keyword or `H.NOTR` for a letter of a name.

The list of keywords is [basic/kwtable.inc](../../basic/kwtable.inc);
[gen_kwtable.py](../../tools/gen_kwtable.py) packs it into 718 bytes, grouped by first letter, with the token
behind each word. The same packed list gives `LIST` its words, so a keyword cannot
crunch one way and list another.

The store is `store_line` in [basic/linestore.asm](../../basic/linestore.asm), in the references' order
([writes to the program](../../evidence/linestore_probe.out)): a line with the same number goes first, then the lines behind the new one move
up, and it is written. Then the links from that line on are made anew, and `CLEAR`'s work is done: files closed, variables, `DEFINT` and
its like, `FOR`, `GOSUB`, `CONT` and traps gone. `H.FINI` is called before that and `H.FINE` after it. When there is no room the old line is
gone and the new one is not there, as on the references. `DELETE` ends in the same steps.

`LIST` is `ex_list` and `list_walk` in [basic/list.asm](../../basic/list.asm).
`list_body` writes a whole line's text into `BUF` (`$F55E`) and it is printed from there, as on
the references; an ASCII `SAVE` takes the same text. `BUF` holds 255 characters, so the listed text of a
longer line is cut there, on the references too
([evidence](../../evidence/listlong_probe.out)).

The measurements behind this page are in
[lnblank-msx1-characterization.md](../lnblank-msx1-characterization.md),
[lnref-msx1-characterization.md](../lnref-msx1-characterization.md),
[linemax-vg8020-characterization.md](../linemax-vg8020-characterization.md) and
the token specs [spec-tokenise.md](../../basic/docs/spec-tokenise.md) and
[spec-tokens-statements.md](../../basic/docs/spec-tokens-statements.md).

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

## Tests that cover it

- `make lnblank-acceptance` — the stored bytes of each crunch shape: line
  numbers and blanks, the line-number ceiling, decimal and `.` constants,
  names, keywords after an exponent, and line references, walked over the
  reserved words; on the VG-8020, the CF-3300 and zerobas.
- `make lnblank-say-acceptance` — the effect on `LIST`, `.` and the error code.
- `make linemax-acceptance` — the 254-character and 314-byte limits.
- `make listflt-acceptance` — how `$1D` / `$1F` constants are listed and
  survive an ASCII save.
- `make editverb-acceptance` — `RENUM`, `AUTO` and `LLIST`.
- `make sessions-acceptance` — lines typed at the prompt one at a time, the
  whole screen compared after each: `AUTO`, `RENUM`, `DELETE`, `STOP` /
  `CONT`, and what an edit clears ([sessions](../../probes/sessions/)).
- `make txtceil-acceptance` — a program never outgrows its memory.
- `make kwsweep` — the crunched bytes of the keyword rows it carries.
- `tests/test_loadbase.py` (in `make unit-test`) — `NEW` keeps a moved start;
  programs saved from another start load at ours, or at a moved one.
