- [ ] **D-DIRZERODISK — FILES / DIR on an unformatted (all-zero) disk say File not found; the references a disk error**
      🎚️ TIER 2 — a wrong answer on a likely case (a blank disk in the drive).
      🤖 **AUTONOMOUS** — measure BASIC's FILES on an all-zero disk on both references first, then fix.
      📏 **REPORTED (2026-12-19, the DOS project, MSXDOS.SYS 1.03 + COMMAND.COM 1.08, DIR on an all-zero disk):**
        CF-3300: "Disk error reading drive A" / "Abort, Retry, Ignore?" (R: the same error; A ends).
        VG-8020 + HBD-F1, NMS 8250: "Unsupported media type error reading drive A", back at A> with no question.
        zerobas (old and new ROMs alike): "File not found".
        A style split: the VG-8020's answer ships (Joost's rule), once BASIC's rows are measured too.
      ➡️ NEXT: a probe of FILES / OPEN / DSKF on an all-zero 720 KB image, CF-3300, VG-8020 + NMS 1200, ours.
