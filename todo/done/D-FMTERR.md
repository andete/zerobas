- [x] **D-FMTERR — FORMAT's dialogue off the happy path is unmeasured**
      (Filed 2026-11-11 by D-DSKFMT's close.)
      🎚️ TIER 6 — every error: a key outside A / B or 1..4, a write-protected disk, Ctrl-STOP
      at each prompt, from MSX-DOS's `format` and from CALL FORMAT.
      🤖 **AUTONOMOUS** — probes/disk/fmtdos_acceptance.py's screen-polled steps drive both
      machines; compare what each prints and what the disk holds afterwards. Today a failed
      format is main's `load error` from CALL FORMAT (the old disposition).
      ✅ **CLOSED 2026-12-30**: all measured on six machines. A key outside the menu: [4025.md](../../disk/docs/fixed/4025.md); CTRL+STOP at each question gives `Aborted`, and from BASIC `Break`, on ours too; a failed format was a fault of ours: [D-FORMATSAY](D-FORMATSAY.md).
