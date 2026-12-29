- [x] **D-LINKZERO — A file whose chain of clusters links to 0**
      🎚️ TIER 1 — happy path: starting a disk or a cartridge is the first thing a user does.
      🤖 **AUTONOMOUS** — facdemo2 on the MSX1: four originals go on in cluster 0 (sectors 10 and 11), ours stops there. Links to 1, `$FEF`, `$FF0` and `$FF7` agree.
      ✅ **CLOSED 2026-12-29**: as the originals, with one difference kept on purpose (`COPY` outside the disk); facdemo2 ends as on the CF-3300.
      [zerolink_probe.out](../../evidence/zerolink_probe.out), run in `openfile-acceptance`.
