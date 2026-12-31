- [x] **D-ERRDRIVE — MSX-DOS 1: a disk error on `B:` names drive A in the question**
      🎚️ TIER 3 — reason: the user is told to look at the wrong disk; the data goes to the right one.
      🤖 **AUTONOMOUS** —
      `COPY B:A.TXT B:Z.TXT` with a write-protected disk in `B:`: the NMS 8255 and the FS-5500F2 say `Write protect error writing drive B`, ours `drive A`. The routines that read and write one
      sector pass drive 0 to the disk error handler. Found by `random_baddos.py --two`, seeds 15, 21 and 37.
      ✅ **CLOSED 2026-12-31**: the drive in the question is now the selected one. Checked by `random_baddos.py --two --check` (seeds 15, 21).
