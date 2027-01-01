<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `INIT32` ($006F) — set up the 32-column text screen (SCREEN 1)

`INIT32` sets up SCREEN 1, the text screen of up to 32 columns with sprites.

| | |
|---|---|
| **In** | nothing |
| **Uses** | `LINL32` (`$F3AF`): the width; `T32NAM` to `T32PAT` (`$F3BD`-`$F3C5`): where the tables go in VRAM; `FORCLR`, `BAKCLR`, `BDRCLR`: the colours; `CGPNT` (`$F91F`): the font; `CNSDFG`: whether the function keys are shown |

It programs the video chip, copies the font to VRAM, fills the colour table, takes the 32 sprites off the screen, clears the text, puts the cursor at the top
left and draws the function keys when they are on. The rules are on [INITXT's page](INITXT.md).

From the MSX2 on, the call waits until the VDP has just finished a picture, and comes back at that moment ([measured](../../evidence/modeframe_probe.out)). That takes up to one picture, 1/50 or 1/60 second. On an MSX1 it does not wait.

## Differences from the reference

As on [INITXT's page](INITXT.md#differences-from-the-reference): the font, and the function keys at unusual widths (D-INITEDGES).

## On the turbo R

- With the key line on at width 255, row 13 holds "key0" only -- no "key1" at column 34, which every earlier machine writes; at width 0 the name table's sum differs from the FS-A1WSX's. FS-A1GT = FS-A1ST: [AE_trall/xinit.out](../../evidence/AE_trall/xinit.out), [AE_trall/xinit4.out](../../evidence/AE_trall/xinit4.out); the details are on [INITXT's page](INITXT.md).

## How it was measured

> **Spec:** FINAL (2026-11-18)

Together with INITXT: the rules and the runs are on [its page](INITXT.md#how-it-was-measured).
