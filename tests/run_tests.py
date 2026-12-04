#!/usr/bin/env python3
"""Run every hook against recorded bad cases and good cases, plus the tool tests.

A guard you never test against the real failure it was written for is a guard you only believe in.
Each case in cases.json feeds a hook the exact JSON Claude Code would send and states what must
happen: deny / block / allow (no output) / context~<substring>.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS = os.path.join(ROOT, "hooks")
TOOLS = os.path.join(ROOT, "tools")
HOME = tempfile.mkdtemp(prefix="house-rules-test-")
ENV = dict(os.environ, HOUSE_RULES_HOME=HOME)
shutil.copy(os.path.join(ROOT, "examples", "RULES.md"), os.path.join(HOME, "RULES.md"))
json.dump({"language": {"code": "zh"}}, open(os.path.join(HOME, "config.json"), "w"))
fails = []


def run_hook(name, inp, args=()):
    r = subprocess.run([sys.executable, os.path.join(HOOKS, name)] + list(args), input=json.dumps(inp),
                       capture_output=True, text=True, env=ENV, timeout=30)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def verdict(out):
    if not out:
        return "allow", ""
    o = json.loads(out)
    h = o.get("hookSpecificOutput") or {}
    if h.get("permissionDecision") == "deny":
        return "deny", h.get("permissionDecisionReason", "")
    if o.get("decision") == "block":
        return "block", o.get("reason", "")
    return "context", h.get("additionalContext", "")


def check(label, ok, detail=""):
    print("%-4s %s%s" % ("ok" if ok else "FAIL", label, ("  -> " + detail[:160]) if not ok and detail else ""))
    if not ok:
        fails.append(label)


# 1. hook cases
for c in json.load(open(os.path.join(ROOT, "tests", "cases.json"), encoding="utf-8")):
    rc, out, err = run_hook(c["hook"], c["input"])
    kind, text = verdict(out)
    exp = c["expect"]
    ok = rc == 0 and (kind == exp if "~" not in exp else (kind == "context" and exp.split("~", 1)[1] in text))
    check("%s: %s" % (c["hook"], c["name"]), ok, "rc=%s kind=%s %s %s" % (rc, kind, text, err))

# 2. once.py: same paragraph twice in one session -> second time nothing; system prompt -> nothing
inp = {"hook_event_name": "UserPromptSubmit", "session_id": "t-once", "prompt": "hello"}
echo = [sys.executable, "-c", "print('Rule A: always run the tests.\\n\\nRule B: never force-push.')"]
r1 = subprocess.run([sys.executable, os.path.join(HOOKS, "once.py"), "para"] + echo, input=json.dumps(inp), capture_output=True, text=True, env=ENV)
r2 = subprocess.run([sys.executable, os.path.join(HOOKS, "once.py"), "para"] + echo, input=json.dumps(inp), capture_output=True, text=True, env=ENV)
check("once.py: first delivery has both rules", "Rule A" in r1.stdout and "Rule B" in r1.stdout, r1.stdout + r1.stderr)
check("once.py: second delivery is empty", r2.stdout.strip() == "", r2.stdout)
r3 = subprocess.run([sys.executable, os.path.join(HOOKS, "once.py"), "para"] + echo,
                    input=json.dumps(dict(inp, session_id="t-once2", prompt="<task-notification>x</task-notification>")),
                    capture_output=True, text=True, env=ENV)
check("once.py: system-event prompt runs nothing", r3.stdout.strip() == "", r3.stdout)
blk = [sys.executable, "-c", "import sys; sys.stderr.write('blocked'); sys.exit(2)"]
r4 = subprocess.run([sys.executable, os.path.join(HOOKS, "once.py"), "para"] + blk, input=json.dumps(inp), capture_output=True, text=True, env=ENV)
check("once.py: exit code 2 passes through", r4.returncode == 2 and "blocked" in r4.stderr, str(r4.returncode))

# 3. memory_nest: an index over the line limit sinks its oldest recent entries
md = tempfile.mkdtemp(prefix="mem-")
idx = ["# Memory", "Read MEMORY-2.md too: tier 2 holds everything.", "", "## High frequency"]
idx += ["- [keep %d](keep_%d.md) - important" % (i, i) for i in range(20)]
idx += ["", "## Recently added"]
for i in range(200):
    p = os.path.join(md, "note_%03d.md" % i)
    open(p, "w").write("x")
    os.utime(p, (time.time() - (300 - i) * 60,) * 2)  # note_000 is the oldest
    idx.append("- [note %d](note_%03d.md) - lesson %d" % (i, i, i))
open(os.path.join(md, "MEMORY.md"), "w").write("\n".join(idx))
r = subprocess.run([sys.executable, os.path.join(HOOKS, "memory_nest.py"), "--apply", "--dir", md], capture_output=True, text=True, env=ENV)
after = open(os.path.join(md, "MEMORY.md")).read()
tier2 = open(os.path.join(md, "MEMORY-2.md")).read()
check("memory_nest: index now under the sink line", after.count("\n") + 1 <= 170, r.stdout)
check("memory_nest: oldest entry moved, newest kept", "note_000.md" in tier2 and "note_199.md" in after and "note_199.md" not in tier2, r.stdout)
check("memory_nest: high-frequency section untouched", all("keep_%d.md" % i in after for i in range(20)))

# 4. memory_recall: a prompt about a tier-2 topic brings the line back
open(os.path.join(md, "MEMORY-2.md"), "a").write("- [wrangler deploy dir](wrangler_dir.md) - pages deploy needs the build dir, not the repo root\n")
rc, out, err = run_hook("memory_recall.py", {"hook_event_name": "UserPromptSubmit", "session_id": "t-recall",
                                             "prompt": "the wrangler deploy uploaded the wrong folder"}, ["--dir", md])
os.environ["HOUSE_RULES_HOME"] = HOME
cfg_path = os.path.join(HOME, "config.json")
json.dump({"language": {"code": "zh"}, "memory": {"dir": md}}, open(cfg_path, "w"))
rc, out, err = run_hook("memory_recall.py", {"hook_event_name": "UserPromptSubmit", "session_id": "t-recall",
                                             "prompt": "the wrangler deploy uploaded the wrong folder"})
check("memory_recall: relevant tier-2 line injected", "wrangler_dir.md" in out, out + err)

# 5. transcript_repair: poisoned transcript is cleaned and stays valid JSONL
proj = tempfile.mkdtemp(prefix="proj-")
os.makedirs(os.path.join(proj, "p1"))
tp = os.path.join(proj, "p1", "abcd1234-0000.jsonl")
img = "A" * 500
lines = [{"type": "user", "message": {"content": [{"type": "text", "text": "look"}, {"type": "image", "source": {"type": "base64", "data": img}}]}},
         {"type": "assistant", "message": {"content": [{"type": "text", "text": "ok"}]}},
         {"type": "system", "errorDetails": {"message": "an image in the conversation could not be processed"}}]
open(tp, "w").write("\n".join(json.dumps(x) for x in lines) + "\n")
os.utime(tp, (time.time() - 5,) * 2)
r = subprocess.run([sys.executable, os.path.join(TOOLS, "transcript_repair.py"), "--root", proj], capture_output=True, text=True)
check("transcript_repair: dry run reports", "images 1" in r.stdout and open(tp).read().count(img) == 1, r.stdout)
r = subprocess.run([sys.executable, os.path.join(TOOLS, "transcript_repair.py"), "--root", proj, "--apply", "--session", "abcd1234"], capture_output=True, text=True)
txt = open(tp).read()
valid = all(json.loads(l) is not None for l in txt.split("\n") if l)
check("transcript_repair: image and error card removed, JSONL valid", img not in txt and "errorDetails" not in txt and valid, r.stdout)
check("transcript_repair: backup written", any(f.startswith("abcd1234-0000.jsonl.bak-") for f in os.listdir(os.path.join(proj, "p1"))))

# 6. todo.py
tf = os.path.join(HOME, "t.json")
T = [sys.executable, os.path.join(TOOLS, "todo.py")]
a = subprocess.run(T + ["add", "renew the TLS cert", "--say", "remind me before it expires", "--due", "2030-01-01", "--file", tf], capture_output=True, text=True)
l1 = subprocess.run(T + ["list", "--file", tf], capture_output=True, text=True)
subprocess.run(T + ["done", "1", "renewed, expiry now 2031", "--file", tf], capture_output=True, text=True)
l2 = subprocess.run(T + ["list", "--file", tf], capture_output=True, text=True)
check("todo.py: add / list / done", "added #1" in a.stdout and "renew the TLS cert" in l1.stdout and "0 item(s)" in l2.stdout, a.stdout + l1.stdout + l2.stdout)

# 7. router self-test on the example rules
r = subprocess.run([sys.executable, os.path.join(HOOKS, "rule_router.py"), "--test", os.path.join(ROOT, "tests", "router_cases.json"),
                    os.path.join(ROOT, "examples", "RULES.md")], capture_output=True, text=True, env=ENV)
check("rule_router --test: no misses, no false positives", r.returncode == 0, r.stdout)

shutil.rmtree(HOME, ignore_errors=True)
shutil.rmtree(md, ignore_errors=True)
shutil.rmtree(proj, ignore_errors=True)
print("\n%s" % ("all tests passed" if not fails else "FAILED: %d" % len(fails)))
sys.exit(1 if fails else 0)
