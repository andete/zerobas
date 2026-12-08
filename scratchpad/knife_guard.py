#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Re-export of probes/lib/knife_guard.py for the knife runners here that import it from their own directory.

A new knife imports it from probes/lib (`sys.path.insert(0, <repo>/probes/lib)`, then `import knife_guard`)."""
import importlib.util as _ilu
import os as _os

_path = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "probes", "lib", "knife_guard.py")
_spec = _ilu.spec_from_file_location("_knife_guard_lib", _path)
_mod = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
globals().update({k: v for k, v in vars(_mod).items() if not k.startswith("__")})

if __name__ == "__main__":
    import sys as _sys
    _sys.exit(_mod._selftest())
