- [x] **D-POOLHANG — A test that could not start openMSX in time waited for ever**
      🎚️ APPARATUS — reason: a GitHub job of 2026-12-30 stood still for 15 minutes after its last answer; without a limit it would have run for six hours.
      🤖 **AUTONOMOUS** — An openMSX that needed over 30 seconds to start ended the worker of a `multiprocessing.Pool`, and the script went on waiting for its answer. The stopped job's log misses only [playwait_probe.py](../../evidence/playwait_probe.py), one of eleven scripts with such a pool; the message itself was lost with the job.
      ✅ **CLOSED 2026-12-30**: a start may take 240 seconds ([station.py](../../probes/lib/station.py)), a stop in a worker is an error for the script ([omsx_repl.py](../../probes/lib/omsx_repl.py), checked by `make station-check`), and every GitHub job has a time limit.
      The hang came back in the run of this very change, so the slow start was not its cause, or not the only one: [D-PLAYWAITHANG](D-PLAYWAITHANG.md).
