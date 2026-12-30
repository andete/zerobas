- [ ] **D-KNIFESCOPE — The table of the BASIC words' state cannot be made again: its measurement is too old**
      🎚️ APPARATUS — reason: [tier-status.md](../../docs/tier-status.md) still shows an older state.
      🤖 **AUTONOMOUS** — [tier_table.py](../../tools/tier_table.py) refuses the recorded knife run, which is of older ROMs, older rows and an older statement table. It needs `python3 probes/basic/kwknife.py --all` and `--allfn` again, in a copy of the tree, since they rebuild the ROMs while they run.
