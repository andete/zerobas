<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `ERAFNK` ($00CC) — erase the function-key line

`ERAFNK` takes the function keys off the screen: it sets `CNSDFG` to 0 and clears their row. [DSPFNK's page](DSPFNK.md) has the rest.

## Differences from the reference

The values left in A and F, as on [DSPFNK's page](DSPFNK.md#differences-from-the-reference). They are not documented.

## How it was measured

> **Spec:** FINAL (2026-11-18)

Together with DSPFNK: the rules and the runs are on [its page](DSPFNK.md#how-it-was-measured).
