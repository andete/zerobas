- [x] **D-MVDIRPARENT — MSX-DOS 2: MVDIR by way of the directory itself: 2.20 refuses, ours looks only at the end**
      🎚️ TIER 6 — reason: nobody types it; ours moves the directory to the right place, or gives another error text.
      🤖 **AUTONOMOUS** — `MVDIR S1 S1\..\S2`: 2.20 says `Invalid directory move`, ours moves S1 into S2. `MVDIR S1 S1\..`: the same message on 2.20, ours says
      `Duplicate filename`. The rule on 2.20, measured with 18 commands: a path that passes through the directory being moved is refused, also when it starts there
      (the current directory) or comes out again with `..`. A path with a directory that does not exist gives `Directory not found` first. `move` (disk2/dir.asm)
      looks from the end of the path upwards only. A repair needs about 20 bytes: each step of `walk` compares its directory with the one in `t_ent`. Kernel 2.31
      has 3 free. Found by `random_msxdos2.py`, seed 1325.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
