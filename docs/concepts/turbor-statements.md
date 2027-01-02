# The turbo R's own statements

A turbo R has three statements no other MSX has. They are in its music ROM, not in BASIC itself, so they start with
`CALL` (or `_`). On other machines they are a `Syntax error`.

| Statement | What it does |
|---|---|
| `CALL PAUSE(ms)` | waits that many milliseconds, 0 to 65535 |
| `CALL PCMPLAY(source,rate[,S])` | plays a sound sample |
| `CALL PCMREC(source,rate[,[level][,[compress][,S]]])` | records one from the microphone |

```basic
10 DEFINT A: DIM A(8000)
20 PRINT "Speak": CALL PCMREC(A,,3)
30 CALL PAUSE(500)
40 CALL PCMPLAY(A,,3)
```

## CALL PAUSE

The wait has the same length whichever processor runs. STOP does not end it. More than 65535 is `Overflow`; -1 counts as 65535.

## The source

- `@first,last`: the addresses of the first and the last byte. Both are included.
- `array,[bytes]`: a numeric array, by its name without brackets. Without `bytes` all of it is used. A string array, an array that does not
  exist, or more bytes than it has is `Illegal function call`.

With `S` at the end the addresses are in video memory, 0 to 131071. For `PCMPLAY` that is the third argument: `(@0,1023,3,S)`. For `PCMREC` it
is the last of all: `(@0,1023,3,,,S)`. In an earlier place `S` is just the variable `S`.

## The rate

| Rate | Samples a second | 16 KB lasts |
|---|---|---|
| 0 | 15750 | 1.0 s |
| 1 | 7875 | 2.1 s |
| 2 | 5250 | 3.1 s |
| 3 | 3938 | 4.2 s |

`PCMREC` refuses rate 0 with `Illegal function call`, unless the processor runs in its fastest mode (R800, DRAM).

## Recording

- `level`, 0 to 127: recording starts at the first sound that loud. The steps are 8 wide, so 1 to 7 count as 0, which starts at once.
- `compress`, 0 or 1: with 1 a stretch of silence takes two bytes, a 0 and its length.

## Playing

- A byte 0 is not a sample. It and the byte after it are a silence of that many samples, 256 for 0. An array full of zeros is therefore a very
  long silence.
- STOP ends the sample, and the program stops with `Break`.

## Which processor BASIC runs on

A turbo R has a Z80, as every MSX, and an R800 that is several times as fast. BASIC takes one at the start, and keeps it:

| At the start | BASIC runs on |
|---|---|
| no disk in the drive, or one that is not formatted | the R800, in its fastest mode (DRAM) |
| a disk made for MSX-DOS 2 | the R800, in the same mode |
| any other disk | the Z80, so that older programs keep their speed |
| a cartridge with a BASIC program, or one that [starts through `H.STKE`](disk-rom-host.md) | the Z80; without a disk ROM the R800 |

Measured ([disks](../../evidence/trbasiccpu.out), [cartridges](../../evidence/stkeboot_probe.out)) on the FS-A1GT and the FS-A1ST; that is the choice between [MSX-DOS 2 and MSX-DOS 1](../../disk2/docs/start.md#on-a-turbo-r).

## No tape

A turbo R has no cassette port. [`CSAVE`](../keywords/CSAVE.md), [`CLOAD`](../keywords/CLOAD.md) and [`MOTOR`](../keywords/MOTOR.md) are a
`Syntax error` there. It still knows the name `CAS:`, but every statement that opens it is `Bad file name`.

## Where this comes from

Measured on the Panasonic FS-A1GT: 108 lines ([probe](../../probes/bios/trcall_probe.py), [results](../../evidence/trcall_probe.out)). zerobas gives the same
answers (`make trcall-acceptance`). The code is [cbios/src/pcmcall.asm](../../cbios/src/pcmcall.asm); the sound itself is made by the BIOS calls
`PCMPLY` (`$0186`) and `PCMREC` (`$0189`).
