- [x] **D-ISRPAGE0 — A check that the interrupt routine only reaches code in page 0**
      🎚️ TIER 2 — reason: a jump from the interrupt into page 1 runs another slot's code when a disk ROM is there; it hangs only now and then.
      🤖 **AUTONOMOUS** — follow every `call` and `jp` from `keyint` in the built ROM; each target must be below `$4000`, or be a hook.
      Known from one such fault, which [keytrap_probe.py](../../probes/bios/keytrap_probe.py) shows only with the right timing.
      ✅ **CLOSED 2026-12-29**: [check_isr_page0.py](../../tools/check_isr_page0.py) runs at every build of the machines, for all four generations; `--selftest` puts the fault back and must see it.
