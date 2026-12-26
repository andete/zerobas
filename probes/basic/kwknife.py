#!/usr/bin/env python3
"""🔪 IS THIS ROW LOAD-BEARING? Break the keyword and see whether its row notices.

Joost ruled 2026-09-13 that every keyword is TIER 0 — no tier established — because
a `SUPPORTED` verdict is ONE AGREEMENT POINT and agreement can be vacuous. This is
the non-vacuity half of what establishing a tier needs: disable a statement's
handler in the BUILT ROM and re-run only its kwsweep row. A row still SUPPORTED
with the handler dead is BLIND, and its keyword's evidence is worth nothing.

⚠️ A KNIFE CAN BE SILENTLY INERT because the plant never happened, and it reports
that the same way a keyword with no defect reports (TODO.md: 13 runners lacked the
guard). So the plant is VERIFIED here: the ROM bytes are read back after writing,
and the run refuses if they are not what was written.

The statement dispatch is a table (`db token / dw handler`), so a knife is a
two-byte write to one entry — no rebuild, and no risk of hitting a handler some
OTHER keyword shares, which is why the table entry is cut and not the handler.
"""
import io, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import knife_guard  # D-KNIFEROM: prove the cut reached the INSTALLED images
ROM = os.path.join(ROOT, "build", "zerobas-main-eu.rom")
SYM = os.path.join(ROOT, "build", "basic-reloc.sym")

def syms():
    out = {}
    for line in io.open(SYM, errors="replace"):
        m = re.match(r"(\w+)\s+EQU\s+0?([0-9A-Fa-f]+)H", line)
        if m:
            out[m.group(1)] = int(m.group(2), 16)
    return out

def token_of(name):
    """The token byte for a statement keyword, from sysvars.inc's own equate."""
    src = io.open(os.path.join(ROOT, "basic", "sysvars.inc"), encoding="utf-8").read()
    m = re.search(r"^%s_TOKEN\s+equ\s+\$([0-9A-Fa-f]+)" % name, src, re.M)
    if not m:
        sys.exit(f"knife: no {name}_TOKEN equate — nothing was measured")
    return int(m.group(1), 16)

DEADTOK = 0xFE          # matches no kwtable entry, so a `cp` against it never fires


def plant_optab(tok, func):
    """Cut an operand's row of `ev_optab` (basic/str-engine.asm): its handler becomes `err_missop`,
    the evaluator's own Syntax error. The table holds the $FF functions by their second byte, then the
    tokens USR .. POINT; `func` says which of the two `tok` is, since the same byte names a statement too."""
    s, idx = syms(), None
    if func and 0x81 <= tok < 0xB1:
        idx = tok - 0x81
    elif not func and 0xDD <= tok <= 0xED:
        idx = tok - 0xDD + 48
    if idx is None:
        return None, "no ev_optab row"
    off, dead = s["ev_optab"] + 2 * idx, s["err_missop"]
    new = bytes([dead & 0xFF, dead >> 8])
    rom = bytearray(io.open(ROM, "rb").read())
    orig = bytes(rom[off:off + 2])
    if orig == new:
        return None, "the ev_optab row is no operand -- refusing"
    rom[off:off + 2] = new
    io.open(ROM, "wb").write(bytes(rom))
    if io.open(ROM, "rb").read()[off:off + 2] != new:
        sys.exit("knife: the ev_optab plant did NOT take -- nothing was measured")
    return (off, orig), None


def plant_fn(tok, kw=""):
    """Cut an operand token outside `ev_optab` (TIME, VDP, BASE, PLAY) by changing the operand of its
    `cp <TOK>` / `jp z,<ev_* handler>` test: the token then never matches and the chain runs on into its own
    error. A site counts only if that jump follows and its target is a named evaluator entry, and there must be
    exactly one: the byte also occurs in the tokeniser, in data and in other operands."""
    rom = bytearray(io.open(ROM, "rb").read())
    byaddr = {}
    for line in io.open(SYM, errors="replace"):
        m = re.match(r"(\w+)\s+EQU\s+0?([0-9A-Fa-f]+)H", line)
        if m:
            byaddr[int(m.group(2), 16)] = m.group(1)
    hits = []
    for i in range(len(rom) - 4):
        if rom[i] != 0xFE or rom[i + 1] != tok:
            continue
        if rom[i + 2] == 0xCA and byaddr.get(rom[i + 3] | (rom[i + 4] << 8), "").startswith("ev_"):
            hits.append(i)
    if len(hits) != 1:
        return None, f"{len(hits)} `cp ${tok:02X}` site(s) with an ev_* target -- refusing"
    off = hits[0] + 1
    orig = bytes(rom[off:off + 1])
    rom[off] = DEADTOK
    io.open(ROM, "wb").write(bytes(rom))
    if io.open(ROM, "rb").read()[off] != DEADTOK:
        sys.exit("knife: the function plant did NOT take — nothing was measured")
    return (off, orig), None


# D-STMTIDX (space plan B-6, 2026-10-04): stmt_table is INDEXED -- one `dw` per
# keyword statement token, in token order from $81 (END) to $D8 (LOCATE), no
# token bytes in it (basic/interp.asm, beside stmt_table). The old `db tok, dw
# handler` walk below this line would now read handler bytes as tokens: a
# plant would land on whatever row happened to hold the byte, and the
# enumeration would stop at the first $00 address byte. Both read the row
# straight off the token now.
STMT_TOK_LO, STMT_TOK_HI = 0x81, 0xD8


def stmt_row(tok):
    """-> the ROM offset of `tok`'s stmt_table row, or exit if it has none."""
    if not STMT_TOK_LO <= tok <= STMT_TOK_HI:
        sys.exit(f"knife: token ${tok:02X} is outside stmt_table's $81..$D8 -- "
                 "nothing was measured")
    return syms()["stmt_table"] + 2 * (tok - STMT_TOK_LO)


def plant(tok, dead):
    """Point the statement's table entry at `dead`. Returns (offset, original)."""
    off = stmt_row(tok)
    rom = bytearray(io.open(ROM, "rb").read())
    orig = bytes(rom[off:off + 2])
    # 🔴 A ROW THAT IS ALREADY err_syntax IS NOT A CUT: the old search refused a
    # token with no row, and a switched-off verb's row now holds err_syntax.
    if orig == bytes([syms()["err_syntax"] & 0xFF, syms()["err_syntax"] >> 8]):
        sys.exit(f"knife: token ${tok:02X}'s row is err_syntax (no handler) -- "
                 "nothing was measured")
    rom[off] = dead & 0xFF
    rom[off + 1] = dead >> 8
    io.open(ROM, "wb").write(bytes(rom))
    # 🔴 READ IT BACK: an unplanted knife and a keyword with no defect
    # report identically, so the plant is proved before the run.
    back = io.open(ROM, "rb").read()[off:off + 2]
    if back != bytes([dead & 0xFF, dead >> 8]):
        sys.exit("knife: the plant did NOT take — nothing was measured")
    return off, orig

def install(before=None):
    """Re-install, and PROVE the images moved when a cut is in place.

    🔴 Verifying the bytes I wrote is not enough: the probe reads the INSTALLED
    machine, and an install that silently did not happen reports exactly like a
    keyword with nothing to find. `knife_guard.hashes()` is the shared
    implementation the tree already uses for this, and `knife-guard-check` refuses
    a runner that invokes machines without it -- it refused THIS one, and was
    right [[a-knife-can-be-inert-because-the-build-did-not-happen]]."""
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "install_machines.py"),
                    "--only", "zerobas_MSX1_EU,zerobas_MSX1_EU_DISK"],
                   check=True, capture_output=True)
    after = knife_guard.hashes()
    if before is not None and not knife_guard.moved(before, after):
        sys.exit("knife: the installed images did NOT move -- nothing was measured")
    return after

SWEEP_PIN = os.path.join(ROOT, "build", "kwsweep-verdicts.json")


def run_row(row):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "probes", "basic", "basic_probe_kwsweep.py"),
                        "--zb-machine", "zerobas_MSX1_EU_DISK", "--only", row],
                       capture_output=True, text=True,
                       # The cut makes the main ROM newer than the ROMs built from its symbols, so the preflight
                       # guard would refuse every row as stale. install() has proved the cut is in the machine.
                       env=dict(os.environ, ZEROBAS_PREFLIGHT="off"))
    for line in r.stdout.split("\n"):
        # 🔴 EXTRA TOO (2026-09-25): the sweep's classifier can return it (the
        # reference errors, zerobas does not), and a word missing from this list
        # read as NO-VERDICT -- a real reading thrown away.
        if line.startswith(("SUPPORTED", "DIVERGENT", "MISSING", "SILENT-GAP",
                            "UNREADABLE", "EXTRA")):
            return line.split()[0]
    # 🔴 D-KNIFENOREAD (2026-09-24): SAY WHY, because this verdict proves nothing
    # and used to be scored as proof (see NO_READING below).
    tail = [l for l in (r.stdout + r.stderr).split("\n") if l.strip()][-4:]
    print("      (no verdict from the sweep; rc=%d; tail: %s)" % (r.returncode, " | ".join(tail)))
    return "NO-VERDICT"


# 🔴 D-KNIFENOREAD (2026-09-24): A CUT THAT PRODUCED NO READING IS NOT A CUT THAT
# WAS NOTICED. `connected` and the console flag both used `v != "SUPPORTED"`, so
# NO-VERDICT -- the sweep printed no verdict at all -- counted as LOAD-BEARING.
# Measured: the D-BUFMERGE chain's knife run read NO-VERDICT on EVERY cut and
# pinned the whole statement set "knife-proven"; the next healthy run read real
# MISSING/DIVERGENT/UNREADABLE verdicts and exactly the four explained BLIND
# rows. An inert knife must never look like a sharp one
# [[a-knife-can-be-inert-because-the-build-did-not-happen]].
NO_READING = ("NO-VERDICT",)
_no_reading = []

WEAK = {}
# 🔴 THE PIN LIVES IN `evidence/`, TRACKED, AND NOT IN `build/` — MEASURED
# 2026-09-13 (D-KWPINLOSS). It sat in gitignored `build/` until a `make kwcover`
# run (which forces gates-full, and cleans) DESTROYED it. The reading it held —
# 94 keywords knifed, 91 connected — cost real machine time and was gone without
# a word; the pin came back holding ONE row. `build/kwsweep-verdicts.json` may
# live in `build/` because EVERY battery regenerates it. Nothing regenerates
# this one, and that asymmetry is what decides where a pin belongs.
PIN = os.path.join(ROOT, "evidence", "kwknife-connected.json")


def _row_subject(row):
    """The STATEMENT a sweep row is about -- `tier_table.stmt_subject`, honouring a
    row's own `SUBJECT:` tag. Returns None when it cannot be derived, so a pin
    written without the sweep importable simply carries no subject rather than a
    guess."""
    try:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        sys.path.insert(0, os.path.join(ROOT, "probes", "basic"))
        import tier_table, basic_probe_kwsweep as sweep
        kwset = set(tier_table.kwtable_keywords())
        for r in sweep.SWEEP:
            if r[0] == row:
                return tier_table.stmt_subject(r[1], kwset,
                                               sweep.row_subject(r[4]))
    except Exception:
        return None
    return None


def record(kw, row, verdict, mode):
    """MERGE this keyword's reading into evidence/kwknife-connected.json.

    🔴 A PIN, NOT A PARSE OF MY OWN CONSOLE OUTPUT. `tier_table` reads
    build/kwsweep-verdicts.json the same way, and a reader that scrapes a report's
    prose breaks the moment the report is reworded — the tree has been bitten by
    instruments that re-implement a consumer's parser. MERGED rather than
    overwritten so a statement sweep and a later `--fn` run accumulate instead of
    replacing one another.
    ⚠️ The ROM fingerprint rides along: a pin whose fingerprint no longer matches
    the built ROM describes a machine that no longer exists, and the reader says so
    rather than quietly reporting stale connectedness."""
    import json, time
    try:
        pin = json.load(open(PIN, encoding="utf-8"))
    except (OSError, ValueError):
        pin = {"rows": {}}
    pin["written"] = time.strftime("%Y-%m-%d %H:%M:%S")
    pin["rom_fingerprint"] = knife_guard.hashes()
    pin["scope_fingerprint"] = knife_guard.scope(ROOT)
    pin["measured_rev"] = subprocess.run(["git", "describe", "--always", "--dirty"], cwd=ROOT,
                                         capture_output=True, text=True).stdout.strip()
    # 🔴 CONNECTED IS "ANY CUT NOTICED", NOT "THE LAST CUT NOTICED". A keyword can
    # have both a statement and a function dispatch, and its ROW exercises only one
    # of them -- so the other cut legitimately changes nothing. Measured 2026-09-13:
    # the function sweep proved BASE, TIME and VDP connected, then the statement
    # sweep overwrote their entries with its own SUPPORTED result and the pin
    # reported them unconnected. Per-mode verdicts are kept and `connected` is their
    # OR, so sweep ORDER can no longer change the answer.
    row_rec = pin.setdefault("rows", {}).setdefault(
        kw, {"row": row, "modes": {}, "weak": bool(WEAK.get(row))})
    row_rec["row"] = row
    row_rec["weak"] = row_rec.get("weak") or bool(WEAK.get(row))
    row_rec.setdefault("modes", {})[mode] = verdict
    row_rec["connected"] = any(v != "SUPPORTED" and v not in NO_READING
                               for v in row_rec["modes"].values())
    row_rec["verdict"] = verdict
    # 🎚️ D-KWSTMTDEN (Joost, 2026-09-14: composites "should have the same TIER and
    # tests"). THE PIN IS KEYED BY THE KEYWORD THIS RUN CUT, WHICH IS NOT ALWAYS
    # THE STATEMENT THE ROW IS ABOUT. Cutting `ON` makes `ongoto` go red, and that
    # row's subject is `ON GOTO` -- so the cut proves the COMPOSITE load-bearing,
    # and the pin threw that away by recording only `ON`.
    # 🔴 `USING` IS WHY THIS HAS TO EXIST AT ALL: its token $E4 is not in
    # stmt_table, so `PRINT USING` can never be connected by cutting a keyword of
    # its own. It can only ever be connected through the cut its own row responds
    # to, which is exactly what this field records.
    subj = _row_subject(row)
    row_rec["subject"] = subj
    # 🔴 AND THE SUBJECT ALSO GOES IN A MAP OF ITS OWN, BECAUSE `rows` IS KEYED BY
    # KEYWORD AND THE LAST CUT WINS. Measured 2026-09-14: `ON:ongoto`,
    # `ON:ongosub` and `ON:onkw` all write the key `ON`, so two of the three
    # composites vanished; and `PRINT:using` OVERWROTE PRINT's own reading with
    # `PRINT USING`'s -- the exact hazard `_warn_row_subject` warns about, now
    # happening by design rather than by mistake.
    # 🎯 A subject entry is never overwritten by a DIFFERENT subject, so one
    # keyword can speak for several statements and each keeps its own verdict.
    if subj:
        subs = pin.setdefault("subjects", {})
        rec = subs.setdefault(subj, {"rows": {}})
        rec["rows"][row] = verdict
        # 🔴 THE SAME NO-READING RULE AS `rows` (2026-09-25). D-KNIFENOREAD fixed
        # the rows map and missed this one: 8 flaked cuts left `rows` honest
        # (connected false) while `subjects` called all 8 connected.
        rec["connected"] = any(v != "SUPPORTED" and v not in NO_READING
                               for v in rec["rows"].values())
    os.makedirs(os.path.dirname(PIN), exist_ok=True)
    # 🔴 CLOSE THE FILE. `json.dump(..., open(...))` leaves the handle to the
    # garbage collector: `open(...,"w")` truncates AT ONCE, so an unflushed buffer
    # means the next read finds an empty file, the merge silently restarts from
    # scratch, and a pin that held 77 keywords comes back holding 12.
    with open(PIN, "w", encoding="utf-8") as fh:
        json.dump(pin, fh, indent=1, sort_keys=True)


def _error_row(note):
    """True for a row that proves an ERROR (`PROVES-T6:<code>` or `PROVES-T3:`) --
    it raises whether or not the handler is knifed, so it never witnesses
    CONNECTEDNESS.
    🔴 D-KNIFET3 (2026-09-29): the D-KWT6 skip named T6 only. The first re-pin
    after the T3 batches moved SEVEN witnesses onto `*_t3` rows (AUTO BSAVE INPUT
    LFILES LOAD RUN SAVE -- each sits earlier in the sweep than its happy-path
    row and shares its stem) and `bsave_t3` read 🔴 BLIND: BSAVE with no end
    address errors with or without a BSAVE handler."""
    import basic_probe_kwsweep as sweep
    return (sweep.row_t6_code(note) is not None
            or "PROVES-T3:" in sweep._row_prefix_tags(note))


def enumerate_targets():
    """Every statement keyword in stmt_table, paired with the kwsweep row that
    claims it -- read from the TABLE and from the SWEEP, never hand-listed.

    🔴 THE KEYWORD-PER-ROW MAPPING IMPORTS `tier_table.stmt_keyword`, the
    CONSUMER'S OWN parser. An ad-hoc regex here would be silent-failure mode 4:
    the last one admitted a bare `A` as a keyword and hid a real miss. The table
    is INDEXED (D-STMTIDX): row i is token $81+i, 88 rows, and a row holding
    err_syntax is a token with no handler (a switched-off verb), not a target."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    sys.path.insert(0, os.path.join(ROOT, "probes", "basic"))
    import tier_table
    import basic_probe_kwsweep as sweep
    kwset = set(tier_table.kwtable_keywords())
    # 🔴 TOKEN BYTES COLLIDE between statement tokens and the $FF-prefixed FUNCTION
    # selectors, so scanning sysvars.inc's `<NAME>_TOKEN equ` lines maps a byte to
    # whichever equate comes first -- the dry run listed EXP, SIN, ATN and ASC as
    # statements. kwtable.inc is authoritative and says which is which: an entry
    # `db len,"NAME",1,TOK` is a ONE-BYTE statement token, while `db len,"NAME",2,
    # PEEK_PREFIX,TOK` is a function.
    eq = {}
    for m in re.finditer(r"^(\w+)\s+equ\s+\$([0-9A-Fa-f]+)",
                         io.open(os.path.join(ROOT, "basic", "sysvars.inc"),
                                 encoding="utf-8").read(), re.M):
        eq[m.group(1)] = int(m.group(2), 16)
    tok2kw = {}
    for m in re.finditer(r'db\s+\d+,"([^"]+)",1,(\w+)',
                         io.open(os.path.join(ROOT, "basic", "kwtable.inc"),
                                 encoding="utf-8").read()):
        t = eq.get(m.group(2))
        if t is not None:
            tok2kw[t] = m.group(1)
    # keyword -> the row that is ABOUT it. Several rows can credit one keyword --
    # `PRINT TAB(..)` credits PRINT -- so prefer a row whose KEY names the keyword
    # and fall back to the first crediting row, rather than taking sweep order.
    kw2row, kw2any = {}, {}
    for row in sweep.SWEEP:
        key, body = row[0], row[1]
        if row[2] is None:                      # crunch-only: nothing to knife
            continue
        kw = tier_table.stmt_keyword(body, kwset)
        if not kw:
            continue
        # 🔴 A `WEAK:` ROW IS ALREADY EXCLUDED FROM THE SWEEP'S OWN TALLY, so the
        # knife must not report it as a discovery. Measured 2026-09-13: the `time`
        # row came back SUPPORTED under the knife and its note ALREADY said why --
        # "absent => variable TI, always 0, and `0>=0` is STILL true". The knife
        # rediscovering a documented weakness is a good sign for the knife and NOT
        # a new finding; labelling it BLIND would double-count a known one.
        note = row[4] if len(row) > 4 else ""
        WEAK[key] = note.startswith("WEAK:")
        # 🔴 D-KWT6 (2026-09-27): a `PROVES-T6:` row is an ERROR row -- `PRINT
        # BIN$()` raises Syntax error whether or not the handler is knifed, so it
        # can never witness CONNECTEDNESS. The first re-pin after the T6 batches
        # picked `t6bin2` for BIN$ and reported it NOT connected, which would have
        # cost BIN$ its T1. Never a witness.
        if _error_row(note):
            continue
        kw2any.setdefault(kw, key)
        base = kw.lower().rstrip("$")
        if kw not in kw2row and (key == base or key.startswith(base)):
            kw2row[kw] = key
    for kw, key in kw2any.items():
        kw2row.setdefault(kw, key)
    rom = io.open(ROM, "rb").read()
    err = syms()["err_syntax"]
    out, i = [], 0
    for tok in range(STMT_TOK_LO, STMT_TOK_HI + 1):
        off = stmt_row(tok)
        if rom[off] | rom[off + 1] << 8 == err:
            continue                            # no handler: nothing to cut
        kw = tok2kw.get(tok)
        if kw and kw in kw2row:
            # 🔴 CARRY THE TOKEN. It was re-derived later from the keyword NAME as
            # `<NAME>_TOKEN`, which cannot work for `DSKO$` / `DSKI$` / `ATTR$` --
            # the `$` is not an identifier character -- and the run EXITED on the
            # first one instead of skipping it, losing the remaining 51 keywords.
            # The enumeration already resolved the byte; nothing should look it up
            # a second time by a different route.
            out.append((kw, kw2row[kw], tok))
        i += 1
    return out, i

def enumerate_fn_targets():
    """Every FUNCTION keyword (a 2-byte `$FF <sel>` token in kwtable.inc) paired with the kwsweep row that
    claims it. A keyword no cut reaches is reported, never guessed at."""
    tg, _ = enumerate_targets()          # reuse the row mapping; ignore its stmt list
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    sys.path.insert(0, os.path.join(ROOT, "probes", "basic"))
    import tier_table
    import basic_probe_kwsweep as sweep
    kwset = set(tier_table.kwtable_keywords())
    kw2row = {}
    for row in sweep.SWEEP:
        key, body = row[0], row[1]
        if row[2] is None:
            continue
        kw = tier_table.stmt_keyword(body, kwset)
        if not kw:
            continue
        WEAK[key] = (row[4] if len(row) > 4 else "").startswith("WEAK:")
        if sweep.row_t6_code(row[4] if len(row) > 4 else "") is not None:
            continue                     # an ERROR row never witnesses (D-KWT6)
        base = kw.lower().rstrip("$")
        if kw not in kw2row and (key == base or key.startswith(base)):
            kw2row[kw] = key
        kw2row.setdefault(kw, key)
    eq = {}
    for m in re.finditer(r"^(\w+)\s+equ\s+\$([0-9A-Fa-f]+)",
                         io.open(os.path.join(ROOT, "basic", "sysvars.inc"),
                                 encoding="utf-8").read(), re.M):
        eq[m.group(1)] = int(m.group(2), 16)
    out = []
    for m in re.finditer(r'db\s+\d+,"([^"]+)",2,\w+,(\w+)',
                         io.open(os.path.join(ROOT, "basic", "kwtable.inc"),
                                 encoding="utf-8").read()):
        kw, sel = m.group(1), eq.get(m.group(2))
        if sel is not None and kw in kw2row:
            out.append((kw, kw2row[kw], sel))
    # 🔴 AND THE TOKEN-FREE SUBJECTS, which this enumeration cannot reach: it
    # walks kwtable.inc, and a keyword with no table entry has none to walk.
    # They carry tok=None, which every token-keyed shape skips.
    # ⚠️ THEIR ROW CANNOT COME FROM `kw2row` EITHER, for the same reason -- that
    # map is keyed on `stmt_keyword` against the kwtable set. It comes from the
    # row's OWN `SUBJECT:` tag, which is how `INPUT$` is already attributed
    # everywhere else in the tree (tools/kwforms.py, tier_table).
    for kw in SUFFIX_CUTS:
        if any(o[0] == kw for o in out):
            continue
        for r in sweep.SWEEP:
            if r[2] is None or len(r) < 5:
                continue
            # 🔴 THE THIRD SITE, AND THE ONE THE D-KWT6 SKIP MISSED: the first
            # re-pin after T6 batch 8 took `t8inputconsole13` (a PROVES-T6 error
            # row declaring SUBJECT:INPUT$, and earlier in the file) as INPUT$'s
            # witness in place of `inputdol_b`. An error row never witnesses.
            if _error_row(r[4]):
                continue
            if sweep.row_subject(r[4]) == kw:
                out.append((kw, r[0], None))
                break
    return out


# Keywords with no token of their own, found by a suffix character: INPUT$ is the token INPUT and a `$`,
# told apart in str_eval_maybe_inputd. The routine is named here, not searched for: a search by name would
# also match ex_input and input_common.
SUFFIX_CUTS = {
    # keyword: (enclosing symbol, the suffix character its dispatch compares)
    "INPUT$": ("str_eval_maybe_inputd", ord("$")),
}


def plant_suffix(kw):
    """🔪 Cut a SUFFIX-dispatched keyword by patching the compared character.

    The `cp <char>` must live INSIDE the named routine and be followed by a
    conditional jump, and EXACTLY ONE site must qualify -- the same ambiguity
    rule every other shape carries. A missing symbol, a missing site or two
    sites all REFUSE; none of them guess.
    Patching the OPERAND rather than the jump fails safely: the suffix simply
    never matches and the caller falls to its own not-a-string-operand path,
    which for `INPUT$` is a Syntax error. That is exactly what a
    row observing the keyword must notice."""
    ent = SUFFIX_CUTS.get(kw)
    if ent is None:
        return None, "no suffix-cut entry for this keyword"
    name, ch = ent
    st = syms().get(name)
    if st is None:
        return None, f"no `{name}` symbol"
    rom = bytearray(io.open(ROM, "rb").read())
    end = min(st + 64, len(rom) - 4)
    hits = [i for i in range(st, end)
            if rom[i] == 0xFE and rom[i + 1] == ch and rom[i + 2] in (0x28, 0xCA, 0x20, 0xC2)]
    if len(hits) != 1:
        return None, (f"{len(hits)} `cp ${ch:02X}` site(s) in {name} — refusing")
    off = hits[0] + 1
    orig = bytes(rom[off:off + 1])
    rom[off] = DEADTOK                  # a byte no suffix character can be
    io.open(ROM, "wb").write(bytes(rom))
    if io.open(ROM, "rb").read()[off] != DEADTOK:
        sys.exit("knife: the suffix plant did NOT take — nothing was measured")
    return (off, orig), f"suffix `cp ${ch:02X}` in {name} at ${off:04X}"


def _enclosing(off):
    """The name of the symbol the ROM offset `off` sits inside -- the greatest
    symbol address not past it. Used to decide whether a `cp <tok>` site BELONGS
    to a keyword when no jump target can say so."""
    best, bestn = -1, ""
    for line in io.open(SYM, errors="replace"):
        m = re.match(r"(\w+)\s+EQU\s+0?([0-9A-Fa-f]+)H", line)
        if m:
            a = int(m.group(2), 16)
            if best < a <= off:
                best, bestn = a, m.group(1)
    return bestn


def plant_logtab(tok):
    """🔪 THE SEVENTH: the BINARY-OPERATOR level table (D-KWOPCUT; D-EVALSLOPE).

    Since D-EVALSLOPE (2026-10-20) the evaluator is ONE climber, and every binary
    operator ($EE `>` .. $FC `\\`) is found by an INDEXED read of `cl_lvtab`
    (basic/island-0160.asm): one byte per token, `token - $EE`, holding the operator's
    precedence code; 0 means "not an operator", so the expression ENDS at the
    token. That byte is what the parser reads, so it is the cut -- the same "patch
    what the comparison reads" idea as every other shape here. (Until then it was
    `logtab`, `db token, dw leaf`, walked loosest first; IMP EQV XOR OR AND only.
    MOD was a `cp`/`ret nz` the named-cp shape cut; it is a table row now.)
    ⚠️ A row that is ALREADY 0 is no operator: refused, never "cut"."""
    st = syms().get("cl_lvtab")
    if st is None:
        return None, "no cl_lvtab symbol"
    idx = tok - 0xEE
    if not 0 <= idx < 15:
        return None, "not a binary-operator token"
    rom = bytearray(io.open(ROM, "rb").read())
    off = st + idx
    if rom[off] == 0:
        return None, "cl_lvtab row already 0 -- refusing"
    orig = bytes(rom[off:off + 1])
    rom[off] = 0
    io.open(ROM, "wb").write(bytes(rom))
    if io.open(ROM, "rb").read()[off] != 0:
        sys.exit("knife: the cl_lvtab plant did NOT take — nothing was measured")
    return (off, orig), None


# 🔴 D-KNIFESTALE (2026-09-25): BUILD THE ROM BEFORE READING A SINGLE SYMBOL.
# `_force_clean_rom` rebuilds at EXIT, which protects the NEXT run from THIS one
# -- and nothing protected this run from the tree. `make basic-reloc` refreshes
# build/basic-reloc.sym but NOT the merged ROM, so after a 1-byte source edit
# the knife read `err_syntax` = $42FE from the new .sym and planted it into an
# old ROM whose `err_syntax` was $42FF: every cut pointed at the LAST BYTE OF THE
# ROUTINE BEFORE IT. The run looked healthy -- 53 MISSING became DIVERGENT, 8 read
# nothing, NEW/REM/WIDTH went BLIND -- and hand cuts on a rebuilt ROM restored
# every one [[a-knife-can-be-inert-because-the-build-did-not-happen]].
# 🔴 D-KNIFEBASE (2026-09-27): delete EVERY built ROM, not only the merged one.
# The merged ROM is assembled from basic-reloc.rom, overflow.rom and disk.rom, and a
# part left mutated by an aborted tool is NEWER than its sources, so `make`
# re-merges it and the baseline this run cuts into is not a build of the tree
# -- the filed "knife baseline integrity" failure, one level down. Measured: a
# byte flipped in build/overflow.rom SURVIVED the old start-up rebuild.
for _p in (ROM,) + tuple(os.path.join(ROOT, "build", n)
                         for n in ("basic-reloc.rom", "overflow.rom", "disk.rom")):
    try:
        os.remove(_p)
    except OSError:
        pass
subprocess.run(["make", "machines"], cwd=ROOT, check=True, capture_output=True)
if not os.path.exists(ROM):
    sys.exit("knife: `make machines` did not produce %s -- nothing was measured" % ROM)
FNMODE = "--fn" in sys.argv
if FNMODE:
    sys.argv = [a for a in sys.argv if a != "--fn"]
TARGETS = None
if len(sys.argv) > 1 and sys.argv[1] == "--list":
    tg, n = enumerate_targets()
    print(f"stmt_table holds {n} entries; {len(tg)} have a kwsweep row to knife\n")
    for kw, row, tok in tg:
        print("   %-10s %-12s $%02X" % (kw, row, tok))
    sys.exit(0)
if len(sys.argv) > 1 and sys.argv[1] == "--allfn":
    TARGETS = enumerate_fn_targets()
    FNMODE = True
elif len(sys.argv) > 1 and sys.argv[1] == "--all":
    TARGETS, _ = enumerate_targets()
elif len(sys.argv) > 1:
    TARGETS = [tuple(a.split(":")) for a in sys.argv[1:]]
else:
    TARGETS = [("POKE", "pokekw", 0x98), ("VPOKE", "vpoke", 0xC6)]
def _kwtable_name(tok, fallback):
    """The name `kwtable.inc` gives a function selector, e.g. $81 -> "LEFT$".

    🔴 THE CLI TAKES THE EQUATE STEM AND THE PIN MUST NOT. The equate for LEFT$ is
    `LEFTD_TOKEN`, so the command line says `LEFTD:left` — and recording that stem
    wrote a key NOTHING reads: `tier_table` matches pin keys against kwtable
    keywords, where the word is `LEFT$`. Measured 2026-09-13: a CLI run left
    BIND/HEXD/LEFTD/MIDD/OCTD/RIGHTD/SPACED in the pin beside the real names —
    seven entries contributing no evidence to the keyword they were measured for,
    while still inflating the row count that `knife_connected`'s floor reads. A pin
    key is a keyword or it is noise, so the name is normalised at the source.

    🔴 AND THE **PREFIX** IS PART OF THE IDENTITY, WHICH THIS IGNORED (D-KWMATHCUT
    2026-09-14). A two-byte entry is `<prefix>,<token>`, and two of them can share
    the TOKEN while differing in the PREFIX: `kwtable.inc` holds
    `db 4,"ELSE",2,COLON,ELSE_TOKEN` and `db 3,"FIX",2,PEEK_PREFIX,FIX_TOKEN`,
    and `ELSE_TOKEN` and `FIX_TOKEN` are BOTH `$A1`. Matching on the token alone
    returned whichever appears first in the file, so a `--fn FIX:fix` cut was
    recorded in the pin under **ELSE** -- a keyword it has nothing to do with, and
    one that is a PARTICLE and therefore scored for nobody at all.
    ⚠️ Same shape as every mis-attribution this sweep has turned up, one level
    down: the byte is not the keyword. In function mode the prefix must be the
    `$FF` one."""
    src = io.open(os.path.join(ROOT, "basic", "kwtable.inc"),
                  encoding="utf-8").read()
    eq = syms_equ()
    hits = [(m.group(1), m.group(2), m.group(3))
            for m in re.finditer(r'db\s+\d+,"([^"]+)",2,(\w+),(\w+)', src)
            if eq.get(m.group(3)) == tok]
    if not hits:
        return fallback
    ff = [h for h in hits if eq.get(h[1]) == 0xFF]
    if FNMODE and ff:
        return ff[0][0]
    if len(hits) > 1 and not ff:
        print(f"  \u26a0\ufe0f  token ${tok:02X} names {len(hits)} kwtable entries "
              f"({', '.join(h[0] for h in hits)}) and none is $FF-prefixed -- "
              f"recording the first")
    return hits[0][0]


def syms_equ():
    eq = {}
    for m in re.finditer(r"^(\w+)\s+equ\s+\$([0-9A-Fa-f]+)",
                         io.open(os.path.join(ROOT, "basic", "sysvars.inc"),
                                 encoding="utf-8").read(), re.M):
        eq[m.group(1)] = int(m.group(2), 16)
    return eq


def _warn_row_subject(kw, row):
    """Warn when a CLI pair names a row whose SUBJECT is a DIFFERENT keyword.

    🔴 THE PIN IS MERGED BY KEYWORD, SO A WRONG PAIR OVERWRITES A GOOD READING.
    Measured 2026-09-14: `GOSUB:ongosub` recorded GOSUB as connected=False with
    row='ongosub', silently replacing the full sweep's correct `gosubkw` result --
    because `ON n GOSUB` is dispatched ENTIRELY by ON's handler (it consumes the
    GOSUB token inline) so cutting GOSUB's stmt_table entry changes nothing and the
    run reports 🔴 BLIND. That verdict was about the PAIRING, not the row.
    🎯 A BLIND VERDICT CAN MEAN "YOU CUT THE WRONG KEYWORD FOR THIS ROW". The row's
    subject is what `tier_table.stmt_keyword` says it is, and a mismatch is worth
    saying out loud rather than writing into the pin unremarked."""
    try:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        sys.path.insert(0, os.path.join(ROOT, "probes", "basic"))
        import tier_table, basic_probe_kwsweep as sweep
        kwset = set(tier_table.kwtable_keywords())
        for r in sweep.SWEEP:
            if r[0] == row:
                # 🎚️ D-KWSTMTDEN: `stmt_subject`, not `stmt_keyword`. A row whose
                # SUBJECT is a composite (`PRINT:using` -> `PRINT USING`) is a
                # CORRECT pairing -- cutting PRINT is the only way that composite
                # can be shown load-bearing -- and warning on it trained the eye
                # to ignore the warning that matters.
                subj = tier_table.stmt_subject(r[1], kwset,
                                               sweep.row_subject(r[4]))
                if subj and kw.rstrip("$") not in subj.split():
                    print(f"  \u26a0\ufe0f  row {row} is ABOUT {subj}, not {kw} -- a BLIND "
                          f"verdict here would be about the PAIRING, and the pin is "
                          f"merged BY KEYWORD so it would overwrite {kw}'s real "
                          f"reading")
                return
    except Exception:
        return


if TARGETS and len(TARGETS[0]) == 2:        # explicit KW:row pairs on the command line
    TARGETS = [(_kwtable_name(token_of(k), k) if FNMODE else k, r, token_of(k))
               for k, r in TARGETS]
    for _k, _r in [(t[0], t[1]) for t in TARGETS]:
        _warn_row_subject(_k, _r)

# 🔴 THE KNIFE DESTROYS THE PIN IT DEPENDS ON, unless this guard exists. Each cut
# runs `basic_probe_kwsweep --only <row>`, and the sweep WRITES
# build/kwsweep-verdicts.json every run — so a single-row invocation replaces the
# whole-battery pin with ONE row. Measured 2026-09-13: after a knife session the
# pin held exactly `vdpkw`, and `tier_table` (which reads that pin for evidence)
# silently lost every other keyword's verdict. The pin is saved before the first
# cut and restored after the last, whatever happens in between.
_sweep_pin_backup = None
if os.path.exists(SWEEP_PIN):
    _sweep_pin_backup = io.open(SWEEP_PIN, "rb").read()
import atexit
@atexit.register
def _restore_sweep_pin():
    if _sweep_pin_backup is not None:
        io.open(SWEEP_PIN, "wb").write(_sweep_pin_backup)


@atexit.register
def _force_clean_rom():
    """🔴 A KNIFE'S WRITE DEFEATS `make`'s UP-TO-DATE CHECK, and that is worse than
    it sounds. Writing build/zerobas-main-eu.rom makes the artifact NEWER than its
    sources, so a later `make machines` does nothing and the tree keeps a
    KNIFED machine while every command reports success. Measured 2026-09-13: after
    an interrupted run the installed main ROM was 63721706 where a clean build
    gives e3dbed36, and `make machines` would not replace it. The battery's
    own fingerprint line was the only thing that showed it.
    So the ROM is DELETED and rebuilt at exit -- once per session, not per cut --
    and the machine re-installed from those canonical bytes."""
    try:
        os.remove(ROM)
    except OSError:
        pass
    subprocess.run(["make", "machines"], cwd=ROOT, capture_output=True)

dead = syms()["err_syntax"]
FUNCTIONS = set(re.findall(r'db\s+\d+,"([^"]+)",2,\w+,\w+',   # the keywords with a two-byte ($FF) token
                           io.open(os.path.join(ROOT, "basic", "kwtable.inc"), encoding="utf-8").read()))
print("knife: statement handlers -> err_syntax $%04X; a row still SUPPORTED is BLIND\n" % dead)
for kw, row, tok in TARGETS:
    before = knife_guard.hashes()
    if FNMODE:
        # 🔴 A TOKEN-FREE SUBJECT DECLINES EVERY TOKEN-KEYED SHAPE BY CONSTRUCTION
        # rather than by each one happening to miss: `tok is None` cannot be
        # compared against a ROM byte, and a shape that quietly treated None as 0
        # would cut whatever happens to hold a zero operand.
        res = None
        why = []
        if tok is not None:
            func = kw in FUNCTIONS
            for shape in (lambda: plant_optab(tok, func),
                          lambda: plant_logtab(tok), lambda: plant_fn(tok, kw)):
                res, no = shape()
                if res is not None:
                    break
                why.append(no)
        else:
            why.append("no token")
        if res is None:                      # last: a keyword found by its suffix (SUFFIX_CUTS)
            res, no = plant_suffix(kw)
            if res is None:
                print("  %-8s row %-10s %s" % (kw, row, " / ".join(why + [no]))); continue
        off, orig = res
    else:
        off, orig = plant(tok, dead)
    try:
        install(before)
        v = run_row(row)
    finally:
        rom = bytearray(io.open(ROM, "rb").read())
        # len(orig): a cut is one byte or two.
        before_len = len(rom)
        rom[off:off + len(orig)] = orig
        assert len(rom) == before_len, "restore changed the ROM length"
        io.open(ROM, "wb").write(bytes(rom))
        install()
    record(kw, row, v, "fn" if FNMODE else "stmt")
    if v in NO_READING:
        _no_reading.append(kw)
    flag = ("⚠️ NO-READING (not proof)" if v in NO_READING
            else "LOAD-BEARING" if v != "SUPPORTED"
            else "WEAK (already excluded)" if WEAK.get(row) else "🔴 BLIND")
    print("  %-8s row %-10s knifed -> %-12s %s" % (kw, row, v, flag))
    sys.stdout.flush()

if _no_reading:
    print("\nknife: %d cut(s) produced NO READING -- they prove nothing and are NOT "
          "recorded as connected: %s" % (len(_no_reading), " ".join(_no_reading)))
    sys.exit(3)
