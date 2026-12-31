- [ ] **D-ASKEMPTYGET — One drive as A: and B:: GET from an empty file asks for its disk**
      🎚️ TIER 6 — reason: one question for a disk too many; the answer is the same.
      🤖 **AUTONOMOUS** — `OPEN "B:NEW.TXT" AS #1 LEN=17`, a new file; a statement that uses A:; then `GET #1,60`. The originals answer error 55 (Input past end)
      without a question. Ours asks for B: first, and then for A: again at the next statement. Found by `random_baddisk.py`, pairs 1s and 2s, seed 144.
