- [x] **D-BIOSSCRATCH — Undocumented registers after SNSMAT / GTTRIG / GTSTCK / CLRSPR**
      (Filed 2026-10-16.)
      🎚️ TIER 6 — no program known to read them.
      🤖 **AUTONOMOUS** — only if a title needs it.
      📏 evidence/calatr_probe.out: SNSMAT returns C = the row on the VG-8020
      (zerobas: C unchanged); GTTRIG(1) C $42 against $22; GTSTCK(0) HL $1252 /
      DE $000F against HL unchanged / DE 0; CLRSPR (Demonia's log) A $0F BC $0080
      DE $570F HL $1B80 against A 0 BC 0 DE $0FD1 HL $3800. A matches everywhere.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept: no program is known that sees it. One that does gets an item of its own.
