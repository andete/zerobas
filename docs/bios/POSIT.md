<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `POSIT` ($00C6) — place the cursor

`POSIT` moves the text cursor.

```
        LD   H,10       ; column 10
        LD   L,5        ; row 5
        CALL $00C6
```

| | |
|---|---|
| **In** | H: the column, L: the row, both counted from 1 |
| **Out** | nothing. `TTYPOS` (`$F661`), BASIC's print column, follows: the column, counted from 0 |
| **Changed** | AF |

A column of 0 or beyond the width becomes the last column. A row of 0 or below the screen becomes the last row, which is the one above the function keys when
those are shown. In SCREEN 2 and 3 nothing happens.

It was measured together with [CLS](CLS.md), and the rules are on that page.

## Differences from the reference

The values left in A and F, as on [CLS's page](CLS.md#differences-from-the-reference). They are not documented.

## How it was measured

> **Spec:** FINAL (2026-11-17)

Together with CLS: the rules and the runs are on [its page](CLS.md#how-it-was-measured).
