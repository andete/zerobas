- [ ] **D-LOADERSLOT — six games from a collection disk load on the NMS 8250 and not on ours**
      🎚️ TIER 1 — happy path: games on disk do not start.
      🤖 **AUTONOMOUS** — Started from the menu with CTRL held, on `zerobas_MSX2_EU_DISK` against the NMS 8250. Barnstormer: `Bad file mode in 100`, at its second `BLOAD`. Monopoly and Deathwish III: the machine starts again. Pinball Blaster: an empty screen. Polar Star: noise in the picture. Ale Hop: stays at the title.
      All load in parts with `BLOAD …,R`; several first set the sub-slot register with `POKE-1`. To compare first: that register after a `BLOAD`, and in the program it starts.
