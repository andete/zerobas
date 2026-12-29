- [x] **D-SWAPMEM — `SWAP` of two new variables with little memory**
      🎚️ TIER 3 — edge case.
      🤖 **AUTONOMOUS** — Error 7 on the originals where ours gives 5; the limit at which `DIM` fails is two bytes away as well (110 and 112).
      ✅ **CLOSED 2026-12-29**: it was not `SWAP` alone. Every statement that makes a variable asks 12 bytes more below the stack than ours did, and
      `DIM` 2 less. Now the same to the byte: [room_new.out](../../probes/basic/answers/room_new.out) and
      [room_new2.out](../../probes/basic/answers/room_new2.out), six originals (the NMS 8250 wants 40 more everywhere; ours follows the other five).
