- [x] 🔴 **Two type-code namespaces share the value `1`** — the published `DEFTBL`
      string code and zerobas's own variable-chain string tag. D-DEFSTR fixed the
      three sites that crossed them (one was a live memory corruption) but the two
      namespaces still overlap on the numeric values, so the next site that feeds
      one into the other reintroduces the class. Collapse to ONE. Detail:
      *“`DEFTBL_STR` SHOULD BE `3`, NOT `1`”*, line 4072.
      🧭 **RULINGS CARRIED FROM TODO.md (2026-12-05):** (TODO.md@12f23e9d:2471-2476, the item's own tail, which had stayed in TODO.md)
      🎚️ OTHER — internal type-code namespaces (architecture)
      🔁 **RULED (Joost, 2026-09-10): stays as classed** — not before TIERS 1–4 unless it
      blocks a keyword tier; still his call when it is picked.
      🤖 AUTONOMOUS — 🏗️ **RULED BY JOOST 2026-10-27**: *"Merge to reference codes"* -- one namespace, the reference's (3 = string in both); see also the D-DEFSTR item below.
      ✅ **CLOSED 2026-12-07 (D-ITEMTRIAGE):** merged into [X-THE-TWO-TYPE-CODE-NAMESPACES-SHOULD](../open/X-THE-TWO-TYPE-CODE-NAMESPACES-SHOULD.md): the same ruling, filed twice.
