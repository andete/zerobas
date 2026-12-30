- [x] **D-DATEORDER — The date question at start-up is always month-day-year, whatever the machine's country**
      🎚️ TIER 3 — every start of a machine without a clock chip shows it, and a Japanese or most European ones expect another order.
      🤖 **AUTONOMOUS** — the originals settle it: the same disk ROM (Sony's and Philips's) asks `M-D-Y`, `D-M-Y` or 年-月-日 by the date order in
      the BIOS's byte `$002B`. Day and month take at most two digits, the year one, two or four; the second separator is the first one's
      character, or the date ends there; what follows is ignored. With the year first all three are needed. Ours refuses text behind the date
      and takes any number of digits.
      ✅ **CLOSED 2026-12-30**: the question and the parser follow `$002B`; 98 typed dates in the three orders give what seven originals give,
      with our disk ROM in our machines and in original ones ([dateorder_probe.out](../../evidence/dateorder_probe.out)).
