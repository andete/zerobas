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
      📏 **HANDLER ENTRY MEASURED (2026-12-18):** [AE_breakventry.out](../../evidence/AE_breakventry.out). On the
        CF-3300, Ctrl-C at PAUSE enters the handler at word($D611) = $D76D (BREAKV = $D611 is a cell holding it, not
        code reached first) with A8 = FFh (all four pages RAM: the TPA is back in page 1), IFF = 0, A = 03h, SP = DBF8h,
        stack F1DE 5451 5448 D88A: its own ROM frames above COMMAND's return word D88A at DBFE.
      🧪 **TRIED, NOT YET WORKING (2026-12-18, a Tcl stand-in for the code, no bytes spent):** at cc_break's
        `jp $0000`, push word(word(BREAKV)), A = RAMAD1, H = 40h, jump to ENASLT ($0024). The handler is then entered
        in the CF-3300's state (A8 = FFh, IFF = 0, SP = DBFAh with conin_body's saved DE and return above D88A) but runs
        off with SP near 0038h before any kernel entry, and loops through $D611. Giving it the CF-3300's AF/BC/DE/HL
        changes nothing. So it reads some other state before its first call: the stack shape (the CF-3300 has three
        ROM words above D88A, ours two), or a work-area cell.
        The stack depth is not it either: the stand-in with D88A on top (SP = DBFEh) and with one word more
        (SP = DBF8h, the CF-3300's depth) both run off the same way.
      ➡️ NEXT: compare the work area (F1xxh..F37Fh, not MSXDOS.SYS's image) on both at handler entry, looking for a
        cell the CF-3300's ROM sets on the way to the break and ours doesn't. Code cost when it works: about 12 B over `jp $0000`, a carve.
        Note for breakpoint filters here: our ROM (3-1) and the RAM (3-0) share primary slot 3, so test the subslot.
