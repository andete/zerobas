- [x] **D-LPTFIELD — FIELD on a file opened to LPT: raises 61 (Bad file mode); the reference 5**
      (Found 2026-12-08 by the channel conversion; filed 2026-12-11 from D-FULLRED.)
      🎚️ TIER 6 — an error code; both refuse the statement.
      🤖 **AUTONOMOUS** — but the room is the disk ROM's: about 12 B, none free near ms_fiel today.
      📏 **MEASURED** (`make lof-acceptance`, row wm_lpt_fld): ref 5, ours 61.
      ➡️ When picked up: ms_fiel (disk/kernel-console.asm) checks the block's device (+4, $FE for LPT:) before
        the mode, and raises 5 for a device that is not a disk.
      ✅ **CLOSED 2026-12-28**: right by now: `FIELD` on a file opened to `LPT:` or `CRT:`, for output or without a mode, is 5 on the CF-3300, the NMS 8250 and ours.
