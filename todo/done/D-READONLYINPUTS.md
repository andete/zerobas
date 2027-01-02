- [x] **D-READONLYINPUTS — The harness mounts a per-run copy of every disk / tape image; checks flag changes**
      🎚️ APPARATUS — a probe that writes (`SAVE`, `BSAVE`, `FORMAT`, `CSAVE` ...) to a mounted image writes the
      tracked fixture or an external sample itself: one suite's run silently moves another's results.
      🤖 AUTONOMOUS — the rule is ruled (docs/roadmap.md, *Inputs are read-only*); this item enforces it.
      🧭 **JOOST 2026-12-05:** of the 2026-09-15 fixture ruling: "isn't that just to avoid leaking test files from one
      in the other, or to avoid editing external sample disks, isn't that a more general underlying principle?" --
      then "yes" to this item.
      📏 FOUND 2026-12-05: `probes/lib/omsx_repl.py` passes `diska` straight to openMSX (`cmd += ["-diska", diska]`),
      no copy, and openMSX writes back to the image file. Settings already get a per-run copy; images do not.
      ➡️ STEPS: (1) the launcher copies every `diska` / `cassette` image into the run's temp dir (under the temp root)
        and mounts the copy; a probe that must READ BACK what it wrote gets the copy's path from the harness, never
        the source; (2) a check: hash every tracked image (disk/*.dsk, ...) and the external corpora a gate mounts,
        before and after the gate -- any change is RED; (3) measure first which probes today rely on writing the
        source image (a row that reads back a previous run's write would break -- that is a finding, not a reason
        to keep the leak).
      ⚠️ Mind the cost of copying large images per run (the disk collection): copy-on-mount only for images the run
        could write, or a read-only mount where openMSX offers one -- measure before choosing.
      ✅ STATE: step 1 is in `probes/lib/omsx_repl.py` (`_own_copy`, `private_image`; an image already under scratch space
        is mounted as it is) and `probes/disk/omsx_session.py`; step 2 is `tools/check_inputs_unchanged.py`
        (wrap a run with `--run -- <command>`). Measurement and what remains (own command
        lines, Tcl-prologue mounts, the `omsx_run.py` CLI): `evidence/readonlyinputs_inventory.md`.
      ✅ **2026-12-15: the check runs in every local run.** `tools/local_run.py` hashes the watched inputs (tracked images,
        disk/*.dsk, `$TAPECORPUS_DIR`, `$ZB_WATCH_DIRS`; 1098 files, 3 s) after its build and again at the end; a
        changed, vanished or new file is a red `inputs` line. Mutation: watching the run's own log directory turned
        the run RED (`APPEARED .../logs/cloadverr-acceptance.log`).
      ➡️ Left: the per-file look at the 24 "no copy seen" launchers, the Tcl-prologue mounts and `omsx_run.py`'s CLI
        (evidence/readonlyinputs_inventory.md); the local run's check now catches any of them that writes an input.
      ⚖️ **A central copy in `omsx_preflight.guarded` was weighed 2026-12-15 and not taken yet:** it would cover every
        own-command-line launcher at once, but guarded cannot see a launch end, so its copies stay until the process
        exits (a 400-launch probe on a 720 KB image holds ~290 MB), and a probe that reads its image back by the
        original path would silently read the untouched source. The check above catches any launcher that
        writes an input; take the central copy if it ever does.
      ✅ **CLOSED 2027-01-02**: the launchers mount copies, and every local run compares the 1,098 watched files before and after. It has been green since 2026-12-15, so nothing writes to an input.
