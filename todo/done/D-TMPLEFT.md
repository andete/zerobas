- [x] **D-TMPLEFT — Test scripts leave their folders behind in /tmp/zerobas**
      🎚️ APPARATUS — reason: 67,000 names on 2026-12-30, half of them from dos2calls; many scripts started at once then wait for each other in that folder.
      🤖 **AUTONOMOUS** — [dos2calls.py](../../probes/dos2/dos2calls.py), dos2fmt.py and others call `tempfile.mkdtemp` and do not remove the folder. The 67,000 that are there now: only with Joost's word.
      ✅ **CLOSED 2026-12-30**: each run has one folder, `/tmp/zerobas/run_PID_…`, and removes it at its end ([probe_tmp.py](../../probes/lib/probe_tmp.py)); twelve scripts that left 50 names leave none.
