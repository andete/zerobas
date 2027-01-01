- [x] **D-DOS2YIELD — Our MSX-DOS 2 ROM never gives way to a newer kernel: Nextor does not start beside it**
      🎚️ TIER 1 — happy path: a Nextor cartridge in our turbo R, or beside our MSX-DOS 2 cartridge, does nothing.
      🤖 **AUTONOMOUS** — On an FS-A1GT, an FS-A1ST and an NMS 8250 with kernel 2.20, Nextor 3.0.1 starts in either slot order. On ours the built-in kernel stays.
      Measured with a cartridge of our own in front that leaves values behind: a second kernel takes over only when `$F313` is below its own number
      (`22h` for 2.20, `23h` for 2.31). Nextor puts `99h` there, and looks at `$F318`: 30h or more, and it gives way. So a first kernel has to leave 0 there.
      ✅ **CLOSED 2027-01-01**: our kernel gives way to one of its own number or a newer one, and writes `22h` or `23h` itself ([sixteen rows](../../evidence/kernelyield_probe.out)).
      Nextor counts on zeros besides: 3.0.1 in `$F319`-`$F31C`, 2.1.1 in `$F2EF` and `$F2FD`. INIT clears the whole range. Both start in every order of slots
      on the NMS 8250, our MSX2 and our turbo R, as beside 2.20; random BASIC programs and command sessions under them agree with the NMS 8250's.
