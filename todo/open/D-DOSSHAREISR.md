- [ ] **D-DOSSHAREISR — Could zerobas-dos use the disk ROM's $0038 handler instead of its own?**
      🎚️ TIER 3 — a simplification on zerobas-dos's side; it would also put the handler on CI's path.
      🔭 **SCOUT-THEN-ASK** — investigate at some point (Joost 2026-12-20); nothing to do before that.
      (Filed 2026-12-20, after D-BREGSSTOP.)

      📍 **NOW:** the disk ROM installs a handler at $DDAE and points page 0's $0038 at it; Microsoft's MSXDOS.SYS
        leaves it in place, zerobas-dos's MSXDOS.SYS replaces it with its own (JP $DA75, written from page 0 at boot).
        So only Microsoft's DOS runs on ours, and the LOWSTK row that guards it cannot run in CI.
      ❓ **TO FIND OUT:** do the references' disk ROMs all leave a handler there with the same contract (the
        CF-3300's and the VG-8020 + HBD-F1's: vector, address, what it calls, its stack), so a DOS may rely on it?
        What does zerobas-dos's own handler do that ours does not? What would it save them?
      ➡️ **THEN:** put it to zerobas-dos as a suggestion; the choice is theirs.
