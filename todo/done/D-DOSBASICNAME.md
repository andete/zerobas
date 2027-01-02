- [x] **D-DOSBASICNAME — `BASIC HELLO.BAS` in MSX-DOS doesn't start the program**

  🎚️ TIER 2 — an ordinary MSX-DOS command, in every machine with a disk drive.

  🤖 **AUTONOMOUS** — the references' answers are measured.

  Two faults in the disk ROM's entry $4022, when MSX-DOS's `BASIC` command comes there:

  1. The name behind `BASIC` is ignored. On the references BASIC runs that program as after `RUN"`.
  2. AUTOEXEC.BAS runs. On the references it doesn't.

  Measured with 15 forms of the command on the CF-3300, the VG-8020 + NMS 1200, the NMS 8250 and the FS-A1WSX, all the same:
  [`dosbasic_name_ref.out`](../../evidence/dosbasic_name_ref.out), by [`dosbasic_name_probe.py`](../../probes/disk/dosbasic_name_probe.py).
  The name is in the rest of the command line that MSX-DOS leaves at $0080 (length, then the characters).

      ✅ **CLOSED 2026-12-28**: the name and AUTOEXEC.BAS as on the references, on eight machines with our disk ROM: MSX1, MSX2 and MSX2+, with two
      interfaces, and in a VG-8020 and an NMS 8250. `make zerobas-dos-acceptance` checks it. What our MSX-DOS 2 ROM does differently is D-DOS2NAMEEND.
