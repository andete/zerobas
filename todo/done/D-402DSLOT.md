- [x] **D-402DSLOT — $402D answered as for an expanded slot when the disk ROM's slot is not**
      🎚️ TIER 6 — reason: only MSX-DOS calls it, and it uses A; seen while measuring the page's open line.
      🤖 **AUTONOMOUS** — The Sony HBD-F1 and the Philips NMS 1200 in a plain slot: C = the slot without bit 7, HL = its EXPTBL cell.
      ✅ **CLOSED 2026-12-30**: `k402d_body` ([disk/kernel-date.asm](../../disk/kernel-date.asm)); check: the slot row of [diskentry_probe.py](../../probes/disk/diskentry_probe.py).
