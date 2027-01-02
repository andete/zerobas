- [x] **D-NAMEWP — NAME on a write-protected disk raises error 0 here; the references raise 68**
      🎚️ TIER 6 — an error path: `NAME "HI.TXT" AS "HJ.TXT"` with the disk write-protected.
      🤖 **AUTONOMOUS** — found by D-OPENFAILCLOSE's probe (2026-12-10). Under ON ERROR, ERR is 0 on zerobas and
      on ZB_FOREIGN_VG_8020 (our disk ROM under the reference BASIC), 68 Disk write protected on the CF-3300 and
      the NMS 1200, so it is the disk ROM's. NAME's write is hkn_stamp (disk/driver.asm) through write_sector;
      its CF reaches hkn_io (disk/kernel-filecmd.asm), which raises the code pending in DISKOP_ERR, so that cell
      looks to be 0 by then. KILL's write path gives 68 (evidence/AE_openfailclose.out).
      ➡️ When picked up: trace hkn_stamp's write on the write-protected image (our own ROM may be traced) and see
      where DISKOP_ERR is cleared or never set; the acceptance is `prog('ERROR 68', 'NAME "HI.TXT" AS "HJ.TXT"')`
      in evidence/openfail_probe.py@75c35e018 giving [ 68 ] [ 68 ] on all four machines.
      ✅ **DONE 2026-12-10:** NAME stamped its directory sector through write_sector, which went to bdos_dskio
        without dc_result, so no DSKIO failure ever set DISKOP_ERR and the mount's 0 was raised. write_sector now
        ends in dskio_calslt (DISKVE's handler, then dc_result): 0 B, the jump's target only (the direct fix in
        hkn_stamp needed 3 B; the disk ROM has none). Its other callers (COPY's stamp, FREN, WRRND, the held
        WRSEQ sector's flush) test only Cy and now leave the mapped code too. evidence/namewp_probe.py@75c35e018:
        NAME and COPY give [ 68 ] [ 68 ] on the CF-3300, zerobas, the VG-8020 + NMS 1200 and ZB_FOREIGN_VG_8020
        (evidence/AE_namewp.out@a5bdd1314); bdos-acceptance 40/40.
