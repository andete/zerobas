- [x] **D-DOS2KDRIVES — several disk interfaces in one machine, and two real drives**
      🎚️ TIER 3 — two-drive MSX2 machines were real (NMS 8255), and so is a machine with a drive and a disk interface in a slot.
      Built (step 10 of docs/archive/dos2-kernel-plan.md): two real drives in disk.rom, on our MSX2 machines with a drive and in the cartridges
      zerobas-disk-2drives and C-BIOS_Disk_2drives (`make twodrives-acceptance`, as the FS-5500F2); several disk ROMs under MSX-DOS 2, also when a
      disk ROM is in a lower slot than the DOS 2 one (evidence/dos2k_drives.out, evidence/dos2k_slave_late_220.out). A machine of another
      maker with our disk.rom in a slot starts, with our drives.
      Under MSX-DOS 1 a later disk ROM's drives are C: and D: behind ours, as the references, `CALL FORMAT` included (`make fardrive-acceptance`, evidence/fardrive_calls.out). An
      MSX-DOS 2 cartridge in a later slot than disk.rom takes over, 2.20 and ours (evidence/dos2k_drives.out).
      As a later disk ROM ours has its drives behind those of the first one, whoever made it, under Disk BASIC 1, MSX-DOS 1 and MSX-DOS 2: files, copies both
      ways, `CALL FORMAT`, CTRL at power-on (`make laterdrive-acceptance`, evidence/laterdrive_ref.out, the VG-8020 with an NMS 1200 and an HBD-F1). Seen on the
      screen as well: three of ours in one machine, and ours before the built-in drive of an NMS 8250. It takes 52 bytes below HIMEM; the references take 50 or 51.
      ✅ **CLOSED 2026-12-27**: all three points are built. Left over, and not ours alone: D-FOURDRIVEERR.
