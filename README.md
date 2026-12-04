<p align="center"><img src="docs/header.png" alt="claude-code-house-rules" width="100%"></p>

<p align="center"><b>Drop-in, stdlib-only Python hooks for Claude Code that stop hanging Bash commands, keep MEMORY.md inside the part Claude Code loads, inject rules only when a prompt needs them, and repair transcripts broken by a bad image.</b></p>

<p align="center"><a href="https://github.com/tj-nova-labs/claude-code-house-rules/actions/workflows/ci.yml"><img src="https://github.com/tj-nova-labs/claude-code-house-rules/actions/workflows/ci.yml/badge.svg" alt="CI"></a></p>

<p align="center"><a href="#quick-start">Quick start</a> · <a href="#hooks">Hooks</a> · <a href="#writing-rules">Writing rules</a> · <a href="#how-it-compares">Compare</a> · <a href="#faq">FAQ</a> · <a href="README.zh-CN.md">中文</a></p>

## Quick start

```bash
git clone https://github.com/tj-nova-labs/claude-code-house-rules && cd claude-code-house-rules
python3 tools/try_hook.py no_hang_guard "tail -f /var/log/app.log"   # see a hook decide, no Claude Code needed
./install.sh --dry-run                                               # what would be copied and merged
./install.sh --settings                                              # install; ~/.claude/settings.json is backed up first
```

Prefer to start with one hook? Add this to `~/.claude/settings.json` and nothing else:

```json
{ "hooks": { "PreToolUse": [ { "matcher": "Bash", "hooks": [
  { "type": "command", "command": "python3 ~/.claude/house-rules/hooks/no_hang_guard.py", "timeout": 10 } ] } ] } }
```

<p align="center"><img src="docs/demo.gif" alt="try_hook.py showing no_hang_guard deny tail -f, then the regression suite" width="100%"></p>

## Hooks

| Hook | Event | What it does |
|---|---|---|
| `no_hang_guard.py` | PreToolUse · Bash | Denies foreground commands that never return (`tail -f`, `watch`, `logs -f`, unbounded loops, `sleep 900`, ssh without a timeout) and says what to run instead. `# HOUSE_RULES_OVERRIDE=<reason>` lets one through and logs it. |
| `memory_nest.py` | Stop | Claude Code loads only the first 200 lines or 25 KB of `MEMORY.md`. Before that limit, the oldest entries under a configurable heading move to `MEMORY-2.md`, with a backup. |
| `memory_recall.py` | UserPromptSubmit | Brings entries from `MEMORY-2.md` back into context when the prompt is about them (CJK aware). |
| `rule_router.py` | SessionStart, UserPromptSubmit | One `RULES.md`, many sections; delivers a section only when its triggers match the prompt, once per session. `--test` reports hits, misses and false positives. |
| `once.py` | wraps any hook | Each paragraph of injected context reaches a session once, even when several hooks repeat it; skips system-event prompts; resets after compaction. |
| `regex_guard.py` | PreToolUse · Bash | Warns before greps that backtrack catastrophically on long lines or have no timeout after a pipe. |
| `write_verify.py` | PostToolUse · Bash | Checks that every `>`, `>>` and `tee` target exists and is not empty, whatever the command printed. |
| `language_guard.py` | Stop | Asks for a rewrite once when the final reply is not in your language (zh, ja, ko, ru, en ...). |

Tools: `tools/transcript_repair.py` strips undecodable images and error cards from a session transcript (dry run by default, validated, backed up) · `tools/todo.py` is a file-locked, append-only task inbox shared by concurrent sessions · `tools/try_hook.py` runs a hook on a command.

Each hook is a short Python process: **12–13 ms median per invocation** (measured on Apple Silicon, Python 3.9, interpreter start included). No network access. State lives in `~/.claude/house-rules/state/`.

## Writing rules

```markdown
## Deploys
<!-- triggers: deploy|release|ship it|rollback -->
- Deploy only through scripts/deploy.sh; it keeps a rollback point.
```

Triggers are case-insensitive regular expressions; `@session-start` sections are delivered at startup and once more after a compaction. Check triggers against real phrases: `python3 hooks/rule_router.py --test phrases.json RULES.md`.

## How it compares

| | house-rules | [destructive_command_guard](https://github.com/Dicklesworthstone/destructive_command_guard) | [cc-safety-net](https://github.com/kenryu42/cc-safety-net) | [claude-code-japanese-guard](https://github.com/minorun365/claude-code-japanese-guard) |
|---|---|---|---|---|
| Blocks commands that never return | yes | — | — | — |
| Blocks destructive commands | — | yes | yes | — |
| Keeps MEMORY.md inside the load limit | yes | — | — | — |
| Rules delivered by topic | yes | — | — | — |
| Reply-language guard | any script | — | — | Japanese |
| Transcript repair | yes | — | — | — |

Use a destructive-command guard alongside this kit: they cover different failures.

## FAQ

**Will a guard block something legitimate?** Every guard has "must pass" cases next to its "must block" cases in `tests/cases.json`. Hit a false positive? Add it as a case in a PR; meanwhile the override marker lets one command through.

**Is the 200 lines / 25 KB limit real?** Yes. The [Claude Code memory docs](https://code.claude.com/docs/en/memory) state that the first 200 lines or 25 KB of `MEMORY.md`, whichever comes first, load at session start.

**Can I rename the memory headings?** Yes, in `~/.claude/house-rules/config.json` (`memory.recent_heading`, file names and limits).

**Windows?** The hooks use `fcntl`; run Claude Code under WSL.

## Testing

`python3 tests/run_tests.py` feeds every hook the JSON Claude Code would send: 42 recorded good and bad cases, plus memory, transcript and inbox tests.

## License

MIT.
