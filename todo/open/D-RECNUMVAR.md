- [ ] **D-RECNUMVAR — `GET #1,I` hangs with another maker's disk ROM when I is not an integer**
      🎚️ TIER 2 — reason: a common statement hangs, but only on our BASIC with a real maker's disk ROM.
      🙋 **NEEDS-JOOST** — may a trial copy of our own ROM show which BASIC addresses such a disk ROM calls?
      Seen on the screen: `I=1:GET #1,I` hangs, `GET #1,1`, `GET #1,I%` and `GET #1` work.
      A program that uses `PUT #1,I` and `GET #1,I` with every type of variable fails with all five disk ROMs of
      `probes/disk/realdisk_acceptance.py`; the VG-8020 with the NMS 1200 runs it.
      Left: find what the disk ROM expects of BASIC there, build it, and add that program to the check.
