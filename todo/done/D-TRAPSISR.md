- [x] **D-TRAPSISR — STRIG, SPRITE, INTERVAL and STOP traps run from H.TIMI, not the BIOS interrupt**
      🎚️ TIER 1 — faithfulness: core code on an extension hook, and the reason D-MOTORTIMI's disk claim would be lost.
      🤖 **AUTONOMOUS** — Joost 2026-12-11: "hooks are for extensions, not for core code"; staged in zerobas as a
        cbios-repack patch written as the C-BIOS change itself (keyint's `TODO: Check sprite collision, Update
        INTCNT`), lifted into C-BIOS by Joost later, the way the KEY trap went (key-trap-bios.patch, D-KEYTRAPREF).
      📏 **MEASURED (2026-12-11)** on the VG-8020, work-area RAM only
        ([`AE_trapref.out`](../../evidence/AE_trapref.out), evidence/trapref_probe.py@75c35e018):
        - H.KEYI and H.TIMI are `C9 C9 C9 C9 C9` after BASIC boots and in every case below: neither BIOS nor BASIC
          claims them.
        - INTCNT ($FCA2, 2 B) is counted down every frame, whatever INTERVAL's state (it runs from garbage when
          INTERVAL was never set). `ON INTERVAL=30` sets INTVAL ($FCA0) to 30. In the frame the count would reach 0
          it is reloaded from INTVAL, and with INTERVAL ON the entry (17, $FC7F) goes 01 -> 05 and ONGSBF := 1 in
          the same frame; 30 frames apart, exactly. With `INTERVAL STOP` (entry 02) the count still runs and
          reloads, and nothing else is written.
        - STRIG(0) ON, the space bar pressed once (0.2 s): entry 12 ($FC70) 01 -> 05 and ONGSBF := 1, once.
        - SPRITE ON with two sprites overlapping: entry 11 ($FC6D) 01 -> 05 and ONGSBF := 1 in the next frame.
        - STOP ON, CTRL+STOP pressed: entry 10 ($FC6A) 01 -> 05 and ONGSBF := 1.
        - The event rule is the KEY trap's, which C-BIOS has (put_key_fnk): entry bit 0 set -> bit 2 set; bit 1
          also clear -> ONGSBF := 1. BASIC then writes 01 (event taken), ONGSBF 00, 03 (handler running), 01 at
          RETURN.
      📏 **ROUND 2 (2026-12-11, [`AE_trapref2.out`](../../evidence/AE_trapref2.out))**, what our entry-bit-6 shadow
        stands for on the reference:
        - CTRL+STOP held 2.5 s: an event at the press, the next ~39 frames later, then one every 3 frames: the
          keyboard's auto-repeat schedule (ours: STOPHOLD reproduces it).
        - The space bar held from before `STRIG(0) ON`: no event at all; a trigger event is a press edge, tracked
          whatever the entry's state.
        - A press inside the handler (entry 03): 03 -> 07, no ONGSBF; at RETURN BASIC writes 05 and ONGSBF 1.
        - `INTERVAL STOP` after ON writes 03 (bit 1 added, bit 0 kept); a period elapsing then gives 07; `INTERVAL
          ON` writes 05 and ONGSBF 1 (one period remembered). `INTERVAL OFF` writes 00 and forgets; ON again writes
          01, and the next event comes when the free-running INTCNT next reaches 0, not a full period after ON.
        - A sprite collision that stays: an event every frame the entry is ON.
        So the states are bits: ON = bit 0, STOP (and handler running) = bit 1, event = bit 2. Ours writes STOP as
        a plain 02 (bit 0 dropped) and keeps a bit-6 shadow; the BASIC side moves to the reference's bits.
      📏 **ROUND 3 (2026-12-11, [`AE_trapref3.out`](../../evidence/AE_trapref3.out))**, inside the interrupt or not
        (an INTCNT write within 1 ms of the event write puts it in the interrupt):
        - SPRITE: in the interrupt, before INTCNT. INTERVAL: in the interrupt, with INTCNT's reload. STRIG(0):
          in the interrupt after INTCNT and before the key scan queues the space (PUTPNT).
        - STOP is NOT raised by the interrupt: the interrupt writes INTFLG := 3 and queues ^C (as with no trap);
          the entry goes 01 -> 05 with ONGSBF 1.3 ms later, from BASIC's INTFLG test. Its repeat is the key
          auto-repeat's (KEY_DELAY 13 and KEY_REPEAT 1 scans of 3 frames: 39, then 3), so STOP stays in BASIC
          (es_latch) and STOPHOLD can go.
        So C-BIOS's keyint gets SPRITE (STATFL bit 5), INTERVAL (INTCNT / INTVAL) and STRIG (TRGFLG edges, where
        TRGFLG is computed), with put_key_fnk's event rule as a shared tail.
      📏 OURS: event_poll (basic/traps.asm, main page 1) and sprtrap-body.inc (in htimi_guard, page 0), reached
        through H.TIMI, which play_install (basic/playsvc.asm) writes at boot. INTERVAL counts in own cells
        (ZINTVAL / ZINTCNT, $FC82 / $FC84) and only while armed; STRIG and STOP keep an edge shadow in entry bit 6.
      ➡️ NEXT: (1) measure what the shadows stand for on the reference: STOP held (our STOPHOLD repeat), a trigger
        held across `STRIG ON`, INTERVAL STOP then ON (ours: one period remembered), a press inside the handler;
        (2) the repack patch: those rules in keyint on TRPTBL / ONGSBF / INTVAL / INTCNT, the event rule shared
        with put_key_fnk; (3) zerobas: event_poll, htimi_guard's trap part and play_install go, INTERVAL moves to
        INTVAL / INTCNT, H.TIMI is never written; the trap gates (basic_probe_*_trap.py) still agree with the
        VG-8020.
      ✅ **BUILT (2026-12-11).** cbios-repack/traps-bios.patch (patch 7, +63 B before the font pad; island 1 now
        starts at $1A11): keyint raises SPRITE (STATFL bit 5), INTERVAL (INTCNT / INTVAL) and STRIG (TRGFLG press
        edges, where TRGFLG is computed) through `trap_event`, which put_key_fnk now shares. zerobas: event_poll,
        htimi_guard, play_install, sprtrap-body.inc, STOPHOLD, TRAPENA and the bit-6 shadow are gone; set_state
        writes the reference's bits (STOP adds bit 1, so STOP after ON is 03 and still latches; a kept event at ON
        wakes the dispatcher a statement on, for every family); ON INTERVAL writes INTVAL / INTCNT.
        - One more reference measurement on the way: STOP ON then STOP STOP, then CTRL+STOP: no break, the entry
          03 -> 07, and the next STOP ON runs the handler once (rp_break's bit-0 test, unchanged, now gives that).
        - zerobas against the same probe ([`AE_trapref4.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_trapref4.out)): H.TIMI and H.KEYI
          `C9` after boot; the events the same, in the interrupt.
        - The nine trap gates all agree with the VG-8020 (interval 149, sprite 123, error 126, key 54, strig 51,
          stop ALL PASS, trapstmt 6/6, trapdepth and trapsvc PASS); tests/test_traps.py ALL PASS.
        - The STOP gate's `E_rearm_under_held_key_refires` now reads 90 fires against the reference's 122 (it was
          1 to 3, a filed divergence): the held-key repeat is the keyboard's auto-repeat, as on the reference.
        - Not measured: a STOP inside the handler, then RETURN. The bits make it 03, so RETURN re-enables it.
        - C-BIOS: the patch is written as the C-BIOS change; lifting it is Joost's.
      🏁 DONE WHEN: zerobas writes no hook cell, H.TIMI reads `C9 C9 C9 C9 C9` after boot on the diskless machine,
        and every trap gate agrees with the VG-8020.
      ✅ **CLOSED 2026-12-15:** the done-when holds on tree c32513f2b -- no BASIC or sub-ROM source writes H.TIMI or
        H.KEYI (only sysvars.inc names them), and the nine trap gates are verified against tests/recorded on every
        push (CI green). Lifting traps-bios.patch into C-BIOS stays Joost's.
