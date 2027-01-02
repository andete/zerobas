- [x] **D-BOOTREGA — our MSX-DOS 2 kernel started a boot sector with its bank number in A**
      🎚️ TIER 1 — happy path: a disk without a system says "Boot error" instead of going to BASIC.
      🤖 **AUTONOMOUS** — Boot sectors keep the A of their start as an error number. Five disks of the collection, on our turbo R only.
      ✅ **CLOSED 2026-12-29**: A is 0 on both calls, as on kernels 2.20, 2.30 and 2.31; [dos2k_boot_probe.py](../../probes/dos2/dos2k_boot_probe.py) compares it now.
