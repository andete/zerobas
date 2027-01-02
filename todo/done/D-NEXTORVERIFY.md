- [x] **D-NEXTORVERIFY — Nextor on our turbo R starts with VERIFY off; on the FS-A1GT it is on**
      🎚️ TIER 5 — writes are not read back unless the user types `VERIFY ON`. MSX-DOS 2 itself does start with it on, on both.
      🤖 **AUTONOMOUS** — Nextor takes the setting over from the machine's own disk ROM. It is on with the CF-3300, the FS-A1WSX and the FS-A1GT, off with the
      NMS 8250. Ours leaves it off everywhere, which is the Philips answer for MSX1 and MSX2; the turbo R has only Panasonic's.
      ✅ **CLOSED 2027-01-02**: our disk ROM starts with VERIFY on on the MSX2+ and turbo R, also behind another disk system, and off on the MSX1 and MSX2 (`make verifystart-acceptance`). Nextor 3 then says `Verify is ON` on our turbo R, as on the FS-A1GT, and `OFF` on our MSX2, as on the NMS 8250. Panasonic's disk ROMs read back whatever VERIFY says: six files of 16 KB take 31 and 33 seconds there, with VERIFY on or off; ours 27 and 12.
