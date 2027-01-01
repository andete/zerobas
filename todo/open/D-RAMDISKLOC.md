- [ ] **D-RAMDISKLOC — On the RAM disk, `LOC` after some `INPUT#`s is one lower than on the originals**
      🎚️ TIER 5 — a program that asks `LOC` of a text file on `MEM:` gets 23 where the MSX2, MSX2+ and turbo R say 24.
      🤖 **AUTONOMOUS** — `python3 probes/programs/random_programs.py --hunt ramdisk 144-144`, test 104: `INPUT#1,X$,Y!,Y#` over a line with a zero byte.
      A simpler one without a zero byte: `--hunt ramdisk 183-183`, test 119: `INPUT$(9,1)`, then `INPUT#1,Y#` up to the end of the line gives 25 where the originals say 26.
