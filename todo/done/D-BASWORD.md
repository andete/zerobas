- [x] **D-BASWORD — From MSX-DOS back to BASIC without our own word at $4002**
      🎚️ TIER 4 — cleaner: it works, but by a link between our two ROMs that the originals don't have.
      🤖 **AUTONOMOUS** — `BASIC` typed in MSX-DOS: our disk ROM starts BASIC again through the word at `$4002` of our main ROM (`bt_boot` in
      [kernel-basent.asm](../../disk/kernel-basent.asm)). The originals have code there, so no other software expects it. Next to another
      maker's BASIC our disk ROM does it with a reset instead.
      📏 The CF-3300 runs no start-up again: it goes back into BASIC and keeps `HIMEM`. First choice: as there. If that doesn't fit in the disk
      ROM: the reset in both cases, when it shows the same screen. Then the word at `$4002` goes.
      ❓ Joost (2026-12-29) asks how it works next to a reference BASIC, and wants this looked into: there the disk ROM leaves a mark and resets the
      machine, and nothing of the other BASIC is needed (`ZB_HOST`; the `dosbasic` row of
      [foreignbasic_acceptance.py](../../probes/disk/foreignbasic_acceptance.py) checks it on a VG-8020). Find out whether one way serves both:
      compare the screen, the time it takes, the date, `HIMEM` and what a second disk ROM or a cartridge sees, on ours and on the originals.
      📏 Looked into 2026-12-29: one way serves every BASIC, and it is a third one. The disk ROM goes back into the H.RUNC part of its own start; no
      start-up runs. From Enter to BASIC's screen 0.6 s on every generation (today 1.5 to 2.2; the reset 4 to 6, with the logo, and it wipes the
      hooks a program has set, which five originals keep). The disk ROM gets 11 bytes smaller. Start-up text, `HIMEM`, `FRE(0)`, the date,
      `AUTOEXEC.BAS` and `BASIC T.BAS` are the same as today.
      It also repairs three faults of today's ROM: `$4022` from a BASIC program hangs the turbo R; `CALL SYSTEM` after `BASIC` is Illegal function
      call there; `BASIC NAME` loses the name next to a cartridge that claims 218 to 254 bytes.
      C-BIOS without BASIC needs no check: neither this repo nor C-BIOS 0.38 builds one any more.
      Before it is built: a cartridge with a BASIC program of its own, the label
      `bt_keep` in `tests/test_bootdate.py`. `probes/disk/disk_probe_dosbasic.py` asks for a machine called None and measures nothing.
      ✅ **CLOSED 2026-12-29**: built. `$4022` goes back into the H.RUNC part of the disk ROM's own start, with every BASIC. The word at `$4002`
      and the mark `ZB_HOST` ($FD0A) are gone from the main ROM. A cartridge with a BASIC program of its own still gets a restart of the machine,
      which runs that program. The three faults are repaired and checked: [stkerestart_probe.py](../../probes/cartridge/stkerestart_probe.py) and
      [dosbasic_name_probe.py](../../probes/disk/dosbasic_name_probe.py) run on the turbo R too, the second one also with a cartridge that claims 240 bytes.
      `disk_probe_dosbasic.py` needs `ZEROBAS_BASIC_MACHINE`, as its make target sets; run that way it passes.
