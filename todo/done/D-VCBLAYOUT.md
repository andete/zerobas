- [x] **D-VCBLAYOUT — PLAY's voice-block bytes: zerobas's own layout, not the reference's**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — Measured on the VG-8020 (evidence/AE_d23_vcbcmd.out@a5bdd1314): offset 18 of a voice block holds the
      packet's vol byte ($80 | V, $90 | S, + $40 while an M is pending), offsets 19-20 the M period; zerobas's
      parser keeps volume 0..15 at 18, $80 | shape at 19 and M at 13 (sub/playparse.asm VCX_*). Only PEEK sees it;
      since the rebase C-BIOS's GICINI writes the reference's defaults, which the parser detects ($FF at 19) and
      re-seeds. Move the parser to the reference layout when sub page 1 has the room.
      ✅ **DONE 2026-12-25**: `PLAY` is now in sub/mcl.asm and keeps its state in the reference's layout: the volume byte at 18, `M` at 19, the string at 2 to 4, the packet
        at 7 to 14, `X`'s place at 29 (evidence/vcbstate_probe.py@3934b4f4d and .out, 49 cases on the VG-8020, the NMS 8250 and our two machines). What still differs is a pointer into
        BASIC's own memory, and the byte the player counts down, read a moment earlier or later.
