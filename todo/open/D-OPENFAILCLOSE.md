- [ ] **D-OPENFAILCLOSE — an OPEN whose mount or create fails leaves its block marked open**
      🎚️ TIER 6 — an error path: a disk error during OPEN, then KILL / NAME / OPEN of that name.
      🤖 **AUTONOMOUS** — once there is room. disk/kernel-chanout.asm msn_open writes the block's mode (+0) before it
      mounts and looks the file up. A missing file now closes the block again (msn_nf, File not found as on the
      CF-3300, kwsweep t8openappend53 / t8killdeletefile53 / t8namerename53). The two other failures, fat_mount
      and fat_dir_create (both `jp c,ms_bl_io`), still raise with +0 set, so the name reads as open afterwards
      ("File still open" / "File already open"). Routing them through msn_fail costs 3 bytes more than the disk
      ROM had on 2026-12-09. ➡️ When picked up: find 3 bytes in the disk ROM, or write +0 only after the open
      succeeded; the acceptance is an OPEN on an unformatted / write-protected disk, then KILL of the name.
