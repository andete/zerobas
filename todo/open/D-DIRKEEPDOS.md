- [ ] **D-DIRKEEPDOS — Under MSX-DOS the references drop the held root sector within ~21 interrupts; ours keeps it**
      (Filed 2026-12-19 from the companion DOS project's answer to D-DIRKEEP's question.)
      🎚️ TIER 3 — a disk taken out between two MSX-DOS file calls is answered from the old disk's directory.
      🤖 **AUTONOMOUS** — measure what drops the hold before any design.
      📏 **MEASURED (companion DOS project, its run dirkeep_gap_20261219.out; MSXDOS.SYS 1.03 + COMMAND.COM 1.08,
        PROGENV A, the disk taken out during the program's key wait):** interrupts from the last FDC command to FOPEN's
        BDOS entry, and the answer: CF-3300 27 (seek + read at FOPEN, Not ready); VG-8020 + HBD-F1 23 (no command,
        Not ready from the status); NMS 8250 25 (seek + reads, Not ready); ours 21 (no command, the held sector:
        R=FF). Under BASIC both references keep the sector for ~60 interrupts after the last command, as ours
        (evidence/AE_ejecthold.out), so the time alone is not it. The $0005 calls between: 1Ah, 09h, 08h (the key
        wait, the eject during it), then 0Fh; before them COMMAND.COM's 27h load of the program.
      ➡️ Asked the DOS project (2026-12-19) for two variants: FOPEN after a JIFFY busy-wait with no console call
        between, and FOPEN straight after an 08h whose key is already typed. Then: which call (or the program start)
        ends the hold, measured on the references, before any change here.
