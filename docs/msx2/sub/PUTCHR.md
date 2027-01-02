<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `PUTCHR` (sub-ROM $0139) — put a character into the key buffer

`PUTCHR` puts a character in the keyboard buffer, as if it had been typed. [CHGET](../../bios/CHGET.md) then returns it. On a Japanese machine it can also turn Latin letters into kana. On the European machines, Philips NMS 8250 and Sony HB-F700P, it does nothing at all.

| | |
|---|---|
| **In** | A: the character. Z flag set: put it in as it is. Z clear: turn it into kana when bit 0 of `MODE` is set |
| **Out** | Z flag: set when the buffer was full. Interrupts are on |
| **Changed** | AF, HL |
| **Kept** | BC, DE, IX, IY |
| **Uses** | `KEYBUF` (`$FBF0`), `PUTPNT` (`$F3F8`), `GETPNT` (`$F3FA`); for kana also `MODE` (`$FAFC`), `CHRCNT` (`$FAF9`), `ROMA` (`$FAFA`, two bytes) and `KANAMD` (`$FCAD`) |

When the buffer is full the new character is lost. The handbook doesn't list this entry.

This is a call in the sub-ROM: put its address, `$0139`, in IX and call [EXTROM](../main/EXTROM.md).

## Kana from Latin letters

With SHIFT held, the KANA key of a Japanese MSX2 or later starts a mode in which Latin letters type kana. The machine sets bit 0 of `MODE` and sends each typed character through `PUTCHR` with the Z flag clear.

A vowel gives its kana at once. A consonant waits until the syllable is complete: `K` puts nothing in the buffer, and the `A` after it gives か. `CHRCNT` holds how many letters wait and `ROMA` holds which ones, as capitals.

| Typed | Result |
|---|---|
| `KA` `SI` `TU` `HU` | か し つ ふ |
| `SHI` `CHI` `TSU` `FU` `JI` | し ち つ ふ じ |
| `KYA` `SHU` `CHO` `JA` | きゃ しゅ ちょ じゃ |
| `FA` `VI` `THI` `DHI` | ふぁ う゛ぃ てぃ て゛ぃ |
| `LA` `LYA` | the small ぁ ゃ |
| `KKA` | っか: the same consonant twice gives a small っ |
| `NN`, or `N` before another consonant | ん |
| `NYA` | にゃ |
| `X` | the long vowel sign ー, whatever waits |

The case of the last letter decides between hiragana (`a`) and katakana (`A`); the call writes it in bit 7 of `MODE` (1 is katakana) and doesn't read it. The voiced and half-voiced marks are characters of their own, so が is two characters.

At most two letters wait. When a third consonant comes, the first one is dropped. Any character that isn't a letter drops all of them, and a few signs change:

| | Becomes |
|---|---|
| `KANAMD` not 0 (a JIS keyboard) | `@` ゛, `[` ゜, `\` ー, `{` 「, `}` 」, `<` 、, `>` 。, `?` ・ |
| `KANAMD` 0 (a keyboard with the kana in dictionary order) | `:` ゛, `]` 。, `{` 「, `*` ー, `}` 」, `>` 、, `?` ゜, `_` ・ |

The function keys don't go through `PUTCHR`, so their texts stay as they are. The whole table, each waiting state with each character, is in [romaji_probe.out](../../../evidence/romaji_probe.out).

## Differences from the reference

None. C-BIOS has one sub-ROM for all countries, so it looks at the character set of the main ROM, and only works on a Japanese machine.

## On the turbo R

On the FS-A1GT and FS-A1ST: every byte a case writes is as on the FS-A1WSX, on both models; the only difference is the capture's last byte, which no case writes (power-on RAM) ([AE_trall/xsubpch.out](../../../evidence/AE_trall/xsubpch.out), [AE_trall/xsubpch2.out](../../../evidence/AE_trall/xsubpch2.out), [AE_trall/xsubpch3.out](../../../evidence/AE_trall/xsubpch3.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Not measured

- Why the NMS 8250 differs (a different sub-ROM revision, or a condition its routine tests) — every input measured
  gave no change there.
- Hooks: whether the routine passes through a hook (none watched).
- Stack depth and time.
- The registers after a character that was turned into kana.

## Related pages

The MSX1 [CHGET](../../bios/CHGET.md), [CHSNS](../../bios/CHSNS.md), [KILBUF](../../bios/KILBUF.md) (the key buffer's
reader side).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubpch.asm](../../../probes/bios/spec/xsubpch.asm), [xsubpch2.asm](../../../probes/bios/spec/xsubpch2.asm); [evidence/AE_xsubpch_msx2.out](../../../evidence/AE_xsubpch_msx2.out), [evidence/AE_xsubpch2_msx2.out](../../../evidence/AE_xsubpch2_msx2.out); round 3 [xsubpch3.asm](../../../probes/bios/spec/xsubpch3.asm), [evidence/AE_xsubpch3_msx2.out](../../../evidence/AE_xsubpch3_msx2.out); decoded by [evidence/xsubpch_decode.py@3934b4f4d](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/xsubpch_decode.py)). **The references disagree:** the NMS 8250 does nothing.

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Case numbers `[M r n]` are the decoders': r = `xsubpch` (round 1: the screen, cases 0-19), `xsubpch2` (round 2:
the key buffer, cases 0-10) or `xsubpch3` (round 3: other BC / DE, pointers outside the buffer, cases 0-3). Rounds 2
and 3 fill KEYBUF[i] with $80 + i and $FC18-$FC1A with $E1-$E3, and set PUTPNT / GETPNT ($F3FA) per case; rounds 1
and 2 enter with BC $B1C2, DE $4E5F, round 3 with BC 0 / DE $FFFF, BC $1234 / DE $5678 and BC $B1C2 / DE $4E5F.

**Interface.**
- Not published: the handbook's sub-ROM listing goes from VDPSTA ($0131) to SETPAG ($013D) [P App. 1, SUB-ROM].
  An entry on all three references [M xsubpch 0-19].
- In: **A = the character** (stored as given: $51, $52, $00, $0D, $FF, ...) [M xsubpch2 0, 1, 5, 6, 7]. HL, the
  cursor and the screen mode are not inputs: in every round-1 case, whatever HL, cursor or mode, HL comes back one
  higher than in the case before ($FBF1, $FBF2, ... $FC04) — PUTPNT advanced once per call [M xsubpch 0-19].
- Out (HB-F900, FS-A1WSX): **HL = PUTPNT + 1, wrapped** (PUTPNT $FC17 → $FBF0, $FB17 → $FBF0), also when the
  buffer is full and PUTPNT is not advanced [M xsubpch2 0-4, 9, 10; xsubpch3 0-3]; A = the low byte of GETPNT
  ($F0, $00, $F6, $10, $19 for GETPNT $FBF0, $FC00, $FBF6, $FC10, $FB19) [M xsubpch2 0-10; xsubpch3 0-3];
  **F = the flags of `CP L`** with that A and L = the low byte of the new HL — Z set exactly when the buffer was
  full (F $62 and $4A full; $B3, $92, $23, $93, $9A otherwise; all 15 values are those flags, bits 5 / 3 from L)
  [M xsubpch2 0-10; xsubpch3 0-3]. BC, DE, IX ($0139) and IY kept (BC $B1C2 / $0000 / $1234, DE $4E5F / $FFFF /
  $5678) [M xsubpch2 0-10; xsubpch3 0-3].
- Interrupts on return (HB-F900, FS-A1WSX): **ON**, entered with DI or EI [M xsubpch 0-19; xsubpch2 0-10; xsubpch3 0-3].

**Behaviour** (HB-F900 and FS-A1WSX; the same on both).
- **(PUTPNT) := A, always** — also when the buffer is full (PUTPNT + 1 = GETPNT, also across the wrap): the byte
  at PUTPNT is written there too, and PUTPNT stays [M xsubpch2 0-7, 9, 10; xsubpch3 0-3 ($FB17 too); full: xsubpch2 3, 4; xsubpch3 1, 2]. That slot is not part of
  the waiting characters (GETPNT .. PUTPNT − 1), so a full buffer loses the new character and keeps the old ones
  [M xsubpch2 3, 4: CHGET then returns the oldest one, $86 / $80].
- **PUTPNT := PUTPNT + 1**, and $FBF0 when the new value's **low byte** is $18 (PUTPNT $FC17 → $FBF0 [M xsubpch2
  2]; also PUTPNT $FB17 → $FBF0, so the test is not "= $FC18" [M xsubpch3 3]); unless the new value's **low byte**
  equals GETPNT's low byte (full), then PUTPNT is kept [M xsubpch2 3, 4]: with PUTPNT $FC18 and GETPNT $FB19 the
  buffer counts as full and PUTPNT stays $FC18, so the test is not a 16-bit compare [M xsubpch3 2]. Inside the
  buffer ($FBF0-$FC17) the low bytes are all different, so both 8-bit tests give the 16-bit answer there. A PUTPNT
  already past the buffer ($FC18) is not pulled back: A is written at $FC18 and PUTPNT becomes $FC19 [M xsubpch2 9].
- **The character is then read back by CHGET:** CHSNS reports a character waiting, and CHGET returns A when the
  buffer was empty before (A $51, $00, $0D, $FF, $57), GETPNT advancing past it [M xsubpch2 0, 5-8, 10].
- **GETPNT is not changed** by the call [M xsubpch2 0-10]; the rest of KEYBUF and $FC18-$FC1A are not changed
  [M xsubpch2 0-10].
- **No screen output:** in SCREEN 0 (width 40 and 80), SCREEN 1 and SCREEN 5, for printable characters, control
  characters (CR, LF, BS, FF, ESC, DEL, TAB, $01) and the cursor at the last column / bottom right, no VRAM byte of
  the name table (SCREEN 5: the 27136-byte bitmap) changes, and CSRX / CSRY, LINTTB, CNSDFG, ESCCNT, GRPACX and GRPACY
  stay as found [M xsubpch 0-19].

**The NMS 8250** does none of this: every register comes back as it went in (A, F $C5, HL, IX $0139), the
interrupt state is kept (off when entered with DI, on with EI), and KEYBUF, PUTPNT, GETPNT, VRAM and the cells
above are unchanged [M xsubpch 0-19; xsubpch2 0-10; xsubpch3 0-3] — the capture is byte-identical to C-BIOS's on every case
(`SAME` in the msx2eu row of all three run files).

**Kana from Latin letters** (HB-F1XD, FS-A1WSX and FS-A1GT; the same on all three) [M
[romaji_probe.out](../../../evidence/romaji_probe.out)]. The probe sets CHRCNT, ROMA, MODE and KANAMD, calls PUTCHR through EXTROM and
reads the key buffer and those cells: 50 waiting states with each of the 52 letters, two with each other character. With the Z
flag set, or with bit 0 of MODE clear, the character goes in as it is and the waiting letters stay. The keys themselves, with SHIFT, CTRL,
GRAPH and CAPS and the ways to start and end the mode, are in [kanakey_probe.out](../../../evidence/kanakey_probe.out).

**The last round** [M] (2026-12-22, 35 cases over KYKLOK and PUTCHR, [xkana.asm](../../../probes/bios/spec/xkana.asm),
[evidence/AE_xkana_msx2_decoded.out](../../../evidence/AE_xkana_msx2_decoded.out)) confirms the rules above:

- The NMS 8250 (European) does nothing for KYKLOK and for PUTCHR; the two Japanese machines do both.

The tests are `make msx2stage-acceptance` and `make keytrap-acceptance`.
