- [ ] **D-DOS2KDRIVES — several disk interfaces in one machine, and two real drives**
      🎚️ TIER 3 — two-drive MSX2 machines were real (NMS 8255), and so is a machine with a drive and a disk interface in a slot.
      Built (step 10 of docs/dos2-kernel-plan.md): two real drives in disk.rom, on our MSX2 machines with a drive and in the cartridges
      zerobas-disk-2drives and C-BIOS_Disk_2drives (`make twodrives-acceptance`, as the FS-5500F2); several disk ROMs under MSX-DOS 2, also when a
      disk ROM is in a lower slot than the DOS 2 one (evidence/dos2k_drives.out, evidence/dos2k_slave_late_220.out). A machine of another
      maker with our disk.rom in a slot starts, with our drives.
      Under MSX-DOS 1 a later disk ROM's drives are C: and D: behind ours, as the references (`make fardrive-acceptance`, evidence/fardrive_calls.out).
      🤖 **AUTONOMOUS** — In the BASIC release (Joost, 2026-12-27). What is left is disk.rom with another disk interface, and each needs room in its 16 KB:
        - `CALL FORMAT` offers A: and B: only, where a reference offers every drive, with the later ROM's CHOICE and DSKFMT;
        - with disk.rom in a lower slot than an MSX-DOS 2 cartridge, the machine starts with Disk BASIC 1.0, where 2.20 behind a reference's
          disk ROM takes over;
        - under MSX-DOS 2, disk.rom stays out as the second or third driver ROM behind another maker's.
