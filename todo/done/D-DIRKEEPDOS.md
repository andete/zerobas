- [x] **D-DIRKEEPDOS — Under MSX-DOS the references drop the held root sector within ~21 interrupts; ours keeps it**
      (Filed 2026-12-19 from the companion DOS project's answer to D-DIRKEEP's question.)
      🎚️ TIER 3 — a disk taken out between two MSX-DOS file calls is answered from the old disk's directory.
      🤖 **AUTONOMOUS** — measure what drops the hold before any design.
      📏 **MEASURED (companion DOS project, its run dirkeep_gap_20261219.out; MSXDOS.SYS 1.03 + COMMAND.COM 1.08,
        PROGENV A, the disk taken out during the program's key wait):** interrupts from the last FDC command to FOPEN's
        BDOS entry, and the answer: CF-3300 27 (seek + read at FOPEN, Not ready); VG-8020 + HBD-F1 23 (no command,
        Not ready from the status); NMS 8250 25 (seek + reads, Not ready); ours 21 (no command, the held sector:
        R=FF). Under BASIC both references keep the sector for ~60 interrupts after the last command, as ours
        (evidence/AE_ejecthold.out@a5bdd1314), so the time alone is not it. The $0005 calls between: 1Ah, 09h, 08h (the key
        wait, the eject during it), then 0Fh; before them COMMAND.COM's 27h load of the program.
      ➡️ Asked the DOS project (2026-12-19) for two variants: FOPEN after a JIFFY busy-wait with no console call
        between, and FOPEN straight after an 08h whose key is already typed. Then: which call (or the program start)
        ends the hold, measured on the references, before any change here.
      📏 **ANSWERED (companion DOS project, 2026-12-19, its dirkeep_variants run):** four variants, each FOPEN 45
        interrupts after the last FDC command, the disk out: CF-3300, VG-8020 + HBD-F1 all Not ready; ours R=00 (held).
        Mode 4 (the program's own FOPEN with the disk in, then the second FOPEN, no $0005 call between) settles it:
        not the console, not the program start. Under MSX-DOS FOPEN checks the disk itself within 45 interrupts,
        where Disk BASIC's rows hold for about 60; SFIRST under MSX-DOS keeps the old FAT within about a second
        (their badmedia runs, 2026-12-14).
      ➡️ Asked (2026-12-19): with the disk IN, the FDC commands of a second FOPEN 5, 20, 45 and 70 interrupts after
        the first, on both references -- whether FOPEN always reads the media sector / FAT under MSX-DOS, or has
        a shorter window, before a design.
      📏 **THE SECOND SWEEP (companion DOS project, 2026-12-19):** every FOPEN of their file re-read the root's
        three sectors from 5 interrupts on; the CF-3300 re-checks the FAT from 60, the HBD-F1 not up to 99.
      📏 **MEASURED HERE (2026-12-19, evidence/AE_dirkeepdos.out, AE_dirkeepdos_eject.out; programs of our own under
        MSX-DOS, every FDC command logged):** the held sector is kept across FOPENs on both references when the file is
        IN it: FOPEN / SFIRST of COMMAND.COM (the root's first sector) 5 to 59 interrupts after a FOPEN of it reads
        nothing on the CF-3300, the VG-8020 + HBD-F1 and ours; an RDBLK between them changes nothing (one buffer for
        the directory and the data is not the rule). The CF-3300 checks the disk again at 62 (the media sector and
        the FAT), ours from 59 at 50 Hz (both about a second; D-DSKCHGTIME's window). Their file was in the third
        sector, so every walk starts at a sector not held: a read. With the disk EJECTED between the two FOPENs:
        the CF-3300 and ours answer COMMAND.COM from the held sector (A = 00, no command) at 20, 30, 40 and 50
        interrupts; KEEP.TXT (third sector) at 45 reads and gets "Not ready error reading drive A", the question,
        on both. The VG-8020 + HBD-F1 reads the media sector at 20 already: its drive's disk-change signal.
      ✅ **CLOSED (2026-12-19): today's build matches the CF-3300 on every row.** The DOS project's R=00 rows were
        on 6786e4305; their mode 1-4 file is in the third sector, where today's ours reads (EK45) as the CF-3300.
        The HBD-F1's early check is that interface's hardware; ours follows the CF-3300 (no disk-change line).
        Found on the way: D-DOSWALKS (FMAKE and FDEL walk the root twice).
