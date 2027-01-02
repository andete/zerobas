# Japanese text

The MSX has two sets of Japanese characters. The half-width katakana are single characters of the ordinary character set of a Japanese MSX. The *kanji*,
and with them hiragana, full-width letters and signs, are 16 dots wide and come from a font ROM of their own. In a string each of those takes two bytes.

BASIC has three things for them:

- [`PUT KANJI`](../keywords/PUT.md) draws one character on a bitmap screen, on MSX2 and up;
- ten `CALL` statements work on strings with such characters in them, on MSX2+ and turbo R;
- `CALL KANJI` makes the text screen show them, on MSX2+ and turbo R.

To the `CALL` statements on this page an MSX1 or MSX2 answers `Syntax error`, a Japanese one too.

```basic
10 SCREEN 5:X=0
20 A$="":FOR I=1 TO 3:READ C$
30 CALL KNJ(K$,C$):A$=A$+K$:NEXT
40 CALL KLEN(N,A$)
50 FOR I=1 TO N:CALL KMID(K$,A$,I,1)
60 CALL JIS(J$,K$)
70 PUT KANJI(X,0),VAL("&H"+J$)
80 X=X+16:NEXT
90 GOTO 90
100 DATA 467C,4B5C,386C
```

This makes a string of three kanji from their codes, 日本語, and draws it.

## The text screen: `CALL KANJI`

```basic
CALL KANJI
PRINT CHR$(&H93)+CHR$(&HFA)+CHR$(&H96)+CHR$(&H7B)
```

prints 日本. From here on `PRINT`, `LIST`, `INPUT` and the line editor all know kanji. A kanji takes two places in a line, and the editor's DEL, BS and the
cursor take it as a whole. The screen is a picture of `SCREEN 5` or 7, but to BASIC it is `SCREEN 0`, also after `SCREEN 1`, so `PUT SPRITE`, `SPRITE$` and `CLS` are error 5 ([recorded](../../probes/basic/answers/kanjisprite.msx2p.out)): `SCREEN 0` clears it, and after a program's
graphics screen the prompt is back in kanji.

| Statement | Letters | Rows, with the function keys | Longest line |
|---|---|---|---|
| `CALL KANJI` or `KANJI0` | 8 dots wide | 13 | 64 |
| `CALL KANJI1` | 6 dots | 13 | 80 |
| `CALL KANJI2` | 8 dots | 24, the picture interlaced | 64 |
| `CALL KANJI3` | 6 dots | 24, interlaced | 80 |

- **`CALL ANK`** goes back to the ordinary text screen. Without kanji mode it does nothing.
- **`CALL CLS`** clears the screen; so does `PRINT CHR$(12)`. The statement `CLS` is an `Illegal function call` in the kanji mode.
- **`CALL PALETTE(colour,red,green,blue)`** changes a colour, each part from 0 to 7, and `CALL PALETTE` gives the standard colours. They work in every mode.
  `COLOR=(…)`, `COLOR=NEW`, `COLOR=RESTORE` and `COLOR` alone are an `Illegal function call` in the kanji mode. `COLOR 15,4` works, for what is printed after it.
- **The length of the line** at the start follows from `WIDTH` and the size of the letters, 6 dots in `SCREEN 0` and 8 in `SCREEN 1`: letters of the same size keep `WIDTH`'s number. From `SCREEN 0` to letters of 8 dots it is four fifths of that, rounded down (32 from `WIDTH 40`, 31 from `WIDTH 39`), and from `SCREEN 1` to letters of 6 dots five fourths (40 from `WIDTH 32`). It is never below 26. After it `WIDTH` takes 26 up to the longest
  line. Above 32 or 40 letters the picture is `SCREEN 7`. A shorter line stands in the middle. `WIDTH` always clears the screen here, also with the width it has already.
- **Kana you type** with the KANA key on, or in Latin letters after SHIFT+KANA, are full-width hiragana in the kanji mode. A program gets them from `INPUT$` and `INKEY$` as two bytes, one at a time.
  Katakana (CAPS on) and the marks `ー`, `゛` and `゜` stay half-width, one byte. GRAPH with a key types nothing. This also holds in a graphics mode, until `CALL ANK`.
- **On the printer** the text is in the code of a kanji printer: `ESC K`, then two bytes for each character, and `ESC H` before the end of the line. A kanji goes as its two bytes in JIS, a letter as 0 and its own code, a
  control character as it is. This holds for `LPRINT`, `LLIST`, a file on `LPT:`, programs that call [LPTOUT](../bios/LPTOUT.md), and MSX-DOS. To send a printer your own bytes, set `$F418` first: `POKE &HF418,1`. `CALL ANK` ends it.
- **The first `CALL KANJI` clears the variables**, as `CLEAR` does, and takes some memory, which `CALL ANK` does not give back. Later ones, also after `CALL ANK`, clear only the screen. `CALL SYSTEM` keeps the kanji mode: MSX-DOS then ends below that memory, so a program there has a little less.
- **File names** can have kanji in them: `SAVE "日本"`. Small letters in a name become capitals, but the byte behind the first half of a kanji stays as it is. A kanji has to fit as a
  whole in the eight characters of the name or the three behind the dot: otherwise a new file is `Too many files`, and an old one `File not found` ([recorded](../../probes/basic/answers/kanjinames.msx2p.out)). After `CALL ANK` the bytes are letters again,
  so such a file may then not be found. The disk ROM knows by the four bytes at [`$F30F`](../../disk/docs/overview/work-area.md).
- **`PRINT USING` on a turbo R** prints a kanji of the format as it is, also when its second half looks like the sign of a field: `PRINT USING CHR$(&H81)+"##";5` is a first half with its second,
  then a field of one digit ([recorded](../../probes/basic/answers/kanjiusing.tr.out)). An MSX2+ takes the bytes one by one, as BASIC does without the kanji mode.
- **A first half without its second.** Any character from 32 on behind a first half counts as the second one; if together they are no kanji, two places stay empty. A
  control character makes it forget the first half.
- **At the end of a line** a kanji that needs one place more goes to the next line. The place that stays free is no part of the text. When you insert or delete something before it, the editor lays the rest of the line out again: the kanji comes back when there is room for it, and others may go to the next line.
- **Half a kanji.** `PRINT` over one half of a kanji leaves the other half on the screen. Typing over it in the editor takes both away. With the cursor on the second half, DEL
  takes the kanji away and BS the character before it.
- **BS, DEL and cursor left** from the start of a line step over a place that stayed free at the end of the line above.
- **CTRL+B and CTRL+F** take every kanji as part of a word, a full-width space too, and also the free place at the end of a line.

### Typing kanji

After `CALL KANJI`, press CTRL+SPACE. The function keys make room for an input line. Type the sound of a word there in Latin letters, `nihongo`, and にほんご appears. The space key turns it into kanji, and
Return gives the result to BASIC, as if it came from the keyboard. CTRL+SPACE closes the line.

| Key | On the input line |
|---|---|
| letters | become kana as soon as they are a syllable; with the KANA key on you type kana directly. For ん at the end of a word type `nn`: `nihonn` is にほん, and `nihon` keeps a loose n |
| space | turns the text into kanji; each next press shows another way to write the first phrase. With cursor down too, and cursor up goes back |
| Return | accepts the first phrase; the rest stays for you to choose |
| typing on | accepts everything |
| ESC, cursor left or right | from kanji back to kana |
| F1 | full-width Latin letters, and kana again |
| F2, F3 | katakana, half-width katakana |
| F5 | accepts everything |
| SHIFT+SPACE | a wide space |
| CTRL+SPACE, or GRAPH+SELECT | opens the line, and closes it when it is empty |

- **A sentence** can be typed as a whole. The part that will change is shown in other colours.
- **The dictionary remembers** which word you chose, also when the machine is off. It has a ROM of its own with battery memory. Programs can use it too, and add words to it: that is [MSX-JE](msx-je.md).
- **The line only works when a program reads keys**: at the prompt, in `INPUT`, `INPUT$` and `INKEY$`, and in MSX-DOS. A program that looks with `INKEY$` stands still from the first key on the line until there is a
  character for it, as on the real machines.
- **On a machine without the dictionary** letters become full-width, and nothing converts.

## On a graphics screen

In the kanji mode `PRINT` also writes on `SCREEN 2` to 12, straight into the picture and without `OPEN "GRP:"`:

```basic
10 CALL KANJI
20 SCREEN 5
30 LINE (0,0)-(255,211),4,BF
40 COLOR 15,4
50 LOCATE 8,3:PRINT "SCORE";100
60 GOTO 60
```

| Screen | Letters on a line, 8 or 6 dots | Lines | With `KANJI2` and `KANJI3` |
|---|---|---|---|
| `SCREEN 5`, 8, 10 to 12 | 32 or 40 | 13 | 24 |
| `SCREEN 6`, 7 | 64 or 80 | 13 | 24 |
| `SCREEN 2`, 4 | 32 or 40 | 12 | 12 |
| `SCREEN 3` | 8 or 10; a dot is a block | 3 | 3 |

- `LOCATE`, `CSRLIN`, `POS`, TAB and the ESC codes work as in the text screen. No cursor shows. `INPUT` goes to the text screen first.
- A letter is drawn with its background, in the colours of `COLOR`, on the active page of `SET PAGE`. A logical operation such as `XOR` does not count. The picture moved with the
  vertical scroll register: the letters move along.
- With `KANJI2` and `KANJI3` the odd lines go into the page after the active one. They show when you display the two pages by turns, with `SCREEN ,,,,,3` and an odd page number in `SET PAGE`.
- Past the last line the picture itself moves up, by one line of text. `PRINT CHR$(12)` and `CLS` clear it.
- The first `PRINT` after a change to another `SCREEN` starts at the top left. `CALL KANJI` with another size does that too, and leaves the picture.
- `WIDTH` is an `Illegal function call`. `KEY ON` and `KEY OFF` draw and clear the last line.
- `SCREEN 6` has four colours. A background colour above 3 that was set before `SCREEN 6`, such as the 4 at the start, gives fine stripes: set the colours after `SCREEN 6`.
- In `SCREEN 2` and 4 each group of eight dots has two colours, so a letter changes the colours of all groups it touches. In `SCREEN 10` a letter keeps the lowest three bits of each
  dot, which are part of the picture's colours.

One thing is different on the original machines: they use the four lines below the picture (212 to 215) for themselves. zerobas leaves them alone. The answers of the original machines are in
[kanjigraph_probe.out](../../evidence/kanjigraph_probe.out).

### For machine language

Device 17 of the extended BIOS (`EXTBIO`, `$FFCA`) is the kanji mode, from the first `CALL KANJI` on. Registers without a mention keep their value.

| D | E | A before | A after |
|---|---|---|---|
| 17 | 0: ask | | 0 without kanji mode, 1 to 4 for `KANJI0` to `KANJI3` |
| 17 | 1: set | 0 for `ANK`, 1 to 4 for `KANJI0` to `KANJI3`; all others do nothing | the same |

The device does not add itself to the list that device 0 makes. `CHPUT`, `CLS`, `POSIT`, `INLIN` and the other text calls of the BIOS work in the kanji mode as in a text screen, except `EOL` (`$0168`): it writes its blanks into the picture, on the real machines too.

## Two codes for one character

| | Used in | The first kanji, 亜 |
|---|---|---|
| **JIS** | `PUT KANJI`, tables of characters | `3021` |
| **Shift-JIS** | strings | `889F` |

In a string a byte from `&H81` to `&H9F` or from `&HE0` to `&HFC` is the first half of a character, and the byte behind it is the second half, whatever it is.
Every other byte is a character by itself. `LEN`, `MID$` and `INSTR` know nothing of this: they count bytes.

## The statements

The result goes into the variable at the front.

| Statement | What it gives |
|---|---|
| `CALL KLEN(n,string[,type])` | how many characters the string has: type 0 all of them (as without it), 1 those of one byte, 2 those of two |
| `CALL KMID(r$,string,first[,number])` | a part of the string, as `MID$`, counted in characters |
| `CALL KINSTR(n,[first,]string,part)` | the character at which the part starts, as `INSTR`; 0 if it is not there |
| `CALL KTYPE(n,string,number)` | the type of one character of the string: 0 for one byte, 1 for two |
| `CALL KEXT(r$,string,type)` | only the characters of one byte (type 0) or of two (type 1) |
| `CALL AKCNV(r$,string)` | the string in full-width characters: `A` becomes Ａ, a half-width katakana a full-width one |
| `CALL KACNV(r$,string)` | the other way round; hiragana become half-width katakana too |
| `CALL JIS(r$,string)` | the JIS code of the first character, as hexadecimal digits: four, or two for a character of one byte |
| `CALL SJIS(r$,string)` | its Shift-JIS code |
| `CALL KNJ(r$,string)` | the character with the code of four hexadecimal digits, in JIS or in Shift-JIS |

```basic
10 A$="AB"+CHR$(&H88)+CHR$(&H9F)+"C"
20 FOR I=1 TO 4:CALL KTYPE(T,A$,I)
30 PRINT T;:NEXT:PRINT
40 CALL KEXT(B$,A$,0):PRINT B$
50 CALL KINSTR(P,A$,"C"):PRINT P;INSTR(A$,"C")
```

prints

```
 0  0  1  0
ABC
 4  5
```

- **Marks.** `AKCNV` joins a half-width katakana and the voiced mark (`&HDE`) or half-voiced mark (`&HDF`) behind it to one character, and `KACNV` takes it
  apart again. A character without a counterpart stays as it is.
- **Half a character.** A first half at the very end of a string counts as a character of one byte, but `KTYPE` says 1 and `KEXT` puts it with the characters of two.
- **Nothing to find.** `KINSTR` gives 0 when the string has no character at `first`, for an empty part too. `KMID` gives an empty string there.

## Errors

| Error | When |
|---|---|
| 2 `Syntax error` | an argument is missing or there is one too many. The variable already has its new value when only the end of the statement is wrong |
| 5 `Illegal function call` | a position of 0 or above 255; `KTYPE` behind the last character; a type that does not exist; an empty string for `JIS` or `SJIS`; anything but four hexadecimal digits for `KNJ` |
| 6 `Overflow` | a number above 32767 |
| 13 `Type mismatch` | a number where a string belongs, or the other way round, the variable at the front included |
| 15 `String too long` | the result of `AKCNV` would be longer than 255 bytes |

## Differences from the reference

- **Typing: the words are others.** Ours come from a free word list, Pubdic+, so another kanji can be first, and a sentence can be cut into other phrases. The keys, the letters-to-kana table and the screen are the same
  ([217 situations](../../evidence/kanjiline_probe.out), [every key](../../evidence/kanjikeys_probe.out), [the ones that differ](../../evidence/kanjikeys_ours.out)).
- **Typing: some keys together with SHIFT and CTRL, or SHIFT and GRAPH**, do something else, such as SHIFT+CTRL+SPACE. CTRL+@ stops the input line of a real machine for good; ours accepts the text.
- **Typing without a dictionary**: the FS-A1FX lets you choose a kanji for a single kana. zerobas hands the kana to the program.
- **The kanji screen: codes that are no character** stay empty. The font ROMs of the real machines have pictures of their maker at some of them.
- **The letters** are zerobas's own shapes, and the kanji those of its public-domain font.
- **A lone first half, typed at the prompt**, and then a control key such as BS or INS: a real machine leaves the half in the text, zerobas forgets it. No keyboard types half a kanji; a program that fills the key buffer can.
- **A kanji inserted at the very end of the last line of a text** gets a new line below it. On a real machine the cursor goes to the next line of the screen without one, and what is typed then lands before the text that stands there.
- **CTRL+F and CTRL+B on the wide screens**, with more than 32 or 40 letters in a line: a real machine also stops at places that look empty. zerobas goes to the next or the previous word.
- **`KINSTR` with two computed strings** gives the right answer. A real machine lays the second string over the end of the first one before it looks:
  `CALL KINSTR(N,A$+"CDZ","C"+"D")` finds the part one character too far there.
- **`KNJ` on a turbo R.** The FS-A1GT takes a Shift-JIS code with a second half below `&H80` for a JIS code and gives another character. zerobas does what the
  FS-A1WX and FS-A1WSX do, and leaves it as it is.
- **`KACNV` with bytes that are no character** behind `&H82` or `&H83` leaves them as they are, where a real machine gives something arbitrary.

The kanji screen of zerobas's MSX2+ and turbo R has the same text, places and colours as that of the FS-A1WX, FS-A1WSX and FS-A1GT in 122 cases, and is as fast or faster:
forty times ten kanji take 2.41 seconds against the FS-A1WSX's 3.71, forty scrolls 1.00 against 2.03 ([`kanjitext_probe.py`](../../probes/kanji/kanjitext_probe.py),
[`kanjitext_probe.out`](../../evidence/kanjitext_probe.out)).

The statements for strings give the FS-A1WSX's answer in the other 8,618 cases we tried, with every byte in every place
([`kanjistr_probe.py`](../../probes/kanji/kanjistr_probe.py), [`kanjistr_probe.out`](../../evidence/kanjistr_probe.out); `make trcall-acceptance`).
All of this is in a ROM of its own beside the sub-ROM ([cbios/src/kanji_driver.asm](../../cbios/src/kanji_driver.asm), [kanji_screen.asm](../../cbios/src/kanji_screen.asm)), as on the real machines.

## See also

- [`PUT KANJI`](../keywords/PUT.md) · [Strings and string space](strings-and-string-space.md) · [Generations and countries](generations.md)
