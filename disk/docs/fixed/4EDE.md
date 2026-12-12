<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# $4EDE — an entry the MSX-DOS boot calls

One of the 21 disk-ROM addresses the reference's MSX-DOS loader and shell were seen to call while COMMAND.COM loads.

**Called by:** the MSX-DOS 1 loader or shell, during the COMMAND.COM load, on the CF-3300.

## What it must do

Return. MSX-DOS reaches its `A>` prompt on our ROM with a bare return here.

## Our implementation

A bare `ret` at $4EDE itself, in [disk/kernel.asm](../../kernel.asm): one byte, so the code after it may follow at once.

## Evidence

[§5.3 of the kernel spec](https://github.com/andete/zerobas/blob/5083a3030fd9/docs/archive/disk/spec-diskrom-kernel.md#53-the-call-surface--a-cluster-of-shared-kernel-entries): the list of 21, which of them are shared across seven vendors.

## Not yet measured

- What the CF-3300's code there does, and whether anything after the boot calls it. Tracked in D-PINWORTH.

**See also:** [Index by address](../index-by-address.md) · [$5C11](5C11.md), the worked example of a pin
