- [ ] **THE WORK-AREA VECTORS $F371 / $F374 READ $C9 ON ZEROBAS; THE CF-3300 HOLDS JP $F327 / JP $F32C THERE (D-F371VEC -- a
      published-vector divergence nothing was seen to call).**
      🎚️ TIER 6 — every error: no caller measured. Raise it if any software is found reading or calling either vector.
      🏗️ **JOOST 2026-11-28: *"Leave unwritten, file it"*** — after *"Measure callers first"* found none.
      MEASURED 2026-11-28 (D-COPYSLOW; [vectors_probe.py](../../scratchpad/vectors_probe.py),
      [AE_vectors.out](../../scratchpad/AE_vectors.out)): the CF-3300 has $F371 = JP $F327 and $F374 = JP $F32C at A>
      and at Ok, two 5-byte stubs in $F327-$F335 written once at boot (docs/ram-atlas.md); zerobas leaves both C9.
      [f371_probe.py](../../scratchpad/f371_probe.py) ([AE_f371.out](../../scratchpad/AE_f371.out)) counted the
      reads of both vectors over the standard 24-step MSX-DOS session: read only during boot (the CF's own, 2-4 reads
      beyond the RAM check), never by any DOS command nor by `BASIC`.
      🤖 **AUTONOMOUS** — re-measure: the disk game corpus with the same read count; a reader found reopens the question
      to Joost (write JP vectors to a zerobas RET, or real stubs).
