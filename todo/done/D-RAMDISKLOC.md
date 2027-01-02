- [x] **D-RAMDISKLOC — On the RAM disk, `LOC` after some `INPUT#`s is one lower than on the originals**
      🎚️ TIER 5 — a program that asks `LOC` of a text file on `MEM:` gets 23 where the MSX2, MSX2+ and turbo R say 24.
      🤖 **AUTONOMOUS** — `python3 probes/programs/random_programs.py --hunt ramdisk 144-144`, test 104: `INPUT#1,X$,Y!,Y#` over a line with a zero byte.
      A simpler one without a zero byte: `--hunt ramdisk 183-183`, test 119: `INPUT$(9,1)`, then `INPUT#1,Y#` up to the end of the line gives 25 where the originals say 26.
      ✅ **CLOSED 2027-01-02**: to find an item's end, `INPUT#` reads one byte further and gives it back. On the RAM disk the originals leave the position where it is, so `LOC` counts that byte; and when it was the file's last one, `EOF` is true and the byte is lost. Ours does the same now ([answers](../../probes/basic/answers/memdiskloc.msx2.out)).
