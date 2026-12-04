"""Shared helpers for claude-code-house-rules hooks (stdlib only, POSIX)."""
import json
import os
import re
import sys

HOME = os.environ.get("HOUSE_RULES_HOME", os.path.expanduser("~/.claude/house-rules"))
STATE = os.path.join(HOME, "state")

DEFAULTS = {
    "rules_file": os.path.join(HOME, "RULES.md"),
    "rules_max_chars": 8000,
    "override_marker": "HOUSE_RULES_OVERRIDE=",
    "memory": {
        "dir": "",                      # empty = derive from transcript_path (<project>/memory)
        "index": "MEMORY.md",           # tier 1, loaded by Claude Code at startup
        "archive": "MEMORY-2.md",       # tier 2, not preloaded; recalled by topic
        "recent_heading": "## Recently added",
        "sink_bytes": 21000,            # start sinking at ~85% of the 25 KB load limit
        "sink_lines": 170,              # ... and at 85% of the 200-line load limit
        "hard_bytes": 25000,
        "hard_lines": 200,
        "recall_max_lines": 12,
    },
    "language": {"code": "en", "min_ratio": 0.5, "min_units": 30},
    "todo_file": os.path.join(HOME, "todo.json"),
}

# Prompts that are system events, not words typed by the user. Matching keywords on them = noise.
SYSTEM_PROMPT = re.compile(
    r"^\s*(<(task-notification|side-sessions-event|ci-monitor-event|system-reminder|local-command-stdout|"
    r"local-command-stderr|command-name|command-message|bash-input|bash-stdout)\b|\[SYSTEM NOTIFICATION)")


def _merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def config():
    path = os.path.join(HOME, "config.json")
    try:
        with open(path, encoding="utf-8") as f:
            return _merge(DEFAULTS, json.load(f))
    except FileNotFoundError:
        return DEFAULTS
    except Exception as e:  # a broken config must never break the session
        sys.stderr.write("house-rules: config.json unreadable (%s), using defaults\n" % e)
        return DEFAULTS


def read_input():
    raw = sys.stdin.read()
    try:
        return json.loads(raw or "{}")
    except Exception:
        return {}


def expand(p):
    return os.path.expanduser(os.path.expandvars(p)) if p else p


def safe_id(sid):
    return re.sub(r"[^\w.-]", "_", str(sid or "nosession"))[:80]


def state_path(sid, name):
    os.makedirs(STATE, exist_ok=True)
    return os.path.join(STATE, "%s.%s" % (safe_id(sid), name))


def emit_context(event, text):
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text[:9800]}},
                         ensure_ascii=False))


def emit_deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}, ensure_ascii=False))


def emit_block(reason):
    print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))


def memory_dir(inp, cfg):
    d = expand(cfg["memory"].get("dir") or "")
    if d:
        return d
    tp = inp.get("transcript_path") or ""
    return os.path.join(os.path.dirname(expand(tp)), "memory") if tp else ""
