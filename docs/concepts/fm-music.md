# FM music

Every MSX2+ and turbo R has a second sound chip, MSX-MUSIC, with nine channels of FM sound. BASIC reaches it with `CALL MUSIC` and an
extended [`PLAY`](../keywords/PLAY.md). The statements are in the music ROM, so an MSX1 or MSX2 has them too when an MSX-MUSIC cartridge is in a slot.
Machine code has [its own calls](fm-bios.md) in that ROM.

```basic
10 CALL MUSIC
20 CALL VOICE(@0,@6)
30 PLAY #2,"T120L4O4CDEF","L2O3CG"
```

Until `CALL MUSIC` has been given, every other statement on this page is a `Syntax error`.

## The statements

| Statement | What it does |
|---|---|
| `CALL MUSIC[([mode][,[0][,n1[,n2…]]])]` | starts FM music and says which string of `PLAY #2` plays on how many channels |
| `CALL VOICE([@n][,[@n]…])` | gives channels 1 to 9 a voice, 0 to 63. An array's name in place of `@n` gives the channel [the voice in that array](#voices) |
| `CALL VOICE COPY(from,to)` | copies a voice's data to an array, or from an array to voice 63 |
| `CALL PITCH(n)` | the A of octave 4 in hertz, 410 to 459; it starts at 440 |
| `CALL TRANSPOSE(n)` | raises everything by n hundredths of a semitone, -12799 to 12799 |
| `CALL TEMPER(n)` | the tuning, 0 to 21; it starts at 9 (equal temperament). How far each note is from that, in cents: `fm_tunings` in [fmbasic.asm](../../cbios/src/fmbasic.asm) |
| `CALL BGM(n)` | 1: the program goes on while the music plays (as at the start); 0: `PLAY` waits until it is over |
| `CALL PLAY(n,variable)` | is string n still playing? -1 for yes, 0 for no; n = 0 asks for any string |
| `CALL STOPM` | stops the music and puts every string's settings back |
| `CALL AUDREG(register,value[,0])` | writes one register of the chip: 0 to 7, 14 to 24, 32 to 40 or 48 to 56. The others don't exist and are an `Illegal function call` |

`CALL MUSIC` clears all variables, open `FOR` loops and `GOSUB`s, as `CLEAR` does, and takes about 800 bytes from the top of BASIC's memory. Put
it first in a program. A second `CALL MUSIC` starts over with new settings and takes no more memory.

### Which string plays what

| `mode` | Channels for notes | Drums |
|---|---|---|
| 0 | 9 | no |
| 1 | 6 | yes, one string |

The numbers `n1`, `n2`… say how many channels each FM string gets; a string with two channels plays its notes on both, which is louder, or richer
when `CALL VOICE` gives them different voices. Together they may not be more than the 9 or 6 there are. Plain `CALL MUSIC` is
`CALL MUSIC(1,0,1,1,1)`: three FM strings and drums. With a mode but without numbers there is no string for notes: `CALL MUSIC(1,0)` leaves the drums and the PSG.

| Statement | Its strings, in order |
|---|---|
| `PLAY #2,…` or `PLAY #3,…` | the FM strings, then the drums if there are any, then the three voices of the PSG |
| `PLAY #0,…` or `PLAY …` | the three voices of the PSG |

More strings than that is a `Syntax error`; another number behind `#` is an `Illegal function call`.

## The music language on FM

A string on the PSG takes what [`PLAY`](../keywords/PLAY.md) always takes, and after `CALL MUSIC` also `>`, `<`, `&`, `@W` and `N0` (a pause of no
length); `Q`, `@`, `@V` and `Y` are read and do nothing there (`Y` with registers 0 to 200). `{` is refused. An FM string takes this:

| Command | Meaning | Range |
|---|---|---|
| `A` to `G` | a note, with `+`, `#` or `-`, a length and dots behind it. A sharp or flat stays in its octave | length 1 to 64 |
| `N`n | a note by its number. `N0` is the C of octave 1. A length may follow as a variable: `N36=A;` | 0 to 96 |
| `O`n, `>`, `<` | the octave; one up, one down | 1 to 8 |
| `L`n | the length of notes that give none | 1 to 64 |
| `R`n | a rest. `R` alone is a quarter, whatever `L` says | 1 to 64 |
| `&` | ties two notes: the second goes on without a new start | |
| `{`…`}`n | divides the length n over the notes between the braces. The number of notes times n may not be more than 64: `{CDE}21`, not `{CDE}22` | 1 to 64 |
| `Q`n | how much of a note sounds, in eighths | 1 to 8 |
| `T`n | the tempo, in quarters a minute | 32 to 255 |
| `V`n, `@V`n | the volume, coarse and fine | 0 to 15, 0 to 127 |
| `@`n | the voice, for all channels of the string | 0 to 63 |
| `@W`n | goes on for that length without a new note. Without a number, at the end of a string, it takes the length of `L`; on the PSG a quarter | 1 to 64 |
| `Y`r`,`v | writes value v to register r of the chip | registers as with `CALL AUDREG`, 0 to 255 |
| `X`name`;` | plays the string in that variable | |

On a turbo R lengths go up to 96 in place of 64, also between braces, on the drums and on the PSG.

A number may also be `=name;`, a variable's value. Anything else is an `Illegal function call`, and that puts the settings of every string (`T`, `L`,
`O`, `V`…) back to what they were after `CALL MUSIC`: `T120 O4 L4 Q8 V8`, and voice 0.

## Drums

The drum string has letters for five drums, and they need a length at the end. A length of 0 is a sixteenth:

| Letter | Drum |
|---|---|
| `B` | bass drum |
| `S` | snare drum |
| `M` | tom-tom |
| `C` | cymbal |
| `H` | hi-hat |

`"BH8H8SH8H8"` is a bass drum with a hi-hat, a hi-hat, a snare with a hi-hat, a hi-hat. A `!` behind a letter makes that beat an accent, at the volume `@A`n (0
to 15). `T`, `V`, `@V`, `R`, `Y` and `X` work as above.

## Voices

There are 64 voices; their names are in the list at `voices` in [fmbios.asm](../../cbios/src/fmbios.asm). The chip itself has fifteen of them, and those can sound together freely: 0, 2, 3, 4, 5, 6, 9, 10, 12, 14, 16, 23, 24, 33 and 48. The others share the
chip's one free place, so two different ones cannot sound at the same time: the last one chosen is what all of them play. The fifteen cannot be copied
with `CALL VOICE COPY`.

An array for `CALL VOICE` or `CALL VOICE COPY` is any numeric array of at least 32 bytes, such as `DIM V%(15)`. The bytes are those of the MSX Datapack's voice format:

| Bytes | What they are |
|---|---|
| 0-7 | the name |
| 8-9 | how much higher the voice is played, in hundredths of a semitone, low byte first |
| 10 | feedback in bits 3-1 |
| 16, 24 | bits 7-4: tremolo, vibrato, sustained, key scaling; bits 3-0: the multiple. First operator, second operator |
| 17, 25 | bits 7-6: level key scale; bits 5-0: the level |
| 18, 26 | attack, decay |
| 19, 27 | sustain level, release |
| 21 | bits 4-3: the wave forms (zerobas's own place for them) |

```basic
10 CALL MUSIC: DIM V%(15)
20 CALL VOICE COPY(@1,V%)
30 V%(13)=V%(13) OR &HF0: ' the fastest attack
40 CALL VOICE COPY(V%,@63)
50 CALL VOICE(@63): PLAY #2,"CDE"
```

## Differences from the reference

The answers of 494 statements and the notes of 33 tunes are the same as on the Panasonic FS-A1WSX ([statements](../../evidence/fmstmt_probe.out),
[tunes](../../evidence/fmsound_probe.out), [which strings are errors](../../probes/basic/answers/fmstrings.msx2p.out)), and so are the errors and playing times of random strings
on that machine and the FS-A1GT, except for these:

- **The voices sound like their names, not exactly like the reference's.** They are C-BIOS's own; the fifteen in the chip are the same everywhere.
- **`X`name`;` with more music behind it** is refused on the reference. zerobas plays on.
- **`CALL MUSIC(0)`**, which leaves only the PSG: on an FS-A1GT the next `PLAY` hangs or is an `Illegal function call`. It works on the FS-A1WSX and here.
- **An array element with a type sign**, as in `V=B%(1);` or `XB$(1);`, is a `Syntax error` on the reference; zerobas takes it.
- **`CALL VOICE` with an array** puts the voice in the place of voice 63 here. Whether the reference does so too is not measured.
- **Where the wave forms are in a voice's data** on the reference is not known. The published format does not say, and copying a voice there and back works on both.
- **Memory**: `CALL MUSIC` takes 817 bytes, 10 more than on the reference.

## Where it lives

[`cbios/src/fmbasic.asm`](../../cbios/src/fmbasic.asm), in the music ROM; [`romcall.asm`](../../cbios/src/romcall.asm) has what it shares with the turbo R's
[`CALL PCMPLAY`](turbor-statements.md). `PLAY #` comes in through the hook `H.PLAY`. `make fmmusic-acceptance` compares it with the recorded answers.
