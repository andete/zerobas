- [x] **D-DSKCHGREGS — DSKCHG's unknown answer returns working values; the reference returns the media byte**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/disk/DSKCHG.md R-DC-UNKNOWN / R-DC-F (evidence/XDENT2_run1.out): when DSKCHG ($4013)
      answers B 0 (after 3 s idle, or first), the VG-8020 + NMS 1200 returns A = the disk's media byte, C as entered,
      DE = HL + 19, F $50; zerobas A $03, C 0, DE $0007, F $04, HL $A412. Its clock (B 1 within ~1 s, B 0 after
      ~3 s) and its DPB are the reference's. Fix with D-GETDPBMEDIA (the same disk/ code).
      🔨 **NARROWED (2026-12-03), with D-DSKCHGFF:** the reading answer's A (the media byte), C (as entered) and DE (the
        entry HL + 19) match the CF-3300's now ([`XDENT3_cf3300_ff.out`](../../evidence/XDENT3_cf3300_ff.out)). LEFT: F ($6A here, $50 on the CF-3300 / NMS 1200;
        $AC against $38 for B $FF) and HL (the DPB's media cell here; the references' working values, $7429 on the
        CF-3300 -- not modelled), and a B 1 answer's F ($44 against $0A / $02).
      Also F, C, DE and HL when the drive is empty (R-DC-NRREGS): working values as well.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept: no program is known that sees it. One that does gets an item of its own.
