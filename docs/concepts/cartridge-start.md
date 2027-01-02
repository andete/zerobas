<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# How a cartridge starts

← [Concept pages](README.md) · [Slots](slots.md) · [What a disk ROM expects](disk-rom-host.md)

At power-on the machine looks for ROMs in every slot and lets each one start. Then it goes on to BASIC, unless a cartridge keeps the machine for itself. This page is for
people who write a cartridge, or want to know why one behaves as it does.

It was measured with small cartridges of our own on six original machines in openMSX: the Philips VG-8020, National CF-3300, Philips NMS 8250, Sony HB-F700P, Panasonic FS-A1WSX and FS-A1GT.
Where nothing else is said all six do the same, and so does zerobas. The [differences](#differences-from-the-reference) are at the end.

## The header

A ROM begins with 16 bytes, at `$4000` or `$8000`. A word that is 0 is not used.

| Offset | Name | What it is |
|---|---|---|
| 0 | | the letters `AB` |
| 2 | INIT | the address of a routine to call at the start |
| 4 | STATEMENT | the address of the handler for [`CALL`](../keywords/CALL.md) |
| 6 | DEVICE | the address of the handler for [a device name](files-and-devices.md#how-a-cartridges-device-is-called), as in `OPEN "NAME:"` |
| 8 | TEXT | the address of a BASIC program in the ROM |
| 10 | | six bytes, 0 |

## The order

```mermaid
flowchart TD
    A["power-on"] --> B["the INIT of each ROM:<br>slot by slot, $4000 before $8000"]
    B --> C["H.RUNC: a disk ROM makes itself ready"]
    C --> D["H.STKE"]
    D --> E{"a ROM with TEXT?"}
    E -- yes --> F["its BASIC program"]
    E -- no --> G["the disk, or BASIC's prompt"]
```

- **Slot 1 comes before slot 2**, and in one slot the header at `$4000` before the one at `$8000` ([measured](../../evidence/cartscan_probe.out)). The disk ROM of a machine with a
  built-in drive is mostly in slot 3, so it comes after the cartridges.
- **A ROM of 16 KB can be started twice.** In most cartridges it shows at `$4000` and again at `$8000`, and the machine finds a header at both places. An INIT that takes memory then takes it twice, unless
  it notices that it has run before.
- **Of two BASIC programs the one in the lowest slot runs.**

## What INIT finds

| | |
|---|---|
| Page 0 | the BIOS |
| The page of the header | the cartridge |
| The other pages | the main ROM in page 1, RAM in page 2. So a ROM of 32 KB sees only half of itself |
| Page 3 | RAM |
| C | the cartridge's slot, in the form [`ENASLT`](../bios/ENASLT.md) takes |
| SP | `$F08E` ([measured](../../evidence/cartscan_probe.out)) |
| Interrupts | off |
| BASIC's program | an empty one, in place: `TXTTAB` is `$8001`, `VARTAB`, `ARYTAB` and `STREND` are `$8003` ([measured](../../evidence/initcells_probe.out)) |

**To see all 32 KB**, switch the other page on. In an INIT at `$4000`:

```
        LD   A,C
        LD   H,$80
        CALL $0024      ; ENASLT: page 2 shows the cartridge too
```

On a machine with expanded slots, C has the secondary slot as well, so this works in every slot. For page 1 use `LD H,$40`.

**When INIT is called** in the picture differs: an MSX2 calls just before an interrupt is due, an MSX1 8 to 11 ms after one, and the FS-A1WSX and FS-A1GT 6 ms after one
([measured](../../evidence/initmoment_probe.out)). Some games only work because of it, so zerobas does as the machine of its generation.

## Four ways to start

| Way | Good for |
|---|---|
| INIT does not return | games. Nothing else starts: no disk drive in a later slot, no BASIC |
| INIT sets [`H.STKE`](#starting-with-the-disk-ready) and returns | games and programs that want the disk drives |
| TEXT | a program in BASIC |
| INIT returns, with STATEMENT or DEVICE in the header | extensions of BASIC |

### Starting with the disk ready

A cartridge that needs the disk drives cannot use them from INIT: the disk ROM has not started yet. It puts an inter-slot call to its own routine in the hook `H.STKE` (`$FEDA`) and returns:

```
        LD   A,$F7      ; RST $30, the inter-slot call
        LD   ($FEDA),A
        LD   A,C        ; the cartridge's slot
        LD   ($FEDB),A
        LD   HL,START
        LD   ($FEDC),HL
        LD   A,$C9      ; RET
        LD   ($FEDE),A
        RET
```

`START` is called when every ROM has started. The machine has then not started anything from the disk, not even when there is an `AUTOEXEC.BAS` or MSX-DOS on it, and has not asked
for the date ([measured](../../evidence/stkeboot_probe.out)). On a turbo R the Z80 is on; without a disk ROM it is the R800.

### A BASIC program in ROM

- **The header is at `$8000`** and the program in the same 16 KB, as BASIC has it in memory: a byte 0, then the lines. TEXT points to that 0.
- **The program cannot be changed**, and its variables start at `$C000`, in RAM.
- **It starts after `H.RUNC` and `H.STKE`**, before any title is shown. An original machine sets up the screen as for the prompt: `SCREEN 1` on a Japanese MSX1,
  what the clock chip remembers on an MSX2 and up ([measured](../../evidence/bootorder_probe.out)). A program that wants another screen should say so.
- **A program of more than 16 KB** has to be copied to RAM by INIT. BASIC sets `VARTAB` at the start of the RAM, so move it behind the program in `H.RUNC` or `H.STKE`
  ([measured](../../evidence/cartrunc_probe.out)).

## Memory for an extension

An extension that stays beside BASIC needs some RAM. **Lowering `HIMEM` (`$FC4A`) in INIT is not enough.** BASIC's file buffers are there already, just below `$F380`, and they stay where they are:

| After `HIMEM` was lowered by `$200` in INIT | |
|---|---|
| `HIMEM` | `$F180` |
| BASIC's file buffers (`FILTAB`) | still from `$F16A` up |
| The strings (`MEMSIZ`) | still below `$F168` |

They move below the new `HIMEM` at a `CLEAR 200` or `MAXFILES=`; a `CLEAR` alone leaves them. In a machine with a disk drive they move when the disk ROM takes its own memory.

**Don't take much from `HIMEM` in a machine with a disk drive.** The disk ROM has to fit below it, and some stay out when it does not. Then there are no drives:

| Taken in INIT | CF-3300 | NMS 8250, HB-F700P, FS-A1WSX | FS-A1GT | zerobas, MSX1 to MSX2+ | zerobas, turbo R |
|---|---|---|---|---|---|
| 200 bytes | drives | drives | none | drives | drives |
| 400 bytes | drives | drives | none | drives | drives |
| 512 bytes | none | drives | none | none | drives |

([Measured](../../evidence/cartscan_probe.out); the exact limit of the CF-3300 and zerobas is 473 bytes.)

To have memory at once, lower `MEMSIZ` (`$F672`) and `STKTOP` (`$F674`) by the same amount. BASIC puts its strings and stack below them from then on, and the bytes between the new `MEMSIZ` and the
file buffers are free. This works from INIT and from `H.RUNC` ([measured](../../evidence/runclayout_probe.out)). A `CLEAR 200` or `MAXFILES=` in a program takes them back.

## Differences from the reference

- **Memory taken before the disk ROM starts**: the table [above](#memory-for-an-extension). zerobas follows the CF-3300, on MSX2 and MSX2+ too.
- **A BASIC program** that is announced by a header at `$4000`, with TEXT pointing above `$8000`: the six originals never get to BASIC. zerobas leaves the program out and shows the prompt.

## More

- [`CALL`](../keywords/CALL.md#in-zerobas) and [devices](files-and-devices.md#how-a-cartridges-device-is-called): how the two handlers are called.
- [Adding to BASIC through its hooks](extension-hooks.md): statements without `CALL`.
- [Entries in the BASIC ROM](interpreter-entries.md) that cartridges use.
- [What a disk ROM expects](disk-rom-host.md): the same start, seen from the disk ROM.
