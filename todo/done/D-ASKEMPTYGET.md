- [x] **D-ASKEMPTYGET — One drive as A: and B:: GET from an empty file asks for its disk**
      🎚️ TIER 6 — reason: one question for a disk too many; the answer is the same.
      🤖 **AUTONOMOUS** — `OPEN "B:NEW.TXT" AS #1 LEN=17`, a new file; a statement that uses A:; then `GET #1,60`. The originals answer error 55 (Input past end)
      without a question. Ours asks for B: first, and then for A: again at the next statement. Found by `random_baddisk.py`, pairs 1s and 2s, seed 144.
      The same with `INPUT$(255,#1)` from a file on B: whose sector is still in memory (seed 155), and with `PUT #1,1` into such a sector (seed 292). Cause of both: ours asks when it selects the FCB's drive, the originals at
      the first sector they really read or write.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
