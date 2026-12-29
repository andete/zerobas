- [ ] **D-IFACEVALID — Claims about the original in the disk ROM's comments without evidence**
      🎚️ TIER 6 — every edge.
      🤖 **AUTONOMOUS** — The interface between BASIC and the disk ROM is checked: hooks, their order, and five makers' disk ROMs with our BASIC (`make hooksweep-acceptance`, `make realdisk-acceptance`).
      Left: about 120 of 330 comment blocks in `disk/*.asm` that say what the CF-3300 or another original does name no evidence file. Name it, measure it, or remove the claim. `kernel-errtext.asm`, `fat.asm` and `init.asm` have the most. A file is done when a task opens it.
