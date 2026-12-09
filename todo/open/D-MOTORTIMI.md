- [ ] **D-MOTORTIMI — The drive motor goes off after every DSKIO; the reference turns it off later from H.TIMI**
      🎚️ TIER 4 — speed and real hardware: invisible in the emulator, a spin-up per sector call on a real drive.
      🤖 **AUTONOMOUS** — measure first, then price; the ROM has ~160 B free in small holes.
      📏 WHAT IS KNOWN: the reference (VG-8020 + NMS 1200) claims H.TIMI ($FD9F) after boot; ours does not
        ([`AE_ifacecensus.out`](../../scratchpad/AE_ifacecensus.out)). disk/docs/expansion-protocol.md lists H.TIMI
        among the hooks a disk ROM claims, as motor-off housekeeping. Ours calls mtoff at the end of each DSKIO
        (disk/driver.asm), so a sequential read, one DSKIO per sector, starts the motor every sector.
      ➡️ Measure on the reference, black box: the drive's motor / LED state over time after one sector read (openMSX
        exposes the FDD LED), and which work-area cell counts down under H.TIMI (RAM only, never the cell's code).
        Then on ours, the same; price a count set by DSKIO and an H.TIMI handler that runs mtoff at zero. Check the
        CF-3300 too: it is the hardware this ROM is written for.
      🏁 DONE WHEN: the motor timing matches the reference's within a frame or two, or a measured reason not to
        is written here.
