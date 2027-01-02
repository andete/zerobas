- [x] **D-MOTORTIMI — The drive motor goes off after every DSKIO; the reference turns it off later from H.TIMI**
      🎚️ TIER 4 — speed and real hardware: invisible in the emulator, a spin-up per sector call on a real drive.
      🤖 **AUTONOMOUS** — measure first, then price; the ROM has ~160 B free in small holes.
      📏 WHAT IS KNOWN: the reference (VG-8020 + NMS 1200) claims H.TIMI ($FD9F) after boot; ours does not
        ([`AE_ifacecensus.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_ifacecensus.out)). docs/archive/disk/expansion-protocol.md lists H.TIMI
        among the hooks a disk ROM claims, as motor-off housekeeping. Ours calls mtoff at the end of each DSKIO
        (disk/driver.asm), so a sequential read, one DSKIO per sector, starts the motor every sector.
      ➡️ Measure on the reference, black box: the drive's motor / LED state over time after one sector read (openMSX
        exposes the FDD LED), and which work-area cell counts down under H.TIMI (RAM only, never the cell's code).
        Then on ours, the same; price a count set by DSKIO and an H.TIMI handler that runs mtoff at zero. Check the
        CF-3300 too: it is the hardware this ROM is written for.
      📏 **MEASURED (2026-12-09)**, every write to the FDC window during one FILES
        ([`AE_motortimi.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_motortimi.out)): the CF-3300 turns the motor on once ($49 to
        $7FBC) and off 2.0 s after its last FDC command, with one write; the NMS 1200 writes $03 (off) to $7FFD on
        every interrupt and its motor goes off 3.0 s after the last command. Ours writes $09 / $00 around every
        DSKIO: three off-on cycles in one FILES, each off within 0.1 s. Also unlike the CF-3300: our motor-on value
        is $09, the CF-3300's $49 (bit 6 is set there; what it drives is not known yet).
      💰 PRICE: H.TIMI ($FD9F) is below the hookrow table (from $FDEF), so its own install code, plus chaining the
        cell's previous contents (another cartridge may have claimed it first) and a 1 B count. Roughly 35-40 B of
        ROM and 6 B of RAM; the ROM has ~80 B left, in 1-12 B holes, so it needs moves like D-FOREIGNCHAN's.
      📐 **DESIGN (2026-12-09):** (1) disk: HOOK_LO := H_TIMI ($FD9F, index 105 at the top still fits a byte) so
        H.TIMI is a plain `hookrow`; install_basic_hooks first copies the cell's 5 B to a save area (INIT runs once);
        ms_timi (AF and HL kept, as event_poll needs) counts a byte down and calls mtoff at 0, then jumps into the
        saved copy; DSKIO's end sets the count (120: the CF-3300's 2.0 s at its 60 Hz) where it calls mtoff now.
        RAM, both canary-tested free on ZB_FOREIGN and the repack: the count at $F086, the copy at $F089..$F08D.
        (2) zerobas main: play_install (basic/playsvc.asm) overwrites H.TIMI after the extension-ROM scan without
        saving it, so the disk's claim would be lost and the motor never turned off. Main must copy the old cell
        (5 B of main RAM) and htimi_service (basic/traps.asm, page 1, not the low region) call it: +3 B there, +11 B (estimated 2026-12-09)
        in play_install. ⛔ (2) needs 5 B of main RAM: the zerobas channel tables (FCH_*) that D-IFACEVALID phase B
        retires are the natural source, so this follows phase B, or a RAM hunt of its own.
      ➡️ **2026-12-11, Joost:** "hooks are for extensions, not for core code". So (2) is not built: zerobas stops
        writing H.TIMI at all (D-TRAPSISR, the traps into the BIOS interrupt), and the disk ROM's claim then chains
        to the `C9` it saved. Before the disk side: measure the NMS 1200's count cell and where it keeps the H.TIMI
        copy (RAM only), for Joost's RAM placement call.
      ✅ **Measured 2026-12-11** ([`AE_motorram.out`](../../evidence/AE_motorram.out), evidence/motorram_probe.py@75c35e018:
        RAM snapshots every 20 ms plus the drive latch writes; no ROM byte, no PC). D-TRAPSISR is in (a5b211e84), so
        H.TIMI is `C9` when the disk ROM initialises.
        - Count: one byte in the disk ROM's own work area, $FF while the drive works, loaded when the operation
          ends, stepped down once per interrupt; the motor-off latch write comes in the interrupt where it reaches 0.
          NMS 1200: $F1C1, loaded $96 (150 frames, 3.0 s at 50 Hz). CF-3300: $F1BF, loaded $78 (120: 2.0 s at
          its 60 Hz, 2.4 s at 50 Hz; it read 2.08 s here, with some steps of 2). The CF-3300 counts a second byte,
          $F1C0, from $3C the same way (not the motor; not identified).
        - H.TIMI copy: none found. With H.TIMI `C9` neither machine keeps a 5-byte `C9` run that is new in the claim
          frame and lasts (only $F329.. on both, which also holds `3E 1A`, so other data). With a marker
          `C3 9A FD BB CC` put in H.TIMI before disk init, the marker is in no RAM cell after the claim, on either
          machine; and the NMS 1200 then reboots once at 9.2 s, the CF-3300 crashes (RAM all `FF`). So neither
          reference chains to an earlier H.TIMI claim in a way RAM shows; the design's save area may be ours alone.
      ✅ **BUILT (2026-12-11).** The RAM is Joost's (12-11): 6 B, the count at $F1BF (the CF-3300's cell) and the
        H.TIMI copy at $F1C0..$F1C4, in the disk ROM's fixed area (ours from INIT on, on every host). The design's
        $F086 / $F089 failed on the foreign VG-8020: that RAM is its stack (the main ROM's interrupt pushes write it
        through FILES), so the per-interrupt count broke the boot; it is ours only under zerobas BASIC.
        - INIT copies H.TIMI to TIMI_SAVE and claims it (hook_tab's first row; HOOK_LO := H_TIMI). ms_timi counts
          MOTOR_CNT down, calls mtoff at 0, then jumps to TIMI_SAVE. fdc_prep clears the count, DSKIO's end loads
          100 (2.0 s at 50 Hz) instead of calling mtoff. FORMAT's error exit still turns the motor off at once.
        - Measured (evidence/motorram_probe.py@75c35e018): one motor-off write per FILES on the repack machine and on the
          foreign VG-8020, ~1.98 s after the count is loaded; the CF-3300's 2.00 s. Before: three off/on cycles.
        - The claim census now matches the NMS 1200's (36 cells, AE_ifacecensus3.out's one "reference only" cell).
        - Room, 48 B in a ROM with none: the five console bodies share `bios_in` (17 B); three reviews of the
          $607B..$75A5 bin gave 35 B in kernel-wrblk (a dead store, the cursor path into wpe_walk) and
          dskfmt / errtext (dskio_bump, ms_mki, ms_pard, cinl_ctl, the FORMAT entries); the six internal pins
          ($4217 $4257 $43A4 $44F4 $46E6 $4C29) are gone. Left: 6 B before $75A5. Unused candidates (~18 B, kept
          for later): hdl_direct / hd_last / hk_kill / hkn_noas / hkc_noto in kernel-hooks / filecmd, rdblk's
          RRSTART add and pad loop, wrblk's `or a`, CURVALID and `ld de,0`.
        - Not measured: a 60 Hz machine (the CF-3300 loads 120 there; ours keeps 100 frames = 1.67 s).
      📏 **MEASURED (2026-12-18, [AE_motor60.out](../../evidence/AE_motor60.out)):** the NMS 1200's count is a
        constant, not derived from the machine's frequency: plugged into the 60 Hz National CF-2700 it still loads
        $96 (150) into $F1C1 after FILES, and the motor goes off 2.5 s later (3.0 s on its 50 Hz VG-8020). The
        CF-3300's disk ROM is built in, so it runs at 60 Hz only; its 120 is 2.0 s there. Each reference fixes one
        value for its own market. Joost (12-18) leans to a count from the ID byte ($002B bit 7: 100 at 50 Hz, 120 at
        60 Hz; INIT stores it in a RAM byte, about 11 B of ROM): what neither reference does. The alternative is the
        CF-3300's 120, fixed (0 B).
      📏 **MEASURED (2026-12-18, [AE_motor_hbdf1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_motor_hbdf1.out)):** a third reference, the
        Sony HBD-F1 on the 50 Hz VG-8020 and the 60 Hz CF-2700, every write to $7F80-$7FFF during one DSKI$: it
        writes $FC to its latch $7FFD for the read and $3C / $3D / $3F 0.16 s later, at the operation's end, then
        nothing for the next 6 s, the same at both frequencies: no run-on counted in software. Three references,
        three fixed rules (CF-3300 120 frames, NMS 1200 150 frames, HBD-F1 none), none from the frequency.
      ✅ **DONE (2026-12-18, Joost: "set it to a fixed 120"):** MOTOR_FRAMES 120, the CF-3300's constant: 2.0 s at
        60 Hz, 2.4 s at 50 Hz, as the CF-3300's ROM would. Measured on the repack machine (50 Hz,
        [AE_motor120.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_motor120.out)): $F1BF loaded $78, the motor-off write 2.38 s later.
        BDOS acceptance, Disk BASIC acceptance, dossession and the unit tests pass.
      🏁 DONE WHEN: the motor timing matches the reference's within a frame or two, or a measured reason not to
        is written here.
