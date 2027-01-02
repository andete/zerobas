- [x] **D-DOCBASENTRIES — No page lists BASIC's fixed addresses that disk ROMs call**
      🎚️ TIER 5 — somebody who writes or changes a disk ROM, or BASIC, needs the list.
      🤖 **AUTONOMOUS** — text only. The build holds about a hundred addresses of BASIC in place ([pin_plan.py](../../tools/pin_plan.py)). Fifteen entries are on no live page: `$2F08` `$2F99` `$3042` `$325C` `$46FF` `$4756` `$4C5F` `$517A` `$521B` `$521F` `$54F7` `$668E` `$6A6D` `$6F0B` `$7323`, and `$269A` of the math pack.
      The others are spread over [game-internal-addresses.md](../../docs/game-internal-addresses.md), [basic-placement.md](../../docs/basic-placement.md) and the disk ROM's pages.
      Wanted: one page with each address, its name, what goes in and comes out, and who calls it; and a check that a newly held address is on it.
      ✅ **CLOSED 2027-01-02**: [basic-entries.md](../../docs/concepts/basic-entries.md) has every address in `PINS` and the math pack's from the BIOS part, with what goes in and comes out. `make pin-check` fails when a held address is not on it.
