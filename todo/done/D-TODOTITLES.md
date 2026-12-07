- [x] **D-TODOTITLES — Item titles in one plain shape: ID first, sentence case, no capitals for emphasis**
      🎚️ OTHER — presentation of the documentation deliverable (TODO.md is generated from the item titles).
      ⏫ D-TIGHTEN rank 4.
      🤖 **AUTONOMOUS** — Joost 2026-12-05: "don't do it now, add it as a new todo item to pick up".
      Most open item titles (184 of 225 on 2026-12-05; recount, don't quote) are written mostly in capitals --
      the same SHOUTING D-COMMENTSTYLE removed from source comments. They also vary in shape: the ID first or in
      brackets at the end, dates and attributions in the title, many long enough that TODO.md cuts them with "...".
      Target shape: `**D-ID** — sentence-case summary`, short enough not to be cut; acronyms (BASIC, ROM, HIMEM,
      BDOS) stay upper case; dates and attributions move into the body.
      Plan: (1) Sonnet drafts every open title, reviewed here against each item's body (a lower-casing script
      cannot tell an acronym from emphasis); (2) `todo_items.py --check` refuses a title that is mostly capitals;
      (3) item bodies follow gradually, as comments do under D-COMMENTSTYLE.
      ✅ **CLOSED 2026-12-07:** (1) every open title redrafted by four Sonnet readers and reviewed here (nine rewritten in
        review: stale, self-referential, or with a `*` that breaks the bold); a date or attribution only the old title
        carried became a body line; six old-title fragments left after the bold were removed. (2) `todo_items.py --check`
        (the pre-commit bookkeeping) now refuses an open item whose title has two or more capitalised English function
        words (THE, ARE, WITH ...; never AND / OR / NOT / ON / AS, which are BASIC) or is over 110 characters. (3) Item
        bodies follow gradually, as comments do under D-COMMENTSTYLE.
