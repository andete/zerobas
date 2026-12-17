- [x] **D-DEVPRNOUT — `COPY X PRN` drops the file here; the CF-3300 presumably prints it**
      🎚️ TIER 6 — a program printing through an FCB on PRN / LST prints nothing here; MSX-DOS's own COPY X PRN too.
      🤖 **AUTONOMOUS** — measure on the CF-3300 with the printer logged, then the output path.
      (Filed 2026-12-17, from D-FCBDEVNAMES.) A record write to a PRN / LST FCB answers A 0 and takes the data
      (dev_wr in disk/kernel-errtext.asm); only CON prints. Not measured on the CF-3300 yet: what a WRBLK / WRSEQ to
      PRN / LST sends to the printer port (up to a ^Z, as CON?), and what AUX does with no AUX device.
      ➡️ When picked up: a DEVNX-style program writing to PRN with the printer logged (lstout-acceptance has the
      printer log), on the CF-3300 first; then the output path, in whatever disk-ROM room is left (`dw_con` takes the
      byte through P1_BLIT; LSTOUT's body is lstout_body).
      ✅ **Done (2026-12-17).** Measured ([`DEVPRN_printer.out`](../../evidence/DEVPRN_printer.out)): on the CF-3300 a
      record write to PRN or LST prints the DTA up to a ^Z, as CON does on the screen (128 bytes with no ^Z); AUX
      prints nothing anywhere; every call answers A 0. Ours printed nothing. Now `dev_wr` stores the device in
      P1_DEST + 1 (the bounce word is idle during a device write) and calls dw_con for CON, PRN and LST; dw_con's
      byte goes to dw_char, which picks conout_body or lstout_body (10 B in the FDC-window gap, 5 B in the $75A5
      pad, both now full). `COPY HELLO.TXT PRN` / `LST` print the same bytes on all three machines. Gated:
      bdos-acceptance row DEVNX4, whose capture now plugs a printer logger on each side and fails on any
      printer difference (disk_probe_diff.py capture --plug-printer). The record-count gaps it found (CR / RR not
      advanced; WRBLK's HL not times the record size) are D-DEVRECCOUNT.
