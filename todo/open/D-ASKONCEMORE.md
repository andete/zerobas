- [ ] **D-ASKONCEMORE — One drive for A: and B:: ours asks for a disk again where the originals don't, in two cases**
      🎚️ TIER 6 — reason: one question for a disk too many, on a disk that fails; nothing is lost
      🤖 **AUTONOMOUS** — `random_baddisk.py --hunt 151-151 1s` and `155-155`; `scratch/k231/sw2.py` showed at which statement. 151: `FILES "*.*"` with a full, failing B: asks for
      A:, B:, A:, B: on ours and for A:, B: on the CF-3300, the HBD-F1 and the NMS 8250. 155: `INPUT$(255,#1)` after a failed `COPY` asks for B: on ours only.
      The cause is not looked at; D-ASKEMPTYGET may be the same.
      Also random_baddisk 1s, seed 234 (two questions more).
