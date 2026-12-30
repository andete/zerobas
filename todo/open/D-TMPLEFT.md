- [ ] **D-TMPLEFT — Test scripts leave their folders behind in /tmp/zerobas**
      🎚️ APPARATUS — reason: 67,000 names on 2026-12-30, half of them from dos2calls; many scripts started at once then wait for each other in that folder.
      🤖 **AUTONOMOUS** — [dos2calls.py](../../probes/dos2/dos2calls.py), dos2fmt.py and others call `tempfile.mkdtemp` and do not remove the folder; [omsx_preflight.py](../../probes/lib/omsx_preflight.py) lists the whole folder at each script's first start. The folders that are there now: only with Joost's word.
