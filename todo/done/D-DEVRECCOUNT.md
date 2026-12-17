- [x] **D-DEVRECCOUNT — A device write leaves CR / RR alone and WRBLK sends HL bytes, not HL x the record size**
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
      ✅ Done 2026-12-17: measured on the CF-3300 and the VG-8020 + NMS 1200 with
      [`devnx5.asm`](../../probes/disk/devnx5.asm) -> [`DEVREC_fcb.out`](../../evidence/DEVREC_fcb.out): every device
      write moves the record fields as a file write does (WRSEQ CR + 1 into EX, WRRND / WRZER from RR with +14 := 0,
      WRBLK RR += HL), WRBLK sends HL x the record size (0 is 128, written back; a product of 0 runs to the ^Z),
      record writes answer HL = 0. Each write's entry has its own step after one shared check (`dw_chk`,
      disk/kernel-errtext.asm); 62 B of the $75A5 pad. Gated by bdos-acceptance row DEVNX5 (DEVNX4's two allowlisted
      bytes dropped) and tests/test_fcbdev.py. Left: WRZER at RR n sends n zero records after its record on the
      references, ours only the record (disk/docs/overview/devices.md, Differences).
