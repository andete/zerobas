- [ ] **D-BUFINCTLBS — BS over a TAB in the line input wipes only one place on the screen**
      🎚️ TIER 5 — reason: in the MSX-DOS line input everything typed after BS over a TAB stands too far to the right; the line itself is right.
      🤖 **AUTONOMOUS** — The six originals go back to the column before the TAB; ESC and Ctrl-U too. They work the columns out again from the line's start. Costs about 55 bytes in the disk ROM, which has none left. A control key, shown as `^E`, is wiped as on the originals ([conkeys_probe.out](../../evidence/conkeys_probe.out)).
