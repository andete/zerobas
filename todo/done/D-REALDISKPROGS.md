- [x] **D-REALDISKPROGS — Programs that go further on MS-BASIC than on ours, both with a real disk ROM**
      🎚️ TIER 2 — found on real disks; each is a program that stops or restarts.
      🤖 **AUTONOMOUS** — each can be run on both sides and traced on ours.
      Found 2026-12-23: 55 disks whose BASIC program runs, each for 45 seconds on the VG-8020 with an NMS 1200, on our full BASIC and on the small
      one with the same disk ROM. About 12 end differently on the full BASIC:
        - 2 give `Syntax error in 32896` after a program returns from machine code; MS-BASIC goes back to its prompt
        - 1 restarts the machine; MS-BASIC gives `Illegal function call in 20`
        - 1 (two disks) stands at the disk ROM's date question, so the machine started again; MS-BASIC is in the game
        - 3 games stop in SCREEN 0 or 2 where MS-BASIC is in SCREEN 2 or 3; two of them run with our own disk ROM
        - the rest stop at another line, or run where MS-BASIC stopped; not looked at
      Leave out what the memory size or the missing sub-ROM explains.
      ✅ **2026-12-23, looked at**:
        - A line whose link was written over by machine code: MS-BASIC goes on from its place in the text, ours followed the link. Fixed: the
          run loop takes the line behind the end byte (`over` in `make realdisk-acceptance`; 188 statement forms checked, 21 typed lines).
        - The restart in place of `Illegal function call in 20` is chance: a PC boot sector, whose 8086 bytes run as Z80 code. Nothing to fix.
        - `Syntax error in 32896` (2 disks) is MemMan's restart of Disk BASIC: D-CARTSCAN.
        - With D-CARTSCAN built, 12 of the 55 disks still end differently on the full BASIC, the PC boot sector among them.
        - Where the 11 part from MS-BASIC, same disk ROM on both: most run the same lines and then stay in machine code that goes on, on the
          reference, to a game. One starts the machine over at a line's `BLOAD` or `USR`; one loops through a restart. Next: that restart.
      ✅ **2026-12-23, closed: none of the 11 is a fault of ours.** The comparison was unfair: the VG-8020 has no expanded slots, our machine
      has. With MS-BASIC in our machine's layout (RAM in 3-0, the same controller and disk ROM in 3-1):
        - 4 start over on MS-BASIC as well. One of them does `POKE -1,170`, which is the slot register where a slot is expanded.
        - 1 loads a file over the disk ROM's work area and the stack: MS-BASIC gives `Bad FAT` in one layout and hangs in the other.
        - the other 6 are programs for MSX2 and up (SCREEN 5 to 8, sub-ROM calls, a mapper) and end in garbage or a wait on both.
      To compare two BASICs on real disks, change the ROM only: same slots, same disk ROM.
