<p align="center"><img src="docs/hero.png" alt="claude-code-house-rules — house rules for Claude Code when you run many sessions a day" width="100%"></p>

**Small, stdlib-only hooks that keep long-running, many-session Claude Code setups responsive, informed and recoverable. Every guard ships with the real failure it was written for, as a test.**

<p align="center"><a href="#quick-start">Quick start</a> · <a href="#whats-inside">What's inside</a> · <a href="#writing-rules">Writing rules</a> · <a href="#how-it-compares">Compare</a> · <a href="#faq">FAQ</a> · <a href="README.zh-CN.md">中文</a></p>

<p align="center"><img src="docs/demo.gif" alt="no_hang_guard refusing tail -f, then the 42-check test suite passing" width="100%"></p>

## Why

Run Claude Code all day across many sessions and the same things go wrong:

- a command that never returns (`tail -f`, a polling loop, an ssh without a timeout) freezes a session for hours, and you never see its output;
- `MEMORY.md` grows past the first 200 lines or 25 KB that Claude Code actually loads, and new lessons silently disappear;
- one long rulebook pasted into every session gets truncated or ignored;
- one image the API cannot process breaks a session for good, because the transcript is re-sent every turn.

## Quick start

```bash
git clone https://github.com/tj-nova-labs/claude-code-house-rules
cd claude-code-house-rules
python3 tests/run_tests.py      # 42 recorded good and bad cases
./install.sh --settings         # copies to ~/.claude/house-rules and merges the hooks into ~/.claude/settings.json (backup kept)
```

Start a new session and run `/hooks` to see them. Every hook is independent: copy only the ones you want from [examples/settings.json](examples/settings.json).

## What's inside

| Piece | Event | What it does |
|---|---|---|
| `rule_router.py` | SessionStart, UserPromptSubmit | One `RULES.md`; delivers only the sections whose triggers match the prompt, each once per session. `--test` measures hits, misses and false positives. |
| `once.py` | wraps any hook | Each paragraph of injected context reaches a session once, even when several hooks repeat it. Skips system-event prompts, resets after compaction, passes blocking exit codes through. |
| `memory_nest.py` | Stop | Before `MEMORY.md` reaches the load limit, the oldest "Recently added" entries move to `MEMORY-2.md` (with a backup). |
| `memory_recall.py` | UserPromptSubmit | Brings tier-2 memories back when the prompt is about them (keyword scoring, CJK aware). |
| `no_hang_guard.py` | PreToolUse · Bash | Denies foreground commands that never return and says what to do instead. Override marker, logged. |
| `regex_guard.py` | PreToolUse · Bash | Warns before greps that backtrack catastrophically on long lines or have no timeout after a pipe. |
| `write_verify.py` | PostToolUse · Bash | Checks every `>`, `>>`, `tee` target exists and is not empty, whatever the command echoed. |
| `language_guard.py` | Stop | Asks for a rewrite when the final reply is not in your language (zh, ja, ko, ru, en, ...). Never loops. |
| `tools/transcript_repair.py` | manual | Strips undecodable images and error cards from a session transcript, validates every line, keeps a backup. |
| `tools/todo.py` | any session | A shared "remember this for later" inbox with the user's exact words. Nobody is woken up. File-locked. |

## Writing rules

```markdown
## Deploys
<!-- triggers: deploy|release|ship it|rollback -->
- Deploy only through scripts/deploy.sh; it keeps a rollback point.
```

Triggers are case-insensitive regular expressions. `@session-start` sections are delivered at startup and once more after a compaction. Test triggers against real phrases before trusting them:

```bash
python3 ~/.claude/house-rules/hooks/rule_router.py --test my_phrases.json ~/.claude/house-rules/RULES.md
```

## How it compares

| | house-rules | destructive_command_guard, cc-safety-net | claude-code-japanese-guard | infrastructure showcases |
|---|---|---|---|---|
| Focus | hangs, memory limits, rule delivery, recovery | destructive commands | reply language (Japanese) | skill activation patterns |
| Language guard | any script (zh, ja, ko, ru, en ...) | — | Japanese | — |
| Memory that stays inside the load limit | yes | — | — | — |
| Transcript repair | yes | — | — | — |
| Regression test per guard | 42 cases | yes | — | — |

They complement each other; use a destructive-command guard next to this kit.

## FAQ

**Will a guard block something legitimate?** Each guard has good cases in `tests/cases.json` that must pass untouched. If you hit a false positive, add the command as a good case in a PR. Meanwhile, `# HOUSE_RULES_OVERRIDE=<reason>` lets one command through and logs it.

**Does it slow sessions down?** Each hook is a short Python process with a 10-second timeout and no network access.

**Windows?** The hooks use `fcntl`; use WSL. Contributions for native Windows are welcome.

**Where is state kept?** `~/.claude/house-rules/state/` (or `$HOUSE_RULES_HOME`): per-session "already sent" records, memory backups and the override log.

**Is the 200 lines / 25 KB limit real?** Yes, from the Claude Code memory documentation: the first 200 lines or 25 KB of `MEMORY.md`, whichever comes first, load at session start.

## License

MIT. Part of [tj-nova-labs](https://github.com/tj-nova-labs): [paipan](https://github.com/tj-nova-labs/paipan) · [ship-gates](https://github.com/tj-nova-labs/ship-gates) · [app-review-preflight](https://github.com/tj-nova-labs/app-review-preflight) · [web-sentinel](https://github.com/tj-nova-labs/web-sentinel).
