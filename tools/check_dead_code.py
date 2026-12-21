#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Standing gate: transitive dead-code sweep, both builds.

docs/spec-deadcode-gate.md; background in docs/rom-region-structure-review.md.

Why a tool: pasmo's `Var x is never used` is per-symbol, so it cannot see a
routine that is referenced only from code that is itself dead (`var_find`,
reached only from the callerless `var_get_key`/`var_set_key`; `div_zero`,
reached only from the callerless `div_de_bc`/`mod_de_bc`).

The model: every label owns a linear span, from its line to the line before the
next label in the same file. A span is live if it is a seed, is mentioned by a
live span, or is entered by fallthrough from a live span whose last code line is
not an unconditional terminator. Iterate to a fixed point; what is still dead is
unreachable ROM.

    python3 tools/check_dead_code.py build/basic-reloc.sym build/sub.sym
    python3 tools/check_dead_code.py --report build/basic-reloc.sym build/sub.sym
    python3 tools/check_dead_code.py --why NAME build/basic-reloc.sym build/sub.sym build/disk.sym

`--why NAME` prints, for each build that has the label, the chain that holds it
live: the seed and where the seed came from, then each span with the kind of
edge taken (mention, fallthrough, include, rst). It reads the sweep's own seeds
and edges and changes no result. A label the sweep reports dead prints "not live".

The fixes below are the tool's actual content; the fixed-point loop is the easy
part. Each corresponds to a confidently wrong row the sweep produced.

  (1) Terminator test. Uses check_tenant_closure.py's `_is_terminator`, which
      honours the condition field. A naive `^(ret|jp|jr)` matches `jp nc,x` and
      `ret nz` and so falsely kills fallthrough-entered routines (it reported
      `ei_set` and `spr_set` dead; both are live).

  (2) Prologue spans. Lines before a file's first label belong to no span, so
      references made there are invisible (an included body can open with a
      `jr z,<label>` above its first label). Each file gets a synthetic
      always-live prologue span, and an `include` edge points at the included
      file's prologue.

  (3) Data references. The closure follows every identifier a span mentions, not
      just call/jp/jr/djnz targets: a hook handler installed by `ld hl,<label>`
      and called by the BIOS is live, and a call-graph-only walk never reaches it.

  (4) "Dead" is per build. Each build is walked separately with its own include
      closure and seeds. A routine defined in a shared body and
      called only from a file that only sub/save.asm included was dead in main
      and live in sub, so deleting it broke the build. The fix for that shape is
      `IF SUB_BUILD`, not deletion.

  (5) A comment is not a reference, so it may not be a seed. The main seed set
      is scraped out of sub/ and tools/ by their code column only: a scrape that
      reads prose makes a main span invisible to this gate whenever its label's
      name appears in a comment over there (a comment documenting the removal of
      `parse_close_run`'s head from the sub copy hid the same dead head in
      main). The class measured 24 B (`str_heap_alloc`, `sha_oom`,
      `ex_mid_stmt`, all page-0 LOW). `_code_column()` does the stripping: `;`
      tails go for .asm/.inc, `#` comments and docstrings go for .py, and string
      literals stay, because a tool naming a symbol it looks up in the .sym file
      does so in a string and that is a reference. _selftest_code_column() runs
      on every invocation because a stripper that silently stops stripping
      restores the blindness.

  (6) A name is not a route: sub/ code may not seed the main build. A name
      referenced in sub/ code usually resolves sub-locally (sub/fatprim.asm's
      `call fat_read_fat_sector` reaches basic/fat-prim-body.inc's own copy;
      sub/format.asm defines its own write_sector), so seeding the main label of
      that name keeps dead main spans alive. The shape that creates these is an
      eviction: moving a caller into the sub-ROM leaves its main-side shim
      standing, and the moved body's own `call` reads as the reason to keep it.
      The fix is the real surface, not a narrower scrape:
      sub/basic-resident-abi.inc, generated from build/basic-reloc.sym, is the
      only file in the tree that imports a main address; anything else a sub
      file names resolves sub-locally or the sub build does not assemble.
      _assert_sub_resolves_locally() is the standing control on that claim.
      Measured: 60 main labels named in sub/ code, 60 resolvable, 0 escapes.
      Fix (5) still matters, for tools/, which still seeds.

  (7) An empty prologue cannot fall through. Fix (2)'s always-live prologue span
      also carried a fallthrough edge into the file's first label, and 42 of 49
      main prologues (53 of 66 sub) are comments only, so those first labels were
      live by construction. Only prologue spans are skipped: "an empty span
      cannot fall through" is false in general, because a bare label directly
      above another label is an alternate entry point whose fallthrough is the
      routine (cutting those too reported 1227 spans / 27727 B dead in a 22510 B
      ROM, measured). A prologue that emits code still falls through
      (an included body can open with a `jr z,<label>` above its first label).

  (19) A label after a pin pad is a pinned entry, also when the pad sits under
      `IF BASICINT_PINS ... ENDIF` (see pad_pinned()).

  (21) The tail of an `IF ... ENDIF` is decided by its arms (see _last_code()).
      An include whose whole body is a conditional used to read as a span that
      falls through, which kept the next label live in a build where the body is
      absent. A callerless routine below such an include stayed in the ROM for
      that reason; `--why` is how that kind of chain is read.

  (12) A callee whose only caller is in another ROM. The disk ROM calls back into
      main BASIC across slots, so a main routine can be live with zero main-side
      callers. The model is disk_abi_seeds(), which reads the generated disk
      import and checks it against tools/gen_resident_abi.py's declared profile,
      so the generator, the file and the label set must all agree or the gate
      fails. The tools/ intersection arm is not the model. A callee that exists
      purely for the disk ROM has no main-side caller; the symbols already in the
      import were masked because they have main-side callers too
      (docs/archive/disk/spec-diskbasic-hook-rearchitecture.md §4 phase 0a).

Seeds: the choice matters more than the algorithm.

  main: `init` (the cartridge header's entry point), the resident-ABI import
  (fix 6), and every label named in the code column of tools/ (a tool naming a
  symbol it looks up in the .sym file is an external reference; prose does not
  seed, fix 5). Not sub/ (fix 6), and not tests/ or probes/: a test naming a
  routine is not a reason to keep ROM bytes, and seeding on them hides the whole
  vars.asm block because the ported tests still name it. That one choice is the
  difference between 16 dead spans and 4.
  Also the disk ROM's resident-ABI import (fix 12): `disk.rom` is a page-1 ROM in
  another slot, and a main routine that exists only to be called back from there
  has no main-side caller. It is seeded from the same generated import the
  assembler consumes, with the name list taken from tools/gen_resident_abi.py's
  own profile, so a rename fails loudly in three places.

  sub: the page-0 and page-1 entry-table tenants, plus all prologues. This set
  is closed and complete: the main ROM reaches sub code only through
  SUBROM_ENTRY_BASE_P0/_P1 + 3*index, so the two tables are the whole external
  surface.

`init`, the sub entry-table tenants and both resident-ABI imports are each
asserted to resolve to a real label, so a rename fails loudly instead of
shrinking the seed set. The tools/ arm is not: it is an intersection with the
label set, so a main routine renamed out from under a tools/ lookup drops out of
the seeds quietly. The arm over-seeds by construction, so the failure direction
is a missed finding, not a false one; it is not fixed because the fix is a
per-tool lookup model, not a stricter regex.
"""
from __future__ import annotations
import ast
import collections
import glob
import io
import os
import re
import sys
import tokenize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "probes", "lib"))
import probe_tmp                       # noqa: E402,F401 -- one temp root
import importlib.util

_spec = importlib.util.spec_from_file_location(
    "ctc", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "check_tenant_closure.py"))
ctc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ctc)

ALLOWFILE = os.path.join("tools", "deadcode-allow.txt")
# the generated resident-ABI import is the main build's external surface (fix 6)
RESIDENT_ABI = os.path.join("sub", "basic-resident-abi.inc")
DISK_ABI = os.path.join("disk", "basic-resident-abi.inc")
DISK_ABI_FLOOR = 2       # REQUIRED_DISK_CODE is 3; a floor an edit cannot cross
ABI_EQU = re.compile(r'^\s*([A-Za-z_]\w*)\s+equ\b', re.IGNORECASE)
ABI_FLOOR = 8            # REQUIRED is 12; a floor an edit cannot quietly cross
IDENT = re.compile(r'[A-Za-z_]\w*')
INCLUDE = re.compile(r'^\s*include\s+"([^"]+)"', re.IGNORECASE)
PROLOGUE = "@prologue:"
PAGE1 = 0x4000


def _resolve(arg, build):
    """Mirror each build's include search: the sub build assembles with `-I sub`,
    so a bare name resolves under sub/; an explicit path is repo-root relative."""
    if '/' in arg:
        return arg
    return os.path.join('sub', arg) if build == 'sub' else arg


MAIN_TOP = "cbios/src/main_msx1_eu_basic.asm"

class Spans:
    """The span model for one build."""

    def __init__(self, top, build, only=None):
        self.build = build
        self.nodes = {}          # name -> code lines
        self.owner = {}          # name -> defining file
        self.seq = {}            # file -> ordered span names (prologue first)
        self.first_label = {}    # file -> its first label
        walked = [f for f in ctc.collect_sources(top) if os.path.exists(f)]
        files = [f for f in walked if only is None or f.startswith(only)]
        # identifiers the rest of the assembly (C-BIOS's own source, in the merged main ROM) names
        self.outside_refs = set()
        for f in walked:
            if f not in files:
                for ln in open(f):
                    self.outside_refs.update(re.findall(r"[A-Za-z_]\w*", ln.split(';', 1)[0]))
        if not files:
            sys.exit(f"FAIL: {top} pulled in no readable sources")
        self.files = files
        for f in files:
            code = [ln.split(';', 1)[0] for ln in open(f)]
            idx = [i for i, c in enumerate(code) if ctc._LBL.match(c)]
            # (2) prologue span: lines before the first label belong to no
            # routine, but references made there are real.
            pro = PROLOGUE + f
            self.nodes[pro] = code[:idx[0]] if idx else code
            order = [pro]
            if idx:
                self.first_label[f] = ctc._LBL.match(code[idx[0]]).group(1)
            for k, i in enumerate(idx):
                end = idx[k + 1] if k + 1 < len(idx) else len(code)
                name = ctc._LBL.match(code[i]).group(1)
                if name not in self.nodes:       # first definition wins
                    self.nodes[name] = code[i:end]
                    self.owner[name] = f
                order.append(name)
            self.seq[f] = order
        self.edge_kind = {}      # (from, to) -> kind of the first edge recorded
        self.edges = self._edges()

    # (8) An `include` is not an instruction, and neither is any directive.
    # The walk returns the last source line, so a span ending on `include "f"`
    # was handed that directive, `_is_terminator` said no, and the result was a
    # fallthrough edge that does not exist: it makes the next label reachable and
    # hides dead code (16 B, docs/spec-endifwalk.md: `skip_to_eol`/`ste_done`
    # behind `include "basic/tokskip-body.inc"`, whose real last instruction is
    # the unconditional `jr tsk_data`, and `fat_delete`).
    # Only `include` is resolved here, by scope decision. Over both builds 68
    # span pairs end on a directive (endif 32, if 22, include 13, else 1), but
    # deciding an `IF/ELSE/ENDIF` needs every arm to terminate, and 20 of those
    # conditionals open in a previous span where a per-span walk cannot see them.
    # Resolving includes is unambiguous; the rest needs file-level context and
    # stays open in TODO.md.
    _INC = re.compile(r'^include\s+"([^"]+)"', re.I)

    # (17) A label and its instruction on one line (`k_5C11: ret`) is read as the
    # instruction: with the label left on, `_is_terminator` saw `k_5C11:` and the
    # span fell through into the next label, which stayed live.
    # (18) A pin pad (`ds $XXXX - $`) emits only filler: the span ends on the
    # instruction before it. Read as the last line, it made every routine that
    # ends in `ret` before a pad fall through into the pinned entry after it.
    _PIN = re.compile(r'^ds\s+\$[0-9A-Fa-f]{4}\s*-\s*\$', re.I)

    # (21) A span's tail that is `ENDIF` is decided by its arms. `IF x ... ENDIF`
    # ends in the last line of the body when the condition holds and in what
    # precedes the `IF` when it does not (or in the `ELSE` arm), and the sweep
    # does not evaluate conditions, so the span falls through if ANY of those
    # paths does. Read as an instruction, `endif` always fell through: a span
    # whose last include is a body wrapped in `IF SUB_BUILD ... ENDIF` kept the
    # next label live in a build where the body is absent
    # (`fatprim_bounce`, then the callerless `fat_io_append` below it).
    # An include is expanded in place first, so the `IF` it opens is seen
    # together with the lines before it. An `IF` that opens in an earlier span
    # cannot be seen from here; that tail keeps its edge, the safe direction.
    _IF = re.compile(r'^(if|ifdef|ifndef)\b', re.I)
    _ELSE = re.compile(r'^else\b', re.I)
    _ENDIF = re.compile(r'^endif\b', re.I)

    @staticmethod
    def _conditional_tail(lines, end, _depth):
        """The last code line of the `IF ... ENDIF` whose ENDIF is lines[end]:
        a line that does not terminate if any path out of it falls through,
        else a terminator. None if the opening `IF` is not in `lines`."""
        depth, else_at = 0, None
        for k in range(end - 1, -1, -1):
            t = lines[k].strip()
            if Spans._ENDIF.match(t):
                depth += 1
            elif Spans._IF.match(t):
                if depth == 0:
                    before = lines[:k]
                    arms = ([lines[k + 1:else_at], lines[else_at + 1:end]]
                            if else_at is not None else [lines[k + 1:end], []])
                    tails = [Spans._last_code(before + arm, _depth + 1)
                             for arm in arms]
                    for t_ in tails:
                        if not ctc._is_terminator(t_):
                            return t_ or t
                    return tails[0]
                depth -= 1
            elif depth == 0 and Spans._ELSE.match(t) and else_at is None:
                else_at = k
        return None

    @staticmethod
    def _last_code(lines, _depth=0):
        pad = ""
        for i in range(len(lines) - 1, -1, -1):
            t = lines[i].strip()
            if not t or re.match(r'^\w+:$', t):
                continue
            t = re.sub(r'^[A-Za-z_]\w*:\s*', '', t)
            if Spans._PIN.match(t):
                pad = pad or t
                continue
            if Spans._ENDIF.match(t) and _depth < 6:
                got = Spans._conditional_tail(lines, i, _depth)
                return t if got is None else got
            m = Spans._INC.match(t)
            if m and _depth < 6:
                for cand in (m.group(1), os.path.join('basic', m.group(1)),
                             os.path.join('sub', m.group(1))):
                    if os.path.exists(cand):
                        inner = [ln.split(';', 1)[0] for ln in open(cand)]
                        if Spans._last_code(inner, _depth + 1):
                            # expanded in place: an `IF` wrapped round the whole
                            # body is decided with the lines before the include
                            return Spans._last_code(lines[:i] + inner, _depth + 1)
                return t                  # unresolvable -> unchanged, edge kept
            return t
        return pad

    # (9) A padding span emits no instructions, so it cannot be unreachable code.
    # Region markers (`__MEAS_SUB_P1_END:` then `ds $8000 - $, $FF`) are read from
    # the sym file by check_sub_walls.py; nothing jumps to them, by design. They
    # stayed out of the dead set only through an incoming fallthrough edge, which
    # fix (8) removed. Deliberately narrow: the span's only code line must be a
    # `ds`. A `db` table is data a reference can go missing from, and stays
    # reportable.
    _DATA = re.compile(r'^(db|dw|ds|defb|defw|defs|equ|org|if|ifdef|ifndef|else|'
                       r'endif|macro|endm|end)\b', re.I)
    _LBLEQU = re.compile(r'^[A-Za-z_]\w*\s+equ\b', re.I)

    @staticmethod
    def _data_only(lines):
        """Only data/directives, no executable instruction. EMPTY is NOT data-only."""
        seen = False
        for c in lines:
            t = c.strip()
            if not t or re.match(r'^[A-Za-z_]\w*:$', t):
                continue
            t2 = re.sub(r'^[A-Za-z_]\w*:\s*', '', t)
            if not t2:
                continue
            seen = True
            if not (Spans._DATA.match(t2) or Spans._LBLEQU.match(t2)
                    or Spans._DATA.match(t)):
                return False
        return seen

    @staticmethod
    def _names(lines, label):
        pat = re.compile(r'\b%s\b' % re.escape(label))
        return any(pat.search(l) for l in lines)

    @staticmethod
    def _padding_only(lines):
        code = [c.strip() for c in lines
                if c.strip() and not re.match(r'^\w+:$', c.strip())]
        return bool(code) and all(re.match(r'^ds\b', c, re.I) for c in code)

    def _edges(self):
        edges = collections.defaultdict(set)
        kinds = self.edge_kind

        def link(a, b, kind):
            # the kind only feeds --why; the edge set is what the sweep walks
            edges[a].add(b)
            kinds.setdefault((a, b), kind)
        # (20) An empty label that ends a measured run (`ld bc, x_end - x`) marks an end,
        # not an entry: nothing runs into the code after it through it. It kept
        # hk_format live behind basent_tramp_end, after `jp (hl)`.
        ends = set()
        for lines in self.nodes.values():
            for line in lines:
                for m in re.finditer(r'\b([A-Za-z_]\w*)\s*-\s*([A-Za-z_]\w*)\b', line):
                    if m.group(1) in self.nodes and m.group(2) in self.nodes:
                        ends.add(m.group(1))
        # fallthrough, within a file, gated on (1) the condition-aware terminator
        for order in self.seq.values():
            for a, b in zip(order, order[1:]):
                last = self._last_code(self.nodes.get(a, []))
                # (7) A prologue that emits nothing cannot fall through. Fix (2)
                # makes every prologue always-live, but the same span also carried
                # a fallthrough edge into the file's first label, and most
                # prologues are comments only, so those first labels were live no
                # matter what. Only a PROLOGUE is skipped, never another empty
                # span: a bare label above another label is an alternate entry
                # point and its "fallthrough" is the routine (cutting those too
                # reported 1227 spans / 27727 B dead in a 22510 B ROM, measured).
                if a.startswith(PROLOGUE) and not last:
                    continue
                if a in ends and not last:
                    continue
                # (11) A span that emits only data cannot fall through: nothing
                # runs off the end of a string table (`err_io: db "load",...` was
                # conferring liveness on `do_cload` by source adjacency;
                # docs/spec-deadcode-gate.md §12.5). Measured: main 26 edges cut -> 0 findings,
                # sub 37 -> 3, all three the address-arithmetic class (fix 10
                # seeds two; the third pair was genuinely dead).
                # An empty span is not data-only (§12.1): cutting those too
                # reported 1195 spans / 28820 B dead in a 22510 B ROM, since an
                # empty span is an alternate entry point whose "fallthrough" is
                # the routine.
                # A target the span names keeps its edge: a fallthrough edge and a
                # reference edge to the same label are one entry in this dict, so
                # discarding one discards both. `stmt_table` holds `dw ex_sep` and
                # is followed by `ex_sep`; `em_ill_direct`/`em_table` is the same
                # shape.
                if (self._data_only(self.nodes.get(a, []))
                        and not self._names(self.nodes.get(a, []), b)):
                    continue
                if not ctc._is_terminator(last):
                    link(a, b, 'fallthrough')
        for name, lines in self.nodes.items():
            for line in lines:
                m = INCLUDE.match(line)
                if m:
                    tgt = _resolve(m.group(1), self.build)
                    if PROLOGUE + tgt in self.nodes:
                        link(name, PROLOGUE + tgt, 'include')
                    elif tgt in self.first_label:
                        link(name, self.first_label[tgt], 'include')
                # (3) every identifier, not just transfer targets: catches
                # `ld hl,label`, `dw label`, `equ label`, table bodies.
                for t in IDENT.finditer(line):
                    if t.group(0) in self.nodes:
                        link(name, t.group(0), 'mention')
                # (13) An `rst` is a call: main's RST 10h/18h vectors are its own
                # `chrgtr`/`outdo` (basic/island-0160.asm), which no identifier names
                # at a call site. Without this edge `outdo` read as live only
                # through a tools/ mention, which the standing control refuses.
                r = ctc._RST.match(line)
                if r:
                    tgt = ctc.rst_target(r.group(1))
                    if tgt in self.nodes:
                        link(name, tgt, 'rst')
        return edges

    def dead(self, seeds, parent=None):
        """Dead spans and the live set. `parent`, if given, is filled with
        name -> None for a seed, else the span that first reached it."""
        live, stack = set(), collections.deque((n, None) for n in seeds)
        while stack:
            n, via = stack.popleft()      # breadth first: --why gets short chains
            if n in live or n not in self.nodes:
                continue
            live.add(n)
            if parent is not None:
                parent[n] = via
            stack.extend((t, n) for t in self.edges.get(n, ()))
        return [n for n in self.nodes
                if n not in live and not n.startswith(PROLOGUE)], live

    def why(self, name, seeds, seed_src):
        """Lines saying how `name` is held live: the seed, then each hop with
        the kind of edge taken. A single line if it is not live."""
        if name not in self.nodes:
            return [f"{name}: not a label in this build"]
        parent = {}
        self.dead(seeds, parent)
        if name not in parent:
            return [f"{name}: not live (the sweep reports it dead)"]
        chain, n = [], name
        while n is not None:
            chain.append(n)
            n = parent[n]
        chain.reverse()
        out = [f"{chain[0]}: seed ({seed_src.get(chain[0], 'seed')})"]
        for a, b in zip(chain, chain[1:]):
            out.append(f"  -> {b}  [{self.edge_kind.get((a, b), 'edge')} from {a}; "
                       f"{self.owner.get(b, '?')}]")
        return out

    def size(self, name, syms):
        """Bytes from this span's label to the next label in the same file."""
        f = self.owner.get(name)
        if f is None or name not in syms:
            return None
        order = self.seq[f]
        i = order.index(name)
        if i + 1 >= len(order):
            return None
        nxt = syms.get(order[i + 1])
        a = syms[name]
        return nxt - a if (nxt is not None and nxt > a) else None


def _py_code_column(txt, path):
    """A .py file with `#` comments and docstrings removed, everything else kept.

    Tokenised rather than regexed, because a `#` inside a string literal is not a
    comment and a `'label'` argument to a symbol lookup is a reference.
    Docstrings go too: a triple-quoted module header is prose, and this tool's
    own docstring names a dozen labels in both builds.

    A .py under tools/ that does not parse fails loudly: falling back to the raw
    text would restore fix (5)'s blindness for that file and say nothing.
    """
    try:
        tree = ast.parse(txt)
    except SyntaxError as e:
        sys.exit(f"FAIL: {path} does not parse ({e}) -- the seed scrape cannot "
                 f"read its code column, and falling back to the raw text would "
                 f"silently restore the comment-seeding blindness of fix (5)")
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef)):
            body = getattr(node, 'body', None)
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                docs.add((body[0].lineno, body[0].col_offset))
    out = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(txt).readline):
            if tok.type == tokenize.COMMENT:
                continue
            if tok.type == tokenize.STRING and tok.start in docs:
                continue
            out.append(tok.string)
    except tokenize.TokenError as e:
        sys.exit(f"FAIL: {path} does not tokenise ({e}) -- see above")
    return "\n".join(out)


def _code_column(path, txt):
    """The code column of one source file: prose out, string literals in (fix 5).
    .asm/.inc use the same `;` split the span model itself uses."""
    if path.endswith('.py'):
        return _py_code_column(txt, path)
    return "\n".join(ln.split(';', 1)[0] for ln in txt.splitlines())


# Vectors for _selftest_code_column(): (path, source, must_contain,
# must_not_contain). Both senses are mandatory and the table is floored: a
# self-test table emptied to [] prints 0/0 and exits 0, so it would be vacuous.
_CC_VECTORS = [
    ("x.asm", "                call    live_one    ; dead_one is gone\n",
     ["live_one"], ["dead_one"]),
    ("x.inc", "; dead_one: the head this slice removed\nlive_one:  ld a,1\n",
     ["live_one"], ["dead_one"]),
    ("x.asm", "                cp      ';'         ; dead_one\n",
     ["cp"], ["dead_one"]),
    ("x.py", "# dead_one is dead\nx = sym['live_one']\n",
     ["live_one"], ["dead_one"]),
    ("x.py", '"""Module prose naming dead_one."""\ny = "live_one"\n',
     ["live_one"], ["dead_one"]),
    ("x.py", 'def f():\n    """Doc naming dead_one."""\n    return "live_one"\n',
     ["live_one"], ["dead_one"]),
    ("x.py", 'z = "a # dead_one is not a comment here"\n',
     ["dead_one"], []),          # a `#` inside a string is not a comment
]


def _selftest_code_column():
    """Calibrate the stripper against known positives and negatives before
    trusting a clean sweep: a stripper that stops stripping reads as `0 dead`."""
    if len(_CC_VECTORS) < 6:
        sys.exit(f"FAIL: _CC_VECTORS has {len(_CC_VECTORS)} rows -- the code-column "
                 f"self-test has been gutted; an empty table proves nothing")
    if not any(v[2] for v in _CC_VECTORS) or not any(v[3] for v in _CC_VECTORS):
        sys.exit("FAIL: _CC_VECTORS needs vectors of BOTH senses -- something the "
                 "stripper must KEEP and something it must REMOVE. A table of one "
                 "sense passes a stripper that strips everything, or nothing.")
    for path, src, keep, drop in _CC_VECTORS:
        names = {m.group(0) for m in IDENT.finditer(_code_column(path, src))}
        for k in keep:
            if k not in names:
                sys.exit(f"FAIL: code-column self-test: {path} {src!r} dropped "
                         f"{k!r}, which is a REFERENCE -- the seed set would shrink "
                         f"and live code would be reported dead")
        for d in drop:
            if d in names:
                sys.exit(f"FAIL: code-column self-test: {path} {src!r} kept {d!r}, "
                         f"which is PROSE -- fix (5) has regressed and this sweep "
                         f"is blind to every span a comment names")


def resident_abi_seeds(spans):
    """The main labels the SUB build may legitimately reach (fix 6).

    sub/basic-resident-abi.inc is generated (tools/gen_resident_abi.py) from
    build/basic-reloc.sym and is the only file in the tree that imports a main
    address. Everything else a sub file names resolves sub-locally or the sub
    build does not assemble, so this list is the whole surface, not a proxy for
    it; _assert_sub_resolves_locally() is the standing control on that claim.

    Floored: an import list silently emptied would shrink the seed set to `init`
    and report live code as dead, and one silently ignored would restore the
    over-seeding this fix removes. Every name is asserted to be a real main
    label, so a renamed resident routine fails here instead of dropping out.
    """
    if not os.path.exists(RESIDENT_ABI):
        sys.exit(f"FAIL: {RESIDENT_ABI} is missing -- it is GENERATED into the "
                 f"build (tools/gen_resident_abi.py) and is the main build's "
                 f"external seed surface; without it this sweep cannot say what "
                 f"the sub-ROM may reach")
    names = []
    for ln in open(RESIDENT_ABI):
        m = ABI_EQU.match(ln.split(';', 1)[0])
        if m:
            # an aliased import (`p0_chrgtr equ ...   ; main's chrgtr`) seeds the
            # main label it names, not its local spelling
            al = re.search(r";\s*main's\s+([A-Za-z_]\w*)", ln)
            names.append(al.group(1) if al else m.group(1))
    if len(names) < ABI_FLOOR:
        sys.exit(f"FAIL: {RESIDENT_ABI} yielded {len(names)} import(s), floor is "
                 f"{ABI_FLOOR} -- the resident-ABI surface is the main build's "
                 f"whole external seed set and it cannot be this small. An empty "
                 f"one would seed only `init` and report live code as dead")
    missing = [n for n in names if n not in spans.nodes]
    if missing:
        sys.exit(f"FAIL: resident-ABI import(s) {missing} do not resolve to a "
                 f"main label -- renamed? A seed that silently stops matching "
                 f"shrinks this sweep's seed set instead of failing")
    return set(names)


def disk_seeds(spans):
    """`disk.rom`'s reachable-from-outside surface, derived not listed.

    Every element is parsed from the source that defines it, so the set cannot
    drift: the hook bodies come from `hook_tab`, not from a copy of it.
    """
    out = {n for n in spans.nodes if n.startswith(PROLOGUE)}
    # the kernel is split into disk/kernel*.asm; the hook table sits in one of them
    txt = ''.join(open(p, errors='replace').read()
                  for p in sorted(glob.glob(os.path.join('disk', 'kernel*.asm'))))
    # the hook table's own rows: `hookrow H_xxx, hk_yyy`
    hooks = set(re.findall(r'^\s*hookrow\s+H_[A-Z0-9_]+\s*,\s*([A-Za-z_][\w]*)',
                           txt, re.M))
    if not hooks:
        sys.exit("FAIL: no `hookrow H_*, hk_*` rows found in disk/kernel*.asm -- the "
                 "hook-table scrape broke, and a disk sweep without the hook "
                 "bodies would report the whole ROM dead")
    out |= {h for h in hooks if h in spans.nodes}
    # pinned kernel contract entries (MSX-DOS calls them by address), the BDOS
    # door, the templates LDIR'd into page-3 RAM, and hook_tab itself: INIT
    # reaches the table through the HL that copying posd_bytes (just in front
    # of it) leaves behind, so no instruction names it
    out |= {n for n in spans.nodes
            if re.match(r'k_[0-9A-F]{4}$', n)
            or n in ('bdos_entry', 'init', 'hook_tab')
            or n.endswith('_tmpl')}
    # (16) The pinned SFIRST / SNEXT entries ($4FB8 / $5006), which the MSX-DOS
    # kernel CALLs by address like the k_* entries but which carry their own
    # names. They must not be live merely because kernel.asm's prologue span
    # falls through the `ds $4FB8` pad into `sfirst`: code placed in that pad
    # gives the file an earlier first label and the spans go dead. Declared and
    # asserted to resolve.
    for _pin in DISK_PIN_ROOTS:
        if _pin not in spans.nodes:
            sys.exit(f"FAIL: disk pin root {_pin!r} is not a disk label -- a "
                     f"rename would silently drop a pinned entry (fix 16)")
    out |= set(DISK_PIN_ROOTS)
    out |= pad_pinned(spans)
    return out


def pad_pinned(spans):
    """(19) Every label right after a pin pad is a pinned entry: the pad exists to put it at that
    address, for a caller outside this ROM (the disk ROM's setdta_cache $5058 and getalloc $505D,
    main's published CHRGTR $4666 and FRMEVL $4C64, none named k_XXXX). With fix 18 nothing falls
    into it."""
    out = set()
    for order in spans.seq.values():
        for a, b in zip(order, order[1:]):
            code = [c.strip() for c in spans.nodes.get(a, []) if c.strip()]
            # a pad under `IF BASICINT_PINS` is closed by an ENDIF: the pad is
            # still the last thing that emits, and the entry after it still pinned
            while code and Spans._ENDIF.match(code[-1]):
                code.pop()
            if code and Spans._PIN.match(re.sub(r'^[A-Za-z_]\w*:\s*', '', code[-1])):
                out.add(b)
    return out


# `conin` ($50E0, the CONIN line-routine entry the MSX-DOS kernel CALLs by
# address) has the same shape as sfirst / snext: it must not be live only because
# the span before it falls through the `ds $50E0` pad. Declared here like them.
DISK_PIN_ROOTS = ('sfirst', 'snext', 'conin')


def disk_abi_seeds(spans):
    """The main labels `disk.rom` may legitimately call back into (fix 12).

    This is the per-tool lookup model the tools/ arm could not substitute for.
    Three things must agree and any disagreement is fatal:

      1. tools/gen_resident_abi.py's declared profile for this file (the code
         half; the RAM half is work-area cells, not labels, and is checked to
         be exactly that);
      2. the generated disk/basic-resident-abi.inc the assembler consumes;
      3. the main build's label set.

    A rename that reaches only one of the three fails here. The tools/ arm
    seeded these names by intersection, so a rename made them silently stop
    being seeds instead of making anything go red.
    """
    sys.path.insert(0, "tools")
    try:
        import gen_resident_abi as gra
    except ImportError as e:                                # pragma: no cover
        sys.exit(f"FAIL: cannot import tools/gen_resident_abi.py ({e}) -- it "
                 f"DECLARES the disk ROM's call-back surface and this seed arm "
                 f"is only as loud as that declaration")
    prof = gra.PROFILES.get(DISK_ABI)
    if prof is None:
        sys.exit(f"FAIL: tools/gen_resident_abi.py has no profile for "
                 f"{DISK_ABI} -- the disk ROM's call-back surface is undeclared, "
                 f"so a main routine callable only from disk.rom would read DEAD")
    # The same alias split the generator does. An import written "local=symbol"
    # is emitted under `local` (disk.rom has its own fat_mount/fat_find, so
    # main's would be imported under another name; no alias is declared today),
    # but it is the symbol half that must resolve to a main label. Comparing the
    # two halves against the wrong side shows drift where there is none.
    def _sym(entry):
        return entry.rpartition("=")[2]

    def _local(entry):
        head, _, tail = entry.rpartition("=")
        return head or tail

    code, ram = {_sym(n) for n in prof.code}, {_sym(n) for n in prof.ram}
    callback = {_sym(n) for n in prof.callback}
    # what the generated file is expected to spell, which is the local half
    spelled = {_local(n) for n in prof.code + prof.ram + prof.callback}
    if len(code) < DISK_ABI_FLOOR:
        sys.exit(f"FAIL: the disk ABI declares {len(code)} code import(s), floor "
                 f"is {DISK_ABI_FLOOR} -- an emptied list would stop seeding the "
                 f"cross-ROM callees and report live code as dead")
    if not os.path.exists(DISK_ABI):
        sys.exit(f"FAIL: {DISK_ABI} is missing -- it is GENERATED into the build "
                 f"and is what disk.rom actually calls")
    infile = {m.group(1) for m in
              (ABI_EQU.match(ln.split(';', 1)[0]) for ln in open(DISK_ABI))
              if m}
    drift = sorted(spelled ^ infile)
    if drift:
        sys.exit(f"FAIL: {DISK_ABI} and tools/gen_resident_abi.py's profile "
                 f"disagree on {drift} -- the generated file is STALE (rebuild) "
                 f"or the profile changed without it. This seed arm reads the "
                 f"declaration, so a drift here is a hole in the seed set")
    missing = sorted(n for n in (code | callback) if n not in spans.nodes)
    if missing:
        sys.exit(f"FAIL: disk-ABI code import(s) {missing} do not resolve to a "
                 f"main label -- renamed? A cross-ROM callee that stops matching "
                 f"drops out of the seed set and its span reads as dead")
    mislabelled = sorted(n for n in ram if n in spans.nodes)
    if mislabelled:
        sys.exit(f"FAIL: disk-ABI RAM import(s) {mislabelled} ARE main labels -- "
                 f"the profile files them as work-area cells (ceiling-exempt, not "
                 f"seeds). One of the two classifications is wrong")
    return code | callback, len(callback)


# fix (14): BASIC labels C-BIOS's own code calls in the merged build (cbios/src/chput.asm)
PATCH_ROOTS = ('ttypos_col',)
# (15) Pinned entries: the labels at tools/pin_plan.py's fixed addresses are
# entered by other people's code (a program that CALLs $73E5 or jumps to $3297
# because the reference has an entry there), so no main label reaches them, and
# none should. They must not be live only because the span before them falls
# through a `ds` pad. Declared roots, asserted to resolve, as C-BIOS's patch
# roots are.
PIN_ROOTS = ('basicint_3297', 'basicint_6cf3', 'basicint_taprd',
             'basicint_tapst', 'basicint_run', 'basicint_73e5', 'makint')


def _assert_disk_resolves_locally(m, abi):
    """The standing control on fix (12), symmetric to the sub one below.

    A main label named in disk/ code that is not in the disk ABI must resolve
    disk-locally, or disk.rom reaches main by a route this sweep does not model.
    The assembler enforces it, and "the assembler owns it" rots when nobody
    re-runs it.
    """
    d = Spans('disk/disk.asm', 'disk')
    local = set(d.nodes)
    for f in d.files:
        for ln in open(f, errors='ignore'):
            e = ABI_EQU.match(ln.split(';', 1)[0])
            if e:
                local.add(e.group(1))
    named = set(m.nodes) & external_names(['disk'])
    escapes = sorted(n for n in named if n not in abi and n not in local)
    if escapes:
        sys.exit(f"FAIL: {escapes} name main label(s) in disk/ CODE and resolve "
                 f"to neither the disk ABI ({DISK_ABI}) nor a disk-local "
                 f"definition. Either disk.rom reaches main by a route this sweep "
                 f"does not model -- add it to tools/gen_resident_abi.py's "
                 f"REQUIRED_DISK_CODE and regenerate -- or the name is a leftover")
    return len(named)


def _assert_sub_resolves_locally(m, s, abi):
    """The standing control on fix (6), and the reason dropping sub/ is safe.

    Fix (6) rests on one claim: a main label named in sub/ code that is not in
    the resident ABI resolves to something sub-local, so it is not a reason to
    keep main bytes. The assembler enforces it (an unresolved symbol does not
    build), but "the assembler owns it" rots when nobody re-runs it, and this
    sweep would go quiet rather than loud if it stopped holding. Measured: 60
    main labels named in sub/ code, 60 resolvable, 0 escapes.
    """
    named = set(m.nodes) & external_names(['sub'])
    local = set(s.nodes)
    for f in s.files:
        for ln in open(f, errors='ignore'):
            e = ABI_EQU.match(ln.split(';', 1)[0])
            if e:
                local.add(e.group(1))
    escapes = sorted(n for n in named if n not in abi and n not in local)
    if escapes:
        sys.exit(f"FAIL: {escapes} name main label(s) in sub/ CODE and resolve "
                 f"to neither the resident ABI ({RESIDENT_ABI}) nor a sub-local "
                 f"definition. Either the sub build reaches main by a route this "
                 f"sweep does not model -- add it to the ABI import and to "
                 f"tools/gen_resident_abi.py's REQUIRED -- or the name is a "
                 f"leftover. Fix (6) assumes this list is EMPTY; it is the one "
                 f"assumption that lets sub/ stop seeding the main build")


def _selftest_last_code():
    """Fixes 17 and 18: what a span's last instruction is read as."""
    for lines, want in ((["k_5C11: ret"], "ret"),
                        (["        ret", "        ds      $5FE5 - $, $00"], "ret"),
                        (["        ld a,1", "        ds $5FE5-$,0"], "ld a,1"),
                        (["        ds      $5FE5 - $, $00"], "ds      $5FE5 - $, $00")):
        got = Spans._last_code(lines)
        if got != want:
            sys.exit(f"FAIL: selftest: _last_code({lines!r}) = {got!r}, want {want!r}")


def _selftest_conditional_tail():
    """Fix 21 (the tail of an `IF ... ENDIF`), the pinned entry under a guarded
    pad, and --why, on a synthetic tree: `a` ends in an include whose whole body
    is `IF SUB_BUILD ... ENDIF`, so in a build without it `a`'s tail is its own
    `ret` and `dead_one`, the label under it, has no entry."""
    import tempfile
    for lines, falls in ((["  ret", "  IF X", "  ld a,1", "  ENDIF"], True),
                         (["  ret", "  IF X", "  ret", "  ENDIF"], False),
                         (["  ld a,1", "  IF X", "  ret", "  ELSE", "  ret", "  ENDIF"], False),
                         (["  ld a,1", "  IF X", "  ret", "  ELSE", "  nop", "  ENDIF"], True),
                         (["  IF X", "  ret", "  ENDIF"], True),
                         (["  ENDIF"], True)):         # opens in an earlier span: edge kept
        got = not ctc._is_terminator(Spans._last_code(lines))
        if got != falls:
            sys.exit(f"FAIL: selftest: IF tail of {lines!r}: falls={got}, want {falls}")
    here = os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        try:
            os.mkdir('basic')
            open('basic/body.inc', 'w').write(
                "  IF SUB_BUILD\nbody_fn:\n  ld a,1\n  ret\n  ENDIF\n")
            open('basic/t.asm', 'w').write(
                "init:\n  call a\n  ret\n"
                "a:\n  ret\n  include \"basic/body.inc\"\n"
                "dead_one:\n  ld a,2\n  ret\n"
                "  IF PINS\n  ds $0100 - $, 0\n  ENDIF\n"
                "pinned:\n  ret\n")
            sp = Spans('basic/t.asm', 'main')
            dead, _ = sp.dead({'init'})
            if 'dead_one' not in dead:
                sys.exit(f"FAIL: selftest: a span under an IF-wrapped include's tail "
                         f"was held live by fallthrough (dead={sorted(dead)})")
            # `a` does not end on the guarded body: `body_fn` is reached from nowhere
            # and `pinned` must be a pin seed, not a fallthrough result
            if 'pinned' not in pad_pinned(sp):
                sys.exit("FAIL: selftest: a label under `IF ... ds pad ... ENDIF` "
                         "is not read as pinned")
            parent = {}
            sp.dead({'init'}, parent)
            lines = sp.why('a', {'init'}, {'init': 'test seed'})
            if lines[0] != "init: seed (test seed)" or "a  [mention from init" not in lines[1]:
                sys.exit(f"FAIL: selftest: --why chain wrong: {lines!r}")
            if "not live" not in sp.why('dead_one', {'init'}, {})[0]:
                sys.exit("FAIL: selftest: --why on a dead span did not say so")
        finally:
            os.chdir(here)


def external_names(roots):
    """Every identifier appearing in the code column of the files under `roots`.

    Over-seeding on prose is not the safe direction: a comment cannot execute,
    and the gate would report a clean tree while unable to see the span at all.
    See fix (5) in this file's header.
    """
    _selftest_code_column()
    _selftest_last_code()
    _selftest_conditional_tail()
    out = set()
    for root in roots:
        for dirpath, _, filenames in os.walk(root):
            for fn in filenames:
                if not fn.endswith(('.asm', '.inc', '.py')):
                    continue
                path = os.path.join(dirpath, fn)
                try:
                    txt = open(path, errors='ignore').read()
                except OSError:
                    continue
                out.update(m.group(0)
                           for m in IDENT.finditer(_code_column(path, txt)))
    return out


def load_allow():
    """`<build> <label> <reason>` per line. A missing reason is a parse error:
    an allowlist entry without a justification is how a gate rots."""
    allow = {}
    if not os.path.exists(ALLOWFILE):
        return allow
    for lineno, raw in enumerate(open(ALLOWFILE), 1):
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        parts = line.split(None, 2)
        if len(parts) < 3 or not parts[2].strip():
            sys.exit(f"FAIL: {ALLOWFILE}:{lineno}: need `<build> <label> <reason>`, "
                     f"got {raw.strip()!r} -- a reason is MANDATORY")
        build, label, reason = parts[0], parts[1], parts[2].strip()
        if build not in ('main', 'sub', 'disk'):
            sys.exit(f"FAIL: {ALLOWFILE}:{lineno}: build must be main|sub|disk, "
                     f"got {build!r}")
        allow[(build, label)] = reason
    return allow


def main(argv):
    report_only = '--report' in argv
    why = None
    if '--why' in argv:
        i = argv.index('--why')
        if i + 1 >= len(argv):
            sys.exit("usage: check_dead_code.py --why NAME <main.sym> <sub.sym> <disk.sym>")
        why = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    args = [a for a in argv if not a.startswith('--')]
    # --blind is an internal falsification switch (spec §6.1 row B): it seeds the
    # closure with every label, which makes the sweep find nothing. The allowlist
    # canary below must then fail, which proves this gate cannot go quietly blind
    # and report a clean sweep forever.
    blind = '--blind' in argv
    if len(args) != 4:
        sys.exit(__doc__.strip().splitlines()[0] +
                 "\nusage: check_dead_code.py [--report] [--why NAME] "
                 "build/basic-reloc.sym build/sub.sym build/disk.sym")
    main_sym, sub_sym = ctc.load_syms(args[1]), ctc.load_syms(args[2])
    disk_sym = ctc.load_syms(args[3])

    builds = {}
    # the merged main ROM's own top, BASIC's files only (C-BIOS's are not this check's subject)
    m = Spans(MAIN_TOP, 'main', only='basic/')
    s = Spans('sub/sub.asm', 'sub')
    d = Spans('disk/disk.asm', 'disk')
    if 'init' not in m.nodes:
        sys.exit("FAIL: seed `init` is not a label in the main build -- renamed?")
    # fix (6): the main build's external surface is the generated resident-ABI
    # import plus whatever tools/ looks up by name, not every identifier under
    # sub/. The sub build is walked first because the standing control below
    # needs it.
    abi = resident_abi_seeds(m)
    _assert_sub_resolves_locally(m, s, abi)
    # fix (12): the disk ROM's call-back surface. Unlike the tools/ arm this is a
    # declaration checked three ways, so it may carry weight. It goes into both
    # seed sets below, which lets the tools/ arm's standing control keep
    # measuring only the tools/ arm.
    dabi, _n_callback = disk_abi_seeds(m)
    _n_disk = _assert_disk_resolves_locally(m, dabi)
    # The `tools/` arm is an intersection, not an assertion. `init`, the sub
    # entry-table tenants and the resident-ABI import all fail loudly if they stop
    # resolving; this arm is `set(m.nodes) & external_names(['tools'])`, so a main
    # routine renamed out from under a tools/ by-name `.sym` lookup silently drops
    # out of the seed set (docs/spec-deadcode-gate.md §11.5).
    #
    # The standing control below makes that silence observable, and it works
    # because of a measured fact: this arm contributed 37 seeds, 23 of them seeded
    # no other way, and removing it entirely changes no finding (dead-with =
    # dead-without = 0). Every name it seeds is already reachable from `init` +
    # the resident ABI + the prologue seeds, so the arm is redundant and both
    # failure directions (a missed finding from over-seeding, a dropped seed from
    # a rename) are empty.
    #
    # So the assertion is not "every tools/ name resolves" (that is the per-tool
    # lookup model this cannot substitute for) but "this arm still carries no
    # weight". When it does, build the real model for the specific names named
    # below; until then the arm is belt-and-braces.
    tools_arm = set(m.nodes) & external_names(['tools'])
    # (14) C-BIOS patch roots: BASIC's `call`s inside C-BIOS's own code
    # (cbios/src/chput.asm), so C-BIOS, not any main
    # label, enters them. Like `init`, a declared root, asserted to resolve.
    for _root in PATCH_ROOTS:
        if _root not in m.nodes:
            sys.exit(f"FAIL: patch root {_root!r} is not a main label -- a rename "
                     f"would silently drop what C-BIOS enters (fix 14)")
    for _root in PIN_ROOTS:
        if _root not in m.nodes:
            sys.exit(f"FAIL: pin root {_root!r} is not a main label -- a rename "
                     f"would silently drop a pinned entry (fix 15)")
    # BASIC labels C-BIOS's own source names (its vector table's `jp iscntc`, CHPUT's
    # `call ttypos_col`): C-BIOS enters them
    abi = abi | set(PATCH_ROOTS) | set(PIN_ROOTS) | (m.outside_refs & set(m.nodes))
    m_seeds = {'init'} | abi | dabi | tools_arm
    m_seeds |= {n for n in m.nodes if n.startswith(PROLOGUE)}
    m_seeds |= pad_pinned(m)
    # where each seed came from, for --why (first listed source wins)
    m_src = {}
    for _kind, _set in (('init: the cartridge entry point', {'init'}),
                        ('resident_abi_seeds / patch roots / pin roots', abi),
                        ('disk_abi_seeds: the disk ROM call-back import', dabi),
                        ('pad_pinned: a pinned entry', pad_pinned(m)),
                        ('prologue: always live', {n for n in m.nodes
                                                   if n.startswith(PROLOGUE)}),
                        ('external_names: named in tools/ code', tools_arm)):
        for _n in _set:
            m_src.setdefault(_n, _kind)
    _without = ({'init'} | abi | dabi | pad_pinned(m)
                | {n for n in m.nodes if n.startswith(PROLOGUE)})
    _d_with, _ = m.dead(m_seeds)
    _d_without, _ = m.dead(_without)
    _carried = sorted(set(_d_without) - set(_d_with))
    if _carried:
        sys.exit(
            "FAIL: the `tools/` seed arm has started CARRYING WEIGHT -- "
            f"{len(_carried)} routine(s) are live ONLY because a tools/ file "
            f"mentions them by name: {_carried[:12]}"
            + (" ..." if len(_carried) > 12 else "")
            + "\n  That arm is an INTERSECTION, so a rename drops it SILENTLY "
              "(D-SEEDHOLE2 §11.5) -- and it was measured contributing NOTHING "
              "on 2026-09-05, which is what made it safe to leave coarse.\n"
              "  Give these names a per-tool lookup model that fails loudly, or "
              "seed them from something that does -- disk_abi_seeds() above is "
              "the worked example (fix 12).")
    print(f"  main: disk import surface {len(dabi)} seed(s) "
          f"({_n_callback} of them page-1 call-backs), {_n_disk} main label(s) "
          f"named in disk/ code, 0 escapes")
    builds['main'] = (m, m_seeds, main_sym)
    srcs = {'main': m_src}

    tenants = ctc.page0_seeds('sub/sub.asm') + ctc.page1_seeds('sub/sub.asm')
    missing = [t for t in tenants if t not in s.nodes]
    if missing:
        sys.exit(f"FAIL: sub entry-table seeds do not resolve to labels: {missing}")
    if len(tenants) < 20:
        sys.exit(f"FAIL: only {len(tenants)} sub tenants parsed from the entry "
                 f"tables -- the table scrape broke, seeds would be vacuous")
    # (10) The entry tables themselves are reached by address arithmetic.
    # `page0_seeds`/`page1_seeds` parse these tables to seed their tenants, but
    # the main ROM dispatches into the tables as `SUBROM_ENTRY_BASE_P1 + 3*index`,
    # which no name-following model can see. Fix (11) makes `sub_p1_table` (72 B)
    # reportable, and it is live. Seeded rather than allowlisted: an allowlist
    # entry claims "dead and kept on purpose", which would be false.
    s_seeds = (set(tenants) | pad_pinned(s) | {n for n in s.nodes if n.startswith(PROLOGUE)}
               | {n for n in ('sub_p0_table', 'sub_p1_table') if n in s.nodes})
    builds['sub'] = (s, s_seeds, sub_sym)
    s_src = {}
    for _kind, _set in (('sub entry-table tenant', set(tenants)),
                        ('pad_pinned: a pinned entry', pad_pinned(s)),
                        ('prologue: always live', {n for n in s.nodes
                                                   if n.startswith(PROLOGUE)}),
                        ('entry table (address arithmetic)',
                         {n for n in ('sub_p0_table', 'sub_p1_table')})):
        for _n in _set:
            s_src.setdefault(_n, _kind)
    srcs['sub'] = s_src

    # --- (13) The third build. `disk.rom` is swept as well as main and sub.
    #
    # The seeds are the whole job and are not main's. Almost nothing in this ROM
    # is reached by a `call` a name-following model can see:
    #   * the ROM header's `jp dskio` / `jp dskchg` / ... block is the file
    #     prologue of init.asm, so the prologue spans carry those six entries;
    #   * every `hk_*` body is reached through a 5-byte CALLF stub this ROM
    #     writes into RAM, from a table of addresses, seeded from `hook_tab`
    #     itself so the set cannot drift from the table;
    #   * the `k_*` kernel contract entries sit at pinned addresses and are
    #     called by MSX-DOS, from another ROM entirely;
    #   * `bdos_entry` is reached through a RAM vector;
    #   * the `*_tmpl` blocks are copied into page-3 RAM by LDIR and executed
    #     there, which is address arithmetic no model can follow.
    # A sweep seeded wrongly reports most of the ROM dead.
    d_seeds = disk_seeds(d)
    builds['disk'] = (d, d_seeds, disk_sym)
    srcs['disk'] = {n: ('prologue: always live' if n.startswith(PROLOGUE)
                        else 'disk_seeds: hook table / kernel entries / templates')
                    for n in d_seeds}

    if why is not None:
        # --why NAME: how each build that has the label holds it live. Reads the
        # same seeds the sweep uses and never changes its result.
        found = False
        for name, (spans, seeds, syms) in builds.items():
            if why in spans.nodes:
                found = True
                print(f"[{name}]")
                for ln in spans.why(why, seeds, srcs[name]):
                    print(ln)
        if not found:
            print(f"{why}: not a label in any build")
        return 0

    allow = load_allow()
    findings, canary_alive = [], []
    for name, (spans, seeds, syms) in builds.items():
        if blind:
            seeds = set(spans.nodes)
        dead, live = spans.dead(seeds)
        pad = [d for d in dead if Spans._padding_only(spans.nodes.get(d, []))]
        if pad:
            # never silent: a skipped finding nobody can see is the shape this
            # whole gate exists to remove.
            print(f"  {name:4s}: {len(pad)} padding-only span(s) not reportable "
                  f"(fix 9): {', '.join(sorted(pad))}")
            dead = [d for d in dead if d not in set(pad)]
        # (14) A label the build never assembled cannot be dead code in it. The
        # span model does not parse `IF DISK_BUILD` / `IF SUB_BUILD`, so a routine
        # excluded by a conditional still has a span and looks unreachable. The
        # symbol table settles it: if the assembler emitted the label it is in
        # the build's `.sym`, otherwise those bytes are not in this ROM
        # (`fat_detach_channel`/`fdet_maybe` are in sub.sym and absent from
        # disk.sym, because the channel-restage block is gated out of the disk
        # build).
        # Never silent: a stale or truncated `.sym` would filter real findings
        # away, so the count and the names are always printed.
        unbuilt = [lbl for lbl in dead if syms.get(lbl) is None]
        if unbuilt:
            print(f"  {name:4s}: {len(unbuilt)} span(s) NOT IN THIS BUILD'S .sym "
                  f"-- excluded by a conditional, not dead: "
                  f"{', '.join(sorted(unbuilt))}")
            dead = [d for d in dead if d not in set(unbuilt)]
        deadset = set(dead)
        for lbl in dead:
            reason = allow.get((name, lbl))
            sz = spans.size(lbl, syms)
            addr = syms.get(lbl)
            row = (name, lbl, spans.owner.get(lbl, '?'), addr, sz, reason)
            if reason is None:
                findings.append(row)
            elif report_only:
                print(f"  allowed  [{name}] {lbl:24s} "
                      f"{spans.owner.get(lbl,'?'):26s} "
                      f"{'' if addr is None else format(addr,'#06x')} "
                      f"{sz if sz else '?'} B  -- {reason}")
        # the allowlist doubles as the vacuity canary: an entry that is no longer
        # detected means it gained a caller (drop the entry) or the sweep went
        # blind (fix the sweep). Either way it must not pass silently.
        for (b, lbl), reason in allow.items():
            if b == name and lbl not in deadset:
                canary_alive.append((b, lbl, lbl in spans.nodes, reason))
        n_dead = len([d for d in dead if (name, d) not in allow])
        print(f"  {name:4s}: {len(spans.nodes)} spans, {len(seeds)} seeds -> "
              f"{n_dead} dead (+{len(dead)-n_dead} allowlisted)")

    ok = True
    # In --report mode nothing fails, so the findings must not be headed "FAIL":
    # a red-looking readout on a zero exit is a misleading signal. `make deadcode`
    # says REPORT; the gate says FAIL.
    tag = "REPORT" if report_only else "FAIL"
    if canary_alive:
        ok = False
        print(f"\n{tag}: allowlisted span(s) are no longer detected as dead. Either "
              "they gained a caller (remove the entry) or THIS SWEEP HAS GONE "
              "BLIND (fix it) -- an allowlist that stops matching is the only "
              "warning you get that the gate is measuring nothing:")
        for b, lbl, exists, reason in canary_alive:
            print(f"  [{b}] {lbl}  (label {'exists' if exists else 'IS GONE'})"
                  f"  -- {reason}")
    if findings:
        ok = False
        print(f"\n{tag}: {len(findings)} unreachable span(s) -- delete them, or if a "
              f"SHARED body .inc makes one live in the OTHER build, gate it with "
              f"`IF SUB_BUILD` (see this file's header, fix 4):")
        tot = collections.Counter()
        for b, lbl, f, addr, sz, _ in sorted(findings,
                                             key=lambda r: (r[0], r[3] or 0)):
            reg = '?' if addr is None else ('LOW/P0' if addr < PAGE1 else 'PAGE1')
            if sz:
                tot[(b, reg)] += sz
            print(f"  [{b}] {lbl:24s} {f:28s} "
                  f"{'' if addr is None else format(addr,'#06x')} {reg:6s} "
                  f"~{sz if sz else '?'} B")
        for (b, reg), n in sorted(tot.items()):
            print(f"    {b} {reg}: {n} B")
    if ok:
        print("OK: no unreachable spans in any of the three builds; every allowlist entry "
              "still verified dead (the sweep is not blind).")
    if report_only:
        if not ok:
            print("  (advisory: `make deadcode` always exits 0. The same sweep runs "
                  "as a HARD gate in `make basic-reloc`, and there it fails.)")
        return 0
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
