# Security policy

These hooks run on your machine with your user's permissions every time Claude Code fires an event. They only read the hook JSON from stdin, files under `~/.claude/` (or `$HOUSE_RULES_HOME`), the rules file you configure and your auto-memory directory. They make no network connections.

`tools/transcript_repair.py` rewrites session transcripts only with `--apply`, and keeps a timestamped backup next to each file it changes.

Please report vulnerabilities privately: GitHub *Security* tab → *Report a vulnerability*. Do not open a public issue for a security report. We aim to reply within 7 days.
