# MSX-JE: the interface to a kanji dictionary

A Japanese MSX with a dictionary turns kana into kanji. Programs reach that dictionary through one interface, MSX-JE, whatever maker it comes from. ASCII published it
in the *MSX-Datapack*, volume 2 (1991), part 7, chapter 5; the extended BIOS is in chapter 7. The page numbers below are the book's.

zerobas has a dictionary of its own, [kanji_dict.asm](../../cbios/src/kanji_dict.asm), with the words of Pubdic+. Every MSX2+ and turbo R of ours has it in slot 0-3, with 8 KB of battery memory. [The input line of `CALL KANJI`](kanji.md#typing-kanji) uses it, and knows no other dictionary.

## Finding a dictionary

Bit 0 of `HOKVLD` (`$FB20`) must be 1; otherwise there is no extended BIOS. Then call `EXTBIO` (`$FFCA`) with the stack in page 3 (p. 476-478):

| Register | In | Out |
|---|---|---|
| `D`, `E` | 16, 0 | |
| `B` | slot of the table | slot of the table |
| `HL` | table of 64 bytes in RAM | the byte after the last entry |

`HL` unchanged means that there is none. Each dictionary adds four bytes:

| Byte | Meaning |
|---|---|
| 0 | abilities, see below |
| 1 | slot |
| 2, 3 | entry address |

An ability is there when its bit is **0** (p. 479):

| Bit | Ability |
|---|---|
| 0 | always 0 |
| 1 | the terminal calls, 1 to 10 |
| 2 | the dictionary calls, `$40` to `$4E` |
| 3 | adding and deleting words, `$4F` and `$50` |
| 4-7 | always 1 |

The FS-A1WX, FS-A1WSX, FS-A1ST and FS-A1GT answer `F0 8F 28 40`: every ability, slot 3-3, address `$4028`. The FS-A1FX and the HB-F1XD have no dictionary
([measured](../../evidence/kanjidev16.out)).

## Calling it

Every call goes to the same address, by an inter-slot call, with the number in `A` and the work area in `HL` (p. 479-480). The program supplies the work area; 2560 bytes are
always enough. The work area and all buffers are in page 2 or 3. Only the documented results and `SP` survive a call. A number that does not exist does nothing.

The order is 1 (may be left out with 2560 bytes), 2, the work, 3. Call 3 matters: a dictionary with battery memory may be damaged when the power goes off without it (p. 522).

## The terminal calls

With these a program lets the user type, and the dictionary handles the keys. It never draws; it hands over what to draw.

| `A` | Does | In | Out | Page |
|---|---|---|---|---|
| 1 | sizes of the work area | | `HL` most, `DE` least, `BC` least for learning | 489 |
| 2 | start | `DE` size of the work area | | 490 |
| 3 | end | | | 490 |
| 4 | forget what was typed | | | 491 |
| 5 | take text back to convert it again | `DE` text, `BC` its readings | `A` 0, or `$FF` when it cannot | 492 |
| 6 | handle the waiting keys | | `A` status, `HL` what to draw | 493 |
| 7 | the accepted text | | `HL` text in Shift-JIS, ends in 0 | 494 |
| 8 | the readings of that text | | `HL` | 495 |
| 9 | the windows it may use | `E` longest tail, `B` most lines, `C` longest window | `HL` list of windows | 495 |
| 10 | is the first waiting key one it does not take? | | `A` `$FF` yes, and the key is gone; 0 no | 497 |

A dictionary without 5, 8, 9 or 10 gives a fixed answer: 5 `$FF`; 8 the address of a 0; 9 the address of `1, 28, 1, 0`; 10 takes one key and gives `$FF`.

The status of call 6 (p. 493):

| Bit | Meaning |
|---|---|
| 0 | there is something to draw |
| 1 | there is accepted text: call 7 |
| 2 | the conversion has ended |

After a part was accepted, the program calls 6 again straight after 7. That call handles no key.

### What to draw

Characters in Shift-JIS, mixed with these codes (p. 485-487). Positions and lengths count half-width characters, from 1.

| Code | Followed by | Does |
|---|---|---|
| 0 | | end |
| 5 | | clear from the cursor on |
| 8 | | one character back, clear from there |
| 12 | | clear the window, cursor to its start |
| 18 | length | reverse the colours of that many columns |
| 23 | window | go to that window |
| 24 | column | set the column; 0 hides the cursor |
| 25 | line | set the line |
| 26 | colours | letters in the high four bits, background in the low four |

Without call 9 there is one window of 28 columns and one line. The list of call 9 has three bytes for each window (1 = on its own, 2 = after the program's text; length; height)
and ends in 0 (p. 496).

### Keys

The dictionary takes all characters, the space included, from the keyboard buffer. The program takes the codes below `$20` and `$7F`, except a 1 that begins a pair (p. 482-485). F1 to F5
give the pairs 1, `$31` to 1, `$35` when the dictionary uses them; the program saves the old texts of those keys and puts them back.

What each key does is the dictionary's own choice; the interface does not lay it down (p. 521).

## The dictionary calls

With these a program does the typing itself. A text is a length byte and at most 64 bytes in Shift-JIS (p. 498).

| `A` | Does | In | Out in `A` | Page |
|---|---|---|---|---|
| `$40` | half to full width | `DE` from, `BC` to | 0, or the place of the character that failed | 500 |
| `$41` | full to half width | same | same | 501 |
| `$42` | half-width Latin letters or katakana to katakana | same | same | 502 |
| `$43` | the same to hiragana | same | same | 503 |
| `$44` | katakana to hiragana | same | | 504 |
| `$45` | hiragana to katakana | same | | 505 |
| `$46` | open | `DE` 0 | 5 | 506 |
| `$47` | convert a sentence | `DE` reading | number of candidates for its first phrase, 0 for none | 506 |
| `$48` | next candidate | `DE` buffer for it, `BC` buffer for the rest | its number, 0 for none | 507 |
| `$49` | previous candidate | same | same | 508 |
| `$4A` | next group of candidates | | number of candidates, 0 for no group | 509 |
| `$4B` | previous group | | same | 511 |
| `$4C` | accept the whole sentence | `E` candidate, `BC` buffer | | 512 |
| `$4D` | accept the first phrase | same | length of its reading | 513 |
| `$4E` | close | | 0 | 514 |
| `$4F` | add a word | `DE` reading, `BC` word and kind | see below | 515 |
| `$50` | delete a word | same | see below | 517 |

Another group can move the end of the first phrase. After `$4D` the program converts the rest of the reading with `$47` again.

For `$4F` and `$50` the reading is in full-width katakana. The byte after the word is its kind: 1 noun, 2 surname, 3 given name, 4 place, 5 noun that makes a verb with する.

| `A` | Meaning |
|---|---|
| 0 | done |
| 1 | no room, or no such word |
| 2 | too many words with this reading |
| 4 | bad reading |
| 8 | bad word |
| `$10` | bad kind |
| `$FF` | cannot add or delete words |

## What the book leaves open

The FS-A1WX, FS-A1WSX, FS-A1ST and FS-A1GT do all of this in the same way ([measured](../../evidence/msxje_probe.out)).

**The terminal calls**

- The order is 2, 4, then 6 as often as needed. Without call 4 first, call 6 does not come back.
- Call 6 handles one key, or one character of the text, at a time. The answer is always new drawing codes for what changed: the column, `clear on`, and the characters.
- There is one window of 28 columns, whatever call 9 asks for. The text can have 14 full-width characters; more keys are taken and do nothing.
- Letters become full-width at once, and hiragana as soon as they are a syllable. Typed text has colours 31 (1 on 15), the phrase that is being converted 245 (15 on 5). Half-width katakana arrive as hiragana.
- Without a text, a key that is no character stays in the buffer, with status 4. The program has to take it. A space then gives a full-width space, accepted at once.
- Return accepts one phrase of a conversion: status 3, and 7 with the last one. Typing on accepts everything, and the new key is handled by the next call. BS after a conversion does too, and then stays in the buffer.
- F1 switches between kana and full-width Latin letters. As long as letters stay letters, bit 7 of the status is set.
- F2 turns the text, or the first phrase of a conversion, into katakana. F3 turns all of it into half-width katakana. F5 accepts it. F4 does nothing.
- A code that the book does not give, `01 3F`: the first phrase becomes hiragana again, shown as a conversion. The input line of `CALL KANJI` sends it for CTRL+F5.
- CTRL+N types a full-width space. In a conversion it goes one candidate back, as the up key does. ESC, left and right go back from a conversion to the kana.
- With the cursor inside the text, space converts only the part in front of it, and Return accepts only that part.

**Letters to kana**

- A run of letters becomes kana as a whole. When some of it is no syllable, all of it stays: `bdaka` gives ｂｄａｋａ. A digit or mark behind such letters joins the run: `k1a` gives ｋ１ａ.
- `n` becomes ん before a consonant or a mark, and with `nn` or `n'`. A doubled consonant gives っ, at most twice: `kkka` is っっか, `kkkka` stays.
- `x` alone gives ー. `lya`, `ltu` and so on give the small kana.
- BS takes one letter out of the run: `nk`, BS, `a` gives な. Moving the cursor ends the run.
- `ﾞ` and `ﾟ` join the kana in front of them when that can have them, but う does not.
- Call 8 gives an empty text. Call 10 gives 0 without a key, `$FF` for a control character, which is then gone, and the character itself for any other.
- The sizes of call 1 are 512, 512 and 520.
- None of the calls changes a published cell of BASIC's work area.

**The dictionary calls**

- Candidates count from 1. `$48` and `$49` give 0 after the last and before the first; the buffers and the place in the list then stay as they are.
- After `$47` the first `$48` gives candidate 1 of the first group. The rest of the sentence arrives converted as well.
- `$4A` goes round: after the last group comes the first. `$4B` always goes back to the first group.
- A word that was accepted stands alone in the first group the next time, and `$4A` leads to the others. This also holds with a new work area, and after the power was off.
- `$40` to `$43` give a place in characters, counted from 1, and put what came before it in the buffer. `$40` leaves a voice mark as a character of its own: ｶﾞ becomes カ゛.
  `$41` has no half-width form for ヮ, ヰ and ヱ. `$42` and `$43` stop at the first letter of a run that is no syllable.
- `$44` and `$45` give their own number in `A` and leave other characters as they are.
- A phrase with a digit in it is not remembered.
- `$4F` takes a reading of 1 to 31 kana, without ヴ, small ヵ, ヶ and ヮ, and a word of full-width characters of any kind. The newest word stands first. The same word can be added more than once; `$50` takes one of
  them away, and only with the same kind.
- `$47` gives 0 for an empty text and for a single byte, `$FF` for a text with half-width characters. All other characters are allowed. Letters, marks and lone small kana come out as they are.
- `$48`, `$49`, `$4C` and `$4D` before any `$47` can hang the machine. A number that does not exist gives 0.

**Hangs.** With a `$FF` or `$A0` in the keyboard buffer, or a 1 with nothing behind it, call 6 of these machines does not come back.

## zerobas's dictionary

It gives the same answers to the same calls, except where its words differ ([the rows that do](../../evidence/msxje_ours.out)): another word can come first, and a phrase can end at another place.
It also differs in these points:

- The bytes that hang the originals do nothing.
- A word added with `$4F` stands in the list among the others, in front; on the originals it often stands alone.
- It remembers in 8 KB of battery memory. When that is full, the oldest quarter of the choices goes; added words stay. When the power goes off in the middle of a write, the memory is empty at the next start.
- The work area has 356 bytes for the terminal calls and 512 for the dictionary calls.

The table from Latin letters to kana is in [kanjiroma_probe.out](../../evidence/kanjiroma_probe.out), what each key does on the input line of BASIC in [kanjikeys_probe.out](../../evidence/kanjikeys_probe.out).
How many candidates a word has, and in which order, is each dictionary's own.
