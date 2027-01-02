- [x] **D-KERNELTOPIC — Regroup the disk kernel files by topic, not by address**
      🎚️ OTHER — efficiency of the working process (follows D-FILESIZE's kernel split).
      🤖 **AUTONOMOUS** — Joost 2026-12-07 chose "3": split in address order now, regroup by topic as its own item.
      The kernel's 13 pieces (disk/kernel*.asm) are consecutive in ROM address order, because pasmo has no linker:
      a routine's address is its place in the include order. Code was put wherever a gap between the pinned
      entries had room, so one topic is spread over several files (the RANDOM record engine over five).
      Plan: one topic per slice, RANDOM engine first. Move a topic's scattered routines together, keep every pinned
      entry address, check free space with `make basic-reloc` / the disk walls. This changes the ROM: each slice
      takes the gate tier that a shared-code ROM change needs.
      Joost, same day: "we seem to keep running into no-linker limitations". A toolchain with sections and a linker
      would remove the constraint; that is a separate question for Joost, not part of this item. The pro/con
      study is [decision-assembler-linker.md](../../docs/archive/decision-assembler-linker.md) (2026-12-07).
      ✅ **CLOSED 2027-01-02**: not done, on Joost's yes. It is a lot of moving for code that works; [disk.asm](../../disk/disk.asm) has an index by topic.
