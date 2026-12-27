- [ ] **D-DOS2KDRIVES — several disk interfaces in one machine, and two real drives**
      🎚️ TIER 3 — two-drive MSX2 machines were real (NMS 8255), and so is a machine with a drive and a disk interface in a slot.
      Built (step 10 of docs/dos2-kernel-plan.md): two real drives in disk.rom, on our MSX2 machines with a drive and in the cartridges
      zerobas-disk-2drives and C-BIOS_Disk_2drives (`make twodrives-acceptance`, as the FS-5500F2); several disk ROMs under MSX-DOS 2, also when a
      disk ROM is in a lower slot than the DOS 2 one (evidence/dos2k_drives.out, evidence/dos2k_slave_late_220.out). A machine of another
      maker with our disk.rom in a slot starts, with our drives.
      🙋 **NEEDS-JOOST** — What is left is disk.rom with another disk interface, and each of these needs room in its 16 KB (39 bytes are free):
        - under MSX-DOS 1 a later disk ROM's drives stay unused, where a reference gives them C: and D: (disk.rom has to call a driver through
          the slot in DRVTBL, and count the drives of all);
        - with disk.rom in a lower slot than an MSX-DOS 2 cartridge, the machine starts with Disk BASIC 1.0, where 2.20 behind a reference's
          disk ROM takes over. disk.rom leaves DEVICE = $FF on purpose, because it can't use the others' drives;
        - under MSX-DOS 2, disk.rom stays out as the second or third driver ROM behind another maker's.
      My estimate is 200 to 300 bytes for all three, not worked out. The main session is told before anything is cut.
