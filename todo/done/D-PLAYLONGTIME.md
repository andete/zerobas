- [x] **D-PLAYLONGTIME — A ring-filling PLAY returns 14-15 jiffies earlier than on the VG-8020**
      🎚️ TIER 5 — on-par speed (filed 2026-11-20).
      🤖 **AUTONOMOUS** — `PLAY "T255L64CDEFGAB..."` (40 notes, the ring fills) returns after 86 jiffies here and
      100-101 on the VG-8020, the same on 3e302ee5 (before D-TRGFLGISR / D-PLAYVOICEORDER):
      evidence/PLAYLONG_run1.out@a5bdd1314, probe evidence/playlong_probe.py@75c35e018 (program and direct forms). D-PLAYRATE's floor
      (closed) and playqueue-acceptance's tolerance cover shorter cases. Measure first: the total play time
      (PLAY(0) = 0) against the reference, and whether it is the start or the wait that differs.
      ✅ Closed 2026-12-23: the wait and the notes are right. Both machines read the string, as far as it fits, before the
      first note; zerobas reads it faster (24 notes: 2 jiffies against 15), so everything after ends that much earlier.
      On the way: both references play computed strings in several voices wrong (evidence/playtemp.out, PLAY's page).
