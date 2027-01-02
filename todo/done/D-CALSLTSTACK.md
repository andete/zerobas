- [x] **D-CALSLTSTACK — A CALSLT / CALLF TARGET RUNS 10 BYTES BELOW THE CALLER'S SP ON ZEROBAS; 6 ON THE VG-8020 AND CF-3300 (14 FOR THE CF-3300'S EXPANDED RAM)**
      🎚️ TIER 6 — every edge (a target, or an interrupt in it, that runs within a few bytes of the stack's bottom;
      filed 2026-11-18).
      🤖 **AUTONOMOUS** — docs/bios/CALSLT.md R-CS-SP, docs/bios/CALLF.md R-CF-SP ([`XCALSLT_run4.out`](../../evidence/XCALSLT_run4.out),
      [`XCALSLT_run4c.out`](../../evidence/XCALSLT_run4c.out)): the references' inter-slot call pushes 6 bytes before
      the target runs for a slot that is not expanded, 14 for the CF-3300's expanded 3-0; zerobas's pushes 10 for
      both. The stack is not a published part of the contract. Priced when picked up.      💰 **PRICED 2026-11-20: left unmatched.** Matching the 6-byte stack (14 for an expanded slot) means rewriting
      CALSLT's slot-switch core (C-BIOS slot.asm), which every inter-slot call and interrupt goes through, for a
      value the contract does not publish. Re-open only if a program is found that runs out of stack there.
      🧭 **RE-OPENED (Joost 2026-12-03, "Fix C-BIOS's CALLF")** for a reason this item did not have: a Disk BASIC hook
        handler under MS-BASIC leaves a function hook by dropping a count of stack words that includes this frame
        (D-FOREIGNBASIC), so a disk ROM serving both an MS-BASIC host and zerobas needs the references' frame here.
        (Filed a second time that day as D-CBIOSCALLF before this item was found -- closed into this one.)
      ✅ **FIXED (2026-12-03):** cbios-repack/callf-frame.patch (C-BIOS src/slot.asm calslt, staged in the repack,
        tools/build_repacked_cbios.py; repack sha1 0ee80ff9): a target in a slot that is not expanded skips the
        secondary-slot state and calslt_restore -- clprim's own tail returns to the caller, as the target's AF / BC /
        DE / HL and interrupt state are already right -- 3 words; an expanded one keeps them and two pad words -- 7.
        evidence/xcallf.py@75c35e018 on the patched REPACK_NODISK: 6 bytes into our cartridge (slot 1), 14 into RAM 3-0, as
        the CF-3300 ([`AE_xcallf_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xcallf_fix.out); predicted: hit on both). docs/bios/CALSLT.md R-CS-SP and CALLF.md R-CF-SP
        hold live (spec_live STALE PAGE until refreshed: the fix made them hold). To the C-BIOS inbox after the push.
      🔴 **REGRESSION FOUND AND FIXED (2026-12-03, later):** the fix's SCOPED gate (0e4731ec) did not run dimedge-acceptance,
        and dim-109 broke with it: a DIM the VG-8020 fits by 1 B was refused -- the arrays tenant (sub ROM, expanded slot
        3-2) reads its SP 4 B lower now that CALSLT leaves 14 B there, and STK_ALLOC_RESERVE caps an allocation at that
        SP. Bisected in an isolated instance (tools/agent_wt.py): 927ba09f fits, 0e4731ec refuses
        ([`AE_dim_bisect.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dim_bisect.out)). STK_ALLOC_RESERVE 86 -> 82, the same absolute edge (as D-BOOTCELLS' 88 -> 86):
        dimedge 14/14, deepexpr 6/6, stackpool, clearpool green.
