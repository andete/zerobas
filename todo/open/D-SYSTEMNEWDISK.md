- [ ] **D-SYSTEMNEWDISK — `CALL SYSTEM` does not notice that another disk was put in the drive**
      🎚️ TIER 4 — reason: a user who goes from BASIC to MSX-DOS with a disk put in later gets a wrong error.
      🤖 **AUTONOMOUS** — a ROM change, so after the C-BIOS manual has gone out as 0.40a.
      Started with a data disk, then the system disk put in, `POKE &HF346,1` and `CALL SYSTEM`: the CF-3300, the NMS 8250 and the HB-F700P start MSX-DOS, ours is `Syntax error` on MSX1, MSX2 and
      MSX2+. Waiting, taking the disk out first or a second `CALL SYSTEM` does not help; `FILES` before it does. Without a disk at the start it works. MSX-DOS 2 has no such fault.
      Likely cause, not yet confirmed: `ss_yes` in `disk/kernel-basent.asm` reads the boot sector but never asks whether the disk was changed, so `MSXDOS.SYS` is looked up in the old disk's
      directory. To check as well: back in BASIC after MSX-DOS, another system disk, `CALL SYSTEM`. When it is repaired, `cbios/doc/manual/msx-dos.md` no longer needs its sentence about `FILES`.
