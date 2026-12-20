- [ ] **D-FMTSS — A two-sided FORMAT on a single-sided image: the CF-3300 says "Disk error", ours "Format complete"**
      🎚️ TIER 4 — an emulator edge: a 360 KB image formatted as 720 KB (choice 2 or 4); no real drive measured.
      🔭 **SCOUT-THEN-ASK** — what the CF-3300 detects is timing inside its own Write Track loop; measure only from
        outside (FDC register writes and status, DSKFMT's published entry and return), then ask.
      (Filed 2026-12-20 from D-COMMAND111: fmtdos with choice 4 on the COMMAND 1.11 disk.)

      📏 **MEASURED (openMSX, National-style WD2793 on both):** both issue 160 Write Tracks; openMSX lands each side-1
        track on the next track's side 0, so the last one (track 79, side 1) falls past the image's end. Ours: status
        $00 on that track too, 0.4 s, then the 14-sector system area with a 720 KB BPB, "Format complete" (a broken
        disk). The CF-3300 ($F4, 15 ms settle): that last Write Track lasts 1.09 s against ~0.63 s, then a force
        interrupt and DSKFMT returns Cy = 1, A = 4 (its entry A was 4 too); no system-area write. On a 720 KB image
        both succeed (fmtdos-acceptance).
      ❓ Which condition the CF-3300 tests (a time limit on the Write Track, or something it reads) is not known
        from outside yet; the error code 4 vs the choice 4 is not separated (try choice 2).
