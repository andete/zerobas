- [x] **D-DATEDEL — The start-up date question is read with BASIC's line editor; the reference uses MSX-DOS's**
      🎚️ TIER 5 — someone who corrects the date while typing it sees it (filed 2026-12-12; measured again 2026-12-27).
      🤖 **AUTONOMOUS** — the branch it waited for is in main.
      📏 [`datedit_probe.out`](../../evidence/datedit_probe.out), keys on the matrix: on the VG-8020 with the NMS 1200's disk ROM the cursor
      left erases, ESC starts the line afresh, INS and HOME leave it alone: the line editor of BDOS $0A. Ours moves through the line, so
      `1-2-990`, three times left and `85` gives `1-2-850` where the reference takes `1-2-85`.
      The first report (DEL) was the same thing: the three cursor keys before it had erased. In BASIC, at `Ok` and in `INPUT`, ten edits
      with DEL, BS, INS and ESC are the same on both.
      ➡️ Let the question read its line with our own BDOS $0A instead of INLIN; that may even save room.
      ✅ **CLOSED 2026-12-27**: the question reads its line with our own BDOS $0A editor: 19 key sequences, cursor down after a refused
      date among them, give the VG-8020's answer. No room was saved: the disk ROM is as full as before.
