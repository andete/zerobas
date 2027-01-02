- [x] **D-SDFSCR — SDFSCR is a stub in C-BIOS's sub ROM: MSX-DOS on MSX2 / MSX2+ starts in SCREEN 1**
      (From the C-BIOS session of 2026-11-27.)
      🎚️ TIER 6 — MSX2 is on HOLD (Joost: "not the focus of this release"); for zerobas's MSX2 sub-ROM patch set.
      🤖 **AUTONOMOUS** — when MSX2 comes off hold; black box against the Philips NMS 8250.
      WHAT: main ROM $7D2F (MSX2 builds) -> call_sdfscr -> sub-ROM $0185 SDFSCR, which in C-BIOS only prints a debug
      line, so MSX-DOS keeps the SCREEN 1 C-BIOS's boot left. The reference's SDFSCR restores screen mode, width and
      colours from RTC block 2 (SETSCR at $0189 likely shares it).
      MEASURED by C-BIOS (openMSX, MSX-DOS 1.03 without AUTOEXEC, at A>): NMS 8250 with a never-written RTC: SCRMOD 0,
      LINLEN 37, colours 15/4/4, VDP R1 $70; after BASIC `SCREEN 1:WIDTH 20:COLOR 1,15,8:SET SCREEN`: SCRMOD 1, LINLEN
      20, colours 1/15/8. C-BIOS MSX2 EU _DISK, fresh RTC: SCRMOD 1, LINLEN 29, colours 15/4/4, VDP R1 $60 -- on all 8
      MSX2 / MSX2+ _DISK configs (MSX1 fine: $7D2F names INITXT / INIT32). zerobas's own MSX2 measurement saw the same
      SCREEN 1 (evidence/AE_msx2host_boottrace.out: SCRMOD 1 from H.RUNC to A>); dossession passes because it types
      MODE 40 first.
      ACCEPTANCE: an SDFSCR (+ SETSCR) for C-BIOS's sub ROM restoring mode / width / colours from RTC block 2, measured
      against the NMS 8250 incl. the never-written-RTC case; sent to C-BIOS as a patch item.
      ✅ CLOSED 2026-12-23: SDFSCR and SETSCR were written under D-CBIOSMSX2FIX. MSX-DOS at A> with an empty clock chip has the same screen mode,
        width, colours and VDP R#1 as the NMS 8250, the HB-F900 and the FS-A1WSX ([`sdfscr_dosboot.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/sdfscr_dosboot.out));
        stored settings are compared in [`AE_xbootset_msx2.out`](../../evidence/AE_xbootset_msx2.out).
