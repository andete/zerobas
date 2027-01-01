- [x] **D-SHIFTFB21 — SHIFT held at the start: our disk ROM clears the drive count of a disk ROM in front of it**
      🎚️ TIER 2 — Nextor 2.1.1 in a machine with our disk ROM stops at "Boot error: disk controller ID does not match size of driver table" when SHIFT is held.
      🤖 **AUTONOMOUS** — With SHIFT our ROM stayed out and wrote 0 to `$FB21`. That is the count of the first disk ROM, and Nextor's here.
      ✅ **CLOSED 2027-01-01**: three originals look at SHIFT only when they are the first disk ROM, and then write `FFh` into DEVICE. Behind another one they join
      in, SHIFT or not ([eight rows](../../evidence/shiftstart_probe.out)). Ours does the same now, 24 of 24; before it was 6. Nextor 2.1.1 starts with SHIFT held.
