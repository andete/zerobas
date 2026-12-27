- [ ] **D-DOS2KDRIVES — several disk interfaces in one machine, and two real drives**
      🎚️ TIER 3 — two-drive MSX2 machines were real (NMS 8255), and so is a machine with a drive and a disk interface in a slot.
      🤖 **AUTONOMOUS** — step 10 of docs/dos2-kernel-plan.md (Joost, 2026-12-27: as a separate step at the end). Measured
      (evidence/dos2k_drives.out, probes/dos2/dos2drives.py): on real machines every disk ROM adds its two drives to DRVTBL, so
      an NMS 8255 with a Sony HBD-F1 has A: to D:, under DOS 1 and DOS 2.20 alike. Ours:
        - build/dos2.rom does not start on the NMS 8255 with an HBD-F1 beside it. With the machine's own drives alone it does.
        - disk.rom in a slot of an NMS 8250 or 8255 stops the machine: it is the first disk ROM there and the machine's own the second.
        - disk.rom twice, or beside a machine's own disk.rom: the second one adds nothing, so there are A: and B: of the first only.
          It also stays out behind another disk ROM (disk/docs/overview/boot-and-init.md).
        - disk.rom takes A: and B: for one mechanism with the "Insert disk" prompt. The controller's latch has a bit for the second one.
      To do: (1) the DOS 2 ROM with two driver ROMs; (2) disk.rom as a first disk ROM that uses the later ones' drives, and as a second or
      third one; (3) two real drives in disk.rom, on all generations with one ROM, found at the start as the references do (to be
      measured); (4) two drives on our MSX2 machines (Joost, 2026-12-27: like the NMS 8255). The room in disk.rom's 16 KB is the
      question; it is not worked out yet.
