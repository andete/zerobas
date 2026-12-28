- [ ] **D-DOSBASICNAME — `BASIC HELLO.BAS` in MSX-DOS doesn't start the program**

  🎚️ TIER 2 — an ordinary MSX-DOS command, in every machine with a disk drive.

  🤖 **AUTONOMOUS** — the references' answers are measured.

  Two faults in the disk ROM's entry $4022, when MSX-DOS's `BASIC` command comes there:

  1. The name behind `BASIC` is ignored. On the references BASIC runs that program as after `RUN"`.
  2. AUTOEXEC.BAS runs. On the references it doesn't.

  Measured with 15 forms of the command on the CF-3300, the VG-8020 + NMS 1200, the NMS 8250 and the FS-A1WSX, all the same:
  [`dosbasic_name_ref.out`](../../evidence/dosbasic_name_ref.out), by [`dosbasic_name_probe.py`](../../evidence/dosbasic_name_probe.py).
  The name is in the rest of the command line that MSX-DOS leaves at $0080 (length, then the characters).

  Also to look at: the same command from an MSX-DOS 1 disk and from MSX-DOS 2 with our MSX-DOS 2 ROM.
