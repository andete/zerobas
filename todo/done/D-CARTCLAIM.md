- [x] **D-CARTCLAIM — A cartridge's HIMEM claim is lost at boot: zerobas BASIC puts HIMEM back to $F380**
      🎚️ TIER 1 — happy path: any cartridge with a work area of its own under HIMEM (one claim, a few bytes) has that RAM
      handed back to BASIC, and the string space sits directly under HIMEM.
      MEASURED (probes/disk/disk_probe_guard.py, evidence/AE_room_guard.out@a5bdd1314): a test cartridge (probes/disk/claimer.asm)
      whose INIT lowers HIMEM by 16, scanned before the disk ROM. The CF-3300 keeps the claim (its final HIMEM $DE57, 32 B
      under the plain $DE77). zerobas: the disk ROM's guard sees the lowered HIMEM and declines (as designed), and then
      the prompt reads HIMEM **$F380** -- the cartridge's 16 B given back.
      CAUSE (by reading): basic/interp.asm's boot keeps HIMEM only when its HIGH BYTE is under high TXTMAX (a disk ROM's
      claim, $DCxx..); any smaller claim is overwritten with the ceiling. Fix direction: keep any HIMEM below $F380
      (the C-BIOS value) and take the text ceiling as min(HIMEM, the chosen ceiling) -- check TXTCEIL's two-way choice
      and the diskless floor (D-RAMCEIL) before changing the test.
      NOT MEASURED: the VG-8020 with the claimer (no disk ROM in the way: expected $F370).
      🤖 **AUTONOMOUS** — the probe exists (diskguard-acceptance's claimer); but Joost's focus (2026-11-25) makes it a
      BASIC item: it waits behind the disk ROM's readiness for C-BIOS.
      ✅ DONE 2026-12-22 (with D-BOTTOMIGN): the start-up leaves HIMEM as it finds it. `make cartclaim-acceptance`: a cartridge that lowers HIMEM, raises BOTTOM, does both or
        neither, then a typed program; all eight rows agree with the VG-8020 (no disk ROM) and the CF-3300 (disk ROM).
      📏 One difference kept: without a disk ROM the VG-8020 lays out MEMSIZ and STKTOP under the old HIMEM until the next `CLEAR n` or
        `MAXFILES`, so its file buffers overlap the cartridge's bytes. zerobas lays them out under the new HIMEM at once.
