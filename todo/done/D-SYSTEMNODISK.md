- [x] **D-SYSTEMNODISK — `CALL SYSTEM` without a disk: the originals start BASIC again, ours is an error**
      🎚️ TIER 4 — reason: a user can meet it, but ours loses nothing.
      🤖 **AUTONOMOUS** — the originals settle it.
      After MSX-DOS and `BASIC`, or with `POKE &HF346,1` after a data disk, the disk taken out and then `CALL SYSTEM`: the CF-3300, the NMS 8250 and the HB-F700P show BASIC's title again; the
      variables and the program are gone, also when a program line did it. Ours answers `Syntax error` and keeps the program. With a data disk in the drive all are alike: `Syntax error`, the program stays.
      To find out: which disk errors do this on the originals, and then whether to do the same or keep ours as a known difference (it is the friendlier one).
      D-SYSBOOTERR is its neighbour: `MSXDOS.SYS` deleted.
      ✅ **CLOSED 2027-01-02**: ours stays as it is (Joost: "keep ours"). It is on the page of [known differences](../../docs/known-differences.md).
