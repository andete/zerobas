- [x] **D-FORMATSAY — A failed FORMAT said nothing, and took its memory at $0100 whatever the caller gave**
      🎚️ TIER 4 — reason: FORMAT on a protected disk or an empty drive ended without a word, as if it had worked.
      🤖 **AUTONOMOUS** — The original machines tell the error and return A = 0 without carry; the work area is the caller's HL and BC. A program that called `$4025` with other memory was overwritten on ours.
      ✅ **CLOSED 2026-12-30**: `fmt_dlg` and `fmt_etxt` ([disk/kernel-dskfmt.asm](../../disk/kernel-dskfmt.asm)); the errors of a drive in Disk BASIC's own words, for room. Check: the "format errors" rows of [diskphys_probe.py](../../probes/disk/diskphys_probe.py).
