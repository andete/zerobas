- [x] **D-ERRLISTS — Sixteen test scripts keep their own list of error messages**
      🎚️ APPARATUS — a message that is not in the list can be read as something else.
      🤖 **AUTONOMOUS** — [errmsg_alphabet.py](../../probes/lib/errmsg_alphabet.py) takes the messages from the ROM's source; of the tests only `basic_probe_kwsweep.py` uses it. The others are in `probes/basic/`: `arylv`, `deffn`, `fldary`, `fldwidth`, `forvar`, `inputary`, `lrvar`, `lvfix`, `lvsites`, `msgexact`, `namspc`, `nxary`, `nxlist`, `readvar`, `strparen`, `tgtspc`. The check that caught a message without a reading was removed on 2026-12-28.
      Left: let such a script use the shared list when it is changed anyway.
      ✅ **CLOSED 2027-01-02**: no work of its own. A script takes the messages from `probes/lib/errmsg_alphabet.py` when it is changed for another reason.
