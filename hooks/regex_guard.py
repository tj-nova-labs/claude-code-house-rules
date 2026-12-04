#!/usr/bin/env python3
"""regex_guard.py - PreToolUse(Bash): warn (once per session) before a grep that can eat the machine.

Incident: a grep with quantifiers on both sides of an alternation, run over a 256 KB file that had a
22,000-character line, used 3.4 GB of memory and froze the whole computer. The curl in front of it
had a timeout; the grep after the pipe did not.

Warns about:
  * quantifiers on both sides of an alternation:  .{0,N}(A|B).{0,N}  or  .*(A|B).*
  * grep/rg after a pipe from curl/wget/cat with no timeout of its own
  * very large bounded repeats such as .{0,500}
It never blocks; it adds advice to the context once per session.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import emit_context, read_input, state_path  # noqa: E402


def warnings(cmd):
    if not re.search(r"\b(grep|egrep|ugrep|rg)\b", cmd) or re.search(r"\btimeout\s|alarm ", cmd):
        return []
    w = []
    if re.search(r"\.\{\d+,\d+\}.*\|.*\.\{\d+,\d+\}|\.\*.*\(.*\|.*\).*\.\*", cmd):
        w.append("quantifiers on both sides of an alternation (.*(A|B).* or .{0,N}(A|B).{0,N}) backtrack "
                 "catastrophically on long lines")
    if re.search(r"(curl|wget|cat)[^|]*\|[^|]*\b(grep|ugrep|rg)\b", cmd):
        w.append("the grep after the pipe has no timeout of its own; curl -m does not cover it")
    if re.search(r"\.\\?\{0,\d{3,}\\?\}", cmd):
        w.append("a very large bounded repeat (.{0,N} with N >= 100) is slow or rejected by some engines")
    return w


def main():
    inp = read_input()
    cmd = (inp.get("tool_input") or {}).get("command") or ""
    w = warnings(cmd)
    if not w:
        return
    sid = inp.get("session_id", "")
    flag = state_path(sid, "regex_warned") if sid else ""
    if flag and os.path.exists(flag):
        return
    if flag:
        open(flag, "w").close()
    emit_context("PreToolUse", "Regex may blow up memory:\n" + "\n".join("  - " + x for x in w) +
                 "\nMeasure first: awk '{if(length($0)>m)m=length($0)}END{print m}' FILE (fold -w 200 lines over "
                 "5000 chars), search fixed strings, and give the search its own limit: `timeout 30 grep ...` "
                 "(macOS: `perl -e 'alarm 30; exec @ARGV' grep ...`).")


if __name__ == "__main__":
    main()
