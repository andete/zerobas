#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""station -- one openMSX that runs many short scripts, each on a machine as it was at power-on (or at its first prompt).

    job = station.start(binary, machine, settings, script, disk, errors, prompt=False)     something with poll(), wait() and pid, like a Popen

Starting openMSX costs 60 ms of processor time, and an MSX's own start 20 more; going back to a saved state costs 2 to 4. The state is saved
before the machine's first instruction ("power") and, when nothing is in the machine that its start could read, at BASIC's first prompt ("prompt").
Between two scripts: the events, breakpoints, watchpoints and global variables of the last one go, the disk is taken out, the state is put back.
In a script `exit` ends the script, not openMSX. omsx_repl uses it for our own machines; ZEROBAS_STATION=0 starts openMSX for each case.

A station waits without using the processor (openMSX is paused). It ends with the script that started it, also when that is killed: a small shell
holds the other end of a pipe and kills openMSX when the pipe closes.
"""
import atexit
import html
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading

import omsx_preflight

START = 240                             # seconds: with many starts at once on a small computer one can take a minute; an openMSX that fails ends by itself
IDLE = max(4, os.cpu_count() or 1)      # stations kept for later; more are ended
GUARD = 'p=$$; (read x </dev/fd/%d; kill -9 $p) </dev/null >/dev/null 2>&1 & exec "$@"'
TCL = r"""
set save_settings_on_exit false
set renderer none
set throttle off
namespace eval station { variable globals {}; variable job 0; variable dir {%(dir)s} }
proc ::station::clean {} {
  foreach line [split [after info] "\n"] {
    if {[regexp {^(after#\d+): (time|realtime|idle) } $line -> id]} { catch { after cancel $id } }
  }
  foreach {list remove} {list_bp remove_bp list_watchpoints remove_watchpoint list_conditions remove_condition} {
    foreach line [split [debug $list] "\n"] { if {$line ne ""} { catch { debug $remove [lindex $line 0] } } }
  }
}
proc ::station::begin {n state disk script} {
  clean
  set ::station::job $n
  foreach v [info globals] { if {![dict exists $::station::globals $v]} { catch { unset ::$v } } }
  loadstate $::station::dir/$state
  clean
  if {$disk ne ""} { diska $disk }
  set ::pause off
  if {[catch { uplevel #0 [list source $script] } e]} { puts stderr $e; exit }
}
# with -control, openMSX shows no `puts`; a `message` arrives as a <log> line
rename puts ::station::puts
proc puts {args} { if {[lindex $args 0] eq "stderr"} { message [lindex $args end] warning } else { uplevel 1 [list ::station::puts {*}$args] } }
# BASIC waits for a key at its prompt: CHGET's hook H.CHGE was called, no key is in the buffer, no program runs, and `Ok` is there
# (a disk ROM's question for the date waits for a key too; omsx_preflight answers it)
proc ::station::prompt {} {
  if {$::__w && [machine_info time] - $::__wt >= 0.1 && ![catch {get_screen} s] && [regexp {(^|\n)\W*Ok\W*(\n|$)} $s]} { savestate $::station::dir/prompt; exit; return }
  after time 0.05 ::station::prompt
}
proc ::station::boot {} {
  debug set_bp 0xFDC2 {} { set ::__w [expr {[debug read_block memory 0xF41C 2] eq "\xff\xff" && [debug read_block memory 0xF3F8 2] eq [debug read_block memory 0xF3FA 2]}]; set ::__wt [machine_info time] }
  set ::__w 0; set ::__wt 0
  after time 1 ::station::prompt
}
rename exit ::station::quit
# (`exit` returns here, so a script may get to a second one: only the first of a job counts)
proc exit {args} {
  ::station::clean
  if {$::station::job < 0} { return }
  catch { diska eject }; set ::pause on
  message "STATION-DONE $::station::job."
  set ::station::job -1
}
set power on
savestate $::station::dir/power
foreach v [info globals] { dict set ::station::globals $v 1 }
%(boot)s
"""


class Station:
    def __init__(self, binary, machine, settings, prompt):
        self.done, self.log, self.job = threading.Event(), [], 0
        self.dir = tempfile.mkdtemp(prefix="station_")
        self.errors = os.path.join(self.dir, "stderr")
        with open(self.dir + "/station.tcl", "w") as f:
            f.write(TCL % {"dir": self.dir, "boot": "station::boot" if prompt else "exit"})
        cmd = [binary, "-machine", machine]
        if settings:
            shutil.copy(settings, self.dir + "/settings.xml")
            cmd += ["-setting", self.dir + "/settings.xml"]
        cmd += ["-command", "set renderer none", "-control", "stdio", "-script", self.dir + "/station.tcl"]
        watch, self.hold = os.pipe()
        with open(self.errors, "wb") as err:
            self.process = subprocess.Popen(["/bin/sh", "-c", GUARD % watch, "station", *omsx_preflight.guarded(cmd)], stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, stderr=err, start_new_session=True, pass_fds=(watch,))
        os.close(watch)
        self.pid = self.process.pid
        threading.Thread(target=self._listen, daemon=True).start()
        self._send("<openmsx-control>")

    def _listen(self):
        for line in self.process.stdout:
            if b"STATION-DONE %d." % self.job in line:
                self.done.set()
            elif b"<log" in line or b'result="nok"' in line:
                self.log.append(html.unescape(re.sub(r"<[^>]*>", "", line.decode(errors="replace"))))
                if b"<log" not in line:         # an error in the station's own code
                    self.done.set()
        self.done.set()                 # openMSX is gone

    def _send(self, text):
        try:
            self.process.stdin.write(text.encode() + b"\n")
            self.process.stdin.flush()
        except OSError:
            pass

    def alive(self):
        return self.process.poll() is None

    def run(self, state, disk, script):
        self.job += 1
        self.done.clear()
        self.log.clear()
        self._send("<command>::station::begin %d %s {%s} {%s}</command>" % (self.job, state, disk or "", script))
        if not self.alive():
            self.done.set()

    def end(self):
        try:
            os.killpg(self.pid, signal.SIGKILL)
        except OSError:
            pass
        self.process.wait()
        for f in (self.process.stdin, self.process.stdout):
            try:
                f.close()
            except OSError:
                pass
        os.close(self.hold)
        shutil.rmtree(self.dir, ignore_errors=True)


_free, _lock = [], threading.Lock()             # [(key, station)], the one used last at the end


@atexit.register
def end_all():
    while _free:
        _free.pop()[1].end()


class Job:
    """one script on a station, with the part of Popen's interface that omsx_repl uses"""

    def __init__(self, key, station, state, disk, script, errors):
        self.key, self.station, self.errors, self.code = key, station, errors, None
        self.pid = station.pid
        self.said = os.path.getsize(station.errors)
        station.run(state, disk, script)

    def poll(self):
        if self.code is None and self.station.done.is_set():
            self._finish()
        return self.code

    def wait(self, timeout=None):
        if self.code is None:
            if not self.station.done.wait(timeout):
                raise subprocess.TimeoutExpired("station", timeout)
            self._finish()
        return self.code

    def _finish(self):
        s = self.station
        with open(s.errors, "rb") as f, open(self.errors, "wb") as g:
            f.seek(self.said)
            g.write(f.read() + "".join(s.log).encode())
        if not s.alive():
            self.code = s.process.returncode or 1
            s.end()
            return
        self.code, old = 0, []
        with _lock:
            _free.append((self.key, s))
            while len(_free) > IDLE:
                old.append(_free.pop(0)[1])
        for x in old:
            x.end()


def start(binary, machine, settings, script, disk, errors, prompt=False):
    key = (binary, machine, prompt)
    with _lock:
        n = next((i for i in range(len(_free) - 1, -1, -1) if _free[i][0] == key), None)
        s = None if n is None else _free.pop(n)[1]
    if s and not s.alive():
        s.end()
        s = None
    if s is None:
        s = Station(binary, machine, settings, prompt)
        if not s.done.wait(START) or not s.alive():
            said = open(s.errors).read() + "".join(s.log)
            s.end()
            raise SystemExit(f"station: {machine} did not start: {said.strip()[-400:]}")
    return Job(key, s, "prompt" if prompt else "power", disk, script, errors)
