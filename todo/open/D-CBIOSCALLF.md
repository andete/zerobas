- [ ] **D-CBIOSCALLF — C-BIOS'S CALLF / CALSLT LEAVES 5 STACK WORDS UNDER THE CALLED ROUTINE; THE REFERENCES LEAVE 3**
      🎚️ TIER 1 — happy path (filed 2026-12-03): it blocks D-FOREIGNBASIC -- a Disk BASIC handler's exits drop a fixed
      count that includes this frame, so one disk ROM cannot serve both an MS-BASIC host and zerobas on C-BIOS.
      🤖 **AUTONOMOUS** — Joost 2026-12-03 chose this route ("Fix C-BIOS's CALLF"): make C-BIOS's frame the references'
      3 words, staged as a patch in zerobas's C-BIOS repack, measured black box, then handed to the C-BIOS inbox.
      📏 MEASURED (scratchpad/xfbhook.py `--frame`, D-FOREIGNBASIC): a hook cell := `jp` a RAM stub that records SP and
        does RST 30h itself; the called routine's SP minus the stub's: Philips VG-8020 (Microsoft BIOS) 6 bytes, C-BIOS
        (REPACK_NODISK, pin c0c0b31) 10 bytes (scratchpad/AE_fbframe_vg.out, AE_fbframe_zb.out).
      🔬 READ (C-BIOS source, grade B; src/main.asm callf, src/slot.asm calslt): the 5 words under the called routine are
        CALLF's own return (into the hook stub), `push de` (D = slot ID, E = the saved secondary register), `push hl`
        (calslt_restore), `push af` (the old primary register), and the call's return into C-BIOS's slot restore. The
        references' 3: the return, ONE word of slot state, the return into their restore.
      ➡️ DESIGN SKETCH (to measure before committing to it): the restore needs the old primary register (8 bits), the
        target's primary (2 bits) and whether it is expanded (1 bit) -- one word -- if the old secondary value comes
        back from the SLTTBL mirror instead of a saved byte (SLTTBL left as it was until the restore). That changes
        WHEN SLTTBL moves during an inter-slot call, which other code reads (zerobas's disk ROM's wa_seg bodies read
        the mirror): measure SLTTBL during a CALSLT on the references first (RAM, black box), and keep C-BIOS's
        interrupt-state handling (calslt_iff). CALSLT's callers that are not CALLF get the same frame.
      ✅ ACCEPTANCE: `--frame` reads 6 bytes on the patched repack as on the VG-8020; the BIOS-call spec pages
        (CALSLT / CALLF / ENASLT / RDSLT / WRSLT, docs/bios/) and the battery stay green; then D-FOREIGNBASIC's exits
        measured on zerobas give the VG-8020's counts.
