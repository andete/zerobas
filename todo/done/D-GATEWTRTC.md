- [x] **D-GATEWTRTC — gate_wt's private share does not isolate the RTC: openMSX's .cmos goes to ~/.openMSX**
      (From the C-BIOS session's rig note 2026-11-27.)
      🎚️ APPARATUS — a gate run and a main-tree run (or two worktrees) can share RTC state; an MSX2 row that reads or
      writes the RTC (SET SCREEN, SDFSCR -- D-SDFSCR) would depend on what ran before.
      🤖 **AUTONOMOUS** — tools/gate_wt.py sets OPENMSX_USER_DATA only (its private share); set OPENMSX_HOME to a
      directory in the worktree as well, and check where .cmos lands with a run that writes the RTC.
      Today no gated row writes the RTC on purpose (every gated machine but the MSX2 / MSX2+ NOBASIC hosts is MSX1);
      MEASURE that before calling it harmless.
      ✅ **MEASURED 2026-12-15: ISOLATED.** gate_wt is now a library; both of its users give a worktree its own
        `OPENMSX_HOME` with a `persistent/` directory (`tools/morning.py private_share`, `tools/agent_wt.py`). A
        C-BIOS_MSX2 run under such a home that writes an RTC register (`debug write ioports 0xB4 13`, `0xB5 0`) left its
        `.cmos` at `<home>/persistent/C-BIOS_MSX2/untitled1/cbios-msx2.cmos`, and nothing new under
        ~/.openMSX/persistent came from it. Runs in the main checkout still use the user's own openMSX home, as they
        always have.
