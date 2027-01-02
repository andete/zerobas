- [x] **D-BADCLUSTER — A cluster chain past the volume loads empty, silently; the CF-3300 says Disk offline**
      (Found 2026-09-29.)
      🎚️ TIER 6 — corrupt media: neither shape arises on an intact disk.
      🤖 **AUTONOMOUS** — the reference settles both.
      📏 A crafted copy of `disk/test720.dsk` with one extra root entry, `BAD.BAS`,
      first cluster $7F0 (past a 720 KB volume), size 1000
      ([`errkeep3_probe.py`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/errkeep3_probe.py) →
      [`errkeep3_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/errkeep3_run.out),
      [`errkeep3_run2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/errkeep3_run2.out)):
      • `LOAD "BAD.BAS"` — CF-3300 `Disk offline` (70), with or without a file open;
        zerobas NOTHING (ERR 0, `LIST` empty): the FAT walk treats an out-of-volume
        cluster as the end of the chain and loads zero bytes without complaint.
      • `A$=DSKI$(0,4000)` — CF-3300 no error (ERR 0); zerobas `Disk I/O error` (69).
      The open channel survived the FAILED LOAD on the CF-3300 (a later `PRINT #1`
      raised nothing) — worth knowing for D-ERRKEEP2 whenever a witness turns up.
      ⚠️ 2026-12-01: NOT "LOAD does not close files" in general — a SUCCESSFUL LOAD (and
      MERGE) closes every open file there (D-LOADCLOSE, evidence/AE_closeall.out@a5bdd1314).
      ✅ **CLOSED 2026-12-28**: LOAD, MERGE, BLOAD, RUN, OPEN, COPY and KILL on files whose first or second cluster lies outside the disk answer the same
        as on the CF-3300, the NMS 8250 and, but for its own 69 in place of 70, the HB-F700P; KILL leaves the same FAT. DSKI$ past the end: D-DSKISECT.
