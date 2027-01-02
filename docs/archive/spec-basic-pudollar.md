# D-PUDOLLAR — `PRINT USING`'s `$$` floating dollar

**Status:** shipped 2026-09-09. **Measurement:** `evidence/dollar_probe.py@75c35e018`
(`evidence/dollar_run.out@a5bdd1314` before, `evidence/dollar_after.out@a5bdd1314` after).
**Gate:** `probes/basic/basic_probe_pusing.py`, rows `d.*`.
**Knives:** `evidence/pudollar_knives.py@75c35e018` — **3/3 exact, first round**
(`evidence/pudollar_knives.out@a5bdd1314`).

D-USING swept `PRINT USING`'s whole format vocabulary — 14 rows — and found the
implementation broadly right, with **three reference splits and no single
oracle**: two string specifiers the CF-3300 refuses are implemented here
(following the VG-8020), while `$$` was resolved the CF-3300's way. Nothing had
chosen either; both were outcomes. This closes the third one and, with it, the
item's actual finding.

## 1. It is a CAPABILITY gap, not a house style

The 2026-09-04 standing ruling — *a purely presentational reference split ships
the VG-8020 value on both targets* — looks like it settles this row and is the
wrong instrument for it. `$$###` is the **floating-dollar** specifier, not a
literal `$` in a fixed field:

| | rendering of `USING"$$###";42` | reading |
|---|---|---|
| VG-8020 | `  $42` | five columns, the pair's two positions reserved, one spent on a `$` that **floats** against the number |
| CF-3300 | `$$ 42` | the two dollars echoed **literally**, the number right-justified in the remaining three |

🎯 **AND THE PROOF IS ONE ROW UP IN THE SAME PROBE.** `USING"**###";42` reads
`***42` on **all three machines**. `**` and `$$` are the same grammatical
construct — a two-character prefix that reserves its own positions and then
fills or floats — and the CF-3300 implements `**` correctly while echoing `$$`.
That is not a style; it is a **missing case in the CF-3300's own vocabulary**,
and its own `**` row is what says so. So this resolves the ordinary way, the way
`&` and `\   \` already did: **follow the reference that implements the
specifier.**

## 2. The rule, measured

Thirteen rows, three machines. The VG-8020's rule is one sentence: **the `$` is
CONTENT, not padding** — it takes a column from the value, sits immediately
before the digits and after any sign, and the pair adds 2 to the field width
exactly as `**` does.

| row | format · value | VG-8020 | CF-3300 | what it pins |
|---|---|---|---|---|
| `d.basic` | `$$###` · 42 | `  $42` | `$$ 42` | the anchor: 5 columns, `$` against the number |
| `s.wide` | `$$#####` · 42 | `    $42` | `$$   42` | the pair reserves exactly 2, whatever the run |
| `s.full` | `$$###` · 12345 | `%$12345` | `$$%12345` | the `$` **overflows the field** — it is content |
| `s.neg` | `$$###` · −42 | ` -$42` | `$$-42` | sign OUTSIDE the `$`, not ` $-42` |
| `s.dec` | `$$##.##` · 3.5 | `  $3.50` | `$$ 3.50` | floats past the decimal field too |
| `s.ovf` | `$$#` · 1234 | `%$1234` | `$$%1234` | the `%` marker survives |
| `s.comma` | `$$#####,` · 12345 | ` $12,345` | `$$12,345` | and past comma grouping |
| `s.plus` | `+$$###` · 42 | `  +$42` | `+$$ 42` | the sign specifier may PRECEDE the pair |
| `s.one` | `$###` · 42 | `$ 42` | `$ 42` | **refs agree**: a lone `$` is a literal |
| `s.last` | `##$` · 42 | `42$` | `42$` | **refs agree**: so is a trailing one |

`s.full` is the row that separates "the `$` is a pad character" from "the `$` is
content", and it is the reason the implementation counts it into the LENGTH
rather than emitting it from the pad loop: counted that way, the ordinary
`jr c,pet_over` fires and the overflow marker costs no code of its own.

## 3. Where the code went, and what it cost

Recognition and width live in `basic/pu-render.inc` (`ptf_dollar`,
`ptf_num_fill`), which is a **sub-ROM page-0 tenant**; the emit lives in
`overflow/printusing.asm`'s `pu_emit_tenant`, which D-PUEMIT had already moved
sub-side. So the whole specifier is a sub-ROM change with one resident byte.

**The flag has no home in `PU_FLAGS`, which is FULL** — bit0 trailing separator,
bit1 wrapped, bit2 `**`, bits3–5 the sign specifier, bit6 `.`, bit7 `,` and
D-PUEXP. It rides **`PU_TYPE` bit 2** instead: that byte holds four field types
in bits 0–1 and had six bits free, and the floating dollar is a **modifier on
the numeric type** rather than a type of its own. Every reader therefore masks —
`and $03` for the type, `and $04` for the flag — and that one `or a` → `and $03`
in `basic/printusing.asm` is the entire resident cost.

**Cost: main page 1 130 → 129 B (1 B). Sub page 0 1313 → 1184 B (129 B).**
⚠️ The estimate written before building was ~60 sub-ROM bytes; the measurement is
129. The estimate was short and is recorded as short.

## 4. The pair without a `#` behind it

`**` and `$$` are whole fields by themselves: `$$`;5 is `$5` and `**`;5 is `*5`
([measured](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/before_error_files.out)). `###$$`;42 is ` 42`, because
the text behind the last value ends where the next field starts. `**$$###`;42
is `$42$`: the field is `**$`, the next `$` is text, and `###` is the next
field. The CF-3300 has `**` but not `$$`; zerobas follows the VG-8020.

## 5. Knives — 3/3, and the asymmetry is the evidence

```
K-PD1  the pair stops counting toward the width   moved 7  -- NOT s.full, NOT s.ovf   PASS
K-PD2  the emitted character becomes a space      moved 9  -- INCLUDING both of them  PASS
K-PD3  the `$` goes BEFORE the sign               moved 2  -- s.neg and s.plus only    PASS
```

Eight rows went green together, which is equally consistent with one of the
three changes doing all the work. `s.full` and `s.ovf` are what separate the
first two claims: both are **already overflowing** (`$$###` with 12345, `$$#`
with 1234), so narrowing the field by two cannot change them — they read `%$…`
either way — while killing the `$` itself does, because the character is part of
what overflows. K-PD3 then moves exactly the two rows that HAVE a sign. Had the
arms moved the same rows, the claims would be indistinguishable and two of the
three unproven.

⚠️ **The predictions include `x.dollar` and `s.stardol`, which the gate never
scores.** They are still rows in the survey table, so a knife sees them move —
and D-PUSTAR's round 1 read FAIL on both arms for exactly this reason: the arms
were right and the prediction was short.

## 6. The gate needed a category it did not have

All eight in-scope rows are reference SPLITS, and `basic_probe_pusing.py` scored
only rows where the two references AGREE — splits went to `NO_ORACLE`, printed
and never scored. Pinning `$$` therefore needed a third category, `CHOSEN`,
naming the reference a documented call selected.

🔴 **AND ITS ABSENCE WAS ALREADY COSTING TWO ROWS.** `x.amp` (`&`) and
`x.slash` (`\   \`) have followed the VG-8020 since the verb was written, on
exactly this capability argument — the CF-3300 raises `ERR 5` on two string
specifiers it does not implement — and both sat in `NO_ORACLE`. That is shipped,
deliberate behaviour that **no gate could redden**. They are now `CHOSEN` too, so
the extension pins **nine** rows rather than the seven this change is about.

⚠️ A row may join `CHOSEN` only if the choice is written down where a person can
read it: `$$` here, the two string rows in D-USING. **A split resolved in a
commit message is not resolved.**
