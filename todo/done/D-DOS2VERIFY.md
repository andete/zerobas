- [x] **D-DOS2VERIFY — MSX-DOS 2: VERIFY OFF does nothing, every write is read back and takes 8 times as long**
      🎚️ TIER 3 — reason: every file written under MSX-DOS 2 and Disk BASIC 2 on our disk ROM is slow, on the turbo R and with the cartridge.
      🤖 **AUTONOMOUS** — kernel 2.20 on our own disk ROM shows what is right.
      Measured: 16 KB with function 49h, seconds and bytes read from the disk chip. 2.20 on our driver: VERIFY off 0.9 s and nothing read, on 7.3 s and 16,384 bytes read. Ours: 7.3 s, both ways.
      Our kernel keeps VERIFY to itself. The driver looks at `$F30D`, which is on when the machine starts.
      ✅ **CLOSED 2026-12-31**: the kernel keeps VERIFY in `$F30D` itself, as 2.20 does, and clears it at the start. 16 KB takes 0.9 s with VERIFY off, as with 2.20 on the same driver;
        [dos2verify_probe.py](../../probes/dos2/dos2verify_probe.py) counts the sectors written and read back.
