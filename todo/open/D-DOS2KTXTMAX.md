- [ ] **D-DOS2KTXTMAX — 71 bytes of BASIC's memory stay unused under MSX-DOS 2**
      🎚️ TIER 3 — memory only: every program runs, with 71 bytes less.
      🤖 **AUTONOMOUS** — `mem_layout` (basic/main.asm) stops at the constant `TXTMAX` ($E595) as soon as `H.PHYD` is claimed. With MSX-DOS 2
      as the master `HIMEM` is above that: 25252 bytes free on our turbo R, 25323 without the limit. The same with the original kernel 2.20
      on our BASIC. With `disk.rom` alone `HIMEM` is already $DE77, so the limit does nothing there.
      To do: find out why the limit is there; if `HIMEM` covers it, drop it. Then change `FREE` in evidence/dos2k_boot_probe.py and record the
      screens under evidence/dos2k_* that show the free memory again.
