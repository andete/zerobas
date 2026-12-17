- [ ] **D-DEVPRNOUT — `COPY X PRN` drops the file here; the CF-3300 presumably prints it**
      🎚️ TIER 6 — a program printing through an FCB on PRN / LST prints nothing here; MSX-DOS's own COPY X PRN too.
      🤖 **AUTONOMOUS** — measure on the CF-3300 with the printer logged, then the output path.
      (Filed 2026-12-17, from D-FCBDEVNAMES.) A record write to a PRN / LST FCB answers A 0 and takes the data
      (dev_wr in disk/kernel-errtext.asm); only CON prints. Not measured on the CF-3300 yet: what a WRBLK / WRSEQ to
      PRN / LST sends to the printer port (up to a ^Z, as CON?), and what AUX does with no AUX device.
      ➡️ When picked up: a DEVNX-style program writing to PRN with the printer logged (lstout-acceptance has the
      printer log), on the CF-3300 first; then the output path, in whatever disk-ROM room is left (`dw_con` takes the
      byte through P1_BLIT; LSTOUT's body is lstout_body).
