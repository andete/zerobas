#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Reading our own assembler sources: symbol files, includes, where a routine ends, who calls whom."""
from __future__ import annotations

import os
import re

_SYM = re.compile(r'^(\S+)\s+EQU\s+([0-9A-Fa-f]+)H', re.IGNORECASE)
# A code label; `NAME: equ` (C-BIOS's style for constants and RAM cells) is not one.
LABEL = re.compile(r'^([A-Za-z_]\w*):(?!\s*(?:equ|defl)\b)', re.IGNORECASE)
# call/jp/jr/djnz <optional cc,> <label>   (label = symbolic target, not a number)
_XFER = re.compile(
    r'\b(?:call|jp|jr|djnz)\s+(?:(?:nz|z|nc|c|p|m|pe|po)\s*,\s*)?([A-Za-z_]\w*)')


def load_syms(path):
    syms = {}
    for line in open(path):
        m = _SYM.match(line)
        if m:
            syms[m.group(1)] = int(m.group(2), 16)
    return syms


# An unconditional terminator ends a routine's linear span (no fallthrough
# past it): ret/reti/retn without a condition, jp/jr with an unconditional
# target, and jp (hl/ix/iy).
_COND = ('nz', 'z', 'nc', 'c', 'p', 'm', 'pe', 'po')


def is_terminator(code: str) -> bool:
    s = code.strip().lower()
    if not s:
        return False
    parts = s.split(None, 1)
    op = parts[0]
    rest = parts[1].strip() if len(parts) > 1 else ""
    if op in ('reti', 'retn'):
        return True
    if op == 'ret':
        return rest == ""                     # `ret` uncond; `ret nz` falls through
    if op in ('jp', 'jr'):
        if rest.startswith('(') or op == 'jp' and rest in ('(hl)', '(ix)', '(iy)'):
            return True
        first = rest.split(',', 1)[0].strip()
        return first not in _COND             # `jp X` uncond; `jp nz,X` falls through
    return False


def build_callgraph(files):
    """label -> set(transfer targets) using each routine's linear span: from its
    label through any fallthrough into later labels, up to and including the first
    unconditional terminator. This captures call/jp targets that sit past a
    fallthrough into an internal label. Over-attribution across fallthrough is
    safe (a closure gate must never miss an edge). Fallthrough is tracked within
    a file only (each `include` is scanned separately); edges between routines
    connect by name across the whole file set."""
    graph = {}
    for f in files:
        if not os.path.exists(f):
            continue
        lines = [ln.split(';', 1)[0] for ln in open(f)]
        labels = []  # (line_index, name)
        for i, code in enumerate(lines):
            m = LABEL.match(code)
            if m:
                labels.append((i, m.group(1)))
                graph.setdefault(m.group(1), set())
        for i, name in labels:
            j = i
            while j < len(lines):
                code = lines[j]
                for x in _XFER.finditer(code):
                    graph[name].add(x.group(1))
                r = RST.match(code)
                if r:
                    graph[name].add(rst_target(r.group(1)))
                if j > i and is_terminator(code):
                    break
                j += 1
    return graph


_INCLUDE = re.compile(r'^\s*include\s+"([^"]+)"', re.IGNORECASE)


def _resolve_include(arg, incdir):
    """Mirror the assembler's `-I <incdir>` search: a bare name resolves under
    `incdir`; an explicit path (basic/...) is repo-root relative.

    `incdir` comes from the caller: the disk ROM is built with `-I disk` (Makefile).
    """
    return arg if '/' in arg else os.path.join(incdir, arg)


def collect_sources(top, seen=None, incdir=None):
    """Ordered, de-duplicated list of every source file the assembly at `top`
    pulls in via `include` (recursively). 

    `incdir` is the assembler's `-I` directory; it defaults to the top file's
    own directory: right for disk/disk.asm (`-I disk`) and without effect for
    basic/main.asm, whose includes are all repo-root paths.
    """
    if seen is None:
        seen = []
    if incdir is None:
        incdir = os.path.dirname(top) or '.'
    if top in seen or not os.path.exists(top):
        return seen
    seen.append(top)
    for line in open(top):
        m = _INCLUDE.match(line.split(';', 1)[0])
        if m:
            collect_sources(_resolve_include(m.group(1), incdir), seen, incdir)
    return seen


RST = re.compile(r'^\s*(?:[A-Za-z_]\w*:)?\s*rst\b\s*([^;]*)', re.I)
# our main ROM's own vectors (basic/island-0160.asm): an `rst` is a call, and a walk must follow it
RST_TARGETS = {0x10: "chrgtr", 0x18: "outdo"}


def rst_target(arg: str) -> str:
    """The routine an `rst <arg>` enters: a named main vector, else a
    placeholder no symbol table holds (so the walk records it and moves on)."""
    t = arg.strip().lower()
    try:
        if t.startswith("$"):
            v = int(t[1:], 16)
        elif t.startswith("0x"):
            v = int(t[2:], 16)
        elif t.endswith("h"):
            v = int(t[:-1], 16)
        else:
            v = int(t)
    except ValueError:
        return "__rst_" + t
    return RST_TARGETS.get(v, "__rst_%02x" % v)
