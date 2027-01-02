- [x] **D-APPENDEOF — FOR APPEND went on at the end of the file, not at the first CHR$(26)**
      🎚️ TIER 3 — reason: a text file with a CHR$(26) before its end (made by CP/M programs and editors that pad the last record) got its new lines behind it, where no INPUT # reads them.
      🤖 **AUTONOMOUS** — All six original machines search the file from its start; ours looked at the last byte only.
      ✅ **CLOSED 2026-12-30**: `msn_app` ([disk/kernel-append.asm](../../disk/kernel-append.asm)); check: [append_probe.py](../../probes/disk/append_probe.py), 18 files. Our DOS 2 ROM had it right.
