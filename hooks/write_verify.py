#!/usr/bin/env python3
"""write_verify.py - PostToolUse(Bash): check that files the command claimed to write really exist.

Incident: a session reported "6 memory files created" because its own `echo done` printed; none of
them were on disk (`cat > dir/file` into a directory that did not exist fails, and a later echo
still prints). This hook looks at every `> file`, `>> file` and `tee [-a] file` target with an
absolute or ~ path, and tells the model when the file is missing or empty - whatever was echoed.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import emit_context, expand, read_input  # noqa: E402

TARGET = re.compile(r"(?:(?<![0-9&])>>?|\btee(?:\s+-a)?)\s+(['\"]?)(?P<p>(?:/|~)[^\s'\";|&<>)]+)\1")


def targets(cmd):
    # drop heredoc bodies: text inside them is data, not redirections
    cmd = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?.*?\n\1\b", "<<HEREDOC", cmd, flags=re.S)
    out = []
    for m in TARGET.finditer(cmd):
        p = m.group("p")
        if p.startswith("/dev/") or "$" in p or "*" in p:
            continue
        out.append(p)
    return sorted(set(out))


def main():
    inp = read_input()
    if inp.get("tool_name") != "Bash":
        return
    cmd = (inp.get("tool_input") or {}).get("command") or ""
    if (inp.get("tool_input") or {}).get("run_in_background"):
        return
    bad = []
    for p in targets(cmd):
        f = expand(p)
        if not os.path.exists(f):
            bad.append("%s - the command finished but the file does not exist" % p)
        elif os.path.isfile(f) and os.path.getsize(f) == 0:
            bad.append("%s - the file is empty" % p)
    if bad:
        emit_context("PostToolUse", "Write check failed (regardless of what the command printed):\n"
                     + "\n".join("  - " + b for b in bad)
                     + "\nCheck that the directory exists and that the steps were chained with && .")


if __name__ == "__main__":
    main()
