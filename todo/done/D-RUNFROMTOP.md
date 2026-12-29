- [x] **D-RUNFROMTOP — A program that jumps to $73AC with an empty stack restarts the machine**
      🎚️ TIER 1 — happy path: a finished cartridge does not start.
      🤖 **AUTONOMOUS** — Found by the second run over the cartridges: a memory tester shows its menu on the originals, ours starts again. It comes to `$73AC` with SP = `STKTOP`; `$629A` then wrote its zero word over its own way back.
      ✅ **CLOSED 2026-12-29**: `$629A` puts its way back below that word first ([run_from_top.bas](../../probes/basic/answers/run_from_top.bas), the same on six originals and ours).
