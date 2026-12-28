<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `INLIN` ($00B1) — read a line from the cursor's column

`INLIN` lets the user type and edit a line, as [PINLIN](PINLIN.md) does, and returns it from the column where the cursor was. A program can so print a
question first and get only the answer. PINLIN's page has the rest: the registers, the editing keys and how it was measured.

## Differences from the reference

None, apart from the two undocumented bits of F that [PINLIN's page](PINLIN.md#differences-from-the-reference) names.

## On later generations (MSX2, MSX2+)

As [PINLIN's page](PINLIN.md#on-later-generations-msx2-msx2) states for INLIN: every rule holds on the HB-F900 and NMS 8250 (MSX2) and the FS-A1WSX (MSX2+).

## How it was measured

> **Spec:** FINAL (2026-11-18)

Together with PINLIN: the rules and the runs are on [its page](PINLIN.md#how-it-was-measured).
