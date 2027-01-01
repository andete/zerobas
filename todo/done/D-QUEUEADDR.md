- [x] **D-QUEUEADDR — A cartridge calls $1504 in the BIOS, a music queue's address, and restarts on our MSX1**
      🎚️ TIER 3 — reason: one game, on every MSX1 of ours; the VG-8020 and the CF-3300 run it.
      🤖 **AUTONOMOUS** — On an MSX1 A = the queue's number and HL = its block in the queue table; from the MSX2 on the address is two instructions further in the same routine ([bioscome_probe.out](../../evidence/bioscome_probe.out)).
      Our `calc_queue_address` can do both with its instructions in another order, no bytes more. It has to stand at $1504 (MSX1) or $1502 (later), which is other code in every ROM: reorder the small routines
      around it per generation. Then `bioscome_probe.py --check` joins startbeep-acceptance.
      ✅ **CLOSED 2027-01-01**: `calc_queue_address` stands at `$1504` (MSX1) and `$1502` (from the MSX2 on), with the queue routines in front of it ([queue.asm](../../cbios/src/queue.asm)); the cartridge runs on all our machines. `bioscome_probe.py --check` is part of startbeep-acceptance.
