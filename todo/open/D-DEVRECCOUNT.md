- [ ] **D-DEVRECCOUNT — A device write leaves CR / RR alone and WRBLK sends HL bytes, not HL x the record size**
      🎚️ TIER 6 — every edge: a program writing to a device with a record size above 1, or reading the FCB's
      record fields after a device write. COPY uses record size 1 and prints the same bytes on every machine.
      🤖 **AUTONOMOUS** — measured by [`devnx4.asm`](../../probes/disk/devnx4.asm) ->
      [`DEVPRN_printer.out`](../../evidence/DEVPRN_printer.out) (filed 2026-12-17, from D-DEVPRNOUT).
      📏 On the CF-3300, after two WRSEQs to PRN the FCB's +32 (current record) is 2, and after WRBLK of 10
      records +33 (random record) is $0A; ours leaves both 0 (bdos-acceptance DEVNX4 allowlists the two bytes,
      ours pinned). With record size 5, WRBLK of 2 records prints 10 bytes on the CF-3300 and 2 here: `dev_wr`
      takes WRBLK_REQ, the record count, as the byte count (disk/kernel-errtext.asm). CON shares both.
      ➡️ When picked up: needs disk-ROM room (none left near dev_wr: the $75A5 pad is full, the FDC-window gap
      has 1 B). wrblk_body's inline multiply (wm16_lp, disk/kernel-wrblk.asm) could become a subroutine both use.
