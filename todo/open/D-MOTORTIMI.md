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
      📏 **MEASURED (2026-12-09)**, every write to the FDC window during one FILES
        ([`AE_motortimi.out`](../../scratchpad/AE_motortimi.out)): the CF-3300 turns the motor on once ($49 to
        $7FBC) and off 2.0 s after its last FDC command, with one write; the NMS 1200 writes $03 (off) to $7FFD on
        every interrupt and its motor goes off 3.0 s after the last command. Ours writes $09 / $00 around every
        DSKIO: three off-on cycles in one FILES, each off within 0.1 s. Also unlike the CF-3300: our motor-on value
        is $09, the CF-3300's $49 (bit 6 is set there; what it drives is not known yet).
      💰 PRICE: H.TIMI ($FD9F) is below the hookrow table (from $FDEF), so its own install code, plus chaining the
        cell's previous contents (another cartridge may have claimed it first) and a 1 B count. Roughly 35-40 B of
        ROM and 6 B of RAM; the ROM has ~80 B left, in 1-12 B holes, so it needs moves like D-FOREIGNCHAN's.
      🏁 DONE WHEN: the motor timing matches the reference's within a frame or two, or a measured reason not to
        is written here.
