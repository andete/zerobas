- [ ] **D-TRAPSISR — STRIG, SPRITE, INTERVAL and STOP traps run from H.TIMI, not the BIOS interrupt**
      🎚️ TIER 1 — faithfulness: core code on an extension hook, and the reason D-MOTORTIMI's disk claim would be lost.
      🤖 **AUTONOMOUS** — Joost 2026-12-11: "hooks are for extensions, not for core code"; staged in zerobas as a
        cbios-repack patch written as the C-BIOS change itself (keyint's `TODO: Check sprite collision, Update
        INTCNT`), lifted into C-BIOS by Joost later, the way the KEY trap went (key-trap-bios.patch, D-KEYTRAPREF).
      📏 **MEASURED (2026-12-11)** on the VG-8020, work-area RAM only
        ([`AE_trapref.out`](../../scratchpad/AE_trapref.out), scratchpad/trapref_probe.py):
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
      📏 OURS: event_poll (basic/traps.asm, main page 1) and sprtrap-body.inc (in htimi_guard, page 0), reached
        through H.TIMI, which play_install (basic/playsvc.asm) writes at boot. INTERVAL counts in own cells
        (ZINTVAL / ZINTCNT, $FC82 / $FC84) and only while armed; STRIG and STOP keep an edge shadow in entry bit 6.
      ➡️ NEXT: (1) measure what the shadows stand for on the reference: STOP held (our STOPHOLD repeat), a trigger
        held across `STRIG ON`, INTERVAL STOP then ON (ours: one period remembered), a press inside the handler;
        (2) the repack patch: those rules in keyint on TRPTBL / ONGSBF / INTVAL / INTCNT, the event rule shared
        with put_key_fnk; (3) zerobas: event_poll, htimi_guard's trap part and play_install go, INTERVAL moves to
        INTVAL / INTCNT, H.TIMI is never written; the trap gates (basic_probe_*_trap.py) still agree with the
        VG-8020.
      🏁 DONE WHEN: zerobas writes no hook cell, H.TIMI reads `C9 C9 C9 C9 C9` after boot on the diskless machine,
        and every trap gate agrees with the VG-8020.
