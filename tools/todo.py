#!/usr/bin/env python3
"""todo.py - a shared inbox for "remember this for later" across many agent sessions.

Any session (or you) appends; nobody gets woken up. The session or person who owns the list reads it
when they next start. Writes are serialised with flock, so parallel sessions never lose an item.
Each item keeps the user's own words, which session filed it, and an optional due date.

  todo.py add "<what to do>" [--say "<the user's exact words>"] [--due 2026-12-30] [--urgent] [--from "<who>"]
  todo.py list [all]          open items (all = including done)
  todo.py show <id>
  todo.py note <id> "<progress>"
  todo.py done <id> "<result and evidence>"

The inbox file is $HOUSE_RULES_HOME/todo.json (default ~/.claude/house-rules/todo.json) or --file PATH.
"""
import datetime
import fcntl
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"))
try:
    from _common import config  # noqa: E402
    DEFAULT = config()["todo_file"]
except Exception:
    DEFAULT = os.path.expanduser("~/.claude/house-rules/todo.json")


def opts(args):
    pos, kv, i = [], {}, 0
    while i < len(args):
        a = args[i]
        if a in ("--say", "--due", "--from", "--file") and i + 1 < len(args):
            kv[a[2:]] = args[i + 1]
            i += 2
        elif a == "--urgent":
            kv["urgent"] = True
            i += 1
        else:
            pos.append(a)
            i += 1
    return pos, kv


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    pos, kv = opts(sys.argv[2:])
    box = os.path.expanduser(kv.get("file") or DEFAULT)
    os.makedirs(os.path.dirname(box), exist_ok=True)
    if not os.path.exists(box):
        with open(box, "w", encoding="utf-8") as f:
            f.write("[]")
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    fd = os.open(box, os.O_RDWR)
    fcntl.flock(fd, fcntl.LOCK_EX)
    try:
        data = b""
        while True:
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                break
            data += chunk
        items = json.loads(data.decode("utf-8") or "[]")

        def save():
            b = json.dumps(items, ensure_ascii=False, indent=1).encode("utf-8")
            os.lseek(fd, 0, 0)
            os.ftruncate(fd, 0)
            os.write(fd, b)

        def find(n):
            for it in items:
                if str(it["id"]) == str(n):
                    return it
            sys.exit("no item %s" % n)

        if cmd == "add":
            if not pos:
                sys.exit('usage: todo.py add "<what>" [--say ...] [--due ...] [--urgent] [--from ...]')
            it = {"id": max([i["id"] for i in items] or [0]) + 1, "what": pos[0], "say": kv.get("say", ""),
                  "due": kv.get("due", ""), "urgent": bool(kv.get("urgent")),
                  "from": kv.get("from") or os.environ.get("CLAUDE_CODE_SESSION_ID", ""), "cwd": os.getcwd(),
                  "added": now, "status": "open", "notes": []}
            items.append(it)
            save()
            print("added #%d" % it["id"])
        elif cmd == "list":
            show = items if pos[:1] == ["all"] else [i for i in items if i["status"] == "open"]
            show = sorted(show, key=lambda i: (not i.get("urgent"), i.get("due") or "9999", i["id"]))
            for i in show:
                print("#%-3d %s%s%s %s" % (i["id"], "[urgent] " if i.get("urgent") else "",
                                           ("due %s " % i["due"]) if i.get("due") else "",
                                           "[done]" if i["status"] == "done" else "", i["what"]))
            print("%d item(s)" % len(show))
        elif cmd == "show":
            print(json.dumps(find(pos[0]), ensure_ascii=False, indent=1))
        elif cmd == "note":
            find(pos[0])["notes"].append({"at": now, "text": pos[1]})
            save()
            print("noted #%s" % pos[0])
        elif cmd == "done":
            it = find(pos[0])
            it["status"], it["done_at"], it["result"] = "done", now, pos[1] if len(pos) > 1 else ""
            save()
            print("done #%s" % pos[0])
        else:
            print(__doc__)
            return 1
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
    return 0


if __name__ == "__main__":
    sys.exit(main())
