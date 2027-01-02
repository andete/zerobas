- [x] **D-F37DSETDTAA — $F37D SETDTA returns A = $E1 (references $08)**
      🎚️ TIER 6 — every edge (filed 2026-12-03): neither is a published output.
      🤖 **AUTONOMOUS** — reported 2026-12-03 (measured outside this repo): a sweep that called the disk ROM's own $F37D for every
      MSX-DOS 1 function with no MSXDOS.SYS loaded (from Disk BASIC, from a bare DOS-like page 0, and from a page 0 with
      its own CALLF / CALSLT / ENASLT / $0038), on the CF-3300, VG-8020 + NMS 1200, NMS 8250 and zerobas: zerobas behaves
      as the CF-3300 in all three (and does absolute sector I/O with the buffer at $0080 from the DOS-like page 0, which
      the VG and the NMS 8250 do not). Differences: SETDTA ($1A) leaves A = $E1, all three references $08; interrupts
      after the return -- zerobas leaves them ON after the console functions (CONST, CONOUT, STROUT, DIRIO, CONIN, INNOE,
      BUFIN) and OFF otherwise, the CF-3300 always OFF, the VG and the NMS 8250 always ON. (The other registers outside
      each function's outputs: D-F37DREGS.) Fix only if a caller is found.
      The interrupt state was repaired on 2026-12-29 ([D-CALLINTS](../done/D-CALLINTS.md)): on after every call. What is left is A.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept: no program is known that sees it. One that does gets an item of its own.
