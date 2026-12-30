- [ ] **D-PINBODY — Fixed addresses in the disk ROM: the routine itself, or a jump to it**
      🎚️ OTHER — a choice about the layout of the disk ROM.
      🤖 **AUTONOMOUS** — (Joost 12-30: yes, where it fits) The routine of a fixed entry address stands at that address where it fits, instead of a jump to code somewhere else.
      For it: 3 bytes less for each jump, and the source is easier to follow. Against it: our routines have other sizes than the space between two addresses. At about 23 of 62 fixed addresses there is a jump today (counted in the source).
      [placer.py](../../tools/placer.py) does not do this. Which addresses must stay at all is [D-PINWORTH](D-PINWORTH.md).
