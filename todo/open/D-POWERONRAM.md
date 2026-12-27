- [ ] **D-POWERONRAM — the machine descriptions start with RAM at $FF; real machines alternate $00 and $FF**
      🎚️ TIER 3 — fidelity of the test machines (filed 2026-12-26).
      🤖 **AUTONOMOUS** — a line `<initialContent encoding="hex">00FF</initialContent>` per RAM in tools/install_machines.py.
      openMSX fills RAM with $FF at power-on unless the machine file says otherwise, and our files (like openMSX's own C-BIOS machines)
      say nothing. The files of the real machines carry what was seen on them, mostly $00 and $FF alternating, and neither their
      BIOS nor ours clears it. One 1985 cartridge uses two pointers before it sets them: with $FF it runs over the
      system area and stops, with the real pattern it runs on every generation of ours.
      A-Class Mahjong (1988) is another one: on our MSX1 it runs or goes blank depending on what the RAM holds at its start.
      So does Mirai (1987) on our MSX1: with $C000-$EFFF at $00 it runs, at $FF it crashes; a real VG-8020 runs it at every start moment tried.
      Do it as a change of its own: suites that record a screen may turn out to lean on $FF. The machine files of the next
      C-BIOS release get the same line.
