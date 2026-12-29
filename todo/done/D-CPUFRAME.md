- [x] **D-CPUFRAME — A turbo R program that switches the CPU itself gets its registers mixed up**
      🎚️ TIER 1 — happy path: a finished cartridge stops after its logo.
      🤖 **AUTONOMOUS** — Found by the second run over the cartridges: the picture on the FS-A1GT, a dark red screen on ours. The game writes the CPU chip's register itself and lays the registers on the stack in the order `CHGCPU` uses on the originals; ours took them off in another order.
      ✅ **CLOSED 2026-12-29**: our `CHGCPU` uses the originals' order and always comes out with interrupts on ([chgcpuframe_probe.out](../../evidence/chgcpuframe_probe.out), [CHGCPU](../../docs/turbor/main/CHGCPU.md)).
