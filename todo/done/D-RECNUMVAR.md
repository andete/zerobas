- [x] **D-RECNUMVAR — `GET #1,I` hangs with another maker's disk ROM when I is not an integer**
      🎚️ TIER 2 — reason: a common statement hangs, but only on our BASIC with a real maker's disk ROM.
      🤖 **AUTONOMOUS** — a trial copy of our own ROM shows which BASIC addresses the disk ROM calls (Joost: yes).
      Seen on the screen: `I=1:GET #1,I` hangs, `GET #1,1`, `GET #1,I%` and `GET #1` work.
      A program that uses `PUT #1,I` and `GET #1,I` with every type of variable fails with all five disk ROMs of
      `probes/disk/realdisk_acceptance.py`; the VG-8020 with the NMS 1200 runs it.
      ✅ **CLOSED 2026-12-29**: BASIC has the three addresses they call: division `$289F`, `INT` `$30D1`, a value as an address `$5432`
      ([dbldiv_probe.out](../../evidence/dbldiv_probe.out)). The program `recnum` is in the check, and all five disk ROMs run it as the VG-8020 does.
