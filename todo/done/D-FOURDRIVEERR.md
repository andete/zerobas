- [x] **D-FOURDRIVEERR — a letter past the last drive hangs our BASIC with a maker's disk ROM first and four drives**
      🎚️ TIER 5 — two disk interfaces of other makers in one of our machines, and a drive letter that does not exist.
      Measured (typed lines and the screen, 2026-12-27): on zerobas_MSX1_EU and zerobas_MSX2_EU with a Sony HBD-F1 and a Philips NMS 1200, or either of
      them and our disk ROM behind it, `FILES"E:"`, `FILES"I:"`, `KILL"E:X"`, `LOAD"E:X"`, `OPEN"E:X"` and `DSKF(5)` never come back. With one interface, or
      with CTRL held at power-on (one letter a drive), the answer is "Bad drive name", as the VG-8020 and the CF-3300 give with four drives too.
      `ERROR 62` and "File not found" work with four drives. With our own disk ROM first every case answers. So it is the way a maker's first
      disk ROM raises this one error with more than two drives, and something in our main ROM it finds different.
      🔭 **SCOUT-THEN-ASK** — which address or cell of BASIC that path uses; the way to find out on a machine with a maker's ROM needs Joost's word first.
      🏁 DONE WHEN: `FILES"E:"` answers "Bad drive name" on zerobas_MSX1_EU with the two makers' interfaces.
      ✅ **CLOSED 2026-12-27**: the fault was in our BASIC. A maker's disk ROM closes file 0 (`$6B24`) before it raises an error. File 0 is not open then, and
      ours looked at the device byte of its unused block, which is whatever the memory held: with more drives the block lies elsewhere, and the byte named a
      cartridge that is not there. A file that is not open is left alone now, with the VG-8020's registers (`make biosregs-acceptance`, rows close0_140 and close0_234).
      `FILES"E:"`, `FILES"I:"`, `KILL`, `LOAD`, `OPEN` and `DSKF(5)` give "Bad drive name" on all four generations with two interfaces.
