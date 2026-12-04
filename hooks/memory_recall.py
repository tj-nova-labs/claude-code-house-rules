#!/usr/bin/env python3
"""memory_recall.py - bring tier-2 memory back when the conversation touches it.

UserPromptSubmit hook. Tier 2 (MEMORY-2.md) is not preloaded, so a session will not think of an
old lesson unless something reminds it. This hook scores every tier-2 index line against the words
of the prompt and injects the best matches (each line at most once per session). Lines that are
already in tier 1 are skipped. Works for space-separated languages and for CJK text (bigrams).
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import SYSTEM_PROMPT, config, emit_context, memory_dir, read_input, state_path  # noqa: E402

STOP = set("the and for with that this from have what when where which will would could should into your "
           "about there their them then than just like make made does done also been were they please "
           "can how why who are not you all any our out get use".split())
LINK = re.compile(r"\]\(([^)\s]+\.md)\)")


def terms(text):
    t = set(w for w in re.findall(r"[a-z0-9][a-z0-9_\-]{3,}", text.lower()) if w not in STOP)
    for run in re.findall(r"[㐀-鿿぀-ヿ가-힯]{2,}", text):
        t.update(run[i:i + 2] for i in range(len(run) - 1))
    return t


def main():
    inp = read_input()
    prompt = str(inp.get("prompt") or "")
    if not prompt or SYSTEM_PROMPT.match(prompt):
        return
    cfg = config()
    mc = cfg["memory"]
    mdir = memory_dir(inp, cfg)
    arc, idx = os.path.join(mdir, mc["archive"]), os.path.join(mdir, mc["index"])
    if not mdir or not os.path.exists(arc):
        return
    tier1 = set(LINK.findall(open(idx, encoding="utf-8").read())) if os.path.exists(idx) else set()
    q = terms(prompt)
    if not q:
        return
    sent_p = state_path(inp.get("session_id", ""), "recall_sent")
    sent = set(open(sent_p, encoding="utf-8").read().split("\n")) if os.path.exists(sent_p) else set()
    scored = []
    for line in open(arc, encoding="utf-8"):
        line = line.rstrip("\n")
        m = LINK.search(line)
        if not m or m.group(1) in tier1 or m.group(1) in sent:
            continue
        hit = q & terms(line)
        score = sum(2 if re.match(r"[a-z0-9]", w) else 1 for w in hit)
        if score >= 2:
            scored.append((score, m.group(1), line))
    if not scored:
        return
    scored.sort(key=lambda x: -x[0])
    top = scored[: int(mc["recall_max_lines"])]
    sent.update(name for _, name, _ in top)
    with open(sent_p, "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(sent)))
    body = "\n".join(line for _, _, line in top)
    emit_context("UserPromptSubmit", "Possibly relevant memories from %s (open the linked file in %s for details):\n%s"
                 % (mc["archive"], mdir, body))


if __name__ == "__main__":
    main()
