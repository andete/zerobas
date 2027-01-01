# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: assembles a cartridge of our own.
"""testcart -- a random kind's own cartridge: insert(name, source) -> the Tcl that puts it into slot 2. It is assembled once."""
import os
import subprocess
import threading

import probe_tmp

LOCK, MADE = threading.Lock(), {}


def insert(name, source):
    """The cartridge NAME from its assembler text."""
    with LOCK:
        if name not in MADE:
            text, rom = probe_tmp.tmp(name + ".asm"), probe_tmp.tmp(name + ".rom")
            with open(text, "w") as f:
                f.write(source)
            subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", text, rom], check=True)
            MADE[name] = rom
    return f"cartb {{{MADE[name]}}}\n"
