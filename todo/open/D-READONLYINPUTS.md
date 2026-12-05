- [ ] **D-READONLYINPUTS — THE HARNESS MOUNTS A PER-RUN COPY OF EVERY DISK / TAPE IMAGE; A CHECK CATCHES AN INPUT THAT CHANGED**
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
        (`make inputs-unchanged-check`; wrap a run with `--run -- <command>`). Measurement and what remains (own command
        lines, Tcl-prologue mounts, the `omsx_run.py` CLI): `scratchpad/readonlyinputs_inventory.md`.
