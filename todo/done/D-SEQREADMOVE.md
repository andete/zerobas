- [x] **D-SEQREADMOVE — SEQREAD after a random move on a file that FMAKE made, and a record number set above 255**
      🎚️ TIER 6 — no program that was measured does either.
      🤖 **AUTONOMOUS** — measure both on two originals, then follow them.
      (a) A SEQREAD whose FCB record equals the counter reads on from where the last read stopped. (b) A record number above 255 sets the counter, but the place in the file does not follow.
      ✅ **CLOSED 2027-01-02**: measured on six originals and ours, and nothing differs: 31 chosen and 80 random mixes of SEQREAD, SEQWRITE, RDRND, WRRND and a record number set by hand, on an old file and on one made by FMAKE, past record 255 too. Fourteen of them are a test now ([seqrandom.out](../../probes/basic/answers/seqrandom.out)).
