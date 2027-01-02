- [x] **D-CBIOSCALLF — C-BIOS'S CALLF / CALSLT LEAVES 5 STACK WORDS UNDER THE CALLED ROUTINE; THE REFERENCES LEAVE 3, OR 7 FOR AN EXPANDED SLOT**
      🎚️ TIER 1 — happy path (filed 2026-12-03): it blocks D-FOREIGNBASIC -- a Disk BASIC handler's exits drop a fixed
      count that includes this frame, so one disk ROM cannot serve both an MS-BASIC host and zerobas on C-BIOS.
      🤖 **AUTONOMOUS** — Joost 2026-12-03 chose this route ("Fix C-BIOS's CALLF"): make C-BIOS's frame the references'
      3 words, staged as a patch in zerobas's C-BIOS repack, measured black box, then handed to the C-BIOS inbox.
      📏 MEASURED (evidence/xfbhook.py@3934b4f4d `--frame`, D-FOREIGNBASIC): a hook cell := `jp` a RAM stub that records SP and
        does RST 30h itself; the called routine's SP minus the stub's: Philips VG-8020 (Microsoft BIOS) 6 bytes, C-BIOS
        (REPACK_NODISK, pin c0c0b31) 10 bytes (evidence/AE_fbframe_vg.out@a5bdd1314, AE_fbframe_zb.out).
      📏 **CORRECTED THE SAME DAY: THE REFERENCES' FRAME DEPENDS ON THE TARGET SLOT** -- evidence/xcallf.py@75c35e018 (a target of
        ours called by CALSLT and by an inline RST 30h from a USR routine; [`AE_xcallf.out`](../../evidence/AE_xcallf.out)), the frame in bytes:
          | host | target NOT expanded | target EXPANDED |
          |---|---|---|
          | Philips VG-8020 (Microsoft BIOS) | 6 (slot 3; our cartridge, slot 1) | -- (no expanded slot) |
          | National CF-3300 (Microsoft BIOS) | 6 (our cartridge, slot 1) | **14** (RAM 3-0) |
          | C-BIOS (REPACK_NODISK) | 10 (our cartridge) | 10 (RAM 3-0) |
        CALSLT and CALLF agree on every row. So "make it 3 words" (this item's first premise) was WRONG: the target is
        **3 words for a non-expanded slot, 7 for an expanded one** (predicted "CF-3300 expanded: 6": MISSED; the
        cartridge rows: hit). A disk ROM knows its own slot, so it can know which. And a STATEMENT handler need not
        count at all: SP := (SAVSTK) ($F6B1), page 1 := BASIC, NEWSTT works on the VG-8020 -- FOR loop intact, the
        same SP at every FILES ([`AE_fbsavstk_vg.out`](../../evidence/AE_fbsavstk_vg.out); predicted: hit). The frame matters for FUNCTION hooks (they
        return mid-expression) -- and for any other software that leaves a CALLF'd routine by counting.
      🔬 READ (C-BIOS source, grade B; src/main.asm callf, src/slot.asm calslt): the 5 words under the called routine are
        CALLF's own return (into the hook stub), `push de` (D = slot ID, E = the saved secondary register), `push hl`
        (calslt_restore), `push af` (the old primary register), and the call's return into C-BIOS's slot restore. The
        references' 3: the return, ONE word of slot state, the return into their restore.
      ➡️ DESIGN SKETCH (written for "3 words" -- REDO it for 3 / 7; to measure before committing to it): the restore needs the old primary register (8 bits), the
        target's primary (2 bits) and whether it is expanded (1 bit) -- one word -- if the old secondary value comes
        back from the SLTTBL mirror instead of a saved byte (SLTTBL left as it was until the restore). That changes
        WHEN SLTTBL moves during an inter-slot call, which other code reads (zerobas's disk ROM's wa_seg bodies read
        the mirror): measure SLTTBL during a CALSLT on the references first (RAM, black box), and keep C-BIOS's
        interrupt-state handling (calslt_iff). CALSLT's callers that are not CALLF get the same frame.
      ✅ ACCEPTANCE: xcallf.py@75c35e018 reads 6 bytes for a non-expanded target and 14 for an expanded one on the patched
        repack, as on the CF-3300; the BIOS-call spec pages
        (CALSLT / CALLF / ENASLT / RDSLT / WRSLT, docs/bios/) and the battery stay green; then D-FOREIGNBASIC's exits
        measured on zerobas give the VG-8020's counts.
      ✅ **CLOSED (2026-12-03): THE SAME ITEM AS D-CALSLTSTACK**, filed 2026-11-18 with the same measurement (6 / 14 / 10
        bytes, docs/bios/CALSLT.md R-CS-SP) and priced then "left unmatched". Found when the fix made R-CS-SP hold; the
        fix and its record are D-CALSLTSTACK's.

