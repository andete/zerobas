- [ ] **D-NAMECAPS — European disk ROMs make capitals of accented letters in file names; ours keeps them**
      🎚️ TIER 5 — reason: `LOAD"müller"` does not find the file that a European machine saved under that name
      🤖 **AUTONOMOUS** —
      On the HBD-F1, the NMS 8250 and the HB-F700P thirty characters from 129 to 185 change: ü becomes Ü, é becomes E, ñ becomes Ñ, á becomes A, and so on. The CF-3300, the FS-A1WSX and the
      FS-A1GT change only a to z ([namechars.out](../../evidence/namechars.out)). Ours is one ROM for all countries and does as the Japanese ones.
      It would have to look at the country in the BIOS (`$002B`) and needs a table, about 55 bytes in all. The disk ROM is full: room first (`tools/placer.py --need`).
      A BDOS call's own names (FCB) change too, on the way to the disk and in a search; the FCB itself keeps the letter ([fcbname229.out](../../evidence/fcbname229.out), "name 81").
