- [x] **D-POSBYTEDOC — Three pages say that a file's position byte stays 0; the code moves it**
      🎚️ TIER 6 — only `PEEK` sees it.
      🤖 **AUTONOMOUS** — `PEEK(VARPTR(#1)+6)` counts along while a disk file is read, since 2026-12-19 (`din_fetch` in `disk/kernel-chanrand.asm`). [VARPTR](../../docs/keywords/VARPTR.md), [OPEN](../../docs/keywords/OPEN.md) and [Files and devices](../../docs/concepts/files-and-devices.md) still say that it stays 0.
      Left: read it on the CF-3300 and ours after `OPEN`, after 1, 2, 255, 256 and 257 characters, and after `EOF`; then correct the pages, or make an item for what differs.
      ✅ **CLOSED 2026-12-29**: ours counts as six originals do, reading, writing, appending and in a random file ([file_position.out](../../probes/basic/answers/file_position.out)); the three pages say so now.
