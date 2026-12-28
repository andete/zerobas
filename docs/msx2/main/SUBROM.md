<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `SUBROM` ($015C) — call a sub-ROM routine, with IX on the stack

`SUBROM` calls a routine in the sub-ROM as [EXTROM](EXTROM.md) does, for a program that wants to keep its own IX:

```asm
setpal: push ix
        ld   ix,$0141       ; INIPLT
        jp   $015C          ; SUBROM: returns to the caller of setpal, with IX as it was
```

It is a jump, not a call: `SUBROM` takes IX off the stack and returns to the caller of the routine that jumped to it.

| | |
|---|---|
| **In** | IX: the address of the routine in the sub-ROM; on the stack: the IX to give back. The other registers go on to the routine |
| **Out** | AF, BC, DE and HL as the routine leaves them; IX from the stack |
| **Kept** | IY and the other register set |

Interrupts and slots are as with [EXTROM](EXTROM.md).

## Differences from the reference

None that a program can see. C-BIOS uses 4 bytes of stack less.

## On the turbo R

On the FS-A1GT and FS-A1ST: every byte a case writes is as on the FS-A1WSX, on both models; the only difference is the capture's last byte, which no case writes (power-on RAM) ([AE_trall/xextrom.out](../../../evidence/AE_trall/xextrom.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Not measured

- SB-2: SUBROM entered without the pushed word (a CALL SUBROM, or JP with nothing pushed) -- documents misuse only.
- The time it takes (the harness has no T-state counter).

## Related pages

[region page](README.md), [EXTROM](EXTROM.md), [CHKSLZ](CHKSLZ.md); [CALSLT](../../bios/CALSLT.md),
[slots](../../concepts/slots.md).

## How it was measured

> **Spec:** DRAFT 1

Measured on the HB-F900, NMS 8250 and FS-A1WSX (the same on all three;
[xextrom.asm](../../../probes/bios/spec/xextrom.asm) cases 7-11 and 15,
[evidence/AE_xextrom_msx2.out](../../../evidence/AE_xextrom_msx2.out), decoded by `evidence/xextrom_decode.py@75c35e018`).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface.**
- In: IX = the sub-ROM address, with IX also pushed on the stack [P A1]; the worked example (INIPAL, in
  App. 1's notes) has the caller `PUSH IX` and then `JP SUBROM` [P A1].
- Out: whatever the routine returns [P A1]. The alternate set and IY "reserved", as EXTROM [P A1].

**Measured** [M] (the published pattern, from a routine the probe CALLs; identical on all three references):
- **IX on return = the word pushed before the jump** -- $A5A5 in cases 7, 9-11, 15, $1234 in case 8 -- not the target
  and not the routine's IX; the return lands in the code that CALLed the pattern, with SP back at its value before that
  CALL [M 7-11, 15].
- **Everything else as [EXTROM](EXTROM.md):** A, F, BC, DE, HL and IX (= the target) reach the routine, IY and the
  alternates do not; AF, BC, DE, HL come back from the routine, IY and the alternates are the caller's; the routine
  runs with interrupts off and only page 0 switched; on return interrupts are on if they were on at entry (case 9),
  else the routine's state (off in case 7, on after the routine's EI in case 10); the slots as before [M 7-11].
- With the real sub-ROM: GETPLT through SUBROM gives B $A3, C $06 (the palette set by SETPLT through EXTROM) and IX the
  pushed $A5A5 [M 15]. From page 2 RAM the same (case 11) [M 11].
- **Stack:** the routine's SP is 28 bytes below the SP at the `JP SUBROM` (the pushed IX already on it) [M 7-11] --
  the same 28 as EXTROM's below the SP at its `CALL` instruction (an expanded EXBRSA slot); counted from the last word
  the caller put on the stack (the pushed IX here, the CALL's return address there), the two are 28 and 26.
