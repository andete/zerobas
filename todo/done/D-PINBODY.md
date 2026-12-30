- [x] **D-PINBODY — Fixed addresses in the disk ROM: the routine itself, or a jump to it**
      🎚️ OTHER — a choice about the layout of the disk ROM.
      🤖 **AUTONOMOUS** — (Joost 12-30: yes, where it fits) The routine of a fixed entry address stands at that address where it fits, instead of a jump to code somewhere else.
      For it: 3 bytes less for each jump, and the source is easier to follow. Against it: our routines have other sizes than the space between two addresses. At about 23 of 62 fixed addresses there is a jump today (counted in the source).
      [placer.py](../../tools/placer.py) does not do this. Which addresses must stay at all is [D-PINWORTH](../open/D-PINWORTH.md).
      ✅ **CLOSED 2026-12-30**: placer.py can now make room at a fixed address. The routines of `$5058` and `$5552` stand at their address; the others are larger than the room there, or moving them costs as many bytes as the jump. The same tool joined 22 more routines to the code that jumps to them. Together 67 bytes: the disk ROM has 58 free bytes in small pieces.
