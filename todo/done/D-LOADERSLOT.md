- [x] **D-LOADERSLOT — six games from a collection disk load on the NMS 8250 and not on ours**
      🎚️ TIER 1 — happy path: games on disk do not start.
      🤖 **AUTONOMOUS** — Started from the menu with CTRL held, on `zerobas_MSX2_EU_DISK` against the NMS 8250. Barnstormer: `Bad file mode in 100`, at its second `BLOAD`. Monopoly and Deathwish III: the machine starts again. Pinball Blaster: an empty screen. Polar Star: noise in the picture. Ale Hop: stays at the title.
      All load in parts with `BLOAD …,R`; several first set the sub-slot register with `POKE-1`. To compare first: that register after a `BLOAD`, and in the program it starts.
      ✅ **CLOSED 2026-12-30**: all six run as on the NMS 8250. Two causes.
      1. The subslot register. A program sets it by `POKE-1` so that all four pages can be RAM; our disk statements left page 1 on the disk ROM's subslot, because they went back to BASIC past the inter-slot call instead of through it. Page 0 also has the RAM's subslot after a start with a disk now. Check: `make subslot-acceptance` ([subslot_probe.py](../../probes/bios/subslot_probe.py)).
      2. File 0's buffer. `BLOAD`, `BSAVE` and `SAVE` leave it alone on six originals; ours put the file's first 256 bytes there, and Ale Hop keeps its slot numbers in it. Check: [filebuf.bas](../../probes/basic/answers/filebuf.bas).
