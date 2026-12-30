<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `WAIT` — pause until an I/O port shows a bit pattern

> **Compared with the real machines:** no difference known.

## Summary

`WAIT port,mask[,xor]` reads an I/O port over and over until the byte it reads, XORed with `xor` and ANDed with `mask`,
is not zero. Then the program carries on. It is how a BASIC program blocks on a hardware signal.

## Syntax

```
WAIT <port>,<mask>[,<xor>]
```

`xor` is optional and defaults to 0.

## Details

- **The rule:** continue as soon as `(INP(port) XOR xor) AND mask` is not
  zero; otherwise read the port again. With no `xor`, `WAIT` waits for any of
  the `mask` bits to be 1; an `xor` turns the test round for its bits, so they
  are waited for to be 0.
- **A mask of 0 never comes true.** Pick a mask the port can satisfy.
- **CTRL+STOP ends a wait** that never comes true: `Break in <line>`, and [`CONT`](CONT.md) then answers `Can't CONTINUE`. With a `STOP`
  trap set the wait goes on; the trap runs when it is over ([results](../../evidence/brkcont_probe.out)).
- **The canonical use** is waiting for the next video frame:
  `WAIT &H99,128` (bit 7 of the video chip's status port). Reading that port also clears the flag the system's own interrupt reads.
- **The port goes through the address rule** (−32768 to 65535), as for
  [`OUT`](OUT.md); `WAIT 256*256,1` is `Overflow` (error 6).
- **The mask and the xor are bytes, 0 to 255:** `WAIT 1,256` and
  `WAIT 1,1,256` are `Illegal function call` (error 5).
- **A string anywhere** is `Type mismatch` (error 13).
- **A bare `WAIT`** is `Missing operand` (error 24); `WAIT 1` (no mask) is
  `Syntax error` (error 2).

| you write | you get |
|---|---|
| `WAIT P,V` where `V=INP(P)` and `V<>0` | returns at once |
| `WAIT P,255,V XOR 255` where `V=INP(P)` | returns at once, whatever `V` is |
| `WAIT P,0` | waits until CTRL+STOP |
| `WAIT 1,256`, `WAIT 1,1,256` | error 5, `Illegal function call` |
| `WAIT 256*256,1` | error 6, `Overflow` |
| `WAIT "A",1`, `WAIT 1,"A"`, `WAIT 1,1,"A"` | error 13, `Type mismatch` |
| `WAIT` | error 24, `Missing operand` |
| `WAIT 1` | error 2, `Syntax error` |

The errors of `WAIT` are 2, 5, 6, 13 and 24.

## Example

The example reads the slot register (port `&HA8`) first and builds masks it is
sure to satisfy, so it cannot hang on either machine.

```
10 P=&HA8:V=INP(P)
20 IF V=0 THEN PRINT "zero":END
30 WAIT P,V:PRINT "two"
40 WAIT P,255,V XOR 255:PRINT "three"
50 ON ERROR GOTO 90
60 WAIT P,256
70 WAIT P,1,"A"
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
two
three
Error 5
Error 13
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_wait.out)).

## Differences from the reference

None known.

It takes as much memory as on the original machine.

## In zerobas

`ex_wait` in [basic/input.asm](../../basic/input.asm). It shares its argument checks with `ex_out` ([basic/vdpio.asm](../../basic/vdpio.asm)) and asks
[`CKCNTC`](../bios/CKCNTC.md) for CTRL+STOP each time round.

The tests are `make intarg-acceptance iscntc-acceptance kwsweep kwram`.
