<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `USR` and `DEF USR` — call a machine-code routine

> **Status (2026-11-13):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known difference.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`DEF USR n = address` stores the start address of a machine-code routine in
one of ten slots, 0 to 9. `USR n(x)` then calls that routine with the value
`x` and returns whatever the routine leaves as its result. zerobas hands the
argument over and takes the result back exactly where MSX machine code
expects them, so a routine written for a real MSX works unchanged.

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
- **How the routine receives its argument** (the MSX convention, measured on
  the VG-8020): the argument is in `DAC`, the number accumulator at `&HF7F6`,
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

Calling a slot that was never set has not been compared with the reference.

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

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_usr.out`](../../evidence/kwdoc_usr.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known.

The rung not yet proven is **RAM usage**: it has not been rated for `USR`.

## What we found, and how

- **A `USR` with no `DEFUSR` returned its own argument** (fixed 2026-11-04,
  D-USRDEF). On the VG-8020 all ten `USRTAB` slots read `&H475A` at power-on
  (with `PEEK`), and an unset `USR` is `Illegal function call`. zerobas
  started them at 0 and refused to jump through 0, so `USR(0)` printed 0 and
  `USR("A")` printed `A`. The slots now start at `&H475A`, where zerobas has
  the same error entry ([`usrdef_run.out`](../../evidence/usrdef_run.out),
  [`usrdef_gate.out`](../../evidence/usrdef_gate.out)).

- **`DEFUSR=0` then `USR` raised an error instead of resetting the machine**
  (fixed 2026-11-13, D-ROBOREG). A slot set to 0 is jumped to, like any other:
  `DEFUSR=0:A=USR(0)` restarts the MSX. The disk game ROBOCOP restarts itself
  this way to load its next stage, and the CF-3300 reaches address 0 from that
  line ([`roboirq_fix15.out`](../../evidence/roboirq_fix15.out)). zerobas
  refused, ran on to the next line, and stopped with `Out of memory`
  ([`roboirq_fix16.out`](../../evidence/roboirq_fix16.out)).

- **A routine could not hand back a string** (fixed 2026-11-01,
  D-USRSTRRES). On the VG-8020 a routine that leaves the type at 3 makes
  `USR` a string: `PRINT USR1("ABC")` prints `ABC` and `B$=USR1(S$)` copies
  `S$`; zerobas answered 13. The type is known only after the routine has
  run, and zerobas tries an item as a string before it tries it as a number,
  so the routine now runs during the string attempt. When it turns out to be
  a number, that attempt keeps the result for the number attempt that
  follows, so the routine still runs once: a routine that counts its calls
  shows the same count on both machines, `USR(USR(7))` included. Two
  pitfalls came up while building it, each with a test row: a comparison
  could lose its left side (`5.5>USR(5)` read 0), and the string attempt
  handed the routine the previous number in the accumulator instead of its
  argument (`Y=5` then `PRINT USR1(7)` printed 5).
- **A string argument was `Type mismatch`** (fixed 2026-10-29, D-USRSTR),
  where the VG-8020 hands the routine the string's descriptor. Found by a
  machine-code program written for the program ladder
  ([measured](../../evidence/usrstr_measure.out)).
- **An address past 65535 was accepted** (fixed 2026-10-27, D-DEFUSRRANGE).
  `DEF USR=70000` is `Overflow` on the VG-8020, for every slot; zerobas stored
  part of the number and ran on. It now reads the address the way `POKE` does
  (any value from −32768 to 65535) and raises `Overflow` before storing it.
- **A bare `USR` with no argument gave 0** (fixed 2026-10-24, D-USRBARE).
  `A=USR`, `A=USR1`, `A=USR+1` and `PRINT USR` are `Syntax error` on the
  VG-8020; zerobas marked the fault in a way nothing on that path read, so
  the statement ran on with 0
  ([`contusr_run.out`](../../evidence/contusr_run.out), from
  [`contusr_probe.py`](../../evidence/contusr_probe.py)). It now raises the
  same checked syntax error as `A=(1+2`; all six cases read as on the VG-8020
  afterwards ([`contusr_after.out`](../../evidence/contusr_after.out)).
- **`DEF USR` and `USR` came early** (by June 2026): the classic way a BASIC
  loader jumps into code it has just loaded is `DEFUSR=&Hxxxx : A=USR(0)`.
  The addresses went into the published `USRTAB` from the start, but the
  argument travelled in a register of zerobas's own choosing.
- **That convention was zerobas's own, and MSX code could not read it**
  (fixed 2026-09-25, D-ADDR29). Measured on the VG-8020, the argument is in
  `DAC` and the result is read back from `DAC`; zerobas used HL both ways and
  left `DAC` alone. A routine that read `DAC+2` got 0 where the reference
  gives the argument — four of six test routines answered differently
  ([`usrdac_after.out`](../../evidence/usrdac_after.out) is the 6/6 after
  the fix). Joost ruled on 2026-09-24 that `DAC` be matched in full: *"USR
  then finds its argument in DAC"*.
- **`USR` made a good counter.** A five-byte routine that increments a memory
  cell turned "how many times was this evaluated?" into a number. It showed
  that `"AB"+USR(0)` ran the routine zero times here and once on the
  references; fixed 2026-09-01 (D-CATFIX), it runs once
  ([spec-basic-catusr.md](../spec-basic-catusr.md)).

## Where it lives

[basic/usr.asm](../../basic/usr.asm): `ex_def` reads `DEF USR` (and hands
`DEF FN` to [`FN`](FN.md)'s code), `usr_setslot` stores the address,
`ev_usr` parses a call and performs it.

## Related concepts

- [The memory map](../concepts/memory-map.md) — where BASIC keeps things in RAM
- [ROM layout](../concepts/rom-layout.md) — how zerobas is put together

## Tests that cover it

- `make kwsweep` — `DEF USR` and `USR` for slot 0 and a numbered slot, each
  calling a one-byte routine that returns its argument, and the error rows.
- `make unit-test` — the entry state a routine sees, and the returned value.
- `make usrdef-acceptance` — `USRTAB` at power-on, after `CLEAR` and `NEW`,
  and an unset `USR`.
- `make catusr-acceptance` — the evaluation count.
- `make usrstr-acceptance` — a string argument, and a string result in a
  numeric place (D-USRSTR).
- `make missing-acceptance` — `DEF USR9=70000` under `ON ERROR` (row `du-ovf`).
- `make missing-acceptance` — a bare `USR` and `USR1+1`, caught by `ON ERROR`
  and not caught (rows `us-trap`, `us-plus`).
