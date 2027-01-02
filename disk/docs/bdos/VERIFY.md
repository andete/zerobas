<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# VERIFY ($2E) — verify writes on or off

Turns read-after-write checking on or off.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $2E.

## In / Out

| | In | Out |
|---|---|---|
| C | $2E | — |
| E | 0 = off, other = on | kept |

## Behaviour

With VERIFY on, every sector written is read back from the disk. A write of several sectors writes them all first and
then reads them all back, as on the CF-3300: 16 KB takes about 1.7 seconds, 0.9 with VERIFY off. The command `VERIFY ON`
in COMMAND.COM calls this. The state is in $F30D, E as given: on the CF-3300 and on the
VG-8020 with the HBD-F1, and in ours.

## Errors

A sector that does not read back is reported as that write's disk error.

## Our implementation

`verify_body` in [disk/kernel-date.asm](../../kernel-date.asm); the read-back is the loop `dskio_back` in [disk/driver.asm](../../driver.asm).

**Kernel entry:** $55FF, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

- Whether VERIFY is on at the start differs between the originals. The CF-3300 starts with it on, the VG-8020 with a Philips NMS 1200 with it off
  ([measured](https://github.com/andete/zerobas/blob/844cf6fda/evidence/AE_verifydefault.out)). The FS-A1WSX and the FS-A1GT read everything back, also with VERIFY off.
  Ours starts with it off on the MSX1 and MSX2, and with it on on the MSX2+ and turbo R.

## Evidence

Measured on the CF-3300 by watching the disk controller's commands during a COPY under VERIFY OFF and ON. How a machine starts: `make verifystart-acceptance`. Gated: `make verifyread-acceptance` ([the run](https://github.com/andete/zerobas/blob/90a00b6aa5cc/scratchpad/AE_verify4.out)).

## Not yet measured

- A sector that fails its read-back.

**See also:** [RDABS](RDABS.md) · [WRABS](WRABS.md) · [VERIFY](VERIFY.md) · [SETDTA](SETDTA.md)
