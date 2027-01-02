<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# BUFIN ($0A) — read a line

Reads a line from the keyboard into a buffer, with echo and line editing, until Return.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $0A.

## In / Out

| | In | Out |
|---|---|---|
| C | $0A | — |
| DE | the buffer; byte 0 = the most characters to accept | kept |
| buffer +1 | — | the number of characters typed |
| buffer +2.. | — | the characters, then $0D |

## Behaviour

The characters are echoed as they are typed. Return ends the line: its $0D is stored after the text (not
counted), and it echoes as a carriage return alone, with no line feed.

### The template

What the buffer holds when BUFIN is called is the **template**: its count (byte 1) and characters. The
editing keys copy from it, so a program that calls BUFIN again with the same buffer gets the last line back on
RIGHT or DOWN; COMMAND.COM does this at `A>`. There is no template when the count is above the maximum (on the
CF-3300 and the HB-F700P also when it equals it), or when no $0D stands behind the counted characters. The template is
not touched while the line is typed: the line is built at $F459 and copied into the buffer at Return.

```mermaid
flowchart LR
    T["the caller's buffer<br/>+1 count, +2.. text<br/>(the template)"] -- "RIGHT, DOWN, SELECT copy" --> L["the line, at $F459"]
    K["typed keys"] --> L
    L -- "Return: count, text, $0D" --> T
```

Under MSX-DOS the editing keys are:

| Key | What happens |
|---|---|
| RIGHT, Ctrl-\ | copies one template character |
| DOWN, Ctrl-_ | copies the rest of the template |
| DEL | skips one template character |
| INS, Ctrl-R | insert on / off: inserted keys use no template position; at the template's end they append |
| SELECT, Ctrl-X, then a key | copies up to that key's next place in the template, not including it (from the character after the current one); not there: nothing |
| CLS, Ctrl-L, then a key | skips up to it, the same way |
| HOME, Ctrl-K | echoes `@` and a new line, which starts below the old one; the line typed so far becomes the template, in the buffer already, with its $0D |
| BS (Ctrl-H), LEFT | erases the last character (BS, space, BS on the screen; twice for a control key, shown as `^E`) and backs the template up one, unless insert is on |
| Ctrl-U, ESC, UP | start the line over, at the template's start |
| Ctrl-J | a new screen line (CR LF), which starts below the old one; nothing stored, the template position unchanged |
| GRAPH and a key, for a graphic character of two bytes ($01, then $40 to $5F) | both bytes are stored and the character is shown; see below |
| Ctrl-F | nothing |
| a typed key | stored and echoed; it uses up one template position |
| Ctrl-C | MSX-DOS's break handler (BREAKV) prints `^C` through [$535D](../fixed/535D.md) and ends the program: `A>`, or in a batch file "Terminate batch file (Y/N)?" |
| Ctrl-P / Ctrl-N | printer echo on / off (the flag at $F23B); the key is not stored |
| Ctrl-E, Ctrl-S | stored, and echoed as `^E` / `^S` (but see below) |

A graphic character of two bytes counts as one character: RIGHT copies both bytes, DEL skips both, BS removes both, and typing
one uses up one template character. With only one place left in the buffer it is dropped. A $01 with any other byte behind it is
dropped, and that byte is taken as a key of its own. SELECT and CLS search byte by byte, so a plain `B` ($42) is also found
as the second byte of a graphic character ($01 $42); a graphic character as their key is found as a pair.

Each copied character is echoed as if typed. A full line takes no more keys, and its $0D is not stored; with a maximum of 0 the
buffer stays as it was.

The echo makes [CONOUT](CONOUT.md#console-checks-during-output)'s console checks for a key that waits already, typed ahead: a Ctrl-S there
is not stored, it pauses and takes the key after it along. While the printer echo is on, everything the editor writes goes to the
printer, the BS, space, BS of an erased character too.

## Errors

None.

## Differences

- SELECT with room for one more character, where that is the first half of a graphic character: ours stores the $01 alone, the
  originals store nothing.

## Our implementation

`conin_line_body` in [disk/kernel-dirsearch.asm](../../kernel-dirsearch.asm), the reference's design: the line at $F459 (in KBUF,
idle under MSX-DOS), the template left in the caller's buffer until Return, and the edit's state in registers
(B the line's length, C the maximum, D the insert flag in bit 0 and above it the column where the line starts, E the template characters left, HL the template
position), with only the template's length in a cell. A table, `ed_keys`, names the keys with a routine of their own;
every other key is stored and echoed by `ed_put`, [disk/kernel-basent.asm](../../kernel-basent.asm).

**Kernel entry:** $50E0, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the NMS 1200 and the CF-3300 (the buffer and echo) and on the CF-3300 (each editing key). Gated:
`make seqpos-acceptance` (the keys, the template and the graphic characters, as recorded on six original machines),
`make bdos-acceptance` (BUFINX, BDOSXK), `make bufinctl-acceptance` (11 keys), `make dosctl-acceptance`
(Ctrl-C and Ctrl-P at the `A>` prompt).

Raw logs: one hex record per call (A, F, HL, the key buffer pointers, the cursor), the reference's line first; the cases are listed in the probe's header comment.
- "HI" + Return: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbcon1.asm)
- Started at another column: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbcon3.asm)
- [Each editing key on the CF-3300](https://github.com/andete/zerobas/blob/a89a93d15194/scratchpad/AE_bufinctl_keys.out): `AB`, the key, `CD`, and the line read after.
- Graphic characters, the editing keys and small buffers on six original machines: [conkeys_probe.out](https://github.com/andete/zerobas/blob/fe7d05fd064a/evidence/conkeys_probe.out) ·
  [probe](https://github.com/andete/zerobas/blob/f41fda9d99c2/evidence/conkeys_probe.py)
- [The keys that wait, at each console call](https://github.com/andete/zerobas/blob/fe7d05fd064a/evidence/conkeys_probe.out), six original machines alike · [probe](https://github.com/andete/zerobas/blob/f41fda9d99c2/evidence/conkeys_probe.py)
- [Each key on both machines](https://github.com/andete/zerobas/blob/4c723b2d7ba6/scratchpad/AE_bufctl_probe1.out).
- The template keys, CF-3300 against ours, one row per key sequence: [AE_buftmpl.out](https://github.com/andete/zerobas/blob/e27c5098a126/evidence/AE_buftmpl.out),
  [AE_buftmpl_qrqs.out](https://github.com/andete/zerobas/blob/e27c5098a126/evidence/AE_buftmpl_qrqs.out) (SELECT / CLS over a repeated character, BS, UP) ·
  [probe](https://github.com/andete/zerobas/blob/9d34f5ab9751/evidence/buftmpl_probe.py). Where the reference builds the line (write watchpoints on the buffer
  and on $F459, registers only): [AE_buftmpl_watch.out](https://github.com/andete/zerobas/blob/e27c5098a126/evidence/AE_buftmpl_watch.out).

## Not yet measured

Nothing.

**See also:** [CONIN](CONIN.md) · [DIRIN](DIRIN.md) · [INNOE](INNOE.md) · [DIRIO](DIRIO.md) · [BUFIN](BUFIN.md) · [CONST](CONST.md)
