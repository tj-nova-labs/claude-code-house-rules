#!/usr/bin/env python3
"""once.py - wrap any context-injecting hook so each piece of text reaches a session only once.

Usage in settings.json (wrap the original command):
  python3 ~/.claude/house-rules/hooks/once.py para <command...>   dedupe paragraph by paragraph
  python3 ~/.claude/house-rules/hooks/once.py hook <command...>   the whole hook speaks once per session

Rules
  1. UserPromptSubmit events whose prompt is a system event (<task-notification>, <system-reminder>, ...)
     do not run the wrapped hook at all: matching keywords on machine text only produces noise.
  2. Exit code 2 (block) and any non-zero exit pass through untouched. Guards keep guarding.
  3. In JSON output only `additionalContext` is deduplicated; decision / permissionDecision / systemMessage
     pass through as they are.
  4. Plain-text stdout on SessionStart / UserPromptSubmit is deduplicated and re-emitted as JSON.
  5. SessionStart with source=compact or clear resets the record, so the rules are delivered again once
     after the context was summarised. source=resume does not reset (the old injections are in the transcript).
  6. State lives in $HOUSE_RULES_HOME/state/once/<session>.json and is pruned after 7 days.
"""
import fcntl
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import STATE, SYSTEM_PROMPT, safe_id  # noqa: E402

ONCE_DIR = os.path.join(STATE, "once")
BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+\S")
child = None


def _kill_child(signum, _frame):
    if child and child.poll() is None:
        try:
            os.killpg(child.pid, signal.SIGTERM)
        except Exception:
            pass
    sys.exit(128 + signum)


def norm(s):
    return hashlib.sha1(re.sub(r"\s+", "", s).encode("utf-8")).hexdigest()[:16]


def split_blocks(text):
    """Split on blank lines; never split inside a ``` fence."""
    blocks, cur, fence = [], [], False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            fence = not fence
        if not fence and not line.strip():
            if cur:
                blocks.append(cur)
                cur = []
            continue
        cur.append(line)
    if cur:
        blocks.append(cur)
    return blocks


class State:
    def __init__(self, sid):
        os.makedirs(ONCE_DIR, exist_ok=True)
        self.sid = safe_id(sid)
        self.path = os.path.join(ONCE_DIR, self.sid + ".json")
        self.lockf = open(self.path + ".lock", "a+")
        fcntl.flock(self.lockf, fcntl.LOCK_EX)
        try:
            with open(self.path, encoding="utf-8") as f:
                self.d = json.load(f)
        except Exception:
            self.d = {"sent": [], "hooks": [], "reset_at": 0}
        self.sent = set(self.d.get("sent", []))
        self.hooks = set(self.d.get("hooks", []))

    def save(self):
        self.d["sent"], self.d["hooks"] = sorted(self.sent), sorted(self.hooks)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.d, f)
        os.replace(tmp, self.path)
        fcntl.flock(self.lockf, fcntl.LOCK_UN)

    def reset(self):
        # One compaction fires several SessionStart hooks in parallel: reset at most once per 30 s,
        # otherwise they erase what the sibling just recorded.
        if time.time() - float(self.d.get("reset_at", 0)) > 30:
            self.sent, self.hooks = set(), set()
            self.d["reset_at"] = time.time()
            for f in os.listdir(STATE):  # other hooks' per-session "already sent" files
                p = os.path.join(STATE, f)
                if f.startswith(self.sid + ".") and os.path.isfile(p):
                    try:
                        os.remove(p)
                    except OSError:
                        pass


def dedupe(text, st):
    out = []
    for blk in split_blocks(text):
        bullets = [l for l in blk if BULLET.match(l) and len(l.strip()) > 15]
        if bullets and len(bullets) >= len(blk) - 2:
            keep, new = [], 0
            for l in blk:
                if BULLET.match(l) and len(l.strip()) > 15:
                    h = norm(l)
                    if h in st.sent:
                        continue
                    st.sent.add(h)
                    new += 1
                keep.append(l)
            if new:
                out.append("\n".join(keep))
            continue
        h = norm("\n".join(blk))
        if h not in st.sent:
            st.sent.add(h)
            out.append("\n".join(blk))
    return "\n\n".join(out).strip()


def main():
    global child
    if len(sys.argv) < 3 or sys.argv[1] not in ("para", "hook"):
        sys.stderr.write("usage: once.py para|hook <command...>\n")
        sys.exit(0)
    mode, cmd = sys.argv[1], sys.argv[2:]
    raw = sys.stdin.buffer.read()
    try:
        inp = json.loads(raw.decode("utf-8", "replace") or "{}")
    except Exception:
        inp = {}
    event = inp.get("hook_event_name", "")
    sid = str(inp.get("session_id") or "")
    if event == "UserPromptSubmit" and SYSTEM_PROMPT.match(str(inp.get("prompt") or "")):
        sys.exit(0)
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, _kill_child)
    child = subprocess.Popen(cmd if len(cmd) > 1 else ["bash", "-c", cmd[0]], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    out, err = child.communicate(raw)
    rc = child.returncode
    if rc != 0 or not sid:
        sys.stdout.buffer.write(out)
        sys.stderr.buffer.write(err)
        sys.exit(rc if rc in (0, 2) else (0 if rc < 0 else rc))

    text = out.decode("utf-8", "replace").strip()
    obj = plain = None
    if text.startswith("{"):
        try:
            obj = json.loads(text)
        except Exception:
            obj = None
    if obj is None:
        if event not in ("SessionStart", "UserPromptSubmit") or not text:
            sys.stdout.buffer.write(out)
            sys.stderr.buffer.write(err)
            sys.exit(0)
        plain = text
    ctx = plain if plain is not None else ((obj.get("hookSpecificOutput") or {}).get("additionalContext") or "")

    st = State(sid)
    try:
        if event == "SessionStart" and inp.get("source") in ("compact", "clear"):
            st.reset()
        name = os.path.basename(cmd[-1]).split()[0]
        if ctx:
            if mode == "hook":
                if name in st.hooks:
                    ctx = ""
                else:
                    st.hooks.add(name)
                    ctx = dedupe(ctx, st)
            else:
                ctx = dedupe(ctx, st)
    finally:
        st.save()

    if plain is not None:
        if ctx:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": ctx}},
                             ensure_ascii=False))
        sys.exit(0)
    hso = obj.get("hookSpecificOutput")
    if isinstance(hso, dict) and "additionalContext" in hso:
        if ctx:
            hso["additionalContext"] = ctx
        else:
            del hso["additionalContext"]
            if set(hso) <= {"hookEventName"}:
                del obj["hookSpecificOutput"]
    if obj:
        print(json.dumps(obj, ensure_ascii=False))
    sys.stderr.buffer.write(err)
    sys.exit(0)


if __name__ == "__main__":
    try:
        os.makedirs(ONCE_DIR, exist_ok=True)
        now = time.time()
        for f in os.listdir(ONCE_DIR):
            p = os.path.join(ONCE_DIR, f)
            if now - os.path.getmtime(p) > 7 * 86400:
                os.remove(p)
    except Exception:
        pass
    main()
