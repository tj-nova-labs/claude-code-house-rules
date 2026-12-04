#!/usr/bin/env python3
"""rule_router.py - deliver the rule sections a prompt is about, each section once per session.

Why: a long rulebook pasted into every session start gets truncated or ignored. Keep ONE rules file
(never split it into copies that drift apart) and let the topic of each prompt pull in the sections
it needs.

RULES.md format: level-2 headings are sections; a trigger comment right under the heading says when
to deliver it. Triggers are case-insensitive regular expressions.

    ## Deploys
    <!-- triggers: deploy|release|ship it|rollback -->
    Never deploy with a bare `wrangler pages deploy`; use scripts/deploy.sh ...

    ## Core
    <!-- triggers: @session-start -->
    Delivered at session start (and again once after a compaction).

Hook events: UserPromptSubmit (topic sections) and SessionStart (@session-start sections).
Self-test: rule_router.py --test cases.json   (see tests/router_cases.json for the format)
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import SYSTEM_PROMPT, config, emit_context, expand, read_input, state_path  # noqa: E402

TRIG = re.compile(r"<!--\s*triggers:\s*(.*?)\s*-->", re.I)


def load_sections(path):
    try:
        text = open(path, encoding="utf-8").read()
    except FileNotFoundError:
        return []
    secs, cur = [], None
    for line in text.split("\n"):
        if line.startswith("## "):
            cur = {"title": line[3:].strip(), "lines": [line], "triggers": ""}
            secs.append(cur)
        elif cur is not None:
            m = TRIG.search(line)
            if m and not cur["triggers"]:
                cur["triggers"] = m.group(1)
                continue
            cur["lines"].append(line)
    for s in secs:
        s["body"] = "\n".join(s["lines"]).strip()
        # Specific triggers (few alternatives) outrank broad ones when the size budget is tight.
        s["weight"] = s["triggers"].count("|") + 1
    return [s for s in secs if s["triggers"]]


def match(sections, prompt):
    hits = []
    for s in sections:
        if s["triggers"].strip() == "@session-start":
            continue
        try:
            if re.search(s["triggers"], prompt, re.I):
                hits.append(s)
        except re.error as e:
            sys.stderr.write("rule_router: bad trigger in '%s': %s\n" % (s["title"], e))
    return sorted(hits, key=lambda s: s["weight"])


def deliver(sections, sid, cap):
    path = state_path(sid, "rules_sent") if sid else ""
    sent = set()
    if path and os.path.exists(path):
        sent = set(open(path, encoding="utf-8").read().split("\n"))
    out, size = [], 0
    for s in sections:
        if s["title"] in sent:
            continue
        if size + len(s["body"]) > cap:
            out.append("(more rules match this topic: %s - ask for them by name)" % s["title"])
            continue
        out.append(s["body"])
        size += len(s["body"])
        sent.add(s["title"])
    if path:
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(sorted(x for x in sent if x)))
    return "\n\n".join(out)


def self_test(cases_path, rules_path):
    cases = json.load(open(cases_path, encoding="utf-8"))
    secs = load_sections(rules_path)
    tp = fp = fn = 0
    for c in cases:
        got = {s["title"] for s in match(secs, c["prompt"])}
        want = set(c.get("expect", []))
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)
        if got != want:
            print("MISMATCH %-50s want=%s got=%s" % (c["prompt"][:50], sorted(want), sorted(got)))
    print("router self-test: %d cases, hits %d, false positives %d, misses %d" % (len(cases), tp, fp, fn))
    return 0 if fp == 0 and fn == 0 else 1


def main():
    cfg = config()
    rules = expand(cfg["rules_file"])
    if len(sys.argv) > 2 and sys.argv[1] == "--test":
        sys.exit(self_test(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else rules))
    inp = read_input()
    event = inp.get("hook_event_name", "")
    sid = inp.get("session_id", "")
    secs = load_sections(rules)
    if not secs:
        return
    if event == "SessionStart":
        if inp.get("source") in ("compact", "clear"):
            p = state_path(sid, "rules_sent")
            if os.path.exists(p):
                os.remove(p)
        chosen = [s for s in secs if s["triggers"].strip() == "@session-start"]
    elif event == "UserPromptSubmit":
        prompt = str(inp.get("prompt") or "")
        if not prompt or SYSTEM_PROMPT.match(prompt):
            return
        chosen = match(secs, prompt)
    else:
        return
    emit_context(event, deliver(chosen, sid, int(cfg["rules_max_chars"])))


if __name__ == "__main__":
    main()
