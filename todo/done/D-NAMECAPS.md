- [x] **D-NAMECAPS — European disk ROMs make capitals of accented letters in file names; ours keeps them**
      🎚️ TIER 5 — reason: `LOAD"müller"` does not find the file that a European machine saved under that name
      🤖 **AUTONOMOUS** —
      On the HBD-F1, the NMS 8250 and the HB-F700P thirty characters from 129 to 185 change: ü becomes Ü, é becomes E, ñ becomes Ñ, á becomes A, and so on. The CF-3300, the FS-A1WSX and the
      FS-A1GT change only a to z (`evidence/namechars.out@edc43e6ff`). Ours is one ROM for all countries and does as the Japanese ones.
      It would have to look at the country in the BIOS (`$002B`), which under MSX-DOS is not in page 0, and needs a table of 36 bytes (129 to 164; from 176 to 185 the capital is the even one): 60 to 75 bytes in all. The disk ROM is full: room first (`tools/placer.py --need`).
      A BDOS call's own names (FCB) change too, on the way to the disk and in a search; the FCB itself keeps the letter ([fcbname229.out](../../evidence/fcbname229.out), "name 81").
      Looked at 2027-01-02: a table of 36 bytes for 81h to A4h, `and FEh` for B0h to B9h, and about 36 bytes of code. The date order in `$F30E` tells the country without a look in the BIOS, also under MSX-DOS, when it is set at the start instead of in `dos_go`.
      With D-BUFINCTLBS and D-CTRLKANJITOP that is about 140 bytes. Exact repeats in the ROM give 11, and the 65 bytes that look free at the end are the disk chip's window.
      ✅ **CLOSED 2027-01-02**: on a European machine the accented letters become capitals, for BASIC's names and the file calls, as on the three European originals ([namecaps.eu.out](../../probes/basic/answers/namecaps.eu.out)); a Japanese machine keeps them ([namecaps.jp.out](../../probes/basic/answers/namecaps.jp.out)). The order of the date in `$F30E` tells which it is.
