- [x] **BIOS FORMAT ($0147) ON A BASIC-LESS HOST IS REFUSED, NOT PERFORMED (D-BIOSFORMAT, filed 2026-11-27 by C-BIOS
      integration step 1).**
      🎚️ TIER 6 — every edge: a program that formats through the BIOS entry on a C-BIOS with no BASIC (MSX-DOS 1's
      own FORMAT goes through the disk ROM's $4025 and works).
      🤖 **AUTONOMOUS** — measure first.
      C-BIOS's $0147 is `call H_FORM`; zerobas's H_FORM handler needed zerobas BASIC (main's key source through
      calbak, BASIC's STREND) and CRASHED there ([AE_biosformat_knife.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_biosformat_knife.out)). Since 2026-11-27 hk_format_gate refuses
      (Cy = 1) unless zerobas BASIC's marker ZB_HOST is set ([AE_biosformat1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_biosformat1.out)). fmt_dos is no target: its work area is
      the TPA from $0100, which is the CALLER when a program calls $0147.
      📏 **MEASURED FROM AN MSX-DOS PROGRAM (2026-12-04, D-FOREIGNBASIC step 2; evidence/xbiosfmt.py@75c35e018 + biosfmt.asm,
        evidence/AE_biosfmt_cf.out@a5bdd1314, AE_biosfmt_nobasic.out):** FMTB.COM, run from AUTOEXEC.BAT, CALSLTs $0147 in the main
        ROM's slot. The CF-3300: the SAME dialogue as CALL FORMAT -- "Drive name? (A,B)", its four-line menu, "?", "Strike
        a key when ready", "Format complete" -- in MSX-DOS's SCREEN 1; it returns A = 0, carry clear, SP balanced
        ($D529), 67 s after the call (choice 2). The CPU's writes during the call, per 256-byte page (addresses only):
        $8000-$98FF heavily (~6.4 KB, the track buffer -- page 2, not the TPA at $0100), the stack ($D4xx-$D5xx), the
        work area ($F1xx-$FFxx), $7Fxx (the FDC's memory-mapped registers), 11 writes in $01xx (FMTB's own). Ours (the
        BASIC-less C-BIOS, this tree's disk ROM): refused at once, carry set, A unchanged, no text (as filed).
        ⚠️ A CLEAN-ROOM SLIP OF THE PROBE, TWICE, SCRUBBED AND GUARDED: its end-of-run read of FMTB's register block
        ($01E0) ran while page 0 was the main ROM -- first because the call had not returned, then because MSX-DOS sat
        in a BIOS call -- and printed 11 / 10 bytes of the reference BIOS. Both lines scrubbed from the out file, never
        used; the read now happens inside the watchpoint of FMTB's own end-mark write, when page 0 is RAM.
        ➡️ So the BASIC-less path is the dialogue itself, with the track buffer at $8000 (page 2 is RAM on every host
        that runs a program) and keys through the BIOS (CHGET). Not measured yet: from a ROM / boot program.
      ✅ **CLOSED 2026-12-04 (D-FOREIGNBASIC slice C):** hk_format_gate (disk/kernel.asm, beside fmt_dos) runs the
        dialogue on any host that is not zerobas BASIC -- keys through our own CHGET body, the work area from $8000.
        FMTB.COM on the BASIC-less C-BIOS: the dialogue, "Format complete", back with A = 0, carry clear, SP $D529
        balanced; writes $8000-$9Cxx ([AE_sliceC_biosfmt_nobasic.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_sliceC_biosfmt_nobasic.out)). Still unmeasured: a ROM / boot program.
      NEXT (was): on the CF-3300, call $0147 from an MSX-DOS program and from a ROM / boot program (RAM reads only): which
      dialogue, which keys, and which RAM it uses as the track buffer; then give the BASIC-less path that.
