# Japanese text

The MSX has two sets of Japanese characters. The half-width katakana are single characters of the ordinary character set of a Japanese MSX. The *kanji*,
and with them hiragana, full-width letters and signs, are 16 dots wide and come from a font ROM of their own. In a string each of those takes two bytes.

BASIC has two things for them:

- [`PUT KANJI`](../keywords/PUT.md) draws one character on a bitmap screen, on MSX2 and up;
- ten `CALL` statements work on strings with such characters in them, on MSX2+ and turbo R. An MSX1 or MSX2 answers `Syntax error`, a Japanese one too.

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

- **`CALL KANJI` is missing**, and with it `CALL ANK`, `CALL CLS` and `CALL PALETTE`: the text screen in kanji of the MSX2+ and turbo R. They are a `Syntax error`.
- **`KINSTR` with two computed strings** gives the right answer. A real machine lays the second string over the end of the first one before it looks:
  `CALL KINSTR(N,A$+"CDZ","C"+"D")` finds the part one character too far there.
- **`KNJ` on a turbo R.** The FS-A1GT takes a Shift-JIS code with a second half below `&H80` for a JIS code and gives another character. zerobas does what the
  FS-A1WX and FS-A1WSX do, and leaves it as it is.
- **`KACNV` with bytes that are no character** behind `&H82` or `&H83` leaves them as they are, where a real machine gives something arbitrary.

Otherwise zerobas's MSX2+ and turbo R give the FS-A1WSX's answer in all of 8,618 cases, for every byte in every place, and take no longer over it
([`kanjistr_probe.py`](../../evidence/kanjistr_probe.py), [`kanjistr_probe.out`](../../evidence/kanjistr_probe.out); `make trcall-acceptance`).
The statements are in a ROM of their own beside the sub-ROM ([cbios/src/kanji_driver.asm](../../cbios/src/kanji_driver.asm)), as on the real machines.

## See also

- [`PUT KANJI`](../keywords/PUT.md) · [Strings and string space](strings-and-string-space.md) · [Generations and countries](generations.md)
