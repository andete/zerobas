- [ ] **D-CTLCBREAKV — a Ctrl-C break under MSX-DOS does the warm boot; the CF-3300 goes through BREAKV**
      (Found 2026-12-18 by D-CONINCTLC: Ctrl-C at PAUSE in a batch.)
      🎚️ TIER 3 — a batch can't be stopped: after ^C ours is back at A> without "Terminate batch file (Y/N)?",
        and the batch's state is lost. Every ^C path shares cc_break: BUFIN, CONIN / INNOE, and console output's ^C.
      🤖 **AUTONOMOUS** — measure the handler's entry state on the CF-3300 first.
      📏 [AE_dosctl_pause.out](../../evidence/AE_dosctl_pause.out), `make dosctl-acceptance` rows pausec, pausey and
        printer (pinned KNOWN). BREAKV ($F325) points at $D611, which holds the handler $D76D, on both machines
        ([AE_breakv.out](../../evidence/AE_breakv.out)). D-BUFINCTL's try at entering it from inside the call hung
        ([AE_bufctl_dosctl1.out](../../evidence/AE_bufctl_dosctl1.out)), probably because our code runs in page 1
        and leaves the disk ROM there instead of the TPA's RAM.
      ➡️ NEXT: on the CF-3300, a breakpoint at the handler's entry (a published pointer's target; registers, stack
        words and slot state only) with ^C at PAUSE: SP and what lies on the stack, page 1's slot, interrupts.
        Then reach the same state on ours, probably by unwinding through the BDOS call's own return path so page 1 is
        RAM again.
