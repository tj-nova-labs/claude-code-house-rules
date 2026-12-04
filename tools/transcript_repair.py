#!/usr/bin/env python3
"""transcript_repair.py - unstick a Claude Code session poisoned by an image the API cannot process.

Symptom: after one bad screenshot or image enters a session, every later request fails with
"an image in the conversation could not be processed" (the whole history is re-sent each turn), and an
error card follows every tool call. Deleting the image file does not help: the image lives in the
session transcript (~/.claude/projects/<project>/<session-id>.jsonl).

What it does, per transcript line that contains image data or error details:
  1. image blocks -> a short text placeholder; base64 payloads longer than 200 chars -> ""
  2. text that is only the image-error message -> placeholder
  3. the "errorDetails" field (what the UI renders as an error card) -> removed

Safety:
  * dry run by default; --apply writes, after copying the original to <file>.bak-<timestamp>
  * every rewritten line must parse as JSON or nothing is written
  * the file's mtime is checked before and after; if the session wrote meanwhile, it is skipped
  * --session limits the run to one session id (prefix match); without it every transcript is scanned

Usage:
  transcript_repair.py                       # report affected sessions
  transcript_repair.py --apply --session 1a2b3c4d
  transcript_repair.py --root /path/to/projects
"""
import argparse
import glob
import json
import os
import re
import shutil
import time

PAYLOAD = re.compile(r'"(?:data|base64)"\s*:\s*"[A-Za-z0-9+/]{200,}')
ERR_TEXT = ("could not be processed", "couldn't be processed", "Please try uploading a different image")
PLACEHOLDER = "[image removed by transcript_repair]"


def strip(o):
    n = 0
    if isinstance(o, list):
        out = []
        for x in o:
            if isinstance(x, dict) and x.get("type") == "image":
                out.append({"type": "text", "text": PLACEHOLDER})
                n += 1
            else:
                y, c = strip(x)
                out.append(y)
                n += c
        return out, n
    if isinstance(o, dict):
        d = {}
        for k, v in o.items():
            if k in ("data", "base64") and isinstance(v, str) and len(v) > 200:
                d[k] = ""
                n += 1
            elif k in ("text", "content") and isinstance(v, str) and any(p in v for p in ERR_TEXT) and len(v) < 2000:
                d[k] = "[error message removed]"
                n += 1
            else:
                y, c = strip(v)
                d[k] = y
                n += c
        return d, n
    return o, 0


def repair(path, apply):
    for _ in range(3):
        mt0 = os.path.getmtime(path)
        raw = open(path, encoding="utf-8", errors="replace").read()
        time.sleep(0.15)
        if os.path.getmtime(path) == mt0:
            break
    else:
        return "busy (being written), skipped"
    if not (PAYLOAD.search(raw) or '"errorDetails"' in raw):
        return None
    if not apply:
        return "images %d, errorDetails %d, %.1f MB" % (len(PAYLOAD.findall(raw)), raw.count('"errorDetails"'), len(raw) / 1e6)
    out, changed = [], 0
    for line in raw.split("\n"):  # not splitlines(): it also splits on U+2028 and would cut JSON
        if line and ('"errorDetails"' in line or PAYLOAD.search(line) or '"type":"image"' in line or '"type": "image"' in line):
            try:
                o = json.loads(line)
                o, n = strip(o)
                if isinstance(o, dict) and "errorDetails" in o:
                    del o["errorDetails"]
                    n += 1
                if n:
                    line = json.dumps(o, ensure_ascii=False)
                    changed += n
            except ValueError:
                pass
        out.append(line)
    for l in out:
        if l:
            try:
                json.loads(l)
            except ValueError:
                return "validation failed, nothing written"
    if os.path.getmtime(path) != mt0:
        return "written to during repair, skipped"
    bak = "%s.bak-%s" % (path, time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(path, bak)
    tmp = path + ".repairing"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    os.replace(tmp, path)
    return "repaired %d items, %.1f -> %.1f MB, backup %s" % (changed, os.path.getsize(bak) / 1e6, os.path.getsize(path) / 1e6, bak)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--session", default="")
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(a.root, "*", "*.jsonl")))
    if a.session:
        files = [f for f in files if os.path.basename(f).startswith(a.session)]
    found = 0
    for f in files:
        r = repair(f, a.apply)
        if r:
            found += 1
            print("%s  %s" % (os.path.basename(f)[:13], r))
    if not found:
        print("no affected transcripts")
    elif not a.apply:
        print("dry run; add --apply (and preferably --session <id>) to repair")


if __name__ == "__main__":
    main()
