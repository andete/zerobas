<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `USR` and `DEF USR` — call a machine-code routine

> **Compared with the real machines:** no difference known.

## Summary

`DEF USR n = address` stores the start address of a machine-code routine in one of ten slots, 0 to 9. `USR n(x)` then
calls that routine with the value `x` and returns whatever the routine leaves as its result.

## Syntax

```
DEF USR[<n>] = <address>
USR[<n>](<argument>)
```

`n` is a single digit, 0 to 9; without it, slot 0 is meant.

## Details

- **The ten addresses live in the published `USRTAB` cells** (`&HF39A`, two
  bytes each).
- **Before any `DEFUSR`, every slot holds `&H475A`**, the published entry that
  raises `Illegal function call`, so `USR(0)` or `USR9(1)` on a fresh machine is
  error 5. `CLEAR` and `NEW` leave the slots as they are.
- **How the routine receives its argument** (the MSX convention): the argument is in `DAC`, the number accumulator at `&HF7F6`,
  and its type in `VALTYP` (`&HF663`: 2 integer, 4 single, 8 double). An
  integer sits at `DAC+2` and `DAC+3`, low byte first. The routine is entered
  with HL pointing at `DAC` and A holding the type; for a string DE holds the
  address of its descriptor ([measured](../../evidence/usrcall_probe.out)).
- **A string argument** comes as type 3, with `DAC+2` holding the address of
  the string's descriptor: its length, then the address of its characters.
  For a variable that is the variable's own descriptor, so `USR(S$)` hands
  the routine `VARPTR(S$)`.
- **How the result comes back:** whatever `DAC` holds when the routine
  returns, read according to `VALTYP` — a routine may change the type. A
  routine that only returns hands back its argument unchanged; what it leaves
  in the HL register means nothing. Type 3 makes the result a **string**
  (`DAC+2` the address of its descriptor) -- `PRINT USR1("ABC")` prints `ABC`;
  in a number's place that is error 13, `Type mismatch`.
- **The address may be given as a negative number**, as for `POKE`:
  `DEF USR=-8192` is `&HE000`; `DEF USR=-1` is accepted.
- **Each `USR` call runs the routine exactly once**, even inside an
  expression that then fails.
- **Errors:**

| you write | you get |
|---|---|
| `USR()`, `USR(1,2)`, `USR1()`, `USR1(1,2)` | error 2, `Syntax error` |
| a bare `USR` or `USR1`, with no argument: `A=USR`, `A=USR+1`, `PRINT USR` | error 2, `Syntax error` |
| `DEF USR`, `DEF USR9` | error 2, `Syntax error` |
| `DEF USR="A"`, `DEF USR9="A"` | error 13, `Type mismatch` |
| `DEF USR=70000`, `DEF USR9=70000` | error 6, `Overflow` |

## Example

The routine reads the integer at `DAC+2`, adds 1 and stores it back; its last
byte (`C9`, a plain return) doubles as a second routine that changes nothing.

```
10 FOR I=0 TO 7:READ B$
20 POKE &HD000+I,VAL("&H"+B$):NEXT
30 DATA 2A,F8,F7,23,22,F8,F7,C9
40 DEFUSR=&HD000:DEFUSR1=&HD007
50 PRINT USR(5);USR1(5);USR1(1.5)
60 ON ERROR GOTO 90
70 A=USR(1,2)
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 6  5  1.5
Error 2
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_usr.out)).

## Differences from the reference

None known.

## Related concepts

- [The memory map](../concepts/memory-map.md) — where BASIC keeps things in RAM
- [How the ROMs fit together](../concepts/rom-layout.md)

## In zerobas

[basic/usr.asm](../../basic/usr.asm): `ex_def` reads `DEF USR` (and hands
`DEF FN` to [`FN`](FN.md)'s code), `usr_setslot` ([basic/nisrc.inc](../../basic/nisrc.inc)) stores the address,
`ev_usr` parses a call and performs it.

The tests are `make kwsweep unit-test usrdef-acceptance catusr-acceptance usrstr-acceptance missing-acceptance`.
