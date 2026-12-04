#!/usr/bin/env python3
"""no_hang_guard.py - PreToolUse(Bash): refuse commands that never return in the foreground.

The Bash tool waits for the command to finish. A command that never exits freezes the session, and
you never even see its output. Real incidents behind each rule: a polling loop waiting for a file
that already existed froze a session for 9 hours; an ssh without a timeout hung for 13 hours.

Blocked (unless the command runs with run_in_background, or carries the override marker):
  * unbounded loops: while true / until false / for ((;;)), also inside python -c / node -e
  * polling loops (while/until ... sleep ... done) without a counter or limit
  * follow-style commands: tail -f/-F, watch, journalctl -f, docker/kubectl logs -f, less +F, nc -l
  * foreground sleep of 10 minutes or more
  * ssh without -n and without ConnectTimeout / BatchMode / timeout wrapper

Override: append a comment such as  # HOUSE_RULES_OVERRIDE=<why>  to the command. Overrides are
logged to $HOUSE_RULES_HOME/state/overrides.log.
"""
import datetime
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import STATE, config, emit_deny, read_input  # noqa: E402


def strip_heredoc_bodies(cmd):
    """Heredoc bodies are data unless they are fed to a shell interpreter."""
    pat = re.compile(r"(?m)^(?P<head>[^\n]*?<<-?\s*['\"]?(?P<tag>\w+)['\"]?[^\n]*)\n(?P<body>.*?)\n(?P<end>\s*(?P=tag)\s*)$", re.S)

    def rep(m):
        if re.search(r"(^|[\s;&|(])(bash|sh|zsh)\b", m.group("head")) and not re.search(r"\bssh\b", m.group("head")):
            return m.group(0)
        return m.group("head") + "\n__HEREDOC__\n" + m.group("end")
    return pat.sub(rep, cmd)


def findings(cmd):
    scan = strip_heredoc_bodies(cmd)
    scan = re.sub(r"'[^']*'", "''", scan)
    scan = re.sub(r'"(?:[^"\\]|\\.)*"', '""', scan)
    scan = re.sub(r"(?m)^\s*#.*$", "", scan)
    hits = []
    if re.search(r"\bwhile\s+(true|:|1|\[\s*1\s*\]|\[\[\s*1\s*\]\])\s*(;|\n|do|$)", scan) \
            or re.search(r"\buntil\s+(false|0)\b", scan) or re.search(r"\bfor\s*\(\(\s*;\s*;\s*\)\)", scan):
        hits.append("unbounded loop (while true / until false / for ((;;)))")
    loop = re.search(r"\b(until|while)\b(?P<cond>[^\n]{0,200}?)\bdo\b", scan, re.S)
    if loop and not re.search(r"\bread\b", loop.group("cond")):
        rest = scan[loop.end():]
        done = re.search(r"\bdone\b", rest)
        body = rest[:done.start()] if done else rest
        bounded = re.search(r"-lt\b|-le\b|-gt\b|-ge\b|\bseq\b|\bmax\b|\bcount\b|\+\+|\(\([^)]*[<>][^)]*\)\)|\[\[[^]]*[<>][^]]*\]\]",
                            loop.group("cond"))
        if re.search(r"\bsleep\s+\d", body) and done and not bounded and not hits:
            hits.append("polling loop (while/until ... sleep ... done) with no attempt limit")
    loop_kw = r"while\s+(True|true|1)\s*:|while\s*\(\s*(true|1)\s*\)|\bloop\s*do\b"
    for m in re.finditer(r"\b(?:python3?|node|perl|ruby|php)\b[^\n|;]{0,40}?\s-(?:c|e)\s+(?P<q>['\"])(?P<code>(?:\\.|(?!(?P=q)).)*)(?P=q)", cmd, re.S):
        if re.search(loop_kw, m.group("code")):
            hits.append("infinite loop inside an interpreter one-liner (python -c / node -e ...)")
            break
    if re.search(r"\btail\s+(-\w*\s+)*-\w*[fF]|\btail\s+--follow|\bwatch\s+|\bjournalctl\b[^|]*-f\b|\bless\s+\+F\b"
                 r"|\b(docker|kubectl|podman)\s+logs\b[^|;]*\s-f\b|\bnc\s+(-\w*\s+)*-l", scan):
        hits.append("follow-style command (tail -f, watch, journalctl -f, logs -f, nc -l) never exits")
    for s in re.findall(r"\bsleep\s+(\d+)", scan):
        if int(s) >= 600:
            hits.append("foreground sleep %ss (10 minutes or more)" % s)
            break
    ssh_flags = re.findall(r"(?:^|[\s;&|(])ssh\s+(-\S+)?", scan)
    readonly = bool(ssh_flags) and all(f and re.match(r"-[GVQO]", f) for f in ssh_flags)
    if not readonly and re.search(r"(^|[\s;&|(])ssh\s+(?!-\S*[nN]\b)", scan) and "ConnectTimeout" not in scan \
            and "BatchMode" not in scan and not re.search(r"\btimeout\s+\d", scan) \
            and not re.search(r"perl\s+-e\s+['\"]?\s*alarm\s+\d", cmd) and not re.search(r"\|\s*ssh\b", scan):
        hits.append("ssh without -n and without a timeout (ConnectTimeout, BatchMode or a timeout wrapper)")
    return hits


def main():
    inp = read_input()
    if inp.get("tool_name") != "Bash":
        return
    ti = inp.get("tool_input") or {}
    cmd = ti.get("command") or ""
    if not cmd or ti.get("run_in_background"):
        return
    marker = config()["override_marker"]
    if marker in cmd:
        os.makedirs(STATE, exist_ok=True)
        why = cmd.split(marker, 1)[1].split("\n")[0][:160]
        with open(os.path.join(STATE, "overrides.log"), "a", encoding="utf-8") as f:
            f.write("%s %s no_hang_guard %s\n" % (datetime.datetime.now().isoformat(timespec="seconds"),
                                                  inp.get("session_id", ""), why))
        return
    hits = findings(cmd)
    if not hits:
        return
    emit_deny("This command would freeze the session (the Bash tool waits for it forever):\n"
              + "\n".join("  - " + h for h in hits)
              + "\n\nInstead: read the current state once (tail -n 50, a single check); or run it with "
                "run_in_background so you are notified when it ends; give loops a maximum number of attempts; "
                "use `ssh -n -o ConnectTimeout=10 host '...'` or wrap it with a timeout. If this really is the "
                "exception, add `# %s<reason>` to the command." % marker)


if __name__ == "__main__":
    main()
