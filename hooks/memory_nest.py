#!/usr/bin/env python3
"""memory_nest.py - keep MEMORY.md inside the part Claude Code actually loads.

Claude Code loads only the first 200 lines or 25 KB of the auto-memory index MEMORY.md, whichever
comes first. Entries past that line are silently invisible. This hook keeps a two-tier index:

  MEMORY.md    tier 1: high-frequency entries + a "## Recently added" section (loaded every session)
  MEMORY-2.md  tier 2: every entry, one line each (not preloaded; recalled by memory_recall.py)

When tier 1 crosses the sink line (default 85% of either limit) the OLDEST entries in the
"Recently added" section (by the mtime of the memory file they link to) move to tier 2, so new
memories stay visible. Entries above that heading are never moved. A backup is written first.

Usage:  memory_nest.py [--apply] [--dir <memory dir>]     (as a Stop hook: memory_nest.py --apply --hook)
"""
import datetime
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import STATE, config, memory_dir, read_input  # noqa: E402

LINK = re.compile(r"\]\(([^)\s]+\.md)\)")


def nlines(s):
    return s.count("\n") + (0 if s.endswith("\n") or not s else 1)


def run(mdir, mc, apply):
    idx, arc = os.path.join(mdir, mc["index"]), os.path.join(mdir, mc["archive"])
    if not os.path.exists(idx):
        return 0, "no %s in %s" % (mc["index"], mdir)
    s0 = open(idx, encoding="utf-8").read()
    b0, l0 = len(s0.encode("utf-8")), nlines(s0)
    report = ["MEMORY.md %dB/%dB (%d%%), %d/%d lines (%d%%)" % (
        b0, mc["hard_bytes"], b0 * 100 // mc["hard_bytes"], l0, mc["hard_lines"], l0 * 100 // mc["hard_lines"])]
    if mc["archive"] not in s0[:800]:
        report.append("warning: the first lines of %s do not point to %s; sessions will not know tier 2 exists"
                      % (mc["index"], mc["archive"]))
    if b0 <= mc["sink_bytes"] and l0 <= mc["sink_lines"]:
        return 0, "\n".join(report + ["under the sink line, nothing to move"])
    if not apply:
        return 1, "\n".join(report + ["over the sink line; run with --apply to move the oldest recent entries"])
    lines = s0.split("\n")
    try:
        start = next(i for i, l in enumerate(lines) if l.strip() == mc["recent_heading"])
    except StopIteration:
        return 1, "\n".join(report + ["no '%s' heading; refusing to guess what may move" % mc["recent_heading"]])

    def age(line):
        m = LINK.search(line)
        try:
            return os.path.getmtime(os.path.join(mdir, m.group(1))) if m else 0
        except OSError:
            return 0

    moved = []
    while len("\n".join(lines).encode("utf-8")) > mc["sink_bytes"] or len(lines) > mc["sink_lines"]:
        cand = [i for i in range(start + 1, len(lines))
                if lines[i].startswith(("- [", "- **")) and LINK.search(lines[i])]
        if not cand:
            break
        moved.append(lines.pop(min(cand, key=lambda i: age(lines[i]))))
    if not moved:
        return 1, "\n".join(report + ["over the limit but nothing movable under '%s'" % mc["recent_heading"]])

    bk = os.path.join(STATE, "memory_backups", datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    os.makedirs(bk, exist_ok=True)
    shutil.copy(idx, bk)
    if os.path.exists(arc):
        shutil.copy(arc, bk)
    s1 = open(arc, encoding="utf-8").read() if os.path.exists(arc) else "# Memory index, tier 2\n"
    have = set(LINK.findall(s1))
    new = [m for m in moved if LINK.search(m).group(1) not in have]
    dropped = len(moved) - len(new)
    if new:
        if "## Moved from tier 1" not in s1:
            s1 = s1.rstrip("\n") + "\n\n## Moved from tier 1\n"
        s1 = s1.rstrip("\n") + "\n" + "\n".join(new) + "\n"
        tmp = arc + ".tmp"
        open(tmp, "w", encoding="utf-8").write(s1)
        os.replace(tmp, arc)
    tmp = idx + ".tmp"
    open(tmp, "w", encoding="utf-8").write("\n".join(lines))
    os.replace(tmp, idx)
    report.append("moved %d oldest recent entries to %s%s; MEMORY.md now %dB, %d lines; backup %s" % (
        len(new), mc["archive"], (" (%d were already there and were only removed from tier 1)" % dropped) if dropped else "",
        os.path.getsize(idx), nlines(open(idx, encoding="utf-8").read()), bk))
    report += ["  moved: " + m[:100] for m in moved]
    return 0, "\n".join(report)


def main():
    args = sys.argv[1:]
    cfg = config()
    hook = "--hook" in args
    inp = read_input() if hook else {}
    mdir = args[args.index("--dir") + 1] if "--dir" in args else memory_dir(inp, cfg)
    if not mdir or not os.path.isdir(mdir):
        if not hook:
            print("memory dir not found (pass --dir)")
        return
    rc, msg = run(mdir, cfg["memory"], "--apply" in args)
    if hook:
        moved = [l for l in msg.split("\n") if l.startswith("moved ")]
        if moved:
            sys.stderr.write("memory_nest: " + moved[0] + "\n")  # shown in verbose / debug mode only
        return
    print(msg)
    sys.exit(rc)


if __name__ == "__main__":
    main()
