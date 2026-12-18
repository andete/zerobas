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
      📏 **EVERY PATH MEASURED (2026-12-18):** [AE_breakctx.out](../../evidence/AE_breakctx.out),
        [breakctx_probe.py](../../evidence/breakctx_probe.py). On the CF-3300 every Ctrl-C break under MSX-DOS enters the
        handler the same way: at the A> prompt (BUFIN), at CONIN and INNOE, at PAUSE, and during 02h and 09h output.
        The two stack words on top are always F1DEh (its page-3 code) and then 5451h (from the key reader) or 53DAh
        (from console output). All pages are RAM and IFF = 0. The ROM prints `^C` first, and the handler then does the rest:
        outside a batch it goes to the warm start itself (the stack at DC00h); in a batch it asks "Terminate batch
        file (Y/N)?". Y ends the batch. N ends the current program or command but keeps the batch (PAUSE or K1 end,
        and the next batch line runs). The handler never returned to the ROM in any case measured.
      🧪 **WHY THE FIRST STAND-IN FAILED, AND WHAT WORKS:** the handler prints the batch question through $F1C9 (RES_PRINT)
        and the disk ROM's console entry. Entered through ENASLT, our page-3 state is not what $F1C9 / $F368 expect,
        and it runs off. Entered through F36Bh with its RET going to $F368, the way bdd_call enters the disk-error
        handler, every context gives the CF-3300's screens, the batch question, Y and N included.
      🧭 **DESIGN:** cc_break, under MSX-DOS: `^C` as now, then the handler word(word(BREAKV)) through bdd_call's road,
        then `jp $0000` kept after it for a handler that does return (Microsoft's never does; another MSX-DOS's might).
        BASIC's arm (cc_basic) is untouched. One change serves every path, since BUFIN, CONIN, INNOE and console output all end in
        cc_break. Sharing: bdd_hand's "HL = word(vector); call bdd_call" becomes a 4-byte helper placed to fall into
        bdd_call, used by both. Cost: helper +4, bdd_hand -4, cc_break +6: net +6 B, a carve first.
        Risk: an MSX-DOS that leaves BREAKV pointing nowhere crashes where it now warm-boots; Microsoft's sets it
        before COMMAND runs. Tell the companion DOS project the contract (BREAKV -> a cell -> the handler; entered
        with page 1 on RAM through F36Bh, IFF = 0; `^C` already printed; expected not to return).
      ➡️ NEXT: carve 6 B; implement; dosctl's three pinned rows should go SAME; run dosctl, bufinctl, ctlout, dosctlc,
        dossession, bdos, the disk-error suites (bdd_hand changes).
