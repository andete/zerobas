- [ ] **D-RAMDISKLOC — On the RAM disk, `LOC` after some `INPUT#`s is one lower than on the originals**
      🎚️ TIER 5 — a program that asks `LOC` of a text file on `MEM:` gets 23 where the MSX2, MSX2+ and turbo R say 24.
      🤖 **AUTONOMOUS** — `python3 probes/programs/random_programs.py --hunt ramdisk 144-144`, test 104: `INPUT#1,X$,Y!,Y#` over a line with a zero byte.
