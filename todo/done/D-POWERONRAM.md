- [x] **D-POWERONRAM — the machine descriptions start with RAM at $FF; real machines alternate $00 and $FF**
      🎚️ TIER 3 — fidelity of the test machines (filed 2026-12-26).
      🤖 **AUTONOMOUS** — a line `<initialContent encoding="hex">00FF</initialContent>` per RAM in tools/install_machines.py.
      openMSX fills RAM with $FF at power-on unless the machine file says otherwise, and our files (like openMSX's own C-BIOS machines)
      say nothing. The files of the real machines carry what was seen on them, mostly $00 and $FF alternating, and neither their
      BIOS nor ours clears it. One 1985 cartridge uses two pointers before it sets them: with $FF it runs over the
      system area and stops, with the real pattern it runs on every generation of ours.
      A-Class Mahjong (1988) is another one: on our MSX1 it runs or goes blank depending on what the RAM holds at its start.
      So does Mirai (1987) on our MSX1: with $C000-$EFFF at $00 it runs, at $FF it crashes; a real VG-8020 runs it at every start moment tried
      (**wrong, 2026-12-27**: started 3, 6, 10 or 15 ms later it stops on the VG-8020 too. It turns on its timer hook 2.3 ms before the
      hook's address is written, so it runs only when no frame interrupt falls in between).
      Do it as a change of its own: suites that record a screen may turn out to lean on $FF. The machine files of the next
      C-BIOS release get the same line.
      ✅ **CLOSED 2026-12-27**: every machine of tools/install_machines.py starts with its generation's pattern (VG-8020, NMS 8250,
      FS-A1WSX, FS-A1GT). Thunder Ball runs on all four generations, Mirai on MSX1, MSX2 and turbo R; A-Class Mahjong still goes
      blank on our MSX1. C-BIOS's own machine files get the line with the next hand-over.
