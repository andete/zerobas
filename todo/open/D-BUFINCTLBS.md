- [ ] **D-BUFINCTLBS — BS over a control key wipes only one of its two places on the screen**
      🎚️ TIER 5 — reason: Ctrl-E and the like show as `^E` in the line input; after BS the `^` stays, and everything typed behind it stands one place too far.
      🤖 **AUTONOMOUS** — The six originals wipe both, and after a TAB they go back to the column before it; ESC and Ctrl-U wipe the same way. They work the columns out again from the line's start. Costs about 11 bytes for the control keys and 55 more for TAB; the disk ROM has none left where the line input stands.
