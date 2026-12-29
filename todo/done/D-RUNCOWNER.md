- [x] **D-RUNCOWNER — The MSX-DOS 2 kernel called whoever had `H.RUNC` before it; the originals do not**
      🎚️ TIER 5 — a cartridge that takes `H.RUNC` in its INIT on a machine with MSX-DOS 2.
      🤖 **AUTONOMOUS** — On an FS-A1GT, and on an NMS 8250 with kernel 2.20, a cartridge's own routine in `H.RUNC` never runs. Ours called it once or twice.
      ✅ **CLOSED 2026-12-29**: the kernel frees the hook at its start, and an earlier owner is not called any more.
