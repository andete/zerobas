#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Fetch the pinned zerobas-dos boot disk (tools/zerobas-dos.pin) to build/zerobas-dos-720k.dsk.

zerobas-dos is an open-source MSX-DOS 1 (MSXDOS.SYS and COMMAND.COM). With it the MSX-DOS suites boot a disk that
holds no Microsoft code, so they can run in CI. The zip is downloaded once into build/ and kept; both its SHA-256 and
the image's SHA-1 must match the pin.

    python3 tools/fetch_zerobas_dos.py [out.dsk]
"""
import hashlib
import io
import os
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIN = os.path.join(ROOT, "tools", "zerobas-dos.pin")


def pin() -> dict:
    out = {}
    for line in open(PIN, encoding="utf-8"):
        if line.strip() and not line.startswith("#"):
            k, v = line.split(None, 1)
            out[k] = v.strip()
    return out


def main() -> int:
    p = pin()
    dst = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build", "zerobas-dos-720k.dsk")
    cache = os.path.join(ROOT, "build", os.path.basename(p["url"]))
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    blob = open(cache, "rb").read() if os.path.isfile(cache) else b""
    if hashlib.sha256(blob).hexdigest() != p["zip_sha256"]:
        with urllib.request.urlopen(p["url"], timeout=60) as r:
            blob = r.read()
        got = hashlib.sha256(blob).hexdigest()
        if got != p["zip_sha256"]:
            print(f"zerobas-dos {p['version']}: zip SHA-256 {got}, the pin says {p['zip_sha256']}", file=sys.stderr)
            return 1
        with open(cache, "wb") as fh:
            fh.write(blob)
    dsk = zipfile.ZipFile(io.BytesIO(blob)).read(p["member"])
    got = hashlib.sha1(dsk).hexdigest()
    if got != p["dsk_sha1"]:
        print(f"zerobas-dos {p['version']}: image SHA-1 {got}, the pin says {p['dsk_sha1']}", file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    with open(dst, "wb") as fh:
        fh.write(dsk)
    print(f"zerobas-dos {p['version']}: {dst} (SHA-1 {got})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
